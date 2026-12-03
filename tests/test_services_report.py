"""The coach report: code owns numbers, charts, examples, and the appendix; the LLM's analysis must be group-level,
code-free, within limits, and backed by quotes copied from the examples of the behavior it describes."""

import re
from html import escape as html_escape

import pandas as pd
import pytest

from ifcollab.domain import behaviors
from ifcollab.services import metrics, report

NAMES = behaviors.names()
IDS = behaviors.ids()
METRICS = {"n_utterances": 20, "n_speakers": 3, "n_agent_failed": 0,
           "behaviors": {b: {"name": NAMES[b], "count": i, "rate_per_100": 5.0 * i, "n_speakers": min(i, 3)}
                         for i, b in enumerate(IDS, 1)}}
ALLOWED = {"B1": ["because the rule says so"], "B2": ["Why the 7?"], "B3": ["so you mean the vowel"],
           "B4": ["but on the other hand"], "B5": ["what do you think"]}


def item(b, **override):
    return {"name": NAMES[b], "observation": "Members did this at several points, which moved the group's reasoning forward.",
            "quotes": [ALLOWED[b][0]], "next_step": "Ask the next speaker to add one reason before adding a card.", **override}


GOOD = {"overview": "The group asked many questions and built on the answers.",
        "behaviors": [item(b) for b in IDS],
        "priorities": ["Start with listening, since replies rarely checked meaning.", "Then ask for reasons with each new card."]}


def errors(metrics_=METRICS, names=("Maya",), **override):
    return report.check_sections(report.normalize({**GOOD, **override}), metrics_, list(names), ALLOWED)


def with_items(**per_behavior):
    return [item(b, **per_behavior.get(b, {})) for b in IDS]


def test_clean_sections_pass():
    assert errors() == []


@pytest.mark.parametrize("override, expected", [
    ({"behaviors": with_items(B1={"observation": "Speaker A led the discussion."})}, "individual"),
    ({"behaviors": with_items(B1={"observation": "Maya helped the group."})}, "real name"),
    ({"overview": "The group had a warm tone."}, "R12"),
    ({"overview": "The group asked 77 questions."}, "numbers"),
    ({"overview": "B2 was common."}, "full behavior names"),
    ({"priorities": ["R7 was used.", "Summaries were rare."]}, "full behavior names"),
    ({"priorities": ["Only one."]}, "priorities needs 2 to 3"),
    ({"behaviors": [item(b) for b in IDS[1:]]}, "missing"),
    ({"behaviors": [item(b) for b in IDS] + [item("B1", name="Being Nice")]}, "unknown behavior names"),
    ({"behaviors": [item(b) for b in IDS] + [item("B1")]}, "more than once"),
    ({"behaviors": with_items(B1={"quotes": ["Why the 7?"]})}, "not copied exactly from one of its examples"),
    ({"priorities": ['They said "we nailed it".', "Summaries were rare."]}, "not copied exactly from the labeled evidence"),
    ({"behaviors": with_items(B2={"quotes": []})}, "at least one quote"),
    ({"behaviors": with_items(B1={"observation": ""})}, "observation is empty"),
    ({"behaviors": with_items(B1={"observation": " ".join(["word"] * 91)})}, "91 words"),
    ({"behaviors": with_items(B1={"quotes": [ALLOWED["B1"][0]] * 3})}, "at most 2 quotes"),
    ({"overview": ""}, "overview needs"),
])
def test_each_violation_is_refused(override, expected):
    assert any(expected in e for e in errors(**override))


def test_absent_behavior_may_not_be_quoted():
    zero = {**METRICS, "behaviors": {**METRICS["behaviors"], "B5": {**METRICS["behaviors"]["B5"], "count": 0}}}
    assert any("no quotes allowed" in e for e in errors(zero))
    assert errors(zero, behaviors=with_items(B5={"quotes": []})) == []


def test_total_word_limit():
    long = " ".join(["word"] * 89) + "."
    many = with_items(**{b: {"observation": long, "next_step": " ".join(["w"] * 50)} for b in IDS})
    assert any("in total" in e for e in errors(behaviors=many, overview=" ".join(["w"] * 120),
                                               priorities=[" ".join(["w"] * 50)] * 3))


def test_numbers_inside_a_verified_quote_are_allowed():
    assert errors(priorities=['They asked "Why the 7?" early.', "Summaries were rare."]) == []


def test_next_step_may_quote_a_prompt_for_the_coach_to_say():
    assert errors(behaviors=with_items(B1={"next_step": 'Ask "what would change your mind?" after each proposal.'})) == []
    assert any("not copied exactly" in e for e in errors(behaviors=with_items(B1={"observation": 'They said "we nailed it".'})))


def test_quote_that_itself_contains_double_quotes_is_checked_as_a_whole():
    ev = {**ALLOWED, "B1": ['I selected the "2" and "E" cards']}
    good = report.normalize({**GOOD, "behaviors": with_items(B1={"quotes": ['I selected the "2" and "E" cards']})})
    assert report.check_sections(good, METRICS, [], ev) == []


def test_quote_with_lookalike_hyphen_passes_and_is_stored_as_in_the_transcript():
    # seen with gpt-oss:20b: U+2011 for "-", refused on every attempt until the context filled
    ev = {**ALLOWED, "B1": ["Add a half-fixed toy beside it"]}
    sections = report.normalize({**GOOD, "behaviors": with_items(B1={"quotes": ["Add a half\u2011fixed toy beside it"]})})
    assert report.check_sections(sections, METRICS, [], ev) == []
    assert sections["behaviors"][0]["quotes"] == ["Add a half-fixed toy beside it"]
    misquote = report.normalize({**GOOD, "behaviors": with_items(B1={"quotes": ["Add a fixed toy beside it"]})})
    assert any("not copied exactly" in e for e in report.check_sections(misquote, METRICS, [], ev))


