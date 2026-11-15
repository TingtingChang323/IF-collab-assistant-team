"""The interface every behavior identifier implements, so the agent tools never depend on the backend."""

from dataclasses import dataclass, field
from typing import Protocol

import pandas as pd


@dataclass
class LabelResult:
    """`record` is None when no valid label was produced; callers must report that, never treat it as None-label."""

    utt_id: str
    record: dict | None
    attempts: int = 0
    errors: list[str] = field(default_factory=list)
    seconds: float = 0.0
    prompt_tokens: int = 0
    output_tokens: int = 0


class Identifier(Protocol):
    name: str  # recorded as the annotator of its labels
    versions: dict[str, str]  # what produced the labels (model, codebook, few-shot, prompt), saved with the session

    def label(self, utt: pd.DataFrame, target_id: str, task_context: str) -> LabelResult:
        """Label one target utterance using only the utterances before it."""
