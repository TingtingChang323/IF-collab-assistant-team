"""Pick few-shot examples for the labeling prompt from a human gold run (chosen by code, not by an LLM).

Per behavior: up to --per-behavior utterances the gold annotator labeled with it, preferring single-label
records that already have evidence. Plus --n-none None examples, preferring utterances the contrast
annotator labeled but the gold annotator did not (the confusable cases). Utterances whose text already
appears in the codebook are skipped. Each example has up to --context earlier turns, the target, and the
gold record as the expected output.

Gold records often lack evidence, rules, or responds_to (human labels need only `label`), so the script
lists every example that fails the strict check. Fill those in by hand, then rerun with --check.

Output:  skills/collab-behav-assessment/few_shot.jsonl

Usage (from repo root):
    python scripts/data/build_few_shot.py --run 1110_dev --gold ting --contrast claude
    python scripts/data/build_few_shot.py --check        (validate the file after editing)
"""

import argparse
import json

import pandas as pd

from ifcollab.config import FEW_SHOT_FILE, GOLD_DIR, REPO_ROOT
from ifcollab.domain import behaviors, codebook
from ifcollab.services.validation import check_record

OUTPUT_KEYS = ["labels", "none_rule", "rationale"]


def load(run: str, annotator: str) -> dict[str, dict]:
    path = GOLD_DIR / run / "annotations" / f"{annotator}.jsonl"
    return {r["utt_id"]: r for r in map(json.loads, path.read_text().splitlines())}


def example(utt: pd.DataFrame, rec: dict, n_context: int, run: str) -> dict:
    target = utt.loc[rec["utt_id"]]
    before = utt[(utt.dialogue_id == target.dialogue_id) & (utt.turn < target.turn)].sort_values("turn").tail(n_context)
    return {
        "source": f"{run}:{rec['utt_id']}",
        "context": [{"utt_id": uid, "speaker": r.speaker, "text": r.text} for uid, r in before.iterrows()],
        "target": {"utt_id": rec["utt_id"], "speaker": target.speaker, "text": target.text},
        "output": {"labels": [{k: l.get(k) for k in ("label", "rules", "evidence", "responds_to")} for l in rec["labels"]],
                   "none_rule": rec.get("none_rule"), "rationale": rec.get("rationale")},
    }


def problems(ex: dict, rule_ids: set[str]) -> list[str]:
    """Strict codebook check of one example, against its own context only."""
    rows = ex["context"] + [ex["target"]]
    utt = pd.DataFrame([{**r, "dialogue_id": "x", "turn": i} for i, r in enumerate(rows)]).set_index("utt_id")
    return check_record({"utt_id": ex["target"]["utt_id"], **ex["output"]}, utt, rule_ids, strict=True)


def select(args) -> list[dict]:
    utt = pd.read_csv(GOLD_DIR / args.run / "utterances.csv", dtype={"dialogue_id": str}).set_index("utt_id")
    gold, contrast = load(args.run, args.gold), load(args.run, args.contrast)
    book = codebook.text()
    usable = {uid: r for uid, r in gold.items() if utt.loc[uid].text not in book}

    picked = []
    for b in behaviors.ids():
        cands = [r for r in usable.values() if b in {l["label"] for l in r["labels"]}]
        cands.sort(key=lambda r: (len(r["labels"]) > 1, not all(l.get("evidence") for l in r["labels"]), r["utt_id"]))
        picked += cands[:args.per_behavior]
    nones = [r for r in usable.values() if not r["labels"] and len(utt.loc[r["utt_id"]].text.split()) >= 4]
    nones.sort(key=lambda r: (not contrast.get(r["utt_id"], {}).get("labels"), r["utt_id"]))
    picked += nones[:args.n_none]

    seen, out = set(), []
    for r in picked:  # a multi-label record can be picked for two behaviors
        if r["utt_id"] not in seen:
            seen.add(r["utt_id"])
            out.append(example(utt, r, args.context, args.run))
    return out


def report(examples: list[dict]) -> int:
    rule_ids, n_bad = codebook.rule_ids(), 0
    for ex in examples:
        errs = problems(ex, rule_ids)
        n_bad += bool(errs)
        labels = [l["label"] for l in ex["output"]["labels"]] or ["None"]
        print(f"{ex['source']}  {','.join(labels):8}  {'OK' if not errs else 'NEEDS EDIT: ' + '; '.join(errs)}")
    counts = {b: sum(b in {l['label'] for l in ex['output']['labels']} for ex in examples) for b in behaviors.ids()}
    print(f"{len(examples)} examples, per behavior {counts}, None {sum(not ex['output']['labels'] for ex in examples)}; "
          f"{n_bad} need editing")
    return n_bad


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--run", default="1110_dev")
    p.add_argument("--gold", default="ting", help="annotator whose labels are the expected outputs")
    p.add_argument("--contrast", default="claude", help="annotator used to find confusable None examples")
    p.add_argument("--per-behavior", type=int, default=2)
    p.add_argument("--n-none", type=int, default=3)
    p.add_argument("--context", type=int, default=3, help="earlier turns shown per example")
    p.add_argument("--check", action="store_true", help="only validate the existing file")
    args = p.parse_args()

    if args.check:
        raise SystemExit(1 if report([json.loads(l) for l in FEW_SHOT_FILE.read_text().splitlines()]) else 0)
    if FEW_SHOT_FILE.exists():
        raise SystemExit(f"{FEW_SHOT_FILE.relative_to(REPO_ROOT)} exists; delete it first to rebuild (edits would be lost)")
    examples = select(args)
    FEW_SHOT_FILE.write_text("".join(json.dumps(ex, ensure_ascii=False) + "\n" for ex in examples))
    print(f"Saved -> {FEW_SHOT_FILE.relative_to(REPO_ROOT)}")
    report(examples)


if __name__ == "__main__":
    main()
