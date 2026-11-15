"""The agent loop: send messages to the model, run the tools it calls.

Run 1 ends when the labels wait for human review; Run 2 (after the export) ends when the report is saved.
Each run starts a fresh conversation, so Run 2 does not carry Run 1's messages in its context.
"""

import json
import logging
from typing import Callable

import ollama

from ifcollab.agent.session import STEPS, Session
from ifcollab.agent.tools import ToolBox
from ifcollab.config import MAX_TURNS, MODEL, OPTIONS, SKILL_DIR, THINK


log = logging.getLogger("ifcollab.agent")
LOG_ARGS_CHARS = 200  # INFO shows a compact prefix of tool arguments and results; DEBUG shows them whole


class AgentFailed(Exception):
    """The agent stopped before reaching the end of its run."""


def _compact(value, limit: int | None) -> str:
    text = json.dumps(value, ensure_ascii=False)
    return text if limit is None or len(text) <= limit else text[:limit] + "…"


def log_event(session_id: str, event: dict) -> None:
    """One terminal line per agent event, for engineers; the web page shows only coach-facing status."""
    kind = event["type"]
    limit = None if log.isEnabledFor(logging.DEBUG) else LOG_ARGS_CHARS
    if kind == "run_start":
        log.info("session %s %s started", session_id, event["run"])
    elif kind == "tool_call":
        log.info("session %s turn %s tool_call %s %s", session_id, event["turn"], event["tool"], _compact(event["args"], limit))
    elif kind == "tool_result":
        if event["ok"]:
            log.info("session %s turn %s tool_result %s ok step=%s %s", session_id, event["turn"], event["tool"], event["step"],
                     _compact(event["result"], limit))
        else:
            log.warning("session %s turn %s tool_result %s refused at step %s: %s", session_id, event["turn"], event["tool"],
                        event["step"], event["result"].get("error"))
    elif kind == "nudge":
        log.warning("session %s turn %s agent stopped early; told to call %s. It said: %r", session_id, event["turn"], event["next_tool"],
                    event.get("content", ""))
    elif kind == "bad_tool_call":
        log.warning("session %s turn %s model sent a tool call that is not valid JSON; told to resend: %s", session_id, event["turn"], event["error"])
    elif kind == "progress":
        log.info("session %s labeled %s/%s (%.1fs) %s", session_id, event["done"], event["total"], event.get("seconds") or 0, event["utt_id"])
    else:
        log.info("session %s %s %s", session_id, kind, _compact({k: v for k, v in event.items() if k != "type"}, limit))


RUNS = {  # goal step, first user message
    "run1": ("AWAITING_REVIEW", "Run the first part of the analysis for the session attached to your tools: label the transcript, "
                                "then hand it to the human reviewer. Start with get_session_status."),
    "run2": ("REPORTED", "The human reviewer has exported their review. Revise the reviewed utterances, compute the metrics, "
                         "and submit the coach report. Start with get_session_status."),
}


def current_run(session: Session) -> str | None:
    """Which run the session needs next, or None when it is waiting for the human or finished."""
    if STEPS.index(session.step) < STEPS.index("AWAITING_REVIEW"):
        return "run1"
    if session.at_least("REVIEWED") and session.step != "REPORTED":
        return "run2"
    return None


def system_prompt() -> str:
    return (SKILL_DIR / "SKILL.md").read_text() + "\n\n# Coach report writing guide\n\n" + (SKILL_DIR / "templates" / "coach_report.md").read_text()


def run_agent(session: Session, emit: Callable[[dict], None] = lambda e: None, chat=None, max_turns: int = MAX_TURNS,
              identifier=None) -> str:
    """Run or resume the session's next run until its goal step. Returns the run name. Raises AgentFailed otherwise."""
    run = current_run(session)
    if run is None:
        raise AgentFailed(f"Nothing to run at step {session.step}.")
    goal, task = RUNS[run]
    outer = emit

    def emit(event: dict) -> None:  # every event is also kept in the session's events.jsonl and logged to the terminal
        session.store.append_event(event)
        log_event(session.id, event)
        outer(event)

    box = ToolBox(session, emit, chat=chat, identifier=identifier)
    by_name = {t.__name__: t for t in box.tools}
    llm = chat or ollama.chat
    messages = [{"role": "system", "content": system_prompt()}, {"role": "user", "content": task}]
    emit({"type": "run_start", "run": run})

    for turn in range(1, max_turns + 1):
        if session.at_least(goal):
            return run
        try:
            resp = llm(model=MODEL, messages=messages, tools=box.tools, think=THINK, options=OPTIONS)
        except ollama.ResponseError as e:  # the model wrote a tool call Ollama could not parse (seen with long report JSON)
            if "error parsing tool call" not in str(e):
                raise
            messages.append({"role": "user", "content": "Your last tool call was not valid JSON and was dropped. "
                                                        f"Call {session.next_tool} again with valid JSON: every list closed with ], every object with }}."})
            emit({"type": "bad_tool_call", "turn": turn, "error": str(e)[:300]})
            continue
        if (resp.prompt_eval_count or 0) >= OPTIONS["num_ctx"] - 256:
            raise AgentFailed(f"The conversation filled the model's context window at turn {turn}.")
        messages.append(resp.message)
        calls = resp.message.tool_calls or []
        if not calls:
            messages.append({"role": "user", "content": f"This run is not finished yet. Call the {session.next_tool} tool now."})
            emit({"type": "nudge", "turn": turn, "next_tool": session.next_tool, "content": (resp.message.content or "")[:300]})
            continue
        for call in calls:
            name, args = call.function.name, dict(call.function.arguments or {})
            emit({"type": "tool_call", "turn": turn, "tool": name, "args": args})
            if name not in by_name:
                output = json.dumps({"ok": False, "error": f"Unknown tool {name}.", "next_step": session.next_tool})
            else:
                try:
                    output = by_name[name](**args)
                except TypeError as e:  # the model passed wrong arguments
                    output = json.dumps({"ok": False, "error": f"Wrong arguments: {e}", "next_step": session.next_tool})
            parsed = json.loads(output)
            emit({"type": "tool_result", "turn": turn, "tool": name, "ok": parsed["ok"], "step": session.step, "result": parsed})
            messages.append({"role": "tool", "tool_name": name, "content": output})

    if not session.at_least(goal):
        raise AgentFailed(f"The agent used all {max_turns} turns and stopped at step {session.step}.")
    return run
