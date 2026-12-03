"""Propose codebook edits from one session's review, and apply the ones a person accepts.

The LLM only judges what to change (`propose`). Code decides everything else (`validate`, `apply`): which rules
exist, the old text (never taken from the LLM), new rule ids, whether a proposal copies the discussion, and how
the file changes. Only the de-identified transcript and labels are ever sent to the model.
"""

import json
import re
from collections.abc import Callable
from datetime import date
from typing import Literal

import ollama
from pydantic import BaseModel, ConfigDict, Field

from ifcollab.config import MODEL, OPTIONS, SKILL_DIR, THINK
from ifcollab.domain import behaviors, codebook
from ifcollab.domain.codebook import RULE_ID

MAX_PROPOSALS = 5
MAX_RULE_CHARS = 300
QUOTE_WORDS = 6  # a new rule may not share this many consecutive words with any utterance
CONTEXT_TURNS = 2  # earlier utterances shown with each review item


class StaleCodebook(Exception):
    """The codebook changed after the proposal was made; its old texts and new ids may no longer hold."""


class RawProposal(BaseModel):
    """One change as the LLM returns it. Field descriptions go into the JSON schema the model sees.
    `target` is one required string: small models leave optional id fields null."""

    model_config = ConfigDict(extra="forbid")
    kind: Literal["edit_rule", "add_rule"]
    target: str = Field(description="edit_rule: the ID of the rule to change, e.g. B3-C1. "
                                    "add_rule: the behavior and list to add to, e.g. B4-C (Counts) or B4-N (Does not count).")
    new_text: str = Field(description="The rule sentence only, without its ID.")
    reason: str
    utt_ids: list[str]

    def parsed(self) -> dict:
        """The internal shape `validate` checks: rule_id for edits; behavior and rule_type for additions."""
        target = self.target.strip().strip("*").rstrip(".")
        rule_id = behavior = rule_type = None
        if self.kind == "edit_rule":
            m = re.match(r"[A-Z]\d+-[CN]\d+(?![\w-])", target)
            rule_id = m.group(0) if m else target
        elif m := re.match(r"([A-Z]\d+)-([CN])\d*(?![\w-])", target):  # gpt-oss:20b writes the next id, "B2-N7"; code assigns ids
            behavior, rule_type = m.groups()
        return {"kind": self.kind, "rule_id": rule_id, "behavior": behavior, "rule_type": rule_type,
                "new_text": self.new_text, "reason": self.reason, "utt_ids": self.utt_ids}


class RawProposals(BaseModel):
    model_config = ConfigDict(extra="forbid")
    proposals: list[RawProposal]


def bump(version: str) -> str:
    major, minor = version.lstrip("v").split(".")
    return f"v{major}.{int(minor) + 1}"


# 1. Context: what the reviewer changed or said, with what the agent did

def build_context(transcript, agent: dict[str, dict], diff: dict, rule_texts: dict[str, str]) -> list[dict]:
    """One item per changed or commented utterance. `transcript` is the de-identified frame indexed by utt_id."""
    order = list(transcript.index)
    items = []
    for d in diff.get("items", []):
        uid = d["utt_id"]
        i = order.index(uid)
        rec = agent.get(uid) or {"labels": [], "none_rule": None, "rationale": ""}
        cited = sorted({r for l in rec["labels"] for r in l["rules"]} | ({rec["none_rule"]} if rec.get("none_rule") else set()))
        items.append({
            "utt_id": uid,
            "earlier": [f"{transcript.loc[u, 'speaker']}: {transcript.loc[u, 'text']}" for u in order[max(0, i - CONTEXT_TURNS):i]],
            "target": f"{transcript.loc[uid, 'speaker']}: {transcript.loc[uid, 'text']}",
            "llm_labels": [{"label": l["label"], "rules": l["rules"], "evidence": l["evidence"]} for l in rec["labels"]],
            "llm_none_rule": rec.get("none_rule"),
            "llm_rationale": rec.get("rationale") or "",
            "reviewer_labels": d["human_labels"],
            "reviewer_comment": d.get("comment") or "",
            "cited_rules": {r: rule_texts[r] for r in cited if r in rule_texts},
        })
    return items


