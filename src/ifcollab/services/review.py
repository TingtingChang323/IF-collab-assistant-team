"""Human review of agent labels: validate an export, build the human records and the diff, check revisions, merge final.

The human's labels are always final. The agent may only rewrite evidence and rationale for reviewed
utterances, and may disagree in `agent_note`; it may never change a label.
"""

import re

import pandas as pd
from pydantic import ValidationError

from ifcollab.domain import behaviors
from ifcollab.domain.schema import ReviewExport, revision_model
from ifcollab.services.validation import check_record


def labels_of(record: dict | None) -> list[str]:
    return [l["label"] for l in record["labels"]] if record else []


def validate_export(raw: str, session_id: str, utt_ids: list[str], agent: dict[str, dict],
                    agent_name: str) -> tuple[ReviewExport | None, list[str]]:
    """Return the normalized export, or the reasons it cannot be accepted.

    `agent` holds the agent's records by utt_id; an utterance the agent failed to label has no record.
    """
    try:
        export = ReviewExport.model_validate_json(raw)
    except ValidationError as e:
        return None, [f"export does not match the format: {err['loc']} {err['msg']}" for err in e.errors()]
    errors, known = [], behaviors.ids()
    export.reviewer = export.reviewer.strip().lower()
    if export.session_id != session_id:
        errors.append(f"export is for session {export.session_id}, not {session_id}")
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", export.reviewer):
        errors.append(f"reviewer name must be one simple word (letters, digits, _), got {export.reviewer!r}")
    elif export.reviewer == agent_name.lower():
        errors.append("reviewer name must differ from the agent's name")
    ids = [it.utt_id for it in export.items]
    if len(set(ids)) != len(ids):
        errors.append("export lists an utterance more than once")
    if unknown := sorted(set(ids) - set(utt_ids)):
        errors.append(f"unknown utt_ids: {unknown[:5]}")
    if missing := sorted(set(utt_ids) - set(ids)):
        errors.append(f"export is missing {len(missing)} utterances, e.g. {missing[:5]}")
    for it in export.items:
        if bad := [b for b in it.human_labels if b not in known]:
            errors.append(f"{it.utt_id}: unknown labels {bad}")
        elif len(set(it.human_labels)) != len(it.human_labels):
            errors.append(f"{it.utt_id}: duplicate labels {it.human_labels}")
        if it.utt_id in utt_ids and it.agent_labels != labels_of(agent.get(it.utt_id)):
            errors.append(f"{it.utt_id}: agent labels changed since the review page was loaded; reload it")
        it.human_labels = sorted(set(it.human_labels) & set(known), key=known.index)
        it.comment = it.comment.strip()
    order = {u: i for i, u in enumerate(utt_ids)}
    export.items.sort(key=lambda it: order.get(it.utt_id, len(order)))
    return (export, []) if not errors else (None, errors)


def revision_targets(export: ReviewExport, agent: dict[str, dict]) -> list[str]:
    """Utterances the agent must rewrite: labels changed, commented, or never labeled by the agent."""
    return [it.utt_id for it in export.items
            if it.human_labels != it.agent_labels or it.comment or it.utt_id not in agent]


def build_human(export: ReviewExport, agent: dict[str, dict], agent_name: str, codebook_version: str) -> dict[str, dict]:
    """Human records in the gold annotation format, so they can be copied into data/gold/<run>/annotations/.

    Unchanged utterances keep the agent's full record (the reviewer accepted it). Changed ones keep the
    agent's details for labels the reviewer kept; added labels carry only `label`.
    """
    out = {}
    for it in export.items:
        rec = agent.get(it.utt_id)
        details = {l["label"]: l for l in rec["labels"]} if rec else {}
        unchanged = rec is not None and it.human_labels == it.agent_labels
        out[it.utt_id] = {
            "utt_id": it.utt_id, "annotator": export.reviewer, "codebook_version": codebook_version,
            "labels": [details.get(b, {"label": b}) for b in it.human_labels],
            "none_rule": rec.get("none_rule") if unchanged and not it.human_labels else None,
            "rationale": rec.get("rationale") if unchanged else None,
            "reviewed_from": agent_name, "comment": it.comment or None,
        }
    return out


