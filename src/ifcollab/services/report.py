"""The coach report. Code makes the numbers, charts, example tables, appendix, and layout; the LLM writes the analysis text.

Readers are coaches, so the report uses full behavior names and never codes such as B1 or R7. Every claim the LLM
makes is backed by code-made evidence: the metrics, and example utterances with their evidence words highlighted.
"""

import html
import re

from ifcollab.domain import behaviors, codebook
from ifcollab.domain.quotes import find_verbatim

MAX_OVERVIEW_WORDS = 120
MAX_OBSERVATION_WORDS = 90
MAX_NEXT_STEP_WORDS = 50
MAX_PRIORITY_WORDS = 50
PRIORITIES = (2, 3)  # min, max points
MAX_QUOTES = 2  # per behavior
MAX_TOTAL_WORDS = 800  # all LLM text, not counting quotes

# Codebook R12: reports never comment on tone, emotion, intent, intelligence, or personality.
_BANNED_TERMS = re.compile(
    r"\b(tone|tones|emotion|emotions|emotional|personality|personalities|intelligent|intelligence|smart|"
    r"lazy|rude|shy|arrogant|aggressive|angry|dominant|dominating)\b", re.I)
_SPEAKER_ID = re.compile(r"\bSpeaker\s+[A-Z]\b")
_NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w])")
_QUOTED = re.compile(r"\"([^\"\n]+)\"|“([^”\n]+)”")


def _words(text: str) -> int:
    return len(text.split())


def _codes() -> re.Pattern:
    ids = "|".join(map(re.escape, behaviors.ids()))
    return re.compile(rf"\b(?:{ids}|{codebook.RULE_ID})\b")


def _allowed_numbers(metrics: dict) -> set[float]:
    allowed = {100.0, float(metrics["n_utterances"]), float(metrics["n_speakers"]), float(metrics["n_agent_failed"])}
    for row in metrics["behaviors"].values():
        allowed |= {float(row["count"]), float(row["rate_per_100"]), float(row["n_speakers"])}
    return allowed


def _text(p) -> str:
    """A point may arrive as a string or as {"text": ...}; anything else becomes its string form (and fails checks)."""
    return str(p.get("text", "")).strip() if isinstance(p, dict) else str(p).strip()


def _strip_quote(q) -> str:
    return str(q).strip().strip('"“”').strip()


def normalize(sections: dict) -> dict:
    """Shape the model's sections: overview a string; behaviors [{name, observation, quotes: [str], next_step}]; priorities [str]."""
    overview = sections.get("overview")
    if isinstance(overview, list):
        overview = " ".join(_text(p) for p in overview)
    raw = sections.get("behaviors") or []
    if isinstance(raw, dict):  # {name: {...}} is also accepted
        raw = [{"name": k, **(v if isinstance(v, dict) else {"observation": v})} for k, v in raw.items()]
    items = []
    for b in raw if isinstance(raw, list) else [raw]:
        if not isinstance(b, dict):
            items.append({"name": str(b).strip(), "observation": "", "quotes": [], "next_step": ""})
            continue
        quotes = b.get("quotes") or []
        quotes = [quotes] if isinstance(quotes, str) else quotes if isinstance(quotes, list) else []
        items.append({"name": str(b.get("name") or "").strip(), "observation": _text(b.get("observation") or ""),
                      "quotes": [q for q in (_strip_quote(q) for q in quotes) if q], "next_step": _text(b.get("next_step") or "")})
    priorities = sections.get("priorities") or []
    priorities = [t for t in (_text(p) for p in (priorities if isinstance(priorities, list) else [priorities])) if t]
    return {"overview": _text(overview or ""), "behaviors": items, "priorities": priorities}


def _by_id(sections: dict) -> dict[str, dict]:
    """Behavior items keyed by behavior id (unknown names are dropped; check_sections reports them)."""
    ids = {name: bid for bid, name in behaviors.names().items()}
    return {ids[b["name"]]: b for b in sections["behaviors"] if b["name"] in ids}


