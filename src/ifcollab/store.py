"""All file reads and writes for sessions and gold runs. Swap this module to move to SQLite.

Session layout (data/sessions/<id>/):
    session.json                    state, task context, reviewer, versions; never real names
    private/                        raw upload and deid_map.json; read by code only, never returned by the API
    transcript.csv                  de-identified utterances
    labels/{agent,human,final}.jsonl
    review/export_<reviewer>_<ts>.json, review/diff.json
    events.jsonl                    agent tool calls
    report.md, report.html
    coaching_plan.json              coach's editable follow-up plan
    improve/proposal.json           proposed codebook changes from this review

Codebook changes (data/feedback/codebook_changes/): <old version>_<timestamp>.md snapshots and <new version>.json records.
"""

import json
import os
import re
import shutil
import uuid
from pathlib import Path

import pandas as pd

from ifcollab import config

LABEL_KINDS = ("agent", "human", "final")
TRANSCRIPT_COLUMNS = ["utt_id", "dialogue_id", "turn", "speaker", "text"]


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def _jsonl(records) -> str:
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)


class SessionStore:
    def __init__(self, sid: str, root: Path | None = None):
        if not re.fullmatch(r"[0-9a-f]{12}", sid):  # sid comes from URLs; never let it build an arbitrary path
            raise ValueError(f"invalid session id: {sid!r}")
        self.id = sid
        self.dir = (root or config.SESSIONS_DIR) / sid

    @classmethod
    def new(cls, root: Path | None = None) -> "SessionStore":
        store = cls(uuid.uuid4().hex[:12], root)
        store.dir.mkdir(parents=True)
        return store

    def exists(self) -> bool:
        return (self.dir / "session.json").exists()

    # state
    def read_state(self) -> dict:
        return json.loads((self.dir / "session.json").read_text())

    def write_state(self, state: dict) -> None:
        _write_atomic(self.dir / "session.json", json.dumps(state, ensure_ascii=False, indent=1))

    # private: raw upload and name map
    def write_private(self, name: str, text: str) -> None:
        _write_atomic(self.dir / "private" / Path(name).name, text)

    def read_private(self, name: str) -> str | None:
        path = self.dir / "private" / Path(name).name
        return path.read_text() if path.exists() else None

    # transcript
    def write_transcript(self, rows: list[dict]) -> None:
        _write_atomic(self.dir / "transcript.csv", pd.DataFrame(rows, columns=TRANSCRIPT_COLUMNS).to_csv(index=False))

    def read_transcript(self) -> pd.DataFrame:
        return pd.read_csv(self.dir / "transcript.csv", dtype={"dialogue_id": str, "utt_id": str},
                           keep_default_na=False).set_index("utt_id")

    # labels: {utt_id: record}
    def write_labels(self, kind: str, records: dict[str, dict]) -> None:
        if kind not in LABEL_KINDS:
            raise ValueError(f"unknown label kind: {kind}")
        _write_atomic(self.dir / "labels" / f"{kind}.jsonl", _jsonl(records.values()))

    def read_labels(self, kind: str) -> dict[str, dict]:
        if kind not in LABEL_KINDS:
            raise ValueError(f"unknown label kind: {kind}")
        return {r["utt_id"]: r for r in _read_jsonl(self.dir / "labels" / f"{kind}.jsonl")}

    # review
    def save_export(self, reviewer: str, exported_at: str, raw: str) -> Path:
        """Keep every export as sent; a later export never overwrites an earlier one."""
        stamp = re.sub(r"[^0-9A-Za-z]", "", exported_at)
        path = self.dir / "review" / f"export_{Path(reviewer).name}_{stamp}.json"
        _write_atomic(path, raw)
        return path

    def write_diff(self, diff: dict) -> None:
        _write_atomic(self.dir / "review" / "diff.json", json.dumps(diff, ensure_ascii=False, indent=1))

    def read_diff(self) -> dict | None:
        path = self.dir / "review" / "diff.json"
        return json.loads(path.read_text()) if path.exists() else None

    # events and report
    def append_event(self, event: dict) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        with open(self.dir / "events.jsonl", "a") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")

    def read_events(self) -> list[dict]:
        return _read_jsonl(self.dir / "events.jsonl")

    def write_report(self, markdown: str, html: str) -> None:
        _write_atomic(self.dir / "report.md", markdown)
        _write_atomic(self.dir / "report.html", html)

    def read_coaching_plan(self) -> dict | None:
        try:
            return json.loads((self.dir / "coaching_plan.json").read_text())
        except FileNotFoundError:
            return None

    def write_coaching_plan(self, plan: dict) -> None:
        _write_atomic(self.dir / "coaching_plan.json", json.dumps(plan, ensure_ascii=False, indent=1))

    def write_proposal(self, proposal: dict) -> None:
        _write_atomic(self.dir / "improve" / "proposal.json", json.dumps(proposal, ensure_ascii=False, indent=1))

    def read_proposal(self) -> dict | None:
        path = self.dir / "improve" / "proposal.json"
        return json.loads(path.read_text()) if path.exists() else None

    def delete(self) -> None:
        shutil.rmtree(self.dir)


def read_gold(run: str, annotator: str) -> dict[str, dict]:
    return {r["utt_id"]: r for r in _read_jsonl(config.GOLD_DIR / Path(run).name / "annotations" / f"{Path(annotator).name}.jsonl")}


def session_ids(root: Path | None = None) -> list[str]:
    root = root or config.SESSIONS_DIR
    return sorted(p.name for p in root.iterdir() if (p / "session.json").exists()) if root.exists() else []


SUMMARY_FIELDS = ("id", "title", "parent", "created", "source", "step", "run_status", "guardrails", "n_utterances", "improve")


def summaries(root: Path | None = None) -> list[dict]:
    """The session list, newest first: only SUMMARY_FIELDS of each session.json, nothing from private/.
    Sessions made before titles existed use their source as the title."""
    out = []
    for sid in session_ids(root):
        state = SessionStore(sid, root).read_state()
        row = {k: state.get(k) for k in SUMMARY_FIELDS}
        row["title"] = row["title"] or state["source"]
        out.append(row)
    return sorted(out, key=lambda r: r["created"], reverse=True)


def write_codebook(text: str, old_text: str, record: dict) -> None:
    """Snapshot the old codebook and keep a record of the change, then replace codebook.md.
    `record` needs version and base_version; its snapshot file name is filled in here."""
    root = config.CODEBOOK_CHANGES_DIR
    stamp = re.sub(r"[^0-9A-Za-z]", "", record["applied_at"])
    snapshot = f"{record['base_version']}_{stamp}.md"
    _write_atomic(root / snapshot, old_text)
    _write_atomic(root / f"{record['version']}.json", json.dumps({**record, "snapshot": snapshot}, ensure_ascii=False, indent=1))
    _write_atomic(config.CODEBOOK, text)


def codebook_changes() -> list[dict]:
    """Applied codebook changes, newest first."""
    root = config.CODEBOOK_CHANGES_DIR
    records = [json.loads(p.read_text()) for p in root.glob("v*.json")] if root.exists() else []
    return sorted(records, key=lambda r: r["applied_at"], reverse=True)
