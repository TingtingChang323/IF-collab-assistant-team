"""The improvement loop may change the codebook only as a person accepted, only where intended, and never with
discussion text in it. The LLM's output is untrusted: code checks rule ids, takes old texts, and assigns new ids."""

from datetime import date

import pytest

from ifcollab import config
from ifcollab.domain import codebook
from ifcollab.services import codebook_update as cu

TEXT = config.CODEBOOK.read_text()
BASE = codebook.version(TEXT)
UTTS = {"u1": "I think we should flip the seven card because it could break the rule", "u2": "ok"}
REVIEW = {"u1"}


def raw(**kw):
    return {"kind": "edit_rule", "rule_id": "B1-N1", "behavior": None, "rule_type": None,
            "new_text": "Plain agreement with nothing new.", "reason": "r", "utt_ids": ["u1"], **kw}


def validate(*proposals):
    return cu.validate(list(proposals), TEXT, UTTS, REVIEW)


def test_old_text_comes_from_the_codebook_not_the_model():
    [p], _ = validate(raw(old_text="something the model made up"))
    assert p["old_text"] == codebook.rule_texts(TEXT)["B1-N1"].strip() and p["id"] == "p1" and p["status"] == "pending"


@pytest.mark.parametrize("bad,why", [
    (raw(rule_id="B9-C1"), "no rule"),
    (raw(new_text="Counts when someone says we should flip the seven card because it matters"), "consecutive words"),
    (raw(new_text="Counts when Speaker B agrees."), "speaker"),
    (raw(utt_ids=["u2"]), "review items"),
    (raw(new_text="x" * 301), "characters"),
    (raw(kind="add_rule", rule_id=None, behavior="B9", rule_type="C"), "known behavior"),
])
def test_unsafe_or_invalid_proposals_are_rejected_with_a_reason(bad, why):
    ok, rejected = validate(bad)
    assert ok == [] and why in rejected[0]["reason"]


def test_added_rules_get_the_next_free_ids_in_order():
    add = lambda t: raw(kind="add_rule", rule_id=None, behavior="B4", rule_type="C", new_text=t)
    ok, _ = validate(add("First new rule."), add("Second new rule."))
    last = max(int(r.split("C")[1]) for r in codebook.rule_ids(TEXT) if r.startswith("B4-C"))
    assert [p["rule_id"] for p in ok] == [f"B4-C{last + 1}", f"B4-C{last + 2}"]


def test_apply_edit_changes_only_that_rule_and_the_version_lines():
    [p], _ = validate(raw())
    new = cu.apply(TEXT, [p], BASE, "abc123def456", today=date(2026, 11, 20))
    changed = [(a, b) for a, b in zip(TEXT.split("\n"), new.split("\n")) if a != b]
    assert len(changed) == 3  # title version, Version line, the rule
    assert codebook.version(new) == cu.bump(BASE) and codebook.rule_texts(new)["B1-N1"] == "Plain agreement with nothing new."
    assert codebook.rule_ids(new) == codebook.rule_ids(TEXT)
    version_line = next(l for l in new.split("\n") if l.startswith("Version: "))
    assert "2026-11-20" in version_line and f"{cu.bump(BASE)}: from review of session abc123def456: revised B1-N1" in version_line


def test_apply_add_puts_the_rule_after_the_last_rule_of_its_list_and_it_parses():
    ok, _ = validate(raw(kind="add_rule", rule_id=None, behavior="B4", rule_type="N", new_text="A new exclusion."))
    new = cu.apply(TEXT, ok, BASE, "abc123def456")
    lines = new.split("\n")
    i = lines.index(f"    - **{ok[0]['rule_id']}.** A new exclusion.")
    assert lines[i - 1].lstrip().startswith("- **B4-N")
    assert codebook.rule_ids(new) == codebook.rule_ids(TEXT) | {ok[0]["rule_id"]}


def test_a_proposal_for_an_older_codebook_cannot_be_applied():
    [p], _ = validate(raw())
    with pytest.raises(cu.StaleCodebook):
        cu.apply(TEXT, [p], "v0.9", "abc123def456")


def test_bump_counts_minor_versions_past_nine():
    assert cu.bump("v1.3") == "v1.4" and cu.bump("v1.9") == "v1.10"


def test_a_rule_head_repeated_in_the_text_is_dropped_and_names_the_rule_when_the_id_is_missing():
    # seen with gpt-oss:20b: the id only inside new_text
    [p], _ = validate(raw(rule_id=None, new_text="B1-N1. Plain agreement with nothing new."))
    assert p["rule_id"] == "B1-N1" and p["new_text"] == "Plain agreement with nothing new."
    _, [r] = validate(raw(rule_id="B1-N2", new_text="**B1-N1.** Plain agreement."))
    assert "does not match" in r["reason"]


@pytest.mark.parametrize("kind,target,expect", [
    ("edit_rule", "B3-C1", {"rule_id": "B3-C1", "behavior": None}),
    ("edit_rule", "**B3-C1.**", {"rule_id": "B3-C1"}),
    ("add_rule", "B4-N", {"rule_id": None, "behavior": "B4", "rule_type": "N"}),
    ("add_rule", "B4", {"behavior": None}),  # no list given: validate rejects it
    ("add_rule", "B2-N7", {"rule_id": None, "behavior": "B2", "rule_type": "N"}),  # seen with gpt-oss:20b: the next id
    ("add_rule", "B4-C (Counts)", {"behavior": "B4", "rule_type": "C"}),
    ("add_rule", "B2-N7x", {"behavior": None}),
    ("edit_rule", "B3-C1 (Counts)", {"rule_id": "B3-C1"}),
])
def test_the_model_target_is_parsed_by_code(kind, target, expect):
    p = cu.RawProposal(kind=kind, target=target, new_text="t", reason="r", utt_ids=["u1"]).parsed()
    assert expect.items() <= p.items()
