"""Join a run's utterances with one annotator's labels into a flat labeled table.

Inputs:  data/<run>/utterances.csv                    the utterances of the run (with text)
         data/<run>/annotations/<annotator>.jsonl     codebook Section 5 records
Output:  data/<run>/labeled_<annotator>.csv           one row per utterance: text + B1..B5 (0/1) + details
         data/<run>/manifest.json                     "annotations.<annotator>" updated with counts and codebook versions

The table is derived data: never edit it by hand; fix the annotations file and rebuild.
Run scripts/data/validate_annotations.py first.

Usage (from repo root):
    python scripts/data/build_labeled_set.py --run 1110_dev --annotator claude
"""

import argparse
import json
from datetime import date
from pathlib import Path

import pandas as pd

from ifcollab.config import GOLD_DIR, REPO_ROOT
from ifcollab.domain import behaviors



def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True, help="run folder in data/gold/, e.g. 1110_dev")
    parser.add_argument("--annotator", required=True, help="annotations file in data/<run>/annotations/, e.g. claude")
    args = parser.parse_args()

    run_dir = GOLD_DIR / args.run
    utt = pd.read_csv(run_dir / "utterances.csv", dtype={"dialogue_id": str})
    with open(run_dir / "annotations" / f"{args.annotator}.jsonl") as f:
        recs = [json.loads(line) for line in f if line.strip()]

    labels = pd.DataFrame({
        "utt_id": [r["utt_id"] for r in recs],
        **{b: [int(any(l["label"] == b for l in r["labels"])) for r in recs] for b in behaviors.ids()},
        "none_rule": [r.get("none_rule") for r in recs],
        "rationale": [r.get("rationale") for r in recs],
        "details": [json.dumps(r["labels"], ensure_ascii=False) for r in recs],
        "annotator": [r["annotator"] for r in recs],
        "codebook_version": [r["codebook_version"] for r in recs],
    })
    assert labels.utt_id.is_unique, "duplicate utt_id in annotations file"
    assert set(labels.utt_id) == set(utt.utt_id), "annotations do not cover exactly the run's utterances; run validate_annotations.py"

    labeled = utt.merge(labels, on="utt_id")  # keeps the run's utterance order
    out = run_dir / f"labeled_{args.annotator}.csv"
    labeled.to_csv(out, index=False)

    manifest_path = run_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["annotations"][args.annotator] = {
        "built": date.today().isoformat(),
        "codebook_versions": sorted(labeled.codebook_version.unique()),
        "label_counts": {b: int(labeled[b].sum()) for b in behaviors.ids()},
        "n_none": int((labeled[behaviors.ids()].sum(axis=1) == 0).sum()),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(f"Saved {len(labeled)} labeled utterances -> {out.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
