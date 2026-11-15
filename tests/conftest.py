from types import SimpleNamespace

import pytest

from ifcollab.agent.session import Session

RAW = [
    {"speaker": "Maya Lin", "text": "Should we flip the A?"},
    {"speaker": "Daniel", "text": "Yes, and the 7 too, because Maya is right about the rule."},
    {"speaker": "Priya", "text": "Why the 7?"},
    {"speaker": "Maya Lin", "text": "SECRET-LATER-TEXT comes last."},
]


def reply(content="", tool_calls=None, prompt_tokens=100):
    return SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=tool_calls, thinking=None),
                           prompt_eval_count=prompt_tokens, eval_count=10)


def tool_call(name, **args):
    return SimpleNamespace(function=SimpleNamespace(name=name, arguments=args))


@pytest.fixture
def session(tmp_path):
    return Session.create([dict(u) for u in RAW], "Card task", True, "test", root=tmp_path)
