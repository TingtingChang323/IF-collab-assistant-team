"""The tools, not the model, decide the order of work. The human's labels are final; the agent may only explain them."""

import json
import logging

import pytest
from conftest import RAW, reply, tool_call

from ifcollab.agent.loop import AgentFailed, run_agent
from ifcollab.agent.session import Session
from ifcollab.agent.tools import ToolBox
from ifcollab.domain import behaviors
from ifcollab.services.identify.base import LabelResult


class FakeIdentifier:
    """Labels utterance 3 ("Why the 7?") as B2, the rest None; utt ids in `fail` produce no record."""

    name, versions = "fake", {"model": "fake", "codebook": "v1.2", "few_shot": "x", "prompt": "y"}

    def __init__(self, fail=()):
        self.fail = set(fail)

    def label(self, utt, uid, task_context):
        if uid.endswith(tuple(self.fail)):
            return LabelResult(uid, None, attempts=3, errors=["bad output"])
        labels = [{"label": "B2", "rules": ["B2-C1"], "evidence": "Why the 7?", "responds_to": None}] if uid.endswith("003") else []
        return LabelResult(uid, {"utt_id": uid, "labels": labels, "none_rule": None if labels else "R8", "rationale": "r"}, attempts=1)


def call(result: str) -> dict:
    return json.loads(result)


def uid(session, n):
    return f"{session.id}:{n:03d}"


def run1(session, identifier=None):
    box = ToolBox(session, identifier=identifier or FakeIdentifier())
    box.load_transcript()
    box.deidentify_transcript()
    box.identify_behaviors()
    box.request_human_review()
    return box


def export(session, changes=None, comments=None):
    """Export that accepts the agent's labels, except `changes` {n: labels} and `comments` {n: text}."""
    agent = session.store.read_labels("agent")
    items = []
    for i in range(1, len(RAW) + 1):
        u = uid(session, i)
        a = [l["label"] for l in agent[u]["labels"]] if u in agent else []
        items.append({"utt_id": u, "agent_labels": a, "human_labels": (changes or {}).get(i, a), "comment": (comments or {}).get(i, "")})
    return json.dumps({"session_id": session.id, "reviewer": "ting", "exported_at": "2026-11-12T10:00:00Z", "items": items})


def revision(session, n, labels, evidence=None, note=None):
    lab = [{"label": b, "rules": [f"{b}-C1"], "evidence": evidence, "responds_to": None} for b in labels]
    return {"utt_id": uid(session, n), "labels": lab, "none_rule": None if labels else "R8", "rationale": "r", "agent_note": note}


# Run 1

def test_analysis_is_refused_before_deidentification(session):
    box = ToolBox(session, identifier=FakeIdentifier())
    box.load_transcript()
    out = call(box.identify_behaviors())
    assert not out["ok"] and out["next_step"] == "deidentify_transcript"
    assert session.store.read_labels("agent") == {}


def test_transcript_outside_group_size_is_refused(tmp_path):
    s = Session.create([u for u in RAW if u["speaker"] != "Priya"], "x", True, "test", root=tmp_path)
    assert not call(ToolBox(s).load_transcript())["ok"] and s.step == "UPLOADED"


def test_names_stay_in_private_only(session):
    run1(session)
    public = (session.dir / "session.json").read_text() + (session.dir / "transcript.csv").read_text()
    public += (session.dir / "labels" / "agent.jsonl").read_text()
    assert "Maya" not in public and "Daniel" not in public
    assert "because Speaker A is right about the rule." in public
    assert json.loads(session.store.read_private("deid_map.json"))["Maya Lin"] == "Speaker A"


def test_run1_ends_waiting_for_the_human_and_records_versions(session):
    run1(session)
    assert session.step == "AWAITING_REVIEW" and session.state["versions"]["model"] == "fake"
    out = call(ToolBox(session).get_review_feedback())
    assert not out["ok"] and out["next_step"] == "wait_for_human_review"


# Human review

def test_export_is_refused_before_labels_wait_for_review(session):
    box = ToolBox(session, identifier=FakeIdentifier())
    box.load_transcript()
    box.deidentify_transcript()
    box.identify_behaviors()
    assert session.accept_review(export(session)) and session.step == "IDENTIFIED"


def test_accepted_export_saves_human_labels_diff_and_raw_export(session):
    run1(session)
    assert session.accept_review(export(session, changes={1: ["B2"]}, comments={3: "good"})) == []
    assert session.step == "REVIEWED" and session.state["reviewer"] == "ting"
    assert session.store.read_labels("human")[uid(session, 1)]["labels"] == [{"label": "B2"}]
    diff = session.store.read_diff()
    assert diff["by_behavior"]["B2"]["under"] == 1 and diff["versions"]["model"] == "fake"
    assert list((session.dir / "review").glob("export_ting_*.json"))


