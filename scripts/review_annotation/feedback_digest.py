"""Summarize reviewer feedback from every reviewed session, grouped by model / codebook / few-shot / prompt version.

Use it to decide what to change in the codebook, few-shot examples, or prompt. After a change, the version changes,
so the next digest shows the new version's numbers in their own section.

Inputs:  data/sessions/*/review/diff.json, data/sessions/*/labels/final.jsonl (for agent notes)
Output:  data/feedback/digest_<date>.md

Usage (from repo root):
    python scripts/review_annotation/feedback_digest.py
"""

from datetime import date

from ifcollab.config import FEEDBACK_DIR, REPO_ROOT
from ifcollab.services.digest import digest_markdown
from ifcollab.store import SessionStore, session_ids


def main() -> None:
    sessions = []
    for sid in session_ids():
        store = SessionStore(sid)
        if diff := store.read_diff():
            sessions.append((diff, store.read_labels("final")))
    if not sessions:
        raise SystemExit("No reviewed sessions yet (no data/sessions/*/review/diff.json).")
    today = date.today().isoformat()
    out = FEEDBACK_DIR / f"digest_{today}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(digest_markdown(sessions, today))
    print(f"{len(sessions)} sessions -> {out.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