def check_sections(sections: dict, metrics: dict, names: list[str], allowed_quotes: dict[str, list[str]],
                   safety: bool = True) -> list[str]:
    """Every reason normalized sections cannot be released. Format checks always run; safety checks only when `safety`.

    `allowed_quotes`: per behavior id, the evidence strings of its examples; a quote must be copied from one of them.
    """
    errors = []
    expected = behaviors.names()
    given = [b["name"] for b in sections["behaviors"]]
    if missing := [n for n in expected.values() if n not in given]:
        errors.append(f"behaviors is missing {missing}; give one object per behavior")
    if unknown := [n for n in given if n not in expected.values()]:
        errors.append(f"unknown behavior names {unknown}; use exactly {list(expected.values())}")
    if len(set(given)) != len(given):
        errors.append("behaviors lists a behavior more than once")

    if not sections["overview"]:
        errors.append("overview needs one paragraph")
    elif _words(sections["overview"]) > MAX_OVERVIEW_WORDS:
        errors.append(f"overview has {_words(sections['overview'])} words; the limit is {MAX_OVERVIEW_WORDS}")
    for b in sections["behaviors"]:
        for field, limit in (("observation", MAX_OBSERVATION_WORDS), ("next_step", MAX_NEXT_STEP_WORDS)):
            if not b[field]:
                errors.append(f"{b['name']}: {field} is empty")
            elif _words(b[field]) > limit:
                errors.append(f"{b['name']}: {field} has {_words(b[field])} words; the limit is {limit}")
        if len(b["quotes"]) > MAX_QUOTES:
            errors.append(f"{b['name']}: at most {MAX_QUOTES} quotes, got {len(b['quotes'])}")
    lo, hi = PRIORITIES
    if not lo <= len(sections["priorities"]) <= hi:
        errors.append(f"priorities needs {lo} to {hi} point(s), got {len(sections['priorities'])}")
    for p in sections["priorities"]:
        if _words(p) > MAX_PRIORITY_WORDS:
            errors.append(f"priorities point has {_words(p)} words; the limit is {MAX_PRIORITY_WORDS}: {p[:40]!r}")

    prose = [sections["overview"], *sections["priorities"]] + [b[f] for b in sections["behaviors"] for f in ("observation", "next_step")]
    all_text = "\n".join(prose)
    if _words(all_text) > MAX_TOTAL_WORDS:
        errors.append(f"the sections have {_words(all_text)} words in total, not counting quotes; the limit is {MAX_TOTAL_WORDS}")
    if codes := sorted(set(_codes().findall(all_text))):
        errors.append(f"write full behavior names, not codes: {codes}")

    by_id = _by_id(sections)
    for bid, b in by_id.items():  # every detected behavior is backed by a quote; an absent one is not
        count = metrics["behaviors"].get(bid, {}).get("count", 0)
        if count and not b["quotes"]:
            errors.append(f"{b['name']}: give at least one quote copied from its examples (it was observed {count} times)")
        if not count and b["quotes"]:
            errors.append(f"{b['name']}: no quotes allowed, it was not observed in this discussion")
    if not safety:
        return errors

    all_allowed = [e for es in allowed_quotes.values() for e in es]
    for bid, b in by_id.items():
        for i, quote in enumerate(b["quotes"]):
            exact = next((m for e in allowed_quotes.get(bid, []) if (m := find_verbatim(quote, e)) is not None), None)
            if exact is None:
                errors.append(f"{b['name']}: quote is not copied exactly from one of its examples: {quote!r}")
            else:
                b["quotes"][i] = exact  # the report shows the transcript's own characters
    analysis = "\n".join([sections["overview"], *sections["priorities"]] + [b["observation"] for b in sections["behaviors"]])
    inline = [m.group(1) or m.group(2) for m in _QUOTED.finditer(analysis)]  # next_step may quote a prompt for the coach to say
    for quote in inline:
        if not any(find_verbatim(quote, e) is not None for e in all_allowed):
            errors.append(f"quote is not copied exactly from the labeled evidence: {quote!r}")
    checked = all_text + "\n" + "\n".join(q for b in sections["behaviors"] for q in b["quotes"])
    if m := _SPEAKER_ID.search(checked):
        errors.append(f"the report must be group-level but mentions an individual: {m.group(0)!r}")
    for name in names:
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", checked, flags=re.I):
            errors.append(f"the report contains a participant's real name: {name!r}")
    if terms := sorted({m.group(0).lower() for m in _BANNED_TERMS.finditer(all_text)}):
        errors.append(f"the report comments on tone, emotion, or personality (R12): {terms}")
    body = _QUOTED.sub(" ", all_text)  # quotes were checked against the evidence above
    allowed = _allowed_numbers(metrics)
    if wrong := sorted({n for n in _NUMBER.findall(body) if float(n) not in allowed}, key=float):
        errors.append(f"these numbers are not in the group metrics: {wrong}. Use only numbers from compute_group_metrics")
    return errors


