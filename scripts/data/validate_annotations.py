"""Check one annotator's labels in a run against the codebook rules (Section 1 and Section 5).

Inputs:  data/<run>/utterances.csv, data/<run>/annotations/<annotator>.jsonl

Checks:
    - every run utterance has exactly one record, and no record is outside the run
    - labels: B1..B5, each at most once, in order; empty list means None
    - rules: only Counts rules (-C) of the same behavior, and each rule ID exists in the codebook
    - evidence: a verbatim substring of the target utterance (R9)
    - responds_to: an earlier utterance of the same dialogue (R2); required for B1/B3 (R10)
    - none_rule: required when labels is empty, null otherwise; must exist in the codebook
Fields that are empty are skipped unless --strict (model annotators must fill every field; humans only `label`).

Usage (from repo root):
    python scripts/data/validate_annotations.py --run 1110_dev --annotator claude --strict
Exits with status 1 and lists every error if any check fails.
"""

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from ifcollab.config import GOLD_DIR
from ifcollab.domain import codebook
from ifcollab.services.validation import check_record



def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True, help="run folder in data/gold/, e.g. 1110_dev")
    p.add_argument("--annotator", required=True, help="annotations file in data/<run>/annotations/, e.g. claude")
    p.add_argument("--strict", action="store_true", help="require every field (for model annotators)")
    args = p.parse_args()

    run_dir = GOLD_DIR / args.run
    utt = pd.read_csv(run_dir / "utterances.csv", dtype={"dialogue_id": str}).set_index("utt_id")
    with open(run_dir / "annotations" / f"{args.annotator}.jsonl") as f:
        recs = [json.loads(line) for line in f if line.strip()]
    rule_ids = codebook.rule_ids()

    errors, seen = [], set()
    for rec in recs:
        uid = rec.get("utt_id")
        if uid in seen:
            errors.append(f"{uid}: duplicate utt_id")
            continue
        seen.add(uid)
        if uid not in utt.index:
            errors.append(f"{uid}: not in this run's utterances")
            continue
        errors += [f"{uid}: {e}" for e in check_record(rec, utt, rule_ids, args.strict)]
    errors += [f"{uid}: no annotation" for uid in utt.index if uid not in seen]

    print("\n".join(errors) if errors else f"OK: {len(recs)} records in {args.run}/annotations/{args.annotator}.jsonl pass all checks")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
