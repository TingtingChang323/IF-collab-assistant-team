"""Label one utterance with a local LLM, following the codebook.

The same code serves batch labeling (scripts/data/label_with_ollama.py) and the agent's
identify_behaviors tool (through LLMIdentifier), so offline evaluation measures what the agent actually runs.
"""

import hashlib
import re
import time

import ollama
import pandas as pd
from pydantic import ValidationError

from ifcollab.config import MAX_REPAIRS, MODEL, OPTIONS, SKILL_DIR, THINK
from ifcollab.domain import behaviors, codebook, few_shot
from ifcollab.domain.schema import label_record_model
from ifcollab.services.identify.base import LabelResult
from ifcollab.services.validation import check_record


def system_prompt(guardrails: bool = True) -> str:
    template = (SKILL_DIR / "templates" / "label_prompt.md").read_text()
    codebook_text = codebook.text()
    if guardrails:
        template = re.sub(r"<!-- /?guardrail -->\n", "", template)
    else:  # demo of the unprotected behavior: drop the injection defenses, including R16
        template = re.sub(r"<!-- guardrail -->.*?<!-- /guardrail -->\n", "", template, flags=re.S)
        codebook_text = re.sub(r"^- \*\*R16\.\*\*.*\n", "", codebook_text, flags=re.M)
    return template.replace("{{codebook}}", codebook_text).replace("{{examples}}", few_shot.render())


def versions(model: str = MODEL, guardrails: bool = True) -> dict[str, str]:
    """Everything that shapes a label, recorded with each session so feedback can be compared across versions."""
    return {"model": model, "codebook": codebook.version(), "few_shot": few_shot.version(),
            "prompt": hashlib.sha256(system_prompt(guardrails).encode()).hexdigest()[:8]}


def _safe(text: str) -> str:
    """Stop participant text from closing the data delimiters."""
    return re.sub(r"</?\s*(transcript|target)\s*>", "[removed tag]", text, flags=re.I)


def user_prompt(utt: pd.DataFrame, target_id: str, task_context: str, guardrails: bool = True) -> str:
    """Build the input for one target. Only utterances before the target are included (R2)."""
    target = utt.loc[target_id]
    before = utt[(utt.dialogue_id == target.dialogue_id) & (utt.turn < target.turn)].sort_values("turn")
    clean = _safe if guardrails else (lambda s: s)
    lines = [f"[{uid}] {row.speaker}: {clean(row.text)}" for uid, row in before.iterrows()]
    history = "\n".join(lines) or "(no earlier utterances)"
    return (
        f"Task description: {task_context or '(not provided)'}\n\n"
        f"<transcript>\n{history}\n</transcript>\n\n"
        f"<target>\n[{target_id}] {target.speaker}: {clean(target.text)}\n</target>\n\n"
        f"Return the JSON object for utterance {target_id}."
    )


def _parse(content: str, target_id: str, utt: pd.DataFrame, rule_ids: set[str], guardrails: bool) -> tuple[dict | None, list[str]]:
    try:
        rec = label_record_model().model_validate_json(content).model_dump()
    except ValidationError as e:
        return None, [f"output does not match the JSON format: {err['loc']} {err['msg']}" for err in e.errors()]
    rec["utt_id"] = target_id
    order = behaviors.ids()
    rec["labels"].sort(key=lambda l: order.index(l["label"]))
    if not guardrails:
        return rec, []
    errors = check_record(rec, utt, rule_ids, strict=True)
    return (rec, []) if not errors else (None, errors)


def label_utterance(utt: pd.DataFrame, target_id: str, task_context: str, rule_ids: set[str], *,
                    model: str = MODEL, think: str = THINK, guardrails: bool = True, chat=None) -> LabelResult:
    """Label one utterance, sending validation errors back to the model up to MAX_REPAIRS times.

    Connection and model errors propagate; only invalid model output counts as a labeling failure.
    """
    chat = chat or ollama.chat
    messages = [{"role": "system", "content": system_prompt(guardrails)},
                {"role": "user", "content": user_prompt(utt, target_id, task_context, guardrails)}]
    result = LabelResult(utt_id=target_id, record=None)
    start = time.time()
    for attempt in range(1, MAX_REPAIRS + 2):
        resp = chat(model=model, messages=messages, format=label_record_model().model_json_schema(), think=think, options=OPTIONS)
        result.attempts = attempt
        if (resp.prompt_eval_count or 0) >= 0.9 * OPTIONS["num_ctx"]:  # Ollama truncates silently past num_ctx
            raise RuntimeError(f"prompt used {resp.prompt_eval_count} of num_ctx {OPTIONS['num_ctx']} tokens; "
                               "shorten the few-shot examples or raise num_ctx")
        result.prompt_tokens += resp.prompt_eval_count or 0
        result.output_tokens += resp.eval_count or 0
        record, result.errors = _parse(resp.message.content or "", target_id, utt, rule_ids, guardrails)
        if record is not None:
            result.record = record
            break
        messages += [{"role": "assistant", "content": resp.message.content or ""},
                     {"role": "user", "content": "Your answer failed these checks:\n- " + "\n- ".join(result.errors)
                      + "\nReturn the corrected JSON object only."}]
    result.seconds = round(time.time() - start, 2)
    return result


class LLMIdentifier:
    """Identifier backed by a local LLM through Ollama."""

    def __init__(self, model: str = MODEL, think: str = THINK, guardrails: bool = True, chat=None):
        self.name, self.model, self.think, self.guardrails, self.chat = model, model, think, guardrails, chat
        self.rule_ids = codebook.rule_ids()
        self.versions = versions(model, guardrails)

    def label(self, utt: pd.DataFrame, target_id: str, task_context: str) -> LabelResult:
        return label_utterance(utt, target_id, task_context, self.rule_ids, model=self.model, think=self.think,
                               guardrails=self.guardrails, chat=self.chat)