# Evidence rows made by code

def appendix_rows(final: dict[str, dict], transcript) -> list[dict]:
    """Every utterance with at least one final label, in transcript order, with its evidence and reasoning."""
    rows = []
    for uid, row in transcript.sort_values("turn").iterrows():
        rec = final.get(uid)
        if not rec or not rec["labels"]:
            continue
        rows.append({"turn": int(row.turn), "speaker": row.speaker, "text": row.text,
                     "labels": [l["label"] for l in rec["labels"]], "evidence": [l.get("evidence") or "" for l in rec["labels"]],
                     "rationale": rec.get("rationale") or "", "comment": rec.get("comment"), "agent_note": rec.get("agent_note"),
                     "reviewed": rec.get("source") == "revised"})
    return rows


def _ranges(text: str, evidence: list[str]) -> list[tuple[int, int]]:
    found = sorted((text.find(e), text.find(e) + len(e)) for e in evidence if e and e in text)
    merged: list[list[int]] = []
    for start, end in found:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(s, e) for s, e in merged]


def _marked(text: str, evidence: list[str], open_: str, close: str, escape=lambda s: s) -> str:
    parts, at = [], 0
    for start, end in _ranges(text, evidence):
        parts += [escape(text[at:start]), open_, escape(text[start:end]), close]
        at = end
    parts.append(escape(text[at:]))
    return "".join(parts)


def _bars(rows: list[tuple[str, str, float, str]], max_value: float, caption: str) -> str:
    """Horizontal bar chart as inline SVG. rows: (behavior id, name, value, value text)."""
    label_w, bar_w, row_h, width = 190, 300, 30, 560
    color = {b.id: b.color for b in behaviors.behaviors()}
    parts = [f'<svg class="chart" viewBox="0 0 {width} {row_h * len(rows) + 8}" role="img" aria-label="{html.escape(caption)}">']
    for i, (bid, name, value, text) in enumerate(rows):
        y = i * row_h + 4
        w = 0 if not max_value else bar_w * value / max_value
        parts.append(f'<text x="0" y="{y + 18}" class="label">{html.escape(name)}</text>'
                     f'<rect x="{label_w}" y="{y + 4}" width="{w:.1f}" height="{row_h - 10}" rx="3" fill="{color[bid]}" '
                     f'data-behavior="{bid}" data-value="{value}"/>'
                     f'<text x="{label_w + w + 6:.1f}" y="{y + 18}" class="value">{html.escape(text)}</text>')
    return "".join(parts) + "</svg>"


def charts(metrics: dict) -> list[tuple[str, str]]:
    """(caption, svg) for the two charts. Values come straight from metrics."""
    rows = metrics["behaviors"]
    rate = [(b, r["name"], r["rate_per_100"], f'{r["rate_per_100"]}') for b, r in rows.items()]
    people = [(b, r["name"], r["n_speakers"], f'{r["n_speakers"]} of {metrics["n_speakers"]}') for b, r in rows.items()]
    max_rate = max([r[2] for r in rate] + [1])
    return [("Times per 100 utterances", _bars(rate, max_rate, "Times per 100 utterances")),
            ("Members who showed each behavior", _bars(people, metrics["n_speakers"], "Members who showed each behavior"))]


def _notes(metrics: dict) -> list[str]:
    notes = ["Behavior labels were proposed by an AI model, then checked and corrected by a human reviewer; the analysis text was "
             "written by the AI from the reviewed labels and checked by code.",
             "Numbers describe this one discussion only; use them as a starting point for coaching, not a grade."]
    if metrics["n_agent_failed"]:
        notes.append(f'{metrics["n_agent_failed"]} utterances could not be labeled by the AI and were labeled by the reviewer.')
    return notes


