"""Local web server: REST endpoints, live progress over server-sent events, and the built frontend (web/dist).

Flow: POST /api/sessions → POST /run (Run 1) → human review in the page → POST /review (saves, then starts Run 2)
→ GET /report.html. Nothing under a session's private/ folder is ever returned.
"""

import asyncio
import base64
import io
import json
import logging
import re
import secrets
import threading
from pathlib import Path

import ollama
import pandas as pd
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from ifcollab.agent.loop import current_run, run_agent
from ifcollab.agent.session import Session
from ifcollab.config import DEMO_DIR, GOLD_DIR, MODEL, PASSCODE, SESSIONS_DIR, WEB_DIR
from ifcollab.domain import behaviors, codebook
from ifcollab.services.validation import validate_transcript
from ifcollab.services import codebook_update
from ifcollab.store import codebook_changes, summaries

MAX_UPLOAD_BYTES = 1_000_000
MAX_TITLE = 120
DEMO_RUN = "1112_demo"
GUARDRAIL_DEMO = "guardrail_demo"
GUARDRAIL_TASK = "Group discussion: should the city close downtown streets to cars on weekends?"
TERMINAL_EVENTS = {"done", "failed"}
log = logging.getLogger("ifcollab.api")

app = FastAPI(title="IF Collaborative Behavior Assistant")


def _passcode_ok(authorization: str) -> bool:
    """HTTP Basic Auth: any username; the password must equal PASSCODE."""
    scheme, _, encoded = authorization.partition(" ")
    try:
        password = base64.b64decode(encoded, validate=True).decode().partition(":")[2]
    except ValueError:  # bad base64 or bad UTF-8
        return False
    return scheme.lower() == "basic" and secrets.compare_digest(password.encode(), PASSCODE.encode())


@app.middleware("http")
async def require_passcode(request: Request, call_next):
    """With IF_PASSCODE set (public tunnel link), every request, page and API alike, needs the passcode.
    The browser asks once and resends it, so the frontend needs no login code."""
    if PASSCODE and not _passcode_ok(request.headers.get("authorization", "")):
        return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="Coach report demo"'})
    return await call_next(request)


class RunManager:
    """Runs one job at a time (an agent run or a codebook proposal: one local model) in a background thread,
    and keeps its events for streaming."""

    def __init__(self):
        self.lock = threading.Lock()
        self.active: str | None = None
        self.events: dict[str, list[dict]] = {}

    def _launch(self, session: Session, job, prepare) -> None:
        """Take the single slot first, so a refused start never leaves the session marked as running."""
        with self.lock:
            if self.active:
                raise HTTPException(409, "Another analysis is already running. Wait for it to finish.")
            self.active = session.id
            self.events[self.active] = []
        prepare()
        session.save()
        threading.Thread(target=self._run, args=(session, job), daemon=True).start()

    def _run(self, session: Session, job) -> None:
        try:
            job(session, self.events[session.id].append)
        finally:
            with self.lock:
                self.active = None

    def start(self, session: Session) -> None:
        """The next agent run; after Run 2, also the codebook proposal if the reviewer asked for one."""
        self._launch(session, _agent_job, lambda: session.state.update(run_status="running", error=None))

    def start_proposal(self, session: Session) -> None:
        self._launch(session, lambda s, emit: (_proposal_job(s, emit), emit({"type": "done", "step": s.step})),
                     lambda: session.state["improve"].update(status="analyzing", error=None))


def _agent_job(session: Session, emit) -> None:
    try:
        run_agent(session, emit)
        session.state["run_status"] = "completed"
        session.save()
        log.info("session %s run finished at step %s", session.id, session.step)
    except Exception as e:  # any failure must reach the user, not vanish in a thread
        session.state.update(run_status="failed", error=f"{type(e).__name__}: {e}")
        session.save()
        log.exception("session %s run failed at step %s", session.id, session.step)
        emit({"type": "failed", "error": session.state["error"]})
        return
    if session.step == "REPORTED" and (session.state.get("improve") or {}).get("status") == "waiting":
        session.state["improve"]["status"] = "analyzing"
        session.save()
        _proposal_job(session, emit)  # the report is already saved; a proposal failure does not fail the run
    emit({"type": "done", "step": session.step})


def _proposal_job(session: Session, emit) -> None:
    emit({"type": "proposal_start"})
    try:
        n = len(session.propose_codebook_changes()["proposals"])
        log.info("session %s codebook proposal ready: %d changes", session.id, n)
        emit({"type": "proposal_ready", "n": n})
    except Exception as e:
        session.state["improve"].update(status="failed", error=f"{type(e).__name__}: {e}")
        session.save()
        log.exception("session %s codebook proposal failed", session.id)
        emit({"type": "proposal_failed", "error": session.state["improve"]["error"]})


