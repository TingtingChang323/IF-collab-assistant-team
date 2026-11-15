"""Create a labeling run: select utterances from DeliData and save them with their text.

Picks whole DeliData dialogues (3+ participants), ranked by DeliData hints so B3/B4 are
likely to appear: consider_opposite (~B4) first, then solution_summary (~B3), then Probing
count. Dialogues are taken in rank order; the last one is cut so the total is exactly --n.
With --whole, dialogues are never cut: --n is a maximum, and each picked dialogue is also
saved as data/demo/<dialogue_id>.csv (speaker,text) for uploading to the web app.
Dialogues already used by another run, or listed in --exclude, are skipped.

Output (a new folder; refuses to overwrite):
    data/gold/<run>/utterances.csv   the utterances to label (utt_id, dataset, dialogue_id, turn, speaker, text)
    data/gold/<run>/manifest.json    how the run was selected and which dialogues it contains

Usage (from repo root):
    python scripts/data/select_dev_set.py --run 1110_dev --exclude 8e9390de dca3b7c4   (the deleted 1108 pilot dialogues)
    python scripts/data/select_dev_set.py --run 1112_demo --n 60 --min-len 25 --max-len 32 --whole --exclude 8e9390de dca3b7c4
"""

import argparse
import json
from datetime import date
from pathlib import Path

import pandas as pd

from ifcollab.config import DATA_DIR, DEMO_DIR, GOLD_DIR, REPO_ROOT

DELI = DATA_DIR / "delidata"
UTT_COLS = ["utt_id", "dataset", "dialogue_id", "turn", "speaker", "text"]


def used_dialogues() -> set[str]:
    return {d for f in GOLD_DIR.glob("*/utterances.csv") for d in pd.read_csv(f, dtype=str).dialogue_id}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True, help="run name, <MMDD>_<purpose>, e.g. 1110_dev")
    p.add_argument("--n", type=int, default=150, help="total utterances to select")
    p.add_argument("--min-len", type=int, default=15, help="min utterances per dialogue")
    p.add_argument("--max-len", type=int, default=35, help="max utterances per dialogue")
    p.add_argument("--exclude", nargs="*", default=[], help="dialogue_ids to skip")
    p.add_argument("--whole", action="store_true", help="never cut a dialogue; --n is a maximum; also write data/demo CSVs")
    args = p.parse_args()

    run_dir = GOLD_DIR / args.run
    if run_dir.exists():
        raise SystemExit(f"{run_dir.relative_to(REPO_ROOT)} already exists; choose a new run name")

    utt = pd.read_parquet(DELI / "processed" / "utterances.parquet")
    dlg = pd.read_parquet(DELI / "processed" / "dialogues.parquet")
    raw = pd.read_parquet(DELI / "interim" / "delidata.parquet")

    hints = utt.merge(raw[["message_id", "annotation_type", "annotation_additional"]],
                      left_on="source_id", right_on="message_id", how="left")
    add = hints.annotation_additional.fillna("")
    hints["opp"] = add.str.contains("consider_opposite")
    hints["summ"] = add.str.contains("solution_summary")
    hints["probe"] = hints.annotation_type.eq("Probing")
    score = hints.groupby("dialogue_id")[["opp", "summ", "probe"]].sum()

    cand = dlg[(dlg.n_participants >= 3)
               & dlg.n_utterances.between(args.min_len, args.max_len)
               & ~dlg.dialogue_id.isin(used_dialogues() | set(args.exclude))]
    cand = cand.join(score, on="dialogue_id")
    cand = cand.sort_values(["opp", "summ", "probe", "dialogue_id"], ascending=[False] * 3 + [True])

    picked, total = [], 0
    for d in cand.itertuples():
        if total >= args.n:
            break
        if args.whole and total + d.n_utterances > args.n:
            continue
        picked.append(d.dialogue_id)
        total += d.n_utterances
    sel = utt[utt.dialogue_id.isin(picked)].copy()
    sel["order"] = sel.dialogue_id.map({d: i for i, d in enumerate(picked)})
    sel = sel.sort_values(["order", "turn"])
    if not args.whole:
        sel = sel.head(args.n)
        assert len(sel) == args.n, f"only {len(sel)} utterances available"

    picked_info = cand.set_index("dialogue_id").loc[picked]
    manifest = {
        "run": args.run,
        "created": date.today().isoformat(),
        "selection": {"script": "scripts/data/select_dev_set.py", "n": args.n, "whole": args.whole, "min_len": args.min_len,
                      "max_len": args.max_len, "exclude": args.exclude, "rank_by": ["consider_opposite", "solution_summary", "Probing"]},
        "n_utterances": len(sel),
        "dialogues": [
            {"dataset": d.dataset, "dialogue_id": d.Index, "source_id": d.source_id, "task_context": d.task_context,
             "n_participants": int(d.n_participants), "n_selected": int((sel.dialogue_id == d.Index).sum()),
             "n_utterances": int(d.n_utterances)}
            for d in picked_info.itertuples()
        ],
        "annotations": {},
    }

    run_dir.mkdir(parents=True)
    sel[UTT_COLS].to_csv(run_dir / "utterances.csv", index=False)
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    if args.whole:
        DEMO_DIR.mkdir(exist_ok=True)
        for d, rows in sel.groupby("dialogue_id"):
            rows[["speaker", "text"]].to_csv(DEMO_DIR / f"{d}.csv", index=False)
    print(picked_info[["n_participants", "n_utterances", "opp", "summ", "probe"]])
    print(f"Saved {len(sel)} utterances from {len(picked)} dialogues -> {run_dir.relative_to(REPO_ROOT)}/")


if __name__ == "__main__":
    main()
