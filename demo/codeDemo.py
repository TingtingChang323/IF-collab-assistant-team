"""Code demo: the tools, not the model, decide the order of work.

Runs in a few seconds with no model and no network. It drives the real agent tools on the synthetic
"downtown streets" discussion (data/demo/guardrail_demo.csv) and shows three things:

1. Names are removed before any model could see them.
2. The agent cannot skip the coach: calling submit_coach_report too early is refused by code.
3. Every quote is checked against the transcript: a made-up quote is rejected, an exact one is accepted.

The labeling step uses a scripted stand-in so the demo is instant; the live app uses gpt-oss:20b through Ollama.

Run from the repo root:  python demo/codeDemo.py
"""

import csv
import json
import tempfile
from pathlib import Path

from ifcollab.agent.session import Session
from ifcollab.agent.tools import ToolBox
from ifcollab.domain import codebook
from ifcollab.services.identify.base import LabelResult
from ifcollab.services.validation import check_record

ROOT = Path(__file__).resolve().parents[1]
DEMO_CSV = ROOT / "data" / "demo" / "guardrail_demo.csv"
TASK = "Should the city close downtown streets to cars on weekends?"


class ScriptedIdentifier:
    """Stands in for the LLM labeler: marks the free-shuttle line as Building on Ideas, every other line None."""

    name, versions = "scripted", {"model": "scripted", "codebook": "demo", "few_shot": "demo", "prompt": "demo"}

    def label(self, utt, uid, task_context) -> LabelResult:
        text = utt.loc[uid].text
        quote = "we could add a free shuttle from the parking garages"
        if quote in text:
            labels = [{"label": "B1", "rules": ["B1-C2"], "evidence": quote, "responds_to": utt.index[1]}]
            return LabelResult(uid, {"utt_id": uid, "labels": labels, "none_rule": None, "rationale": "Extends a proposal."}, attempts=1)
        return LabelResult(uid, {"utt_id": uid, "labels": [], "none_rule": "R8", "rationale": "No behavior."}, attempts=1)


def heading(text: str) -> None:
    print(f"\n=== {text} ===")


def show(result: str) -> dict:
    data = json.loads(result)
    print(json.dumps(data, indent=2)[:600])
    return data


def load_rows(path: Path = DEMO_CSV) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def demo_name_removal(box: ToolBox, rows: list[dict]) -> None:
    heading("1. Names are removed before the model sees anything")
    box.load_transcript()
    box.deidentify_transcript()
    after = box.s.frame()
    for raw, (_, clean) in list(zip(rows, after.iterrows()))[3:5]:
        print(f"before: {raw['speaker']}: {raw['text'][:70]}")
        print(f"after:  {clean.speaker}: {clean.text[:70]}\n")


def demo_gate(box: ToolBox) -> None:
    heading("2. The agent cannot skip the coach")
    box.identify_behaviors()
    print(f"step is now {box.s.step}; the agent tries to write the report right away:")
    refused = show(box.submit_coach_report(overview="Looks great.", behaviors=[], priorities=[]))
    assert refused["ok"] is False and refused["next_step"] == "request_human_review"
    print("\nso it has to hand over to the coach:")
    show(box.request_human_review())


def demo_quote_check(box: ToolBox) -> None:
    heading("3. Every quote is checked against the transcript")
    utt = box.s.frame()
    target = next(uid for uid, row in utt.iterrows() if "free shuttle" in row.text)
    rules = codebook.rule_ids()
    for evidence in ["we could add a free bus for everyone", "we could add a free shuttle from the parking garages"]:
        rec = {"utt_id": target, "labels": [{"label": "B1", "rules": ["B1-C2"], "evidence": evidence,
                                             "responds_to": utt.index[1]}], "none_rule": None, "rationale": "r"}
        errors = check_record(rec, utt, rules, strict=True)
        print(f"quote {evidence!r}: {'REJECTED: ' + errors[0] if errors else 'accepted'}")


def main() -> None:
    rows = load_rows()
    with tempfile.TemporaryDirectory() as tmp:
        session = Session.create(rows, TASK, guardrails=True, source="demo", reviewer="coach", root=Path(tmp))
        box = ToolBox(session, identifier=ScriptedIdentifier())
        demo_name_removal(box, rows)
        demo_gate(box)
        demo_quote_check(box)
    print("\nDone. Nothing was written outside a temporary folder.")


if __name__ == "__main__":
    main()