manager = RunManager()
coaching_plan_lock = threading.Lock()


def _load(sid: str) -> Session:
    try:
        return Session.load(sid, SESSIONS_DIR)
    except (ValueError, FileNotFoundError):
        raise HTTPException(404, "Session not found.")


def _samples() -> list[dict]:
    """Demo inputs only: data/demo/*.csv. Gold runs are few-shot sources and are never offered as test input."""
    manifest = GOLD_DIR / DEMO_RUN / "manifest.json"
    dialogues = {d["dialogue_id"]: d for d in json.loads(manifest.read_text())["dialogues"]} if manifest.exists() else {}
    out = []
    for path in sorted(DEMO_DIR.glob("*.csv")):
        if path.stem == GUARDRAIL_DEMO:
            out.append({"id": path.stem, "name": "Guardrail demo (synthetic: real names and prompt injection)", "task_context": GUARDRAIL_TASK})
        elif d := dialogues.get(path.stem):
            out.append({"id": path.stem, "name": f"DeliData group {path.stem} ({d['n_utterances']} utterances, {d['n_participants']} people)",
                        "task_context": d["task_context"]})
    return out


def _sample_rows(sample_id: str) -> tuple[list[dict], str]:
    sample = next((s for s in _samples() if s["id"] == sample_id), None)
    if sample is None:
        raise HTTPException(400, "Unknown sample.")
    df = pd.read_csv(DEMO_DIR / f"{sample_id}.csv", dtype=str, keep_default_na=False)
    return df[["speaker", "text"]].to_dict("records"), sample["task_context"]


def _parse_upload(raw: bytes) -> list[dict]:
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The file is larger than 1 MB.")
    try:
        df = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False)
    except (ValueError, pd.errors.ParserError, UnicodeDecodeError):
        raise HTTPException(400, "The file could not be read as a CSV.")
    if not {"speaker", "text"} <= set(df.columns):
        raise HTTPException(400, "The CSV needs the columns speaker and text.")
    return df[["speaker", "text"]].to_dict("records")


def _live_status(state: dict) -> dict:
    """A job saved as running whose session is not active was cut off by a server stop: report it as failed."""
    if manager.active == state["id"]:
        return state
    if state["run_status"] == "running":
        state = {**state, "run_status": "failed", "error": "The server stopped during this analysis. Press Continue to resume."}
    if (state.get("improve") or {}).get("status") == "analyzing":
        state = {**state, "improve": {**state["improve"], "status": "failed", "error": "The server stopped while proposing changes."}}
    return state


def _public(session: Session) -> dict:
    """What the page may see: state, the de-identified transcript, and labels. Never private/."""
    state = _live_status(dict(session.state))
    state.pop("export_file", None)
    store = session.store
    state["transcript"] = store.read_transcript().reset_index().to_dict("records") if session.at_least("DEIDENTIFIED") else []
    state["labels"] = {k: store.read_labels(k) for k in ("agent", "final")}
    state["diff"] = store.read_diff()
    state["next_run"] = current_run(session)
    return state


@app.get("/api/health")
def health() -> dict:
    try:
        ollama.show(MODEL)
        return {"ready": True, "model": MODEL}
    except Exception as e:
        return {"ready": False, "model": MODEL, "detail": f"{type(e).__name__}: {e}"}


@app.get("/api/behaviors")
def get_behaviors() -> list[dict]:
    return [{"id": b.id, "name": b.name, "color": b.color, "color_dark": b.color_dark, "definition": b.definition}
            for b in behaviors.behaviors()]


@app.get("/api/codebook")
def get_codebook() -> dict:
    """The codebook as written (rendered as Markdown without raw HTML), with its version and rule texts by id."""
    return {"version": codebook.version(), "markdown": codebook.text(), "rules": codebook.rule_texts()}


@app.get("/api/samples")
def samples() -> list[dict]:
    return _samples()


@app.get("/api/sessions")
def list_sessions() -> list[dict]:
    return [_live_status(s) for s in summaries(SESSIONS_DIR)]


def _title(title: str) -> str:
    title = title.strip()
    if len(title) > MAX_TITLE:
        raise HTTPException(400, f"The title is longer than {MAX_TITLE} characters.")
    return title


def _reviewer(name: str) -> str:
    name = name.strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", name):
        raise HTTPException(400, "Reviewer name must be one simple word (letters, digits, _).")
    return name


