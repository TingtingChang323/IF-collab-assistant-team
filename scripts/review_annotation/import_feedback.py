"""Copy a reviewed session's human labels into a gold run, so reviewed demo dialogues become ground truth.

The session must have been made from that gold run's demo CSV (same utterances, same order). Records are
re-keyed to the gold utt_ids and merged into annotations/<reviewer>.jsonl, replacing only that dialogue.

Inputs:  data/sessions/<id>/labels/human.jsonl, data/sessions/<id>/transcript.csv
Output:  data/gold/<run>/annotations/<reviewer>.jsonl

Usage (from repo root):
    python scripts/review_annotation/import_feedback.py --session 1a2b3c4d5e6f --run 1112_demo
    python scripts/review_annotation/import_feedback.py --session 1a2b3c4d5e6f --run 1112_demo --dialogue b083a9b8   (uploaded CSVs)
Then: python scripts/data/validate_annotations.py --run 1112_demo --annotator <reviewer>
"""

import argparse
import json

import pandas as pd

from ifcollab.config import GOLD_DIR, REPO_ROOT
from ifcollab.services.review import to_gold_ids
from ifcollab.store import SessionStore, read_gold


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--session", required=True)
    p.add_argument("--run", required=True, help="gold run folder, e.g. 1112_demo")
    p.add_argument("--dialogue", help="gold dialogue_id; default: taken from the session's sample name")
    args = p.parse_args()

    store = SessionStore(args.session)
    state = store.read_state()
    if state["step"] in ("UPLOADED", "LOADED", "DEIDENTIFIED", "IDENTIFIED", "AWAITING_REVIEW"):
        raise SystemExit(f"session is at {state['step']}; it has no human review yet")
    dialogue = args.dialogue or state["source"].removeprefix("sample:")
    gold_utt = pd.read_csv(GOLD_DIR / args.run / "utterances.csv", dtype={"dialogue_id": str}, keep_default_na=False).set_index("utt_id")
    gold_dialogue = gold_utt[gold_utt.dialogue_id == dialogue]
    if gold_dialogue.empty:
        raise SystemExit(f"dialogue {dialogue!r} is not in {args.run}; pass --dialogue")

    records = to_gold_ids(store.read_labels("human"), store.read_transcript(), gold_dialogue)
    reviewer = state["reviewer"]
    merged = {uid: r for uid, r in read_gold(args.run, reviewer).items() if uid not in records} | records
    order = list(gold_utt.index)
    out = GOLD_DIR / args.run / "annotations" / f"{reviewer}.jsonl"
    out.parent.mkdir(exist_ok=True)
    out.write_text("".join(json.dumps(merged[u], ensure_ascii=False) + "\n" for u in sorted(merged, key=order.index)))
    print(f"Imported {len(records)} records for dialogue {dialogue} ({len(merged)} total) -> {out.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
