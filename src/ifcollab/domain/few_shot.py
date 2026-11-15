"""Few-shot examples for the labeling prompt, read from few_shot.jsonl (built by scripts/data/build_few_shot.py)."""

import hashlib
import json

from ifcollab import config


def examples() -> list[dict]:
    return [json.loads(line) for line in config.FEW_SHOT_FILE.read_text().splitlines() if line.strip()]


def version() -> str:
    """Content hash, so any edit to the examples changes the version recorded with each label."""
    return hashlib.sha256(config.FEW_SHOT_FILE.read_bytes()).hexdigest()[:8]


def render() -> str:
    """The examples in the same input format the labeler sends, each followed by the expected JSON."""
    blocks = []
    for i, ex in enumerate(examples(), 1):
        history = "\n".join(f"[{c['utt_id']}] {c['speaker']}: {c['text']}" for c in ex["context"]) or "(no earlier utterances)"
        t = ex["target"]
        output = json.dumps({"utt_id": t["utt_id"], **ex["output"]}, ensure_ascii=False)
        blocks.append(f"## Example {i}\n\n<transcript>\n{history}\n</transcript>\n\n"
                      f"<target>\n[{t['utt_id']}] {t['speaker']}: {t['text']}\n</target>\n\nOutput:\n{output}")
    return "\n\n".join(blocks)