def _header(metrics: dict) -> str:
    return f'{metrics["n_utterances"]} utterances analyzed · {metrics["n_speakers"]} participants · labels reviewed by a human'


def _stat(metrics: dict, bid: str) -> str:
    r = metrics["behaviors"][bid]
    times = "time" if r["count"] == 1 else "times"
    return f'{r["count"]} {times} · {r["rate_per_100"]} per 100 utterances · {r["n_speakers"]} of {metrics["n_speakers"]} members'


def _coach(text: str) -> str:
    """Label rationales are written for annotators; show behavior ids as names (rule ids such as B4-C1 are left as references)."""
    names = behaviors.names()
    return re.sub(r"\b(" + "|".join(map(re.escape, names)) + r")\b(?!-)", lambda m: names[m.group(1)], text)


SpeakerObservations = dict[str, dict[str, tuple[int, str]]]


def speaker_observations(appendix: list[dict], roster: tuple[str, ...]) -> SpeakerObservations:
    """One verbatim example per anonymized speaker and behavior, in observation order."""
    by_speaker: SpeakerObservations = {
        speaker: {} for speaker in sorted(set(roster)) if _SPEAKER_ID.fullmatch(speaker)
    }
    for row in appendix:
        if (observed := by_speaker.get(row["speaker"])) is None:
            continue
        for behavior, quote in zip(row["labels"], row["evidence"]):
            if quote.strip() and quote in row["text"]:
                observed.setdefault(behavior, (row["turn"], quote))
    return by_speaker


def _new_observation(speaker: str, behavior: str, baseline: SpeakerObservations | None) -> bool:
    return baseline is not None and speaker in baseline and behavior not in baseline[speaker]


def markdown(metrics: dict, sections: dict, examples: dict[str, list[dict]] | None = None, appendix: list[dict] = (), *, roster: tuple[str, ...] = (),
             baseline: SpeakerObservations | None = None) -> str:
    examples, by_id, names = examples or {}, _by_id(sections), behaviors.names()
    lines = ["# Group Collaboration Report", "", _header(metrics), "", "## Overview", "", sections["overview"], "",
             "## Behaviors at a glance", "", "| Behavior | Count | Per 100 utterances | Members involved |", "| --- | --- | --- | --- |"]
    lines += [f'| {r["name"]} | {r["count"]} | {r["rate_per_100"]} | {r["n_speakers"]} of {metrics["n_speakers"]} |'
              for r in metrics["behaviors"].values()]
    for b in behaviors.behaviors():
        item = by_id.get(b.id)
        if not item:
            continue
        lines += ["", f"## {b.name}", "", f"*{b.definition}*", "", _stat(metrics, b.id), "", item["observation"]]
        if item["quotes"]:
            lines += ["", "In their words: " + " · ".join(f'"{q}"' for q in item["quotes"])]
        if examples.get(b.id):
            lines += ["", "**What it looked like**", "", "| Turn | Speaker | Utterance (evidence in bold) | Why it counts |", "| --- | --- | --- | --- |"]
            for ex in examples[b.id]:
                tag = " (reviewed)" if ex["reviewed"] else ""
                lines.append(f'| {ex["turn"]} | {ex["speaker"]} | {_marked(ex["text"], [ex["evidence"]], "**", "**")} | {_coach(ex["rationale"])}{tag} |')
        lines += ["", f'**Try next session:** {item["next_step"]}']
    lines += ["", "## Where to focus first", ""] + [f"{i}. {p}" for i, p in enumerate(sections["priorities"], 1)]
    lines += ["", "## Notes", ""] + [f"- {n}" for n in _notes(metrics)]
    if roster:
        lines += ["", "## Speaker observations", "", "Examples from this discussion. No scores or rankings.", ""]
        for speaker, observed in speaker_observations(appendix, roster).items():
            details = " | ".join(
                f"{names[bid]} (turn {turn}): {quote}"
                + (" (observed only in the follow-up)" if _new_observation(speaker, bid, baseline) else "")
                for bid, (turn, quote) in observed.items() if bid in names
            )
            lines.append(f"- **{speaker}:** {details or 'No reviewed example in this discussion.'}")
    if appendix:
        lines += ["", "## Appendix: every labeled utterance", "", "| Turn | Speaker | Utterance (evidence in bold) | Behaviors | Reasoning |",
                  "| --- | --- | --- | --- | --- |"]
        for row in appendix:
            reasoning = _coach(row["rationale"]) + (" (reviewed)" if row["reviewed"] else "")
            if row["comment"]:
                reasoning += f' Reviewer comment: {row["comment"]}'
            if row["agent_note"]:
                reasoning += f' AI note: {row["agent_note"]}'
            lines.append(f'| {row["turn"]} | {row["speaker"]} | {_marked(row["text"], row["evidence"], "**", "**")} | '
                         f'{", ".join(names[l] for l in row["labels"])} | {reasoning} |')
    return "\n".join(lines) + "\n"


