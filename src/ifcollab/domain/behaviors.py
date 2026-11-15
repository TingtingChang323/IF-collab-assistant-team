"""The behavior classes, read from behaviors.json (the only place they are defined)."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from ifcollab import config


@dataclass(frozen=True)
class Behavior:
    id: str
    name: str
    color: str
    color_dark: str
    needs_responds_to: bool = False
    definition: str = ""  # one plain-English line for coaches, printed in the report


@cache
def _load(path: Path) -> tuple[Behavior, ...]:
    return tuple(Behavior(**b) for b in json.loads(path.read_text())["behaviors"])


def behaviors() -> tuple[Behavior, ...]:
    return _load(config.BEHAVIORS_FILE)  # read through the module so tests can point it elsewhere


def ids() -> list[str]:
    return [b.id for b in behaviors()]


def names() -> dict[str, str]:
    return {b.id: b.name for b in behaviors()}


def needs_responds_to() -> set[str]:
    return {b.id for b in behaviors() if b.needs_responds_to}