def test_invalid_export_saves_nothing(session):
    run1(session)
    bad = json.loads(export(session))
    bad["items"][0]["human_labels"] = ["B9"]
    assert session.accept_review(json.dumps(bad)) and session.step == "AWAITING_REVIEW"
    assert session.store.read_labels("human") == {} and not (session.dir / "review").exists()


# Run 2

def test_revision_cannot_change_the_human_labels(session):
    run1(session)
    session.accept_review(export(session, changes={3: []}))
    box = ToolBox(session)
    items = call(box.get_review_feedback())["items"]
    assert [i["utt_id"] for i in items] == [uid(session, 3)] and items[0]["reviewer_labels"] == ["None"]
    assert "SECRET-LATER-TEXT" not in json.dumps(items)  # no future context
    out = call(box.submit_revision([revision(session, 3, ["B2"], "Why the 7?")]))
    assert out["rejected"] and "exactly the reviewer's" in out["rejected"][0]["error"]
    out = call(box.submit_revision([revision(session, 3, [], note="I read it as an open question.")]))
    assert out["accepted"] == 1 and out["remaining"] == 0


def test_final_labels_equal_human_and_unreviewed_keep_agent_records(session):
    run1(session)
    session.accept_review(export(session, changes={1: ["B2"]}))
    box = ToolBox(session)
    box.get_review_feedback()
    box.submit_revision([revision(session, 1, ["B2"], "Should we flip the A?")])
    assert call(box.get_review_feedback())["remaining"] == 0 and session.step == "REVISED"
    final, human, agent = (session.store.read_labels(k) for k in ("final", "human", "agent"))
    assert all([l["label"] for l in final[u]["labels"]] == [l["label"] for l in human[u]["labels"]] for u in human)
    u3 = uid(session, 3)
    assert final[u3]["source"] == "agent" and final[u3]["labels"] == agent[u3]["labels"]


def test_agent_failures_must_be_revised_and_are_reported(session):
    run1(session, FakeIdentifier(fail=["002"]))
    assert session.accept_review(export(session)) == []
    box = ToolBox(session)
    assert [i["utt_id"] for i in call(box.get_review_feedback())["items"]] == [uid(session, 2)]
    box.submit_revision([revision(session, 2, [])])
    box.get_review_feedback()
    assert call(box.compute_group_metrics())["metrics"]["n_agent_failed"] == 1


def test_report_is_refused_until_metrics_exist(session):
    run1(session)
    out = call(ToolBox(session).submit_coach_report("o", [], ["b", "c"]))
    assert not out["ok"] and not (session.dir / "report.md").exists()


def finish_review(session):
    run1(session)
    session.accept_review(export(session))
    box = ToolBox(session)
    box.get_review_feedback()
    return box


def item(b, **override):
    """A behavior section for the FakeIdentifier run: only Curious Questioning (B2) was observed."""
    return {"name": behaviors.names()[b], "observation": "Members asked for reasons once, which opened the group's thinking.",
            "quotes": ["Why the 7?"] if b == "B2" else [], "next_step": "Ask each member to add one reason to the last idea.", **override}


GOOD = dict(overview="The group asked open questions but rarely built on ideas.",
            behaviors=[item(b) for b in behaviors.ids()],
            priorities=["Start with building on ideas, since questions got answers that nobody extended.", "Then invite quieter members first."])


def test_metrics_and_clean_report_are_saved_with_charts(session):
    box = finish_review(session)
    out = call(box.compute_group_metrics())
    m = out["metrics"]
    status = call(box.get_session_status())  # a resumed run gets the same material from the status call
    assert status["metrics"] == m and status["examples"] == out["examples"]
    assert m["behaviors"]["B2"]["count"] == 1 and m["behaviors"]["B2"]["rate_per_100"] == 25.0
    assert out["examples"]["Curious Questioning"] == [{"speaker": "Speaker C", "text": "Why the 7?", "evidence": "Why the 7?", "rationale": "r"}]
    assert call(box.submit_coach_report(**GOOD))["ok"] and session.step == "REPORTED"
    html = (session.dir / "report.html").read_text()
    assert "Curious Questioning" in html and "<svg" in html and "B2" not in html.replace('data-behavior="B2"', "")
    assert "<mark>Why the 7?</mark>" in html and "Appendix" in html  # code-made evidence backs the text


def test_report_accepts_the_shapes_models_send(session):
    # Seen in the E2E run with gpt-oss: points as {"text": ...} objects, quotes with added quotation marks, behaviors as a dict.
    box = finish_review(session)
    box.compute_group_metrics()
    shaped = {**GOOD, "overview": [GOOD["overview"]], "priorities": [{"text": p} for p in GOOD["priorities"]],
              "behaviors": {b["name"]: {"observation": {"text": b["observation"]}, "quotes": '"Why the 7?"' if b["quotes"] else [],
                                        "next_step": b["next_step"]} for b in GOOD["behaviors"]}}
    assert call(box.submit_coach_report(**shaped))["ok"]
    assert '"Why the 7?"' in (session.dir / "report.md").read_text()