_CSS = """body{font-family:-apple-system,"Segoe UI",Roboto,sans-serif;max-width:760px;margin:32px auto;padding:0 16px;color:#1d1d1f;background:#fff;line-height:1.5}
h1{font-size:1.6rem;margin-bottom:4px}h2{font-size:1.1rem;margin-top:28px;border-bottom:1px solid #ddd;padding-bottom:4px}
h3{font-size:.95rem;margin:14px 0 6px}.meta{color:#555;margin-top:0}table{border-collapse:collapse;width:100%;font-size:.92rem}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid #eee;vertical-align:top}td.n{text-align:right;font-variant-numeric:tabular-nums}
.chart{width:100%;max-width:560px;display:block;margin:8px 0 16px}.chart .label{font-size:13px;fill:#1d1d1f}.chart .value{font-size:12px;fill:#444}
figcaption{font-size:.85rem;color:#555}.definition{color:#555;font-style:italic;margin:2px 0 4px}.stat{font-size:.9rem;color:#555;margin:0 0 10px}
mark{background:#fff0a8;color:#1d1d1f;border-radius:2px;padding:0 1px}.words{color:#444;margin:6px 0}.words q{font-style:italic}
.next{background:#f3f6fb;border-left:3px solid #1f5fa8;padding:8px 12px;margin:12px 0}.tag{font-size:.75rem;color:#555;border:1px solid #bbb;border-radius:8px;padding:0 6px;margin-left:4px}
details{margin:10px 0}summary{cursor:pointer}.speakers{padding-left:1.2rem}.speakers li{margin:4px 0}.notes{color:#555;font-size:.9rem}.sub{color:#555;display:block;margin-top:3px}@media print{body{margin:0}}"""