def compute_diff(export: ReviewExport, agent: dict[str, dict], versions: dict[str, str]) -> dict:
    """Agent vs human per behavior, with the versions that produced the agent labels.

    over = agent labeled it, human did not; under = human labeled it, agent did not.
    Utterances the agent failed to label are counted separately, not as misses.
    """
    compared = [it for it in export.items if it.utt_id in agent]
    by_behavior = {}
    for b in behaviors.ids():
        a = [b in it.agent_labels for it in compared]
        h = [b in it.human_labels for it in compared]
        by_behavior[b] = {"agent": sum(a), "human": sum(h),
                          "over": sum(x and not y for x, y in zip(a, h)), "under": sum(y and not x for x, y in zip(a, h))}
    items = [{"utt_id": it.utt_id, "agent_labels": it.agent_labels, "human_labels": it.human_labels,
              "added": [b for b in it.human_labels if b not in it.agent_labels],
              "removed": [b for b in it.agent_labels if b not in it.human_labels],
              "comment": it.comment or None, "agent_failed": it.utt_id not in agent}
             for it in export.items if it.utt_id in revision_targets(export, agent)]
    return {
        "session_id": export.session_id, "reviewer": export.reviewer, "exported_at": export.exported_at,
        "versions": versions, "n_utterances": len(export.items), "n_compared": len(compared),
        "n_changed": sum(it.human_labels != it.agent_labels for it in compared),
        "n_commented": sum(bool(it.comment) for it in export.items),
        "n_agent_failed": len(export.items) - len(compared),
        "by_behavior": by_behavior, "items": items,
    }


def _rules_as_list(revision: dict) -> dict:
    """gpt-oss:20b sends `rules` as "B1-C1" (or "B1-C1, B1-C2") and repeats it after the format error until the context
    fills (seen 2026-12-03), so a string of rule ids is read as the list it names."""
    labels = revision.get("labels")
    if not isinstance(labels, list):
        return revision
    fixed = [{**l, "rules": re.findall(r"[A-Z]\d+-[CN]\d+", l["rules"])} if isinstance(l, dict) and isinstance(l.get("rules"), str) else l
             for l in labels]
    return {**revision, "labels": fixed}


def check_revision(revision: dict, human: dict, utt: pd.DataFrame, rule_ids: set[str]) -> tuple[dict | None, list[str]]:
    """Validate one agent revision against the human record. Returns the clean record or the errors to send back."""
    try:
        rec = revision_model().model_validate(_rules_as_list(revision)).model_dump()
    except ValidationError as e:
        return None, [f"revision does not match the format: {err['loc']} {err['msg']}" for err in e.errors()]
    if rec["utt_id"] != human["utt_id"]:
        return None, [f"revision is for {rec['utt_id']}, expected {human['utt_id']}"]
    if labels_of(rec) != labels_of(human):
        return None, [f"labels must be exactly the reviewer's {labels_of(human) or ['None']}, got {labels_of(rec) or ['None']}; "
                      "put any disagreement in agent_note"]
    errors = check_record(rec, utt, rule_ids, strict=True)
    return (rec, []) if not errors else (None, errors)


def merge_final(export: ReviewExport, agent: dict[str, dict], revisions: dict[str, dict]) -> dict[str, dict]:
    """Final records: revised ones for reviewed utterances, the agent's own for the rest. Fails if any revision is missing."""
    targets = set(revision_targets(export, agent))
    if missing := sorted(targets - set(revisions)):
        raise ValueError(f"{len(missing)} reviewed utterances have no accepted revision, e.g. {missing[:5]}")
    out = {}
    for it in export.items:
        if it.utt_id in targets:
            out[it.utt_id] = {**revisions[it.utt_id], "source": "revised", "comment": it.comment or None}
        else:
            out[it.utt_id] = {**agent[it.utt_id], "agent_note": None, "source": "agent", "comment": None}
    return out


def to_gold_ids(human: dict[str, dict], transcript: pd.DataFrame, gold_dialogue: pd.DataFrame) -> dict[str, dict]:
    """Re-key a session's human records to the gold run's utt_ids, matching turn by turn.

    Fails if the session is not the same dialogue: lengths or any utterance text differ.
    """
    session_rows, gold_rows = transcript.sort_values("turn"), gold_dialogue.sort_values("turn")
    if len(session_rows) != len(gold_rows):
        raise ValueError(f"session has {len(session_rows)} utterances, gold dialogue has {len(gold_rows)}")
    out = {}
    for (sid, s), (gid, g) in zip(session_rows.iterrows(), gold_rows.iterrows()):
        if s.text != g.text:
            raise ValueError(f"text differs at turn {s.turn}: {s.text!r} vs {g.text!r}")
        rec = human[sid]
        out[gid] = {**rec, "utt_id": gid, "labels": [{**l, "responds_to": _remap(l.get("responds_to"), session_rows, gold_rows)}
                                                     if "responds_to" in l else l for l in rec["labels"]]}
    return out


def _remap(uid: str | None, session_rows: pd.DataFrame, gold_rows: pd.DataFrame) -> str | None:
    return None if uid is None else gold_rows.index[list(session_rows.index).index(uid)]
