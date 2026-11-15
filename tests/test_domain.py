"""Adding a behavior must mean editing behaviors.json, the codebook, and few-shot only; everything else follows."""

import ast
import json
import re
from pathlib import Path

import pandas as pd

from ifcollab import config
from ifcollab.domain import behaviors, codebook
from ifcollab.domain.schema import label_record_model
from ifcollab.services import metrics, report

ROOT = Path(__file__).resolve().parents[1]


def test_behaviors_json_matches_codebook_sections():
    assert behaviors.ids() == codebook.behavior_sections()


def test_no_behavior_codes_are_hard_coded_in_code():
    # Comments and docstrings may mention codes as examples; string literals and CSS selectors may not.
    ids = behaviors.ids()
    for path in list((ROOT / "src").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in ids:
                raise AssertionError(f"{path.name}: hard-coded behavior id {node.value!r}")
    for path in (ROOT / "web").glob("*.*"):
        code = re.sub(r"//[^\n]*|/\*.*?\*/", "", path.read_text(), flags=re.S)
        assert not re.search(rf"\b(?:{'|'.join(ids)})\b", code), f"{path.name} hard-codes a behavior id"


def test_domain_and_services_never_import_agent_or_api():
    for layer in ("domain", "services"):
        for path in (ROOT / "src" / "ifcollab" / layer).rglob("*.py"):
            text = path.read_text()
            assert not re.search(r"from ifcollab\.(agent|api)|import ifcollab\.(agent|api)", text), path


def test_a_sixth_behavior_flows_through_schema_metrics_and_charts(tmp_path, monkeypatch):
    data = json.loads(config.BEHAVIORS_FILE.read_text())
    data["behaviors"].append({"id": "B6", "name": "Test Behavior", "color": "#000000", "color_dark": "#ffffff"})
    path = tmp_path / "behaviors.json"
    path.write_text(json.dumps(data))
    monkeypatch.setattr(config, "BEHAVIORS_FILE", path)

    rec = {"utt_id": "u1", "labels": [{"label": "B6", "rules": [], "evidence": "x", "responds_to": None}], "none_rule": None, "rationale": "r"}
    label_record_model().model_validate(rec)  # the schema accepts the new id

    utt = pd.DataFrame([{"utt_id": "u1", "speaker": "Speaker A"}, {"utt_id": "u2", "speaker": "Speaker B"}]).set_index("utt_id")
    m = metrics.group_metrics({"u1": rec, "u2": {"utt_id": "u2", "labels": []}}, utt, 0)
    assert m["behaviors"]["B6"] == {"name": "Test Behavior", "count": 1, "rate_per_100": 50.0, "n_speakers": 1}
    sections = report.normalize({"overview": "o", "behaviors": [{"name": "Test Behavior", "observation": "s", "quotes": ["x"], "next_step": "n"}], "priorities": ["a", "b"]})
    html = report.to_html(m, sections, metrics.examples({"u1": rec}, utt.assign(turn=[1, 2], text=["x y", "z"]), 3))
    assert "<mark>x</mark>" in html
    assert 'data-behavior="B6"' in html and "Test Behavior" in html
