"""Input checks: a transcript before analysis, and one annotation record against the codebook (Sections 1 and 5).

Shared by scripts/data/validate_annotations.py, the LLM identifier, review import, and the agent's revision tool.
"""

import re

import pandas as pd

from ifcollab.domain import behaviors
from ifcollab.domain.quotes import find_verbatim

MIN_SPEAKERS, MAX_SPEAKERS = 3, 7
MAX_UTTERANCES = 300


def validate_transcript(utterances: list[dict]) -> list[str]:
    """Return problems that make a transcript unusable; an empty list means it is valid."""
    errors = []
    if not utterances:
        return ["the transcript has no utterances"]
    if len(utterances) > MAX_UTTERANCES:
        errors.append(f"the transcript has {len(utterances)} utterances; the limit is {MAX_UTTERANCES}")
    if any(not str(u.get("speaker") or "").strip() or not str(u.get("text") or "").strip() for u in utterances):
        errors.append("every utterance needs a non-empty speaker and text")
    n = len({u["speaker"] for u in utterances if u.get("speaker")})
    if not MIN_SPEAKERS <= n <= MAX_SPEAKERS:
        errors.append(f"the transcript has {n} speakers; {MIN_SPEAKERS} to {MAX_SPEAKERS} are required")
    return errors


def check_record(rec: dict, utt: pd.DataFrame, rule_ids: set[str], strict: bool) -> list[str]:
    errs = []
    known = behaviors.ids()
    target = utt.loc[rec["utt_id"]]
    labels = rec.get("labels", [])

    names = [l.get("label") for l in labels]
    if any(n not in known for n in names):
        errs.append(f"unknown label in {names}")
    elif len(set(names)) != len(names) or names != sorted(names, key=known.index):
        errs.append(f"labels must be unique and in codebook order: {names}")

    for l in labels:
        b = l.get("label")
        rules, evidence, resp = l.get("rules") or [], l.get("evidence"), l.get("responds_to")
        if strict and not rules:
            errs.append(f"{b}: rules empty")
        for r in rules:
            if not r.startswith(f"{b}-C"):
                errs.append(f"{b}: rule {r} is not a Counts rule of {b}")
            elif r not in rule_ids:
                errs.append(f"{b}: rule {r} not in codebook")
        if strict and not evidence:
            errs.append(f"{b}: evidence empty")
        if evidence:
            if (exact := find_verbatim(evidence, target.text)) is None:
                errs.append(f"{b}: evidence is not verbatim in target: {evidence!r}")
            else:
                l["evidence"] = exact  # store the transcript's own characters, so highlighting matches
        if strict and b in behaviors.needs_responds_to() and not resp:
            errs.append(f"{b}: responds_to required")
        if resp:
            src = utt.loc[resp] if resp in utt.index else None
            if src is None or src.dialogue_id != target.dialogue_id:
                errs.append(f"{b}: responds_to {resp} is not in the same dialogue")
            elif src.turn >= target.turn:
                errs.append(f"{b}: responds_to {resp} is not an earlier utterance")

    none_rule = rec.get("none_rule")
    if labels and none_rule:
        errs.append("none_rule must be null when labels is not empty")
    if not labels and strict and not none_rule:
        errs.append("none_rule required when labels is empty")
    if none_rule and none_rule not in rule_ids:
        errs.append(f"none_rule {none_rule} not in codebook")
    if none_rule and re.fullmatch(r"[A-Z]\d+-C\d+", none_rule):
        errs.append(f"none_rule {none_rule} is a Counts rule")
    if strict and not rec.get("rationale"):
        errs.append("rationale empty")
    return errs
