"""Human labels are the ground truth: the agent may explain them, never change them, and every difference is counted."""

import json

import pandas as pd
import pytest

from ifcollab.domain import codebook
from ifcollab.services import review

UTT = pd.DataFrame([
    {"utt_id": "u1", "dialogue_id": "d", "turn": 1, "speaker": "Speaker A", "text": "Should we flip the A?"},
    {"utt_id": "u2", "dialogue_id": "d", "turn": 2, "speaker": "Speaker B", "text": "Yes, and the 7 too, because the rule says so."},
    {"utt_id": "u3", "dialogue_id": "d", "turn": 3, "speaker": "Speaker C", "text": "Why the 7?"},
    {"utt_id": "u4", "dialogue_id": "d", "turn": 4, "speaker": "Speaker A", "text": "Good point."},
]).set_index("utt_id")
IDS = list(UTT.index)
RULES = codebook.rule_ids()
VERSIONS = {"model": "gpt-oss:20b", "codebook": "v1.2", "few_shot": "abcd1234", "prompt": "ef567890"}


def lab(label, evidence, responds_to=None):
    return {"label": label, "rules": [f"{label}-C1"], "evidence": evidence, "responds_to": responds_to}


# Agent: u1 B2 (human removes it), u2 B1 (kept, commented), u3 None (human adds B2), u4 failed (no record).
AGENT = {
    "u1": {"utt_id": "u1", "labels": [lab("B2", "Should we flip the A?")], "none_rule": None, "rationale": "Asks."},
    "u2": {"utt_id": "u2", "labels": [lab("B1", "because the rule says so", "u1")], "none_rule": None, "rationale": "Adds a reason."},
    "u3": {"utt_id": "u3", "labels": [], "none_rule": "R7", "rationale": "Unclear."},
}


def export(**override):
    items = [
        {"utt_id": "u1", "agent_labels": ["B2"], "human_labels": [], "comment": ""},
        {"utt_id": "u2", "agent_labels": ["B1"], "human_labels": ["B1"], "comment": "  Good evidence choice. "},
        {"utt_id": "u3", "agent_labels": [], "human_labels": ["B2"], "comment": ""},
        {"utt_id": "u4", "agent_labels": [], "human_labels": [], "comment": ""},
    ]
    data = {"session_id": "abc123abc123", "reviewer": "Ting", "exported_at": "2026-11-12T10:00:00Z", "items": items}
    data.update(override)
    return json.dumps(data)


def validated(raw=None):
    exp, errors = review.validate_export(raw or export(), "abc123abc123", IDS, AGENT, "gpt-oss-20b")
    assert errors == []
    return exp


def errors_for(raw):
    return review.validate_export(raw, "abc123abc123", IDS, AGENT, "gpt-oss-20b")[1]


# validate_export

def test_valid_export_is_normalized():
    exp = validated()
    assert exp.reviewer == "ting" and exp.items[1].comment == "Good evidence choice."


@pytest.mark.parametrize("change, message", [
    (lambda it: it[0].update(utt_id="u9"), "unknown utt_ids"),
    (lambda it: it.pop(), "missing"),
    (lambda it: it[0].update(human_labels=["B9"]), "unknown labels"),
    (lambda it: it[0].update(human_labels=["None"]), "unknown labels"),
    (lambda it: it[2].update(agent_labels=["B4"]), "agent labels changed"),
])
def test_export_with_wrong_items_is_rejected(change, message):
    data = json.loads(export())
    change(data["items"])
    assert any(message in e for e in errors_for(json.dumps(data)))


def test_export_for_another_session_or_with_unsafe_reviewer_is_rejected():
    assert any("not abc123abc123" in e for e in errors_for(export(session_id="ffffffffffff")))
    assert any("simple word" in e for e in errors_for(export(reviewer="../ting")))
    same = review.validate_export(export(reviewer="Claude"), "abc123abc123", IDS, AGENT, "claude")[1]
    assert any("differ from the agent" in e for e in same)
    assert any("format" in e for e in errors_for("not json"))


# human records and diff

def test_human_records_follow_the_reviewer_and_keep_accepted_agent_details():
    human = review.build_human(validated(), AGENT, "gpt-oss-20b", "v1.2")
    assert {u: review.labels_of(r) for u, r in human.items()} == {"u1": [], "u2": ["B1"], "u3": ["B2"], "u4": []}
    assert human["u2"]["labels"][0]["evidence"] == "because the rule says so"  # kept label keeps agent evidence
    assert human["u3"]["labels"] == [{"label": "B2"}]  # added label: label only, like gold annotations
    assert human["u1"]["rationale"] is None  # the agent's rationale argued for a label the reviewer removed
    assert human["u2"]["comment"] == "Good evidence choice." and human["u2"]["annotator"] == "ting"


def test_diff_counts_over_and_under_labeling_and_records_versions():
    diff = review.compute_diff(validated(), AGENT, VERSIONS)
    assert diff["by_behavior"]["B2"] == {"agent": 1, "human": 1, "over": 1, "under": 1}
    assert diff["by_behavior"]["B1"] == {"agent": 1, "human": 1, "over": 0, "under": 0}
    assert diff["n_changed"] == 2 and diff["n_commented"] == 1 and diff["n_agent_failed"] == 1
    assert diff["versions"] == VERSIONS
    assert [i["utt_id"] for i in diff["items"]] == ["u1", "u2", "u3", "u4"]
    assert diff["items"][2]["added"] == ["B2"] and diff["items"][0]["removed"] == ["B2"]