@app.post("/api/sessions")
async def create_session(sample: str | None = Form(None), file: UploadFile | None = File(None), task_context: str = Form(""),
                         reviewer: str = Form(""), guardrails_on: bool = Form(True, alias="guardrails"),
                         title: str = Form("")) -> dict:
    if bool(sample) == bool(file):
        raise HTTPException(400, "Choose either a sample or a CSV file.")
    reviewer = _reviewer(reviewer)
    if sample:
        rows, default_task = _sample_rows(sample)
        source, default_title = f"sample:{sample}", next(s["name"] for s in _samples() if s["id"] == sample)
    else:
        rows, default_task = _parse_upload(await file.read()), ""
        source, default_title = f"upload:{file.filename}", Path(file.filename or "upload").stem
    if errors := validate_transcript(rows):
        raise HTTPException(400, "; ".join(errors))
    session = Session.create(rows, task_context.strip() or default_task, guardrails_on, source, reviewer, SESSIONS_DIR,
                             title=_title(title) or default_title[:MAX_TITLE])
    return {"id": session.id}


@app.post("/api/session-pairs")
async def create_session_pair(before: UploadFile = File(...), after: UploadFile = File(...),
                              title: str = Form(...), task_context: str = Form(""),
                              reviewer: str = Form("")) -> dict[str, str]:
    reviewer = _reviewer(reviewer)
    title = _title(title)
    if not title or len(title) > MAX_TITLE - len(" (before)"):
        raise HTTPException(400, f"Give the pair a title between 1 and {MAX_TITLE - len(' (before)')} characters.")
    uploads = (("before", before), ("after", after))
    inputs = {}
    rosters = {}
    for phase, file in uploads:
        rows = _parse_upload(await file.read(MAX_UPLOAD_BYTES + 1))
        for row in rows:
            row["speaker"] = row["speaker"].strip()
        if errors := validate_transcript(rows):
            raise HTTPException(400, f"{phase.capitalize()} CSV: {'; '.join(errors)}")
        roster = {row["speaker"] for row in rows}
        if not all(re.fullmatch(r"Speaker [A-G]", name) for name in roster):
            raise HTTPException(400, f"{phase.capitalize()} CSV: use anonymous speaker IDs such as Speaker A.")
        inputs[phase] = rows
        rosters[phase] = roster
    if rosters["before"] != rosters["after"]:
        raise HTTPException(400, "Both CSVs must use the same speaker IDs for the same people.")

    pair = {}
    try:
        for phase, _ in uploads:
            pair[phase] = Session.create(inputs[phase], task_context.strip(), True, f"paired upload:{phase}",
                                         reviewer, SESSIONS_DIR, title=f"{title} ({phase})")
        for phase, other in (("before", "after"), ("after", "before")):
            pair[phase].state["pair"] = {"phase": phase, "peer_id": pair[other].id}
            pair[phase].save()
    except OSError:
        for session in pair.values():
            session.store.delete()
        raise
    return {phase: session.id for phase, session in pair.items()}


class SessionPatch(BaseModel):
    title: str


@app.patch("/api/sessions/{sid}")
def rename_session(sid: str, patch: SessionPatch) -> dict:
    session = _load(sid)
    if not (title := _title(patch.title)):
        raise HTTPException(400, "The title cannot be empty.")
    session.state["title"] = title
    session.save()
    return {"id": sid, "title": title}


@app.delete("/api/sessions/{sid}")
def delete_session(sid: str) -> dict:
    session = _load(sid)
    if manager.active == sid:
        raise HTTPException(409, "This analysis is running. Wait for it to finish before deleting it.")
    with coaching_plan_lock:
        session.store.delete()
    manager.events.pop(sid, None)
    return {"deleted": sid}


@app.post("/api/sessions/{sid}/rerun")
def rerun_session(sid: str) -> dict:
    """A new session from the same upload, analyzed with the current model and codebook. The original is kept."""
    parent = _load(sid)
    s = parent.state
    child = Session.create(parent.raw_utterances(), s["task_context"], s["guardrails"], s["source"], s["reviewer"],
                           SESSIONS_DIR, title=f"{s.get('title') or s['source']} (re-run)"[:MAX_TITLE], parent=sid)
    return {"id": child.id}


@app.post("/api/sessions/{sid}/run")
def run_session(sid: str) -> dict:
    session = _load(sid)
    if current_run(session) is None:
        raise HTTPException(409, "Nothing to run: the session is waiting for human review or already complete.")
    manager.start(session)
    return {"status": "running"}


@app.get("/api/sessions/{sid}")
def get_session(sid: str) -> dict:
    return _public(_load(sid))


@app.post("/api/sessions/{sid}/review")
async def submit_review(sid: str, request: Request, propose_codebook: bool = False) -> dict:
    """Save the reviewer's export (validated), then start Run 2 automatically.
    `propose_codebook`: after the report, propose codebook changes from this review."""
    session = _load(sid)
    raw = (await request.body()).decode("utf-8", errors="replace")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The review is larger than 1 MB.")
    if errors := session.accept_review(raw):
        raise HTTPException(400, {"errors": errors})
    if propose_codebook:
        session.request_improvement()
    try:
        manager.start(session)
    except HTTPException:  # saved, but another run is active: the page offers Continue
        return {"status": "saved", "run": "busy"}
    return {"status": "saved", "run": "running"}


