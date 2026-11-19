"""One analysis session: the step order and its state. All files go through ifcollab.store.

Run 1 (agent): UPLOADED → LOADED → DEIDENTIFIED → IDENTIFIED → AWAITING_REVIEW
Human:         AWAITING_REVIEW → REVIEWED (export accepted by accept_review)
Run 2 (agent): REVIEWED → REVISED → METRICS → REPORTED
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ifcollab.config import MODEL, annotator_name
from ifcollab.domain import codebook
from ifcollab import store
from ifcollab.services import codebook_update, review
from ifcollab.store import SessionStore

STEPS = ["UPLOADED", "LOADED", "DEIDENTIFIED", "IDENTIFIED", "AWAITING_REVIEW", "REVIEWED", "REVISED", "METRICS", "REPORTED"]
NEXT_TOOL = {
    "UPLOADED": "load_transcript",
    "LOADED": "deidentify_transcript",
    "DEIDENTIFIED": "identify_behaviors",
    "IDENTIFIED": "request_human_review",
    "AWAITING_REVIEW": "wait_for_human_review",  # not a tool: Run 1 ends here
    "REVIEWED": "get_review_feedback",
    "REVISED": "compute_group_metrics",
    "METRICS": "submit_coach_report",
    "REPORTED": "done",
}
RUN_GOAL = {"run1": "AWAITING_REVIEW", "run2": "REPORTED"}


class Session:
    def __init__(self, store: SessionStore, state: dict):
        self.store = store
        self.state = state

    @property
    def id(self) -> str:
        return self.store.id

    @property
    def dir(self) -> Path:
        return self.store.dir

    @classmethod
    def create(cls, utterances: list[dict], task_context: str, guardrails: bool, source: str,
               reviewer: str = "", root: Path | None = None, *, title: str = "", parent: str | None = None) -> "Session":
        """`utterances` need speaker and text. The raw rows (with real names) go only to private/.
        `parent`: the session this one re-runs, if any."""
        store = SessionStore.new(root)
        rows = [{"utt_id": f"{store.id}:{i:03d}", "dialogue_id": store.id, "turn": i,
                 "speaker": str(u["speaker"]).strip(), "text": str(u["text"]).strip()} for i, u in enumerate(utterances, 1)]
        store.write_private("upload.json", json.dumps(rows, ensure_ascii=False))
        session = cls(store, {
            "id": store.id, "title": title.strip() or source, "parent": parent,
            "created": datetime.now(timezone.utc).isoformat(), "source": source, "step": "UPLOADED",
            "run_status": "idle", "error": None, "guardrails": guardrails, "task_context": task_context,
            "reviewer": reviewer.strip().lower(), "agent_name": annotator_name(MODEL), "n_utterances": len(rows),
            "versions": None, "failures": {}, "revisions": {}, "metrics": None, "report_sections": None, "improve": None,
        })
        session.save()
        return session

    @classmethod
    def load(cls, sid: str, root: Path | None = None) -> "Session":
        store = SessionStore(sid, root)
        return cls(store, store.read_state())

    def save(self) -> None:
        self.store.write_state(self.state)

    @property
    def step(self) -> str:
        return self.state["step"]

    def advance(self, step: str) -> None:
        if STEPS.index(step) != STEPS.index(self.step) + 1:
            raise RuntimeError(f"cannot move from {self.step} to {step}")
        self.state["step"] = step
        self.save()

    @property
    def next_tool(self) -> str:
        return NEXT_TOOL[self.step]

    def at_least(self, step: str) -> bool:
        return STEPS.index(self.step) >= STEPS.index(step)

    # data the tools need
    def raw_utterances(self) -> list[dict]:
        return json.loads(self.store.read_private("upload.json"))

    def frame(self) -> pd.DataFrame:
        """The de-identified transcript; exists from DEIDENTIFIED on."""
        return self.store.read_transcript()

    def real_names(self) -> list[str]:
        raw = self.store.read_private("deid_map.json")
        return [n for n in json.loads(raw) if not n.startswith("Speaker ")] if raw else []

    def export(self) -> "review.ReviewExport | None":
        """The accepted review export, re-read from disk (the newest saved one)."""
        path = self.state.get("export_file")
        if not path:
            return None
        raw = (self.dir / path).read_text()
        exp, errors = review.validate_export(raw, self.id, list(self.frame().index), self.store.read_labels("agent"), self.state["agent_name"])
        if errors:
            raise RuntimeError(f"saved export no longer validates: {errors}")
        return exp

    def pending_revisions(self) -> list[str]:
        exp = self.export()
        return [u for u in review.revision_targets(exp, self.store.read_labels("agent")) if u not in self.state["revisions"]]

    def accept_review(self, raw: str) -> list[str]:
        """Human export → saved export, human.jsonl, diff.json, step REVIEWED. Returns errors; nothing is saved on error."""
        if self.step != "AWAITING_REVIEW":
            return [f"this session is at step {self.step}; reviews are accepted only at AWAITING_REVIEW"]
        agent = self.store.read_labels("agent")
        exp, errors = review.validate_export(raw, self.id, list(self.frame().index), agent, self.state["agent_name"])
        if errors:
            return errors
        path = self.store.save_export(exp.reviewer, exp.exported_at, raw)
        self.store.write_labels("human", review.build_human(exp, agent, self.state["agent_name"], codebook.version()))
        self.store.write_diff(review.compute_diff(exp, agent, self.state["versions"] or {}))
        self.state.update(reviewer=exp.reviewer, export_file=str(path.relative_to(self.dir)), revisions={})
        self.advance("REVIEWED")
        return []

    # Improvement loop: an optional branch after REPORTED; it never changes the step.
    def request_improvement(self) -> None:
        self.state["improve"] = {"requested": True, "status": "waiting", "base_codebook": None, "applied_version": None, "error": None}
        self.save()

    def propose_codebook_changes(self, chat=None) -> dict:
        """Ask the model for codebook changes from this session's review; validated proposals go to improve/proposal.json."""
        diff = self.store.read_diff() or {"items": []}
        transcript = self.frame()
        text = codebook.text()
        items = codebook_update.build_context(transcript, self.store.read_labels("agent"), diff, codebook.rule_texts(text))
        raw = codebook_update.propose(items, text, chat=chat)
        proposals, rejected = codebook_update.validate(raw, text, dict(transcript["text"]), {d["utt_id"] for d in diff["items"]})
        proposal = {"base_codebook": codebook.version(text), "created": datetime.now(timezone.utc).isoformat(),
                    "proposals": proposals, "rejected": rejected}
        self.store.write_proposal(proposal)
        self.state["improve"].update(status="ready", base_codebook=proposal["base_codebook"], error=None)
        self.save()
        return proposal

    def apply_codebook_changes(self, decisions: dict[str, dict]) -> str:
        """`decisions`: proposal id → {"accept": bool, "new_text": str | None (the reviewer's edit)}. Undecided = rejected.
        Accepted changes are validated again (edits included), written to codebook.md, and recorded. Returns the new version."""
        proposal = self.store.read_proposal()
        if not proposal or (self.state.get("improve") or {}).get("status") != "ready":
            raise ValueError("there is no proposal ready to apply")
        accepted = [{**p, "new_text": decisions[p["id"]].get("new_text") or p["new_text"]}
                    for p in proposal["proposals"] if decisions.get(p["id"], {}).get("accept")]
        transcript = self.frame()
        diff_ids = {d["utt_id"] for d in (self.store.read_diff() or {"items": []})["items"]}
        old = codebook.text()
        checked, rejected = codebook_update.validate(accepted, old, dict(transcript["text"]), diff_ids)
        if rejected:
            raise ValueError("; ".join(f"{r['proposal'].get('rule_id') or r['proposal'].get('behavior')}: {r['reason']}" for r in rejected))
        new = codebook_update.apply(old, checked, proposal["base_codebook"], self.id)
        version = codebook.version(new)
        now = datetime.now(timezone.utc).isoformat()
        store.write_codebook(new, old, {
            "version": version, "base_version": proposal["base_codebook"], "session_id": self.id, "applied_at": now,
            "changes": [{k: p[k] for k in ("kind", "rule_id", "old_text", "new_text", "reason", "utt_ids")} for p in checked]})
        applied = {c["id"]: c for c in checked}  # an added rule may be renumbered if an earlier one was rejected
        for p in proposal["proposals"]:
            c = applied.get(p["id"])
            p["status"] = "accepted" if c else "rejected"
            if c:
                p.update(new_text=c["new_text"], rule_id=c["rule_id"])
        self.store.write_proposal(proposal)
        self.state["improve"].update(status="applied", applied_version=version)
        self.save()
        return version

    def decline_codebook_changes(self) -> None:
        if (self.state.get("improve") or {}).get("status") not in ("ready", "failed"):
            raise ValueError("there is no proposal to decline")
        if proposal := self.store.read_proposal():
            for p in proposal["proposals"]:
                p["status"] = "rejected"
            self.store.write_proposal(proposal)
        self.state["improve"]["status"] = "declined"
        self.save()
