"""Pydantic models for label records (codebook Section 5). The label field follows behaviors.json."""

from functools import cache
from typing import Literal

from pydantic import BaseModel, ConfigDict, create_model

from ifcollab.domain import behaviors


@cache
def _label_record_model(label_ids: tuple[str, ...]) -> type[BaseModel]:
    strict = ConfigDict(extra="forbid")
    item = create_model("LabelItem", __config__=strict, label=(Literal[label_ids], ...), rules=(list[str], ...),
                        evidence=(str, ...), responds_to=(str | None, ...))
    return create_model("LabelRecord", __config__=strict, utt_id=(str, ...), labels=(list[item], ...),
                        none_rule=(str | None, ...), rationale=(str, ...))


def label_record_model() -> type[BaseModel]:
    """The model output schema for one utterance, built from the current behavior list."""
    return _label_record_model(tuple(behaviors.ids()))


class ReviewItem(BaseModel):
    """One utterance in a review export. Label ids are checked against behaviors.json in services/review.py."""

    model_config = ConfigDict(extra="forbid")
    utt_id: str
    agent_labels: list[str]
    human_labels: list[str]
    comment: str = ""


class ReviewExport(BaseModel):
    """What the web review page sends on Export."""

    model_config = ConfigDict(extra="forbid")
    session_id: str
    reviewer: str
    exported_at: str
    items: list[ReviewItem]


@cache
def _revision_model(label_ids: tuple[str, ...]) -> type[BaseModel]:
    return create_model("Revision", __base__=_label_record_model(label_ids), agent_note=(str | None, None))


def revision_model() -> type[BaseModel]:
    """The agent's rewrite of one reviewed utterance: a label record plus an optional note when it disagrees."""
    return _revision_model(tuple(behaviors.ids()))
