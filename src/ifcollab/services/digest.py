"""Summarize human feedback across sessions, grouped by the versions that produced the agent's labels.

Input per session: its diff.json and final records. Output: Markdown for whoever edits the codebook, few-shot, or prompt.
"""

from collections import defaultdict

from ifcollab.domain import behaviors


def version_key(versions: dict) -> str:
    return " · ".join(f"{k} {versions.get(k, '?')}" for k in ("model", "codebook", "few_shot", "prompt"))


def totals(diffs: list[dict]) -> dict[str, dict[str, int]]:
    out = {b: {"agent": 0, "human": 0, "over": 0, "under": 0} for b in behaviors.ids()}
    for d in diffs:
        for b, row in d["by_behavior"].items():
            if b in out:  # a behavior removed since then is not counted
                for k in out[b]:
                    out[b][k] += row[k]
    return out


def digest_markdown(sessions: list[tuple[dict, dict[str, dict]]], today: str) -> str:
    """sessions: (diff, final records) per reviewed session."""
    names = behaviors.names()
    groups = defaultdict(list)
    for diff, final in sessions:
        groups[version_key(diff["versions"])].append((diff, final))
    lines = [f"# Feedback digest ({today})", "",
             f"{len(sessions)} reviewed sessions. over = agent labeled, reviewer removed; under = reviewer added, agent missed.",
             "Utterances the agent could not label are counted separately, not as misses.", ""]
    for key, items in groups.items():
        diffs = [d for d, _ in items]
        t = totals(diffs)
        n = sum(d["n_compared"] for d in diffs)
        lines += [f"## {key}", "", f"{len(items)} sessions, {n} utterances compared, "
                  f"{sum(d['n_agent_failed'] for d in diffs)} the agent could not label.", "",
                  "| Behavior | Agent | Reviewer | Over | Under |", "| --- | --- | --- | --- | --- |"]
        lines += [f"| {names[b]} ({b}) | {r['agent']} | {r['human']} | {r['over']} | {r['under']} |" for b, r in t.items()]
        lines += ["", "### Changed or commented utterances", ""]
        for diff, final in items:
            for it in diff["items"]:
                rec = final.get(it["utt_id"], {})
                fmt = lambda ls: ", ".join(ls) or "None"
                lines.append(f"- **{it['utt_id']}** (session {diff['session_id']}, reviewer {diff['reviewer']}): "
                             f"agent {fmt(it['agent_labels'])} → reviewer {fmt(it['human_labels'])}"
                             + (" (agent failed)" if it["agent_failed"] else ""))
                if it.get("comment"):
                    lines.append(f"    - Reviewer comment: {it['comment']}")
                if rec.get("agent_note"):
                    lines.append(f"    - Agent disagrees: {rec['agent_note']}")
        lines.append("")
    return "\n".join(lines)