def test_failed_agent_utterances_are_not_counted_as_misses():
    data = json.loads(export())
    data["items"][3]["human_labels"] = ["B4"]
    diff = review.compute_diff(validated(json.dumps(data)), AGENT, VERSIONS)
    assert diff["by_behavior"]["B4"]["under"] == 0 and diff["items"][-1]["agent_failed"]


# revisions and final

def human_records():
    return review.build_human(validated(), AGENT, "gpt-oss-20b", "v1.2")


def test_revision_that_changes_the_reviewers_labels_is_rejected():
    rev = {"utt_id": "u1", "labels": [lab("B2", "Should we flip the A?")], "none_rule": None,
           "rationale": "Still a question.", "agent_note": None}
    rec, errors = review.check_revision(rev, human_records()["u1"], UTT, RULES)
    assert rec is None and "exactly the reviewer's" in errors[0]


def test_revision_with_paraphrased_evidence_is_rejected():
    rev = {"utt_id": "u3", "labels": [lab("B2", "asks why seven")], "none_rule": None, "rationale": "Open why-question."}
    rec, errors = review.check_revision(rev, human_records()["u3"], UTT, RULES)
    assert rec is None and any("not verbatim" in e for e in errors)


@pytest.mark.parametrize("rules, expected", [("B1-C1", ["B1-C1"]), ("B1-C1, B1-C2", ["B1-C1", "B1-C2"])])
def test_revision_with_rules_as_a_string_is_read_as_a_list(rules, expected):
    # seen with gpt-oss:20b: the same string repeated after the format error until the context filled
    rev = {"utt_id": "u2", "labels": [{"label": "B1", "rules": rules, "evidence": "because the rule says so", "responds_to": "u1"}],
           "none_rule": None, "rationale": "Adds a reason.", "agent_note": None}
    rec, errors = review.check_revision(rev, human_records()["u2"], UTT, RULES)
    assert errors == [] and rec["labels"][0]["rules"] == expected


def test_revision_may_disagree_only_through_agent_note():
    rev = {"utt_id": "u1", "labels": [], "none_rule": "R7", "rationale": "Procedural question.",
           "agent_note": "I still read this as a curious question."}
    rec, errors = review.check_revision(rev, human_records()["u1"], UTT, RULES)
    assert errors == [] and rec["agent_note"].startswith("I still")


def test_final_uses_revisions_for_reviewed_and_agent_records_for_the_rest():
    exp = validated(export(items=[
        {"utt_id": "u1", "agent_labels": ["B2"], "human_labels": ["B2"], "comment": ""},
        {"utt_id": "u2", "agent_labels": ["B1"], "human_labels": ["B1"], "comment": ""},
        {"utt_id": "u3", "agent_labels": [], "human_labels": ["B2"], "comment": "open question"},
        {"utt_id": "u4", "agent_labels": [], "human_labels": [], "comment": ""},
    ]))
    assert review.revision_targets(exp, AGENT) == ["u3", "u4"]
    revs = {"u3": {"utt_id": "u3", "labels": [lab("B2", "Why the 7?")], "none_rule": None, "rationale": "r", "agent_note": None},
            "u4": {"utt_id": "u4", "labels": [], "none_rule": "R8", "rationale": "r", "agent_note": None}}
    final = review.merge_final(exp, AGENT, revs)
    assert {k: v for k, v in final["u1"].items() if k in AGENT["u1"]} == AGENT["u1"]  # unchanged: agent record as is
    assert final["u1"]["source"] == "agent" and final["u3"]["source"] == "revised"
    assert final["u3"]["comment"] == "open question"
    for it in exp.items:  # final labels always equal the human's
        assert review.labels_of(final[it.utt_id]) == it.human_labels


def test_final_fails_loudly_when_a_revision_is_missing():
    with pytest.raises(ValueError, match="no accepted revision"):
        review.merge_final(validated(), AGENT, {})


# improvement loop: digest and gold import

def test_digest_counts_equal_the_diffs_and_lists_comments_and_notes():
    from ifcollab.services import digest
    diff = review.compute_diff(validated(), AGENT, VERSIONS)
    final = {"u2": {"agent_note": "I would keep this."}}
    md = digest.digest_markdown([(diff, final), (diff, {})], "2026-11-12")
    assert digest.totals([diff, diff])["B2"] == {k: 2 * v for k, v in diff["by_behavior"]["B2"].items()}
    assert "| Curious Questioning (B2) | 2 | 2 | 2 | 2 |" in md
    assert "Reviewer comment: Good evidence choice." in md and "Agent disagrees: I would keep this." in md


def test_digest_separates_versions():
    from ifcollab.services import digest
    a = review.compute_diff(validated(), AGENT, VERSIONS)
    b = review.compute_diff(validated(), AGENT, {**VERSIONS, "few_shot": "new"})
    md = digest.digest_markdown([(a, {}), (b, {})], "d")
    assert md.count("## model") == 2


def test_gold_import_rekeys_ids_and_refuses_a_different_dialogue():
    human = review.build_human(validated(), AGENT, "gpt-oss-20b", "v1.2")
    gold = UTT.rename(index=lambda u: f"delidata:x:{u}")
    out = review.to_gold_ids(human, UTT, gold)
    assert out["delidata:x:u2"]["labels"][0]["responds_to"] == "delidata:x:u1"
    other = gold.copy()
    other.loc["delidata:x:u3", "text"] = "something else"
    with pytest.raises(ValueError, match="text differs"):
        review.to_gold_ids(human, UTT, other)