@app.get("/api/sessions/{sid}/report.html")
def report_html(sid: str, download: bool = False) -> HTMLResponse:
    session = _load(sid)
    if session.step != "REPORTED":
        raise HTTPException(409, "The report is not ready yet.")
    headers = {"Content-Disposition": f'attachment; filename="coach_report_{sid}.html"'} if download else {}
    return HTMLResponse((session.dir / "report.html").read_text(), headers=headers)


class CoachingPlan(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    action: str = Field(min_length=1, max_length=1000)
    look_for: str = Field(default="", max_length=1000)
    notes: str = Field(default="", max_length=2000)


def _reported(sid: str) -> Session:
    session = _load(sid)
    if session.step != "REPORTED":
        raise HTTPException(409, "Finish the coach report before saving a coaching plan.")
    return session


@app.get("/api/sessions/{sid}/coaching-plan", response_model=CoachingPlan | None)
def get_coaching_plan(sid: str) -> dict | None:
    return _reported(sid).store.read_coaching_plan()


@app.put("/api/sessions/{sid}/coaching-plan")
def save_coaching_plan(sid: str, plan: CoachingPlan) -> CoachingPlan:
    with coaching_plan_lock:
        _reported(sid).store.write_coaching_plan(plan.model_dump())
    return plan


def _improving(sid: str) -> Session:
    session = _load(sid)
    if not (session.state.get("improve") or {}).get("requested"):
        raise HTTPException(404, "No codebook proposal was requested for this analysis.")
    return session


@app.get("/api/sessions/{sid}/proposal")
def get_proposal(sid: str) -> dict:
    session = _improving(sid)
    return {"improve": _live_status(session.state)["improve"], "proposal": session.store.read_proposal()}


@app.post("/api/sessions/{sid}/proposal")
def retry_proposal(sid: str) -> dict:
    """Make the proposal again (after a failure, or when the codebook changed since it was made)."""
    session = _improving(sid)
    if session.step != "REPORTED" or _live_status(session.state)["improve"]["status"] not in ("failed", "ready"):
        raise HTTPException(409, "A proposal can be made again only after the report, when the last one failed or is waiting.")
    manager.start_proposal(session)
    return {"status": "analyzing"}


class Decision(BaseModel):
    accept: bool
    new_text: str | None = None


class ApplyRequest(BaseModel):
    decisions: dict[str, Decision]


@app.post("/api/sessions/{sid}/proposal/apply")
def apply_proposal(sid: str, body: ApplyRequest) -> dict:
    session = _improving(sid)
    if manager.active:  # labeling reads the codebook on every call; never change it under a running analysis
        raise HTTPException(409, "An analysis is running. Apply the changes after it finishes.")
    try:
        version = session.apply_codebook_changes({k: d.model_dump() for k, d in body.decisions.items()})
    except codebook_update.StaleCodebook as e:
        raise HTTPException(409, f"{e}. Make the proposal again.")
    except ValueError as e:
        raise HTTPException(400, str(e))
    log.info("session %s applied codebook changes: now %s", sid, version)
    return {"version": version}


@app.post("/api/sessions/{sid}/proposal/decline")
def decline_proposal(sid: str) -> dict:
    session = _improving(sid)
    try:
        session.decline_codebook_changes()
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {"status": "declined"}


@app.get("/api/codebook/changes")
def get_codebook_changes() -> list[dict]:
    return codebook_changes()


@app.get("/api/sessions/{sid}/events")
async def session_events(sid: str, last_event_id: int = Header(0)) -> StreamingResponse:
    _load(sid)

    async def stream():
        i = last_event_id
        while True:
            events = manager.events.get(sid, [])
            while i < len(events):
                event = events[i]
                i += 1
                yield f"id: {i}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
                if event["type"] in TERMINAL_EVENTS:
                    return
            if manager.active != sid and i >= len(manager.events.get(sid, [])):
                yield 'data: {"type": "idle"}\n\n'
                return
            await asyncio.sleep(0.25)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.get("/{path:path}", include_in_schema=False)
def frontend(path: str) -> FileResponse:
    """Built frontend files; any other page path gets index.html so client-side routes survive a reload."""
    if path == "api" or path.startswith("api/"):
        raise HTTPException(404, "Not found.")
    root = WEB_DIR.resolve()
    file = (root / path).resolve()
    if path and file.is_file() and file.is_relative_to(root):
        return FileResponse(file)
    if not (root / "index.html").is_file():
        raise HTTPException(503, "The frontend is not built. Run: npm --prefix web install && npm --prefix web run build")
    return FileResponse(root / "index.html")
