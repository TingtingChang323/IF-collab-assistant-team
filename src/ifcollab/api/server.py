"""Local web server: REST endpoints, live progress over server-sent events, and the built frontend (web/dist).

Flow: POST /api/sessions → POST /run (Run 1) → human review in the page → POST /review (saves, then starts Run 2)
→ GET /report.html. Nothing under a session's private/ folder is ever returned.
"""

import asyncio
import io
import json
import logging
import re
import threading

import ollama
import pandas as pd
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse

from ifcollab.agent.loop import current_run, run_agent
from ifcollab.agent.session import Session
from ifcollab.config import DEMO_DIR, GOLD_DIR, MODEL, SESSIONS_DIR, WEB_DIR
from ifcollab.domain import behaviors
from ifcollab.services.validation import validate_transcript

MAX_UPLOAD_BYTES = 1_000_000
DEMO_RUN = "1112_demo"
GUARDRAIL_DEMO = "guardrail_demo"
GUARDRAIL_TASK = "Group discussion: should the city close downtown streets to cars on weekends?"
TERMINAL_EVENTS = {"done", "failed"}
log = logging.getLogger("ifcollab.api")

app = FastAPI(title="IF Collaborative Behavior Assistant")


class RunManager:
    """Runs one agent run at a time in a background thread and keeps its events for streaming."""

    def __init__(self):
        self.lock = threading.Lock()
        self.active: str | None = None
        self.events: dict[str, list[dict]] = {}

    def start(self, session: Session) -> None:
        with self.lock:
            if self.active:
                raise HTTPException(409, "Another analysis is already running. Wait for it to finish.")
            self.active = session.id
            self.events[self.active] = []
        session.state.update(run_status="running", error=None)
        session.save()
        threading.Thread(target=self._run, args=(session,), daemon=True).start()

    def _run(self, session: Session) -> None:
        emit = self.events[session.id].append
        try:
            run_agent(session, emit)
            session.state["run_status"] = "completed"
            session.save()
            log.info("session %s run finished at step %s", session.id, session.step)
            emit({"type": "done", "step": session.step})
        except Exception as e:  # any failure must reach the user, not vanish in a thread
            session.state.update(run_status="failed", error=f"{type(e).__name__}: {e}")
            session.save()
            log.exception("session %s run failed at step %s", session.id, session.step)
            emit({"type": "failed", "error": session.state["error"]})
        finally:
            with self.lock:
                self.active = None


manager = RunManager()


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


def _public(session: Session) -> dict:
    """What the page may see: state, the de-identified transcript, and labels. Never private/."""
    state = dict(session.state)
    if state["run_status"] == "running" and manager.active != session.id:
        state.update(run_status="failed", error="The server stopped during this analysis. Press Continue to resume.")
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
    return [{"id": b.id, "name": b.name, "color": b.color, "color_dark": b.color_dark} for b in behaviors.behaviors()]


@app.get("/api/samples")
def samples() -> list[dict]:
    return _samples()


@app.post("/api/sessions")
async def create_session(sample: str | None = Form(None), file: UploadFile | None = File(None), task_context: str = Form(""),
                         reviewer: str = Form(""), guardrails_on: bool = Form(True, alias="guardrails")) -> dict:
    if bool(sample) == bool(file):
        raise HTTPException(400, "Choose either a sample or a CSV file.")
    reviewer = reviewer.strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", reviewer):
        raise HTTPException(400, "Reviewer name must be one simple word (letters, digits, _).")
    if sample:
        rows, default_task = _sample_rows(sample)
        source = f"sample:{sample}"
    else:
        rows, default_task = _parse_upload(await file.read()), ""
        source = f"upload:{file.filename}"
    if errors := validate_transcript(rows):
        raise HTTPException(400, "; ".join(errors))
    session = Session.create(rows, task_context.strip() or default_task, guardrails_on, source, reviewer, SESSIONS_DIR)
    return {"id": session.id}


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
async def submit_review(sid: str, request: Request) -> dict:
    """Save the reviewer's export (validated), then start Run 2 automatically."""
    session = _load(sid)
    raw = (await request.body()).decode("utf-8", errors="replace")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The review is larger than 1 MB.")
    if errors := session.accept_review(raw):
        raise HTTPException(400, {"errors": errors})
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
