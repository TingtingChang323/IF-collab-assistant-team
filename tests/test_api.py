"""The API must keep private/ private, reject bad input, run one analysis at a time, and start Run 2 only after a valid review."""

import io
import json
import threading

import pytest
from fastapi.testclient import TestClient

from ifcollab.agent.session import Session
from ifcollab.agent.tools import ToolBox
from ifcollab.api import server
from test_agent import FakeIdentifier

CSV = b"speaker,text\nMaya,Hello\nDan,Hi Maya\nPriya,Why the 7?\n"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "SESSIONS_DIR", tmp_path)
    monkeypatch.setattr(server, "manager", server.RunManager())
    return TestClient(server.app)


def create(client, content=CSV, reviewer="ting"):
    return client.post("/api/sessions", files={"file": ("t.csv", io.BytesIO(content), "text/csv")},
                       data={"task_context": "x", "reviewer": reviewer})


def to_review(tmp_path, sid):
    s = Session.load(sid, tmp_path)
    box = ToolBox(s, identifier=FakeIdentifier())
    for tool in (box.load_transcript, box.deidentify_transcript, box.identify_behaviors, box.request_human_review):
        tool()
    return s


def export(s, human=None):
    agent = s.store.read_labels("agent")
    items = [{"utt_id": u, "agent_labels": [l["label"] for l in agent[u]["labels"]],
              "human_labels": (human or {}).get(u, [l["label"] for l in agent[u]["labels"]]), "comment": ""} for u in agent]
    return json.dumps({"session_id": s.id, "reviewer": "ting", "exported_at": "2026-11-12T10:00:00Z", "items": items})


def test_behaviors_come_from_behaviors_json(client):
    from ifcollab.domain import behaviors
    got = client.get("/api/behaviors").json()
    assert [b["id"] for b in got] == behaviors.ids()
    assert all(b["definition"] for b in got)  # the home page explains each behavior to coaches with this line


def test_no_passcode_set_means_local_use_needs_no_login(client):
    assert client.get("/api/behaviors").status_code == 200


@pytest.mark.parametrize("auth,status", [
    (None, 401),                                       # a stranger who found the tunnel link
    (("judge", "wrong"), 401),
    (("anyone", "demo-pass"), 200),                    # the username is ignored; only the passcode matters
])
def test_passcode_guards_the_public_link(client, monkeypatch, auth, status):
    monkeypatch.setattr(server, "PASSCODE", "demo-pass")
    r = client.get("/api/behaviors", auth=auth)
    assert r.status_code == status
    if status == 401:  # the header makes the browser show its login box
        assert r.headers["www-authenticate"].startswith("Basic")


def test_malformed_auth_header_is_rejected_not_crashed(client, monkeypatch):
    monkeypatch.setattr(server, "PASSCODE", "demo-pass")
    assert client.get("/api/behaviors", headers={"Authorization": "Basic %%%"}).status_code == 401


def test_samples_are_demo_csvs_only(client):
    ids = [s["id"] for s in client.get("/api/samples").json()]
    assert server.GUARDRAIL_DEMO in ids and len(ids) == 3
    assert not any("1110_dev" in i for i in ids)  # the few-shot source is never a test input


def test_unknown_sample_cannot_reach_other_files(client):
    assert client.post("/api/sessions", data={"sample": "../../secrets", "reviewer": "ting"}).status_code == 400


@pytest.mark.parametrize("content,reviewer,detail", [
    (b"name,words\na,b\n", "ting", "columns"),
    (b"speaker,text\nA,hi\nB,hello\n", "ting", "speakers"),
    (b"speaker,text\n" + b"A,x\n" * 400000, "ting", "1 MB"),
    (CSV, "../ting", "Reviewer"),
    (CSV, "", "Reviewer"),
])
def test_bad_uploads_are_rejected_with_a_reason(client, content, reviewer, detail):
    resp = create(client, content, reviewer)
    assert resp.status_code in (400, 413) and detail in resp.json()["detail"]


