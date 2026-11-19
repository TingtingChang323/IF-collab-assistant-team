"""Read the codebook: its version, rule ids, rule texts, and behavior sections."""

import re

from ifcollab import config

RULE_ID = r"R\d+|[A-Z]\d+-[CN]\d+"  # R1..R16, and B1-C1 / B1-N1 style behavior rules


def text() -> str:
    return config.CODEBOOK.read_text()


def version(source: str | None = None) -> str:
    """`source`: codebook text to read instead of the file (e.g. an updated version before it is written)."""
    return re.search(r"\((v[\d.]+)\)", (source or text()).splitlines()[0]).group(1)


def rule_ids(source: str | None = None) -> set[str]:
    return set(re.findall(rf"\*\*({RULE_ID})\.\*\*", source or text()))


def rule_texts(source: str | None = None) -> dict[str, str]:
    return dict(re.findall(rf"\*\*({RULE_ID})\.\*\*\s*(.+)", source or text()))


def behavior_sections() -> list[str]:
    """Behavior ids that have a section ("### B1. ...") in Section 3."""
    return re.findall(r"^### ([A-Z]\d+)\. ", text(), flags=re.M)