# 2. Propose (the only LLM call)

def system_prompt(codebook_text: str) -> str:
    return (SKILL_DIR / "templates" / "codebook_update_prompt.md").read_text().replace("{{codebook}}", codebook_text)


def propose(context: list[dict], codebook_text: str, *, chat: Callable | None = None, model: str = MODEL) -> list[dict]:
    """Ask the model for changes. Returns raw proposals; always run `validate` on them."""
    if not context:
        return []
    resp = (chat or ollama.chat)(
        model=model, think=THINK, options=OPTIONS, format=RawProposals.model_json_schema(),
        messages=[{"role": "system", "content": system_prompt(codebook_text)},
                  {"role": "user", "content": "Review items:\n" + json.dumps(context, ensure_ascii=False, indent=1)}])
    if (resp.prompt_eval_count or 0) >= 0.9 * OPTIONS["num_ctx"]:  # Ollama truncates silently past num_ctx
        raise RuntimeError(f"the prompt used {resp.prompt_eval_count} of num_ctx {OPTIONS['num_ctx']} tokens")
    return [p.parsed() for p in RawProposals.model_validate_json(resp.message.content).proposals]


# 3. Validate: code decides what may be shown to the reviewer

def _ngrams(text: str, n: int) -> set[tuple[str, ...]]:
    words = re.findall(r"\w+", text.lower())
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def validate(raw: list[dict], codebook_text: str, utterances: dict[str, str],
             review_ids: set[str]) -> tuple[list[dict], list[dict]]:
    """Split raw proposals into (proposals to show, rejected with a reason).

    `utterances`: utt_id → text of the whole transcript (no rule may copy it). `review_ids`: the review items a
    proposal may cite. Shown proposals get an id (p1, p2, ...), the old rule text from the
    codebook, and for added rules the next free rule id. Their status starts as "pending".
    """
    rules = codebook.rule_texts(codebook_text)
    quoted = set().union(*(_ngrams(t, QUOTE_WORDS) for t in utterances.values())) if utterances else set()
    next_number: dict[str, int] = {}
    edited: set[str] = set()
    ok, rejected = [], []

    def reject(p: dict, reason: str) -> None:
        rejected.append({"proposal": p, "reason": reason})

    for p in raw:
        text = " ".join(p["new_text"].split())
        # Models often repeat the rule head in the text ("B3-C1. Restates…"): drop it, and use it as the id if none was given.
        if head := re.match(rf"\**({RULE_ID})\.\**\s*", text):
            text = text[head.end():]
            if p["kind"] == "edit_rule" and not p.get("rule_id"):
                p = {**p, "rule_id": head.group(1)}
            elif p.get("rule_id") and p["rule_id"] != head.group(1):
                reject(p, f"rule_id {p['rule_id']} does not match the rule {head.group(1)} named in the text")
                continue
        if len(ok) >= MAX_PROPOSALS:
            reject(p, f"more than {MAX_PROPOSALS} proposals")
        elif not text or len(text) > MAX_RULE_CHARS:
            reject(p, f"rule text must be 1 to {MAX_RULE_CHARS} characters")
        elif "**" in text or re.search(r"\bSpeaker [A-Z]\b", text):
            reject(p, "rule text may not contain bold markup or refer to a speaker")
        elif _ngrams(text, QUOTE_WORDS) & quoted:
            reject(p, f"rule text repeats {QUOTE_WORDS}+ consecutive words from the discussion")
        elif not p["utt_ids"] or any(u not in review_ids for u in p["utt_ids"]):
            reject(p, "utt_ids must be review items of this session")
        elif p["kind"] == "edit_rule":
            rid = p.get("rule_id")
            if rid not in rules:
                reject(p, f"no rule {rid!r} in the codebook")
            elif rid in edited:
                reject(p, f"rule {rid} already has a proposal")
            elif text == rules[rid].strip():
                reject(p, "new text is the same as the current rule")
            else:
                edited.add(rid)
                ok.append({**p, "new_text": text, "old_text": rules[rid].strip(), "behavior": None, "rule_type": None})
        else:  # add_rule
            b, t = p.get("behavior"), p.get("rule_type")
            if b not in behaviors.ids() or t not in ("C", "N"):
                reject(p, "add_rule needs a known behavior and rule_type C or N")
                continue
            key = f"{b}-{t}"
            if key not in next_number:
                taken = [int(m) for m in re.findall(rf"\*\*{key}(\d+)\.\*\*", codebook_text)]
                next_number[key] = max(taken, default=0) + 1
            ok.append({**p, "new_text": text, "rule_id": f"{key}{next_number[key]}", "old_text": None})
            next_number[key] += 1
    return [{**p, "id": p.get("id") or f"p{i}", "status": "pending"} for i, p in enumerate(ok, 1)], rejected