def test_second_run_is_refused_while_one_is_active(client, monkeypatch):
    release, started = threading.Event(), threading.Event()

    def slow(session, emit):
        started.set()
        release.wait(5)

    monkeypatch.setattr(server, "run_agent", slow)
    first, second = create(client).json()["id"], create(client).json()["id"]
    assert client.post(f"/api/sessions/{first}/run").status_code == 200
    started.wait(5)
    assert client.post(f"/api/sessions/{second}/run").status_code == 409
    release.set()


def test_failure_reaches_the_client_and_run_can_be_retried(client, monkeypatch):
    def broken(session, emit):
        raise RuntimeError("model crashed")

    monkeypatch.setattr(server, "run_agent", broken)
    sid = create(client).json()["id"]
    client.post(f"/api/sessions/{sid}/run")
    assert "model crashed" in client.get(f"/api/sessions/{sid}/events").text
    state = client.get(f"/api/sessions/{sid}").json()
    assert state["run_status"] == "failed" and "model crashed" in state["error"]
    assert client.post(f"/api/sessions/{sid}/run").status_code == 200


def test_responses_never_include_private_data(client, tmp_path):
    sid = create(client).json()["id"]
    assert "Maya" not in client.get(f"/api/sessions/{sid}").text  # before de-identification: no transcript at all
    to_review(tmp_path, sid)
    assert (tmp_path / sid / "private" / "deid_map.json").exists()
    body = client.get(f"/api/sessions/{sid}").text
    assert "Maya" not in body and "Speaker A" in body


def test_review_is_refused_before_labels_are_ready(client):
    sid = create(client).json()["id"]
    resp = client.post(f"/api/sessions/{sid}/review", content="{}")
    assert resp.status_code == 400


