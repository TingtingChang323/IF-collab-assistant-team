"""The store is the only code touching session files; it must keep private data separate and paths safe."""

import pandas as pd
import pytest

from ifcollab.store import SUMMARY_FIELDS, SessionStore, summaries

ROWS = [{"utt_id": "s:001", "dialogue_id": "007", "turn": 1, "speaker": "Speaker A", "text": "NA"},
        {"utt_id": "s:002", "dialogue_id": "007", "turn": 2, "speaker": "Speaker B", "text": ""}]


def test_session_id_cannot_escape_the_sessions_folder(tmp_path):
    for bad in ["../etc", "abc", "0123456789ab/..", "0123456789AB"]:
        with pytest.raises(ValueError):
            SessionStore(bad, tmp_path)


def test_transcript_round_trip_keeps_text_and_ids_as_strings(tmp_path):
    # "NA" and leading-zero dialogue ids are real data; pandas must not turn them into NaN or 7.
    s = SessionStore.new(tmp_path)
    s.write_transcript(ROWS)
    df = s.read_transcript()
    assert df.loc["s:001", "text"] == "NA" and df.loc["s:001", "dialogue_id"] == "007" and df.loc["s:002", "text"] == ""


def test_private_files_live_only_under_private(tmp_path):
    s = SessionStore.new(tmp_path)
    s.write_private("../deid_map.json", '{"Maya": "Speaker A"}')
    assert (s.dir / "private" / "deid_map.json").exists() and not (s.dir / "deid_map.json").exists()
    assert s.read_private("deid_map.json") == '{"Maya": "Speaker A"}' and s.read_private("nope") is None


def test_labels_are_keyed_by_utt_id_and_kinds_are_fixed(tmp_path):
    s = SessionStore.new(tmp_path)
    recs = {"s:001": {"utt_id": "s:001", "labels": []}}
    s.write_labels("agent", recs)
    assert s.read_labels("agent") == recs and s.read_labels("human") == {}
    with pytest.raises(ValueError):
        s.write_labels("judge", recs)


def test_every_export_is_kept(tmp_path):
    s = SessionStore.new(tmp_path)
    a = s.save_export("ting", "2026-11-12T10:00:00Z", "{}")
    b = s.save_export("ting", "2026-11-12T10:05:00Z", "{}")
    assert a != b and a.exists() and b.exists()


def test_state_round_trip_and_events_append(tmp_path):
    s = SessionStore.new(tmp_path)
    s.write_state({"step": "UPLOADED"})
    s.append_event({"tool": "a"})
    s.append_event({"tool": "b"})
    assert SessionStore(s.id, tmp_path).read_state() == {"step": "UPLOADED"}
    assert [e["tool"] for e in s.read_events()] == ["a", "b"]


def test_summaries_expose_only_listed_fields_and_fall_back_to_source_for_old_sessions(tmp_path):
    s = SessionStore.new(tmp_path)
    s.write_state({"id": s.id, "created": "2026-11-01T00:00:00", "source": "sample:abc", "step": "REPORTED",
                   "run_status": "completed", "guardrails": True, "n_utterances": 3, "task_context": "secret task"})
    s.write_private("upload.json", "[]")
    [row] = summaries(tmp_path)
    assert set(row) == set(SUMMARY_FIELDS) and row["title"] == "sample:abc" and row["parent"] is None
