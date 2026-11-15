"""Label a run's utterances with a local Ollama model and the codebook.

Inputs:  data/<run>/utterances.csv, data/<run>/manifest.json (task context per dialogue)
Output:  data/<run>/annotations/<annotator>.jsonl   one valid record per line (annotator = model name, ':' -> '-')
         data/<run>/llm_logs/<annotator>.jsonl      one line per utterance: status, attempts, tokens, seconds, errors

Safe to stop and rerun: utterances that already have a record are skipped; failed ones are tried again.

Usage (from repo root):
    python scripts/data/label_with_ollama.py --run 1110_dev --limit 10
    python scripts/data/validate_annotations.py --run 1110_dev --annotator gpt-oss-20b --strict
"""

import argparse
import json

import pandas as pd

from ifcollab.config import GOLD_DIR, MODEL, THINK, annotator_name
from ifcollab.domain import codebook
from ifcollab.services.identify.llm import label_utterance


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True, help="run folder in data/gold/, e.g. 1110_dev")
    p.add_argument("--model", default=MODEL)
    p.add_argument("--think", default=THINK)
    p.add_argument("--limit", type=int, help="stop after this many new utterances")
    args = p.parse_args()

    run_dir = GOLD_DIR / args.run
    utt = pd.read_csv(run_dir / "utterances.csv", dtype={"dialogue_id": str}).set_index("utt_id")
    manifest = json.loads((run_dir / "manifest.json").read_text())
    task = {d["dialogue_id"]: d["task_context"] for d in manifest["dialogues"]}

    name = annotator_name(args.model)
    out = run_dir / "annotations" / f"{name}.jsonl"
    log = run_dir / "llm_logs" / f"{name}.jsonl"
    log.parent.mkdir(exist_ok=True)
    done = {json.loads(line)["utt_id"] for line in out.open()} if out.exists() else set()
    todo = [uid for uid in utt.index if uid not in done][:args.limit]

    rule_ids, version = codebook.rule_ids(), codebook.version()
    failed = 0
    for i, uid in enumerate(todo, 1):
        r = label_utterance(utt, uid, task[utt.loc[uid].dialogue_id], rule_ids, model=args.model, think=args.think)
        if r.record is not None:
            with out.open("a") as f:
                f.write(json.dumps({"utt_id": uid, "annotator": name, "codebook_version": version,
                                    **{k: v for k, v in r.record.items() if k != "utt_id"}}, ensure_ascii=False) + "\n")
        failed += r.record is None
        with log.open("a") as f:
            f.write(json.dumps({"utt_id": uid, "model": args.model, "think": args.think,
                                "status": "ok" if r.record is not None else "failed", "attempts": r.attempts,
                                "seconds": r.seconds, "prompt_tokens": r.prompt_tokens, "output_tokens": r.output_tokens,
                                "errors": r.errors}, ensure_ascii=False) + "\n")
        print(f"[{i}/{len(todo)}] {uid} {'ok' if r.record is not None else 'FAILED'} attempts={r.attempts} {r.seconds}s", flush=True)
    print(f"Done: {len(todo) - failed} labeled, {failed} failed, {len(done) + len(todo) - failed}/{len(utt)} total in {out}")


if __name__ == "__main__":
    main()