def to_html(metrics: dict, sections: dict, examples: dict[str, list[dict]] | None = None, appendix: list[dict] = (), *, roster: tuple[str, ...] = (),
             baseline: SpeakerObservations | None = None) -> str:
    e = html.escape
    examples, by_id, names = examples or {}, _by_id(sections), behaviors.names()
    mark = lambda text, ev: _marked(text, ev, "<mark>", "</mark>", e)
    rows = "".join(f'<tr><td>{e(r["name"])}</td><td class="n">{r["count"]}</td><td class="n">{r["rate_per_100"]}</td>'
                   f'<td class="n">{r["n_speakers"]} of {metrics["n_speakers"]}</td></tr>' for r in metrics["behaviors"].values())
    figures = "".join(f"<figure>{svg}<figcaption>{e(cap)}</figcaption></figure>" for cap, svg in charts(metrics))
    parts = []
    for b in behaviors.behaviors():
        item = by_id.get(b.id)
        if not item:
            continue
        parts.append(f'<h2>{e(b.name)}</h2><p class="definition">{e(b.definition)}</p><p class="stat">{e(_stat(metrics, b.id))}</p>'
                     f'<p>{e(item["observation"])}</p>')
        if item["quotes"]:
            parts.append('<p class="words">In their words: ' + " · ".join(f"<q>{e(q)}</q>" for q in item["quotes"]) + "</p>")
        if examples.get(b.id):
            body = "".join(f'<tr><td class="n">{ex["turn"]}</td><td>{e(ex["speaker"])}</td><td>{mark(ex["text"], [ex["evidence"]])}</td>'
                           f'<td>{e(_coach(ex["rationale"]))}{"<span class=tag>reviewed</span>" if ex["reviewed"] else ""}</td></tr>'
                           for ex in examples[b.id])
            parts.append("<h3>What it looked like</h3><table><thead><tr><th>Turn</th><th>Speaker</th><th>Utterance (evidence highlighted)</th>"
                         f"<th>Why it counts</th></tr></thead><tbody>{body}</tbody></table>")
        parts.append(f'<p class="next"><strong>Try next session:</strong> {e(item["next_step"])}</p>')
    priorities = "".join(f"<li>{e(p)}</li>" for p in sections["priorities"])
    notes = "".join(f"<li>{e(n)}</li>" for n in _notes(metrics))
    appendix_html = ""
    if appendix:
        body = ""
        for row in appendix:
            extra = ("<span class=tag>reviewed</span>" if row["reviewed"] else "")
            if row["comment"]:
                extra += f'<span class="sub">Reviewer comment: {e(row["comment"])}</span>'
            if row["agent_note"]:
                extra += f'<span class="sub">AI note: {e(row["agent_note"])}</span>'
            body += (f'<tr><td class="n">{row["turn"]}</td><td>{e(row["speaker"])}</td><td>{mark(row["text"], row["evidence"])}</td>'
                     f'<td>{e(", ".join(names[l] for l in row["labels"]))}</td><td>{e(_coach(row["rationale"]))}{extra}</td></tr>')
        appendix_html = ("<h2>Appendix: every labeled utterance</h2><table><thead><tr><th>Turn</th><th>Speaker</th>"
                         f"<th>Utterance (evidence highlighted)</th><th>Behaviors</th><th>Reasoning</th></tr></thead><tbody>{body}</tbody></table>")
    observations = []
    for speaker, observed in speaker_observations(appendix, roster).items():
        examples_html = "".join(
            f'<li>{e(names[bid])} · Turn {turn}: <q>{e(quote)}</q>'
            + (" <span class=tag>Observed only in the follow-up</span>" if _new_observation(speaker, bid, baseline) else "")
            + "</li>"
            for bid, (turn, quote) in observed.items() if bid in names
        )
        if examples_html:
            summary = ", ".join(e(names[bid]) for bid in observed if bid in names)
            observations.append(f"<li><details><summary><strong>{e(speaker)}</strong> · {summary}</summary>"
                                f"<ul>{examples_html}</ul></details></li>")
        else:
            observations.append(f"<li><strong>{e(speaker)}</strong> · No reviewed example in this discussion.</li>")
    speaker_note = "Examples from this discussion. No scores or rankings."
    if baseline is not None:
        speaker_note += " Expand a speaker to see what was observed only in the follow-up."
    people = (f"<h2>Speaker observations</h2><p class=notes>{speaker_note}</p>"
              f'<ul class="speakers">{"".join(observations)}</ul>') if observations else ""
    appendix_details = f"<details><summary>Full evidence appendix</summary>{appendix_html}</details>" if appendix_html else ""
    first_action = sections["priorities"][0] if sections["priorities"] else ""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>Group Collaboration Report</title><style>{_CSS}</style></head><body>"
            f'<h1>Group Collaboration Report</h1><p class="meta">{e(_header(metrics))}</p>'
            f'<h2>Overview</h2><p>{e(sections["overview"])}</p>'
            f'<p class="next"><strong>Try next:</strong> {e(first_action)}</p>{people}'
            f"<details><summary>Group metrics and behavior details</summary><h2>Behaviors at a glance</h2>{figures}"
            f"<table><thead><tr><th>Behavior</th><th>Count</th><th>Per 100 utterances</th>"
            f"<th>Members involved</th></tr></thead><tbody>{rows}</tbody></table>"
            f'{"".join(parts)}<h2>Where to focus first</h2><ol>{priorities}</ol>'
            f'<h2>Notes</h2><ul class="notes">{notes}</ul></details>{appendix_details}</body></html>')