def test_invalid_review_is_rejected_with_errors_and_no_run_starts(client, tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(server, "run_agent", lambda s, e: started.append(1))
    sid = create(client).json()["id"]
    s = to_review(tmp_path, sid)
    bad = json.loads(export(s))
    bad["items"][0]["human_labels"] = ["B9"]
    resp = client.post(f"/api/sessions/{sid}/review", content=json.dumps(bad))
    assert resp.status_code == 400 and any("unknown labels" in e for e in resp.json()["detail"]["errors"])
    assert not started and Session.load(sid, tmp_path).step == "AWAITING_REVIEW"


def test_valid_review_saves_and_starts_run2(client, tmp_path, monkeypatch):
    done = threading.Event()
    monkeypatch.setattr(server, "run_agent", lambda s, e: done.set())
    sid = create(client).json()["id"]
    s = to_review(tmp_path, sid)
    assert client.post(f"/api/sessions/{sid}/run").status_code == 409  # waiting for the human
    resp = client.post(f"/api/sessions/{sid}/review", content=export(s))
    assert resp.json() == {"status": "saved", "run": "running"} and done.wait(5)
    state = client.get(f"/api/sessions/{sid}").json()
    assert state["step"] == "REVIEWED" and state["diff"]["reviewer"] == "ting"
    assert (tmp_path / sid / "labels" / "human.jsonl").exists()


def test_report_is_unavailable_until_reported(client):
    sid = create(client).json()["id"]
    assert client.get(f"/api/sessions/{sid}/report.html").status_code == 409


def test_invalid_session_ids_return_404(client):
    assert client.get("/api/sessions/nope").status_code == 404
    assert client.get("/api/sessions/a..b").status_code == 404


@pytest.fixture
def web(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<div id=root></div>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("outside dist")
    monkeypatch.setattr(server, "WEB_DIR", dist)
    return dist


def test_client_routes_get_index_so_a_reload_keeps_the_page(client, web):
    assert client.get("/sessions/abc").text == "<div id=root></div>"
    assert client.get("/assets/app.js").text == "console.log(1)"


def test_unknown_api_path_is_a_404_not_the_page(client, web):
    resp = client.get("/api/nope")
    assert resp.status_code == 404 and resp.headers["content-type"].startswith("application/json")


def test_frontend_route_cannot_read_files_outside_dist(client, web):
    assert "outside dist" not in client.get("/..%2Fsecret.txt").text


def test_missing_build_says_how_to_build(client, tmp_path, monkeypatch):
    monkeypatch.setattr(server, "WEB_DIR", tmp_path / "missing")
    resp = client.get("/new")
    assert resp.status_code == 503 and "npm --prefix web run build" in resp.json()["detail"]


def test_session_list_is_newest_first_and_never_leaks_private_data(client, tmp_path):
    first = create(client).json()["id"]
    second = create(client).json()["id"]
    to_review(tmp_path, first)  # de-identifies, so real names exist only in private/
    listed = client.get("/api/sessions").json()
    assert [s["id"] for s in listed] == [second, first]
    body = json.dumps(listed)
    assert not any(name in body for name in ("Maya", "Dan", "Priya", "Hello"))


def test_upload_title_defaults_to_file_name_and_can_be_renamed(client):
    sid = create(client).json()["id"]
    assert client.get(f"/api/sessions/{sid}").json()["title"] == "t"
    assert client.patch(f"/api/sessions/{sid}", json={"title": "  Week 3 group  "}).json()["title"] == "Week 3 group"
    assert client.get("/api/sessions").json()[0]["title"] == "Week 3 group"
    assert client.patch(f"/api/sessions/{sid}", json={"title": "   "}).status_code == 400


def test_running_session_cannot_be_deleted(client, tmp_path):
    sid = create(client).json()["id"]
    server.manager.active = sid
    assert client.delete(f"/api/sessions/{sid}").status_code == 409
    assert (tmp_path / sid / "session.json").exists()
    server.manager.active = None
    assert client.delete(f"/api/sessions/{sid}").status_code == 200
    assert not (tmp_path / sid).exists() and client.get(f"/api/sessions/{sid}").status_code == 404


def test_rerun_starts_fresh_from_the_same_upload_and_keeps_the_original(client, tmp_path):
    sid = create(client).json()["id"]
    to_review(tmp_path, sid)
    child = client.post(f"/api/sessions/{sid}/rerun").json()["id"]
    c, p = Session.load(child, tmp_path), Session.load(sid, tmp_path)
    assert c.step == "UPLOADED" and c.state["parent"] == sid and c.state["title"] == "t (re-run)"
    assert [u["text"] for u in c.raw_utterances()] == [u["text"] for u in p.raw_utterances()]
    assert c.state["task_context"] == p.state["task_context"] and p.step == "AWAITING_REVIEW"


def test_codebook_rules_match_the_ids_the_labeler_validates_against(client):
    from ifcollab.domain import codebook
    body = client.get("/api/codebook").json()
    assert body["version"] == codebook.version()
    assert set(body["rules"]) == codebook.rule_ids()  # every rule id an AI label can cite can be opened in the page
    assert {"R8", "B1-C1", "B5-N1"} <= set(body["rules"])


@pytest.fixture
def codebook_copy(tmp_path, monkeypatch):
    """The improvement loop writes codebook.md: point it at a copy."""
    from ifcollab import config
    path = tmp_path / "codebook.md"
    path.write_text(config.CODEBOOK.read_text())
    monkeypatch.setattr(config, "CODEBOOK", path)
    monkeypatch.setattr(config, "CODEBOOK_CHANGES_DIR", tmp_path / "changes")
    return path


def reach_report(monkeypatch):
    def run2(s, emit):
        s.state["step"] = "REPORTED"
        s.save()
    monkeypatch.setattr(server, "run_agent", run2)


def wait_idle():
    for _ in range(200):
        if server.manager.active is None:
            return
        threading.Event().wait(0.02)
    raise AssertionError("job did not finish")


def submit_changed_review(client, tmp_path, monkeypatch, propose: bool):
    from ifcollab.services import codebook_update
    asked = []

    def fake_propose(items, text, chat=None):
        asked.append(items)
        return [{"kind": "edit_rule", "rule_id": "B1-N1", "behavior": None, "rule_type": None,
                 "new_text": "Plain agreement with nothing new.", "reason": "reviewer removed B1", "utt_ids": [items[0]["utt_id"]]}]
    monkeypatch.setattr(codebook_update, "propose", fake_propose)
    reach_report(monkeypatch)
    sid = create(client).json()["id"]
    s = to_review(tmp_path, sid)
    first = next(iter(s.store.read_labels("agent")))
    resp = client.post(f"/api/sessions/{sid}/review?propose_codebook={str(propose).lower()}", content=export(s, {first: ["B5"]}))
    assert resp.status_code == 200
    wait_idle()
    return sid, asked


def test_without_the_checkbox_no_proposal_is_made(client, tmp_path, monkeypatch, codebook_copy):
    sid, asked = submit_changed_review(client, tmp_path, monkeypatch, propose=False)
    assert not asked and client.get(f"/api/sessions/{sid}/proposal").status_code == 404


def test_proposal_runs_after_the_report_and_never_sees_or_returns_real_names(client, tmp_path, monkeypatch, codebook_copy):
    sid, asked = submit_changed_review(client, tmp_path, monkeypatch, propose=True)
    body = client.get(f"/api/sessions/{sid}/proposal").json()
    assert body["improve"]["status"] == "ready" and body["proposal"]["proposals"][0]["rule_id"] == "B1-N1"
    for text in (json.dumps(asked), json.dumps(body), json.dumps(client.get("/api/sessions").json())):
        assert not any(name in text for name in ("Maya", "Dan", "Priya"))


def test_applying_accepted_changes_writes_a_new_version_and_a_record(client, tmp_path, monkeypatch, codebook_copy):
    from ifcollab.domain import codebook
    before = codebook.version()
    sid, _ = submit_changed_review(client, tmp_path, monkeypatch, propose=True)
    resp = client.post(f"/api/sessions/{sid}/proposal/apply", json={"decisions": {"p1": {"accept": True, "new_text": "Edited by the coach."}}})
    assert resp.status_code == 200 and codebook.version() == resp.json()["version"] != before
    assert codebook.rule_texts()["B1-N1"] == "Edited by the coach."
    [record] = client.get("/api/codebook/changes").json()
    assert record["base_version"] == before and record["session_id"] == sid
    assert (tmp_path / "changes" / record["snapshot"]).read_text().startswith(f"# Collaborative Discussion Behavior Codebook ({before})")
    # applied once: the same proposal cannot be applied again on top of the new version
    assert client.post(f"/api/sessions/{sid}/proposal/apply", json={"decisions": {"p1": {"accept": True}}}).status_code == 400


def test_codebook_is_not_changed_while_an_analysis_runs(client, tmp_path, monkeypatch, codebook_copy):
    sid, _ = submit_changed_review(client, tmp_path, monkeypatch, propose=True)
    before = codebook_copy.read_text()
    server.manager.active = "other"
    assert client.post(f"/api/sessions/{sid}/proposal/apply", json={"decisions": {"p1": {"accept": True}}}).status_code == 409
    server.manager.active = None
    assert codebook_copy.read_text() == before


def test_decline_leaves_the_codebook_alone(client, tmp_path, monkeypatch, codebook_copy):
    sid, _ = submit_changed_review(client, tmp_path, monkeypatch, propose=True)
    before = codebook_copy.read_text()
    assert client.post(f"/api/sessions/{sid}/proposal/decline").status_code == 200
    assert codebook_copy.read_text() == before
    assert client.get(f"/api/sessions/{sid}/proposal").json()["improve"]["status"] == "declined"


def test_a_refused_start_does_not_leave_the_session_marked_running(client, tmp_path):
    sid = create(client).json()["id"]
    server.manager.active = "other"
    assert client.post(f"/api/sessions/{sid}/run").status_code == 409
    server.manager.active = None
    assert Session.load(sid, tmp_path).state["run_status"] == "idle"


def test_coaching_plan_saves_separately_and_reloads(client, tmp_path):
    sid = create(client).json()["id"]
    session = Session.load(sid, tmp_path)
    session.state["step"] = "REPORTED"
    session.save()
    session.store.write_report("Original report", "<p>Original report</p>")
    state_before = (session.dir / "session.json").read_bytes()
    url = f"/api/sessions/{sid}/coaching-plan"

    assert client.get(url).json() is None
    assert client.put(url, json={"action": "  "}).status_code == 422
    assert client.get(url).json() is None
    plan = {"action": "Ask members to paraphrase a different view.", "look_for": "Accurate restatements.", "notes": ""}
    assert client.put(url, json=plan).json() == plan
    assert client.get(url).json() == plan
    assert Session.load(sid, tmp_path).store.read_coaching_plan() == plan
    assert (session.dir / "session.json").read_bytes() == state_before
    assert (session.dir / "report.md").read_text() == "Original report"
    assert (session.dir / "report.html").read_text() == "<p>Original report</p>"


def test_coaching_plan_requires_an_existing_finished_report(client):
    assert client.get("/api/sessions/000000000000/coaching-plan").status_code == 404
    sid = create(client).json()["id"]
    assert client.put(f"/api/sessions/{sid}/coaching-plan", json={"action": "Try a round."}).status_code == 409


def test_seven_speaker_pair_upload_preserves_anonymous_identity(client, tmp_path):
    from pathlib import Path

    fixtures = Path(__file__).parent / "fixtures" / "facilitationPair"
    response = client.post(
        "/api/session-pairs",
        files={phase: (f"{phase}.csv", (fixtures / f"{phase}.csv").read_bytes(), "text/csv")
               for phase in ("before", "after")},
        data={"title": "Repair cafe", "reviewer": "coach"},
    )
    assert response.status_code == 200, response.text
    ids = response.json()
    assert len(set(ids.values())) == 2
    for phase, other in (("before", "after"), ("after", "before")):
        sid = ids[phase]
        session = Session.load(sid, tmp_path)
        tools = ToolBox(session)
        assert json.loads(tools.load_transcript())["n_speakers"] == 7
        assert json.loads(tools.deidentify_transcript())["ok"]
        detail = client.get(f"/api/sessions/{sid}").json()
        assert detail["pair"] == {"phase": phase, "peer_id": ids[other]}
        assert detail["guardrails"]
        assert {u["speaker"] for u in detail["transcript"]} == {f"Speaker {letter}" for letter in "ABCDEFG"}
        assert detail["transcript"][0]["speaker"] == ("Speaker A" if phase == "before" else "Speaker D")
        assert "deid_map" not in detail
        assert list(session.frame()["speaker"]) == [row["speaker"] for row in session.raw_utterances()]


@pytest.mark.parametrize("after", [
    b"speaker,text\nSpeaker A,Hi\nSpeaker B,Hello\nSpeaker D,Okay\n",
    b"speaker,text\nSpeaker A,Hi\nSpeaker B,Hello\n",
    b"speaker,text\nAlice,Hi\nBob,Hello\nChris,Okay\n",
])
def test_invalid_second_csv_saves_neither_session(client, tmp_path, after):
    before = b"speaker,text\nSpeaker A,Hi\nSpeaker B,Hello\nSpeaker C,Okay\n"
    response = client.post("/api/session-pairs",
                           files={"before": ("before.csv", before), "after": ("after.csv", after)},
                           data={"title": "Repair cafe", "reviewer": "coach"})
    assert response.status_code == 400
    assert not list(tmp_path.iterdir())