def test_report_with_codes_or_invented_quote_is_refused(session):
    box = finish_review(session)
    box.compute_group_metrics()
    out = call(box.submit_coach_report(**{**GOOD, "priorities": ["B1 was rare.", "R3 applies."]}))
    assert not out["ok"] and "full behavior names" in out["error"]
    out = call(box.submit_coach_report(**{**GOOD, "behaviors": [item(b, quotes=["we nailed it"]) if b == "B2" else item(b) for b in behaviors.ids()]}))
    assert not out["ok"] and "not copied exactly" in out["error"]
    assert not (session.dir / "report.md").exists()


# Loop

def script_chat(steps):
    queue = list(steps)
    return lambda **kwargs: queue.pop(0)


def test_run1_stops_at_review_and_run2_finishes_the_report(session, caplog):
    caplog.set_level(logging.INFO, logger="ifcollab.agent")
    chat = script_chat([
        reply(tool_calls=[tool_call("load_transcript")]),
        reply(content="I am finished."),  # stopping early earns a nudge, not success
        reply(tool_calls=[tool_call("deidentify_transcript")]),
        reply(tool_calls=[tool_call("identify_behaviors")]),
        reply(tool_calls=[tool_call("request_human_review")]),
    ])
    events = []
    assert run_agent(session, events.append, chat=chat, identifier=FakeIdentifier()) == "run1"
    assert session.step == "AWAITING_REVIEW" and any(e["type"] == "nudge" for e in events)
    assert session.store.read_events()  # kept on disk too
    logged = [r.getMessage() for r in caplog.records]  # engineers follow the run in the terminal, not in the web page
    assert any("tool_call load_transcript" in m for m in logged) and any("labeled 4/4" in m for m in logged)
    assert any(r.levelno == logging.WARNING and "stopped early" in r.getMessage() for r in caplog.records)
    with pytest.raises(AgentFailed, match="Nothing to run"):
        run_agent(session, chat=chat)

    session.accept_review(export(session))
    chat = script_chat([
        reply(tool_calls=[tool_call("get_review_feedback")]),
        reply(tool_calls=[tool_call("compute_group_metrics")]),
        reply(tool_calls=[tool_call("submit_coach_report", **GOOD)]),
    ])
    assert run_agent(session, chat=chat) == "run2" and session.step == "REPORTED"


def test_out_of_order_and_unknown_tool_calls_are_reported_back(session, caplog):
    caplog.set_level(logging.WARNING, logger="ifcollab.agent")
    chat = script_chat([
        reply(tool_calls=[tool_call("submit_coach_report", **GOOD)]),
        reply(tool_calls=[tool_call("delete_everything")]),
        reply(tool_calls=[tool_call("load_transcript", wrong_argument=1)]),
    ])
    events = []
    with pytest.raises(AgentFailed, match="stopped at step UPLOADED"):
        run_agent(session, events.append, chat=chat, max_turns=3)
    results = [e for e in events if e["type"] == "tool_result"]
    assert len(results) == 3 and not any(r["ok"] for r in results)
    assert sum("refused" in r.getMessage() for r in caplog.records) == 3


def test_unparsable_tool_call_is_sent_back_for_a_retry(session, caplog):
    import ollama
    caplog.set_level(logging.WARNING, logger="ifcollab.agent")
    queue = [ollama.ResponseError('error parsing tool call: raw=\'{"a":[1}\', err=invalid character', 500),
             reply(tool_calls=[tool_call("load_transcript")])]

    def chat(**kwargs):
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        assert "not valid JSON" not in kwargs["messages"][-1]["content"] or kwargs["messages"][-1]["role"] == "user"
        return item

    events = []
    with pytest.raises(AgentFailed, match="stopped at step LOADED"):
        run_agent(session, events.append, chat=chat, max_turns=2)
    assert [e["type"] for e in events][1:] == ["bad_tool_call", "tool_call", "tool_result"] and session.step == "LOADED"
    assert any("not valid JSON" in r.getMessage() for r in caplog.records)


def test_full_context_fails_loudly(session):
    chat = script_chat([reply(tool_calls=[tool_call("load_transcript")], prompt_tokens=16300)])
    with pytest.raises(AgentFailed, match="context"):
        run_agent(session, chat=chat)


def test_resume_keeps_finished_work(session):
    ident = FakeIdentifier()
    box = ToolBox(session, identifier=ident)
    box.load_transcript()
    box.deidentify_transcript()
    box.identify_behaviors()
    reloaded = Session.load(session.id, session.dir.parent)
    assert reloaded.step == "IDENTIFIED" and reloaded.store.read_labels("agent") == session.store.read_labels("agent")
    assert RAW[0]["speaker"] not in json.dumps(reloaded.state)