def test_guardrails_off_skips_only_the_safety_checks():
    bad = report.normalize({**GOOD, "behaviors": with_items(B1={"quotes": ["invented"], "observation": "Speaker A was lazy."})})
    assert report.check_sections(bad, METRICS, ["Maya"], ALLOWED, safety=False) == []
    assert any("priorities needs" in e for e in report.check_sections(report.normalize({**GOOD, "priorities": []}), METRICS, [], ALLOWED, safety=False))


def test_chart_values_match_the_metrics():
    html = report.to_html(METRICS, report.normalize(GOOD))
    values = re.findall(r'data-behavior="(B\d)" data-value="([\d.]+)"', html)
    rates = {b: float(v) for b, v in values[:5]}
    people = {b: float(v) for b, v in values[5:]}
    assert rates == {b: r["rate_per_100"] for b, r in METRICS["behaviors"].items()}
    assert people == {b: r["n_speakers"] for b, r in METRICS["behaviors"].items()}


def test_report_uses_names_not_codes_and_escapes_text():
    md = report.markdown(METRICS, report.normalize({**GOOD, "overview": "<script>x</script>"}))
    html = report.to_html(METRICS, report.normalize({**GOOD, "overview": "<script>x</script>"}))
    assert NAMES["B1"] in md and not re.search(r"\bB[1-5]\b", md)
    assert "<script>x" not in html and "&lt;script&gt;" in html
    assert html_escape(behaviors.behaviors()[0].definition) in html  # the coach sees what each behavior means


# Evidence rows made by code

TRANSCRIPT = pd.DataFrame([
    {"utt_id": "u1", "dialogue_id": "d", "turn": 1, "speaker": "Speaker A", "text": "Why the 7?"},
    {"utt_id": "u2", "dialogue_id": "d", "turn": 2, "speaker": "Speaker B", "text": "Because the rule says so <b>"},
    {"utt_id": "u3", "dialogue_id": "d", "turn": 3, "speaker": "Speaker C", "text": "Why the 7, though?"},
    {"utt_id": "u4", "dialogue_id": "d", "turn": 4, "speaker": "Speaker A", "text": "Why the 7 again?"},
    {"utt_id": "u5", "dialogue_id": "d", "turn": 5, "speaker": "Speaker B", "text": "ok"},
]).set_index("utt_id")


def rec(uid, label, evidence, source="agent", **extra):
    labels = [{"label": label, "rules": [f"{label}-C1"], "evidence": evidence, "responds_to": None}] if label else []
    return {"utt_id": uid, "labels": labels, "none_rule": None if label else "R8", "rationale": f"reason {uid}", "source": source,
            "comment": None, "agent_note": None, **extra}


FINAL = {"u1": rec("u1", "B2", "Why the 7?", rationale="Asks for a reason (B2, rule B2-C1)."),
         "u2": rec("u2", "B1", "Because the rule", "revised", comment="kept it", agent_note="I disagree"),
         "u3": rec("u3", "B2", "Why the 7", "revised"), "u4": rec("u4", "B2", "Why the 7"), "u5": rec("u5", None, None)}


def test_examples_prefer_reviewed_records_and_are_capped():
    ex = metrics.examples(FINAL, TRANSCRIPT, limit=2)
    assert [e["utt_id"] for e in ex["B2"]] == ["u3", "u1"]  # the reviewed one first, then transcript order, capped at 2
    assert ex["B2"][0]["reviewed"] and ex["B2"][0]["rationale"] == "reason u3" and ex["B2"][0]["evidence"] == "Why the 7"
    assert ex["B5"] == []


def test_examples_and_appendix_show_evidence_reasoning_and_review_notes():
    ex, rows = metrics.examples(FINAL, TRANSCRIPT), report.appendix_rows(FINAL, TRANSCRIPT)
    assert [r["turn"] for r in rows] == [1, 2, 3, 4]  # the unlabeled utterance is left out
    html = report.to_html(METRICS, report.normalize(GOOD), ex, rows)
    assert "<mark>Why the 7?</mark>" in html and "Because the rule says so &lt;b&gt;" not in html  # marked text is escaped in pieces
    assert "<mark>Because the rule</mark> says so &lt;b&gt;" in html
    assert "reason u3<span class=tag>reviewed</span>" in html
    assert "Asks for a reason (Curious Questioning, rule B2-C1)." in html  # rationales show behavior names, not ids
    assert "1 time ·" in report.to_html({**METRICS, "behaviors": {**METRICS["behaviors"], "B1": {**METRICS["behaviors"]["B1"], "count": 1}}}, report.normalize(GOOD))
    assert "Reviewer comment: kept it" in html and "AI note: I disagree" in html
    md = report.markdown(METRICS, report.normalize(GOOD), ex, rows)
    assert "**Why the 7?**" in md and "Appendix" in md and "Reviewer comment: kept it" in md


def test_speaker_observations_require_a_verbatim_quote():
    appendix = [
        {"turn": 1, "speaker": "Speaker A", "text": "I agree.", "labels": ["B1"], "evidence": ["invented"]},
        {"turn": 2, "speaker": "Speaker B", "text": "What else could work?", "labels": ["B2"], "evidence": ["What else could work?"]},
        {"turn": 3, "speaker": "Private Name", "text": "What would help?", "labels": ["B2"], "evidence": ["What would help?"]},
    ]
    assert report.speaker_observations(appendix, ("Speaker B", "Speaker A", "Private Name")) == {
        "Speaker A": {},
        "Speaker B": {"B2": (2, "What else could work?")},
    }
