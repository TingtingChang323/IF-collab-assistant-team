"""Read the codebook: its version, rule ids, rule texts, and behavior sections."""

import re

from ifcollab import config

RULE_ID = r"R\d+|[A-Z]\d+-[CN]\d+"  # R1..R16, and B1-C1 / B1-N1 style behavior rules


def text() -> str:
    return config.CODEBOOK.read_text()


def version() -> str:
    return re.search(r"\((v[\d.]+)\)", text().splitlines()[0]).group(1)


def rule_ids() -> set[str]:
    return set(re.findall(rf"\*\*({RULE_ID})\.\*\*", text()))


def rule_texts() -> dict[str, str]:
    return dict(re.findall(rf"\*\*({RULE_ID})\.\*\*\s*(.+)", text()))


def behavior_sections() -> list[str]:
    """Behavior ids that have a section ("### B1. ...") in Section 3."""
    return re.findall(r"^### ([A-Z]\d+)\. ", text(), flags=re.M)