# 4. Apply: write the accepted changes into the codebook text

def _changelog(accepted: list[dict], session_id: str) -> str:
    edits = [p["rule_id"] for p in accepted if p["kind"] == "edit_rule"]
    adds = [p["rule_id"] for p in accepted if p["kind"] == "add_rule"]
    parts = ([f"revised {', '.join(edits)}"] if edits else []) + ([f"new rule {', '.join(adds)}"] if adds else [])
    return f"from review of session {session_id}: {'; '.join(parts)}"


def apply(codebook_text: str, accepted: list[dict], base_version: str, session_id: str, today: date | None = None) -> str:
    """The new codebook text with `accepted` applied and the version bumped. Raises StaleCodebook or ValueError."""
    if codebook.version(codebook_text) != base_version:
        raise StaleCodebook(f"the codebook is now {codebook.version(codebook_text)}, but this proposal was made for {base_version}")
    if not accepted:
        raise ValueError("no accepted changes to apply")
    lines = codebook_text.split("\n")

    for p in accepted:
        rid = re.escape(p["rule_id"])
        if p["kind"] == "edit_rule":
            hits = [i for i, l in enumerate(lines) if re.match(rf"\s*- \*\*{rid}\.\*\* ", l)]
            if len(hits) != 1:
                raise ValueError(f"rule {p['rule_id']} appears {len(hits)} times")
            prefix = re.match(rf"(\s*- \*\*{rid}\.\*\* )", lines[hits[0]]).group(1)
            lines[hits[0]] = prefix + p["new_text"]
        else:
            key = re.escape(f"{p['behavior']}-{p['rule_type']}")
            hits = [i for i, l in enumerate(lines) if re.match(rf"\s*- \*\*{key}\d+\.\*\* ", l)]
            if not hits:
                raise ValueError(f"no {p['behavior']}-{p['rule_type']} rules to add after")
            indent = re.match(r"(\s*)", lines[hits[-1]]).group(1)
            lines.insert(hits[-1] + 1, f"{indent}- **{p['rule_id']}.** {p['new_text']}")

    new_version = bump(base_version)
    lines[0] = lines[0].replace(f"({base_version})", f"({new_version})")
    i = next(i for i, l in enumerate(lines) if l.startswith("Version: "))
    line = re.sub(r"^Version: v\d+\.\d+", f"Version: {new_version}", lines[i])
    line = re.sub(r"\d{4}-\d{2}-\d{2}", (today or date.today()).isoformat(), line, count=1)
    entry = f"{new_version}: {_changelog(accepted, session_id)}"
    lines[i] = f"{line[:-1]}; {entry})" if line.endswith(")") else f"{line} ({entry})"
    new_text = "\n".join(lines)

    # The result must still parse: right version, every old rule kept, every new rule present with its text.
    rules = codebook.rule_texts(new_text)
    if codebook.version(new_text) != new_version or not set(codebook.rule_texts(codebook_text)) <= set(rules):
        raise ValueError("the updated codebook no longer parses")
    if any(rules.get(p["rule_id"], "").strip() != p["new_text"] for p in accepted):
        raise ValueError("an applied rule does not read back as written")
    return new_text
