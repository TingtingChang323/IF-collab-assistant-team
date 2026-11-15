"""Score one annotator's labels against a gold annotator, with an optional baseline annotator.

Inputs:  data/<run>/annotations/<annotator>.jsonl, data/<run>/utterances.csv, data/<run>/llm_logs/<pred>.jsonl (if any)
Output:  data/<run>/eval/<pred>_vs_<gold>.md

Usage (from repo root):
    python scripts/eval_annotation/score_annotations.py --run 1110_dev --gold ting --pred gpt-oss-20b --baseline claude
"""

import argparse
import json

import pandas as pd

from ifcollab.config import GOLD_DIR
from ifcollab.services.metrics import agreement, label_matrix as matrix
from ifcollab.store import read_gold


def load(run_dir, who: str) -> dict[str, set[str]]:
    return {uid: {l["label"] for l in r["labels"]} for uid, r in read_gold(run_dir.name, who).items()}


def table(gold: pd.DataFrame, pred: pd.DataFrame) -> tuple[list[str], float]:
    a = agreement(gold, pred)
    rows = ["| Behavior | Support | Predicted | Precision | Recall | F1 | Kappa |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for b, m in a["behaviors"].items():
        rows.append(f"| {b} | {m['support']} | {m['predicted']} | {m['precision']:.2f} | {m['recall']:.2f} | {m['f1']:.2f} | {m['kappa']:.2f} |")
    rows += ["", f"Macro-F1 {a['macro_f1']:.2f}, micro-F1 {a['micro_f1']:.2f}."]
    return rows, a["macro_f1"]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--gold", required=True)
    p.add_argument("--pred", required=True)
    p.add_argument("--baseline")
    args = p.parse_args()

    run_dir = GOLD_DIR / args.run
    utt = pd.read_csv(run_dir / "utterances.csv").set_index("utt_id")
    gold, pred = load(run_dir, args.gold), load(run_dir, args.pred)
    ids = [i for i in utt.index if i in gold and i in pred]
    g, m = matrix(ids, gold), matrix(ids, pred)

    lines = [f"# {args.pred} vs {args.gold} ({args.run})", "",
             f"Scored {len(ids)} of {len(utt)} utterances. {len(utt) - len(ids)} have no valid label and are excluded.", "",
             "**Limits of this score.** The gold labels were edited after seeing model labels (not blind), and some codebook "
             "v1.2 examples come from this run, so scores are likely optimistic. Check Support before reading a row: a behavior "
             "with very few positives (B3 here) has a meaningless F1.", "", "## Model scores", ""]
    lines += table(g, m)[0]

    if args.baseline:
        base = load(run_dir, args.baseline)
        lines += ["", f"## Baseline: {args.baseline} vs {args.gold}", ""] + table(g, matrix(ids, base))[0]

    log_file = run_dir / "llm_logs" / f"{args.pred}.jsonl"
    if log_file.exists():
        log = pd.DataFrame(map(json.loads, log_file.open())).drop_duplicates("utt_id", keep="last")
        lines += ["", "## Reliability", "",
                  f"- Valid on first attempt: {(log.status.eq('ok') & log.attempts.eq(1)).mean():.1%}",
                  f"- Valid after repair: {log.status.eq('ok').mean():.1%}",
                  f"- Failed after all attempts: {log.status.eq('failed').sum()}",
                  f"- Seconds per utterance: median {log.seconds.median():.1f}, max {log.seconds.max():.1f}"]

    lines += ["", "## Disagreements", ""]
    for i in ids:
        if gold[i] != pred[i]:
            lines.append(f"- **{i}** ({utt.loc[i].speaker}): {utt.loc[i].text}\n    - Gold: {sorted(gold[i]) or 'None'} / Model: {sorted(pred[i]) or 'None'}")

    out = run_dir / "eval" / f"{args.pred}_vs_{args.gold}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
