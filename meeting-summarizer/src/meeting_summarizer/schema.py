"""Structured output contract.

Two layers:
* ``ModelOutput``    - what the LLM is asked to return (small, easy to produce, untrusted).
* ``MeetingSummary`` - what the application returns (validated, grounded, with explicit status).

The model never supplies speaker names for evidence, ids, or status: the application derives them.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1.0"
Confidence = Literal["high", "medium", "low"]
UncertaintyField = Literal["owner", "deadline", "decision", "task", "transcript"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ----------------------------------------------------------------------------- model-facing
class RawEvidence(_Strict):
    turn_id: int = Field(ge=1, description="Turn number shown as [T<n>] in the transcript")
    quote: str = Field(min_length=3, max_length=400, description="Verbatim excerpt from that turn")


class RawDecision(_Strict):
    decision: str = Field(min_length=3, max_length=400)
    evidence: list[RawEvidence] = Field(min_length=1, max_length=3)
    confidence: Confidence = "medium"


class RawActionItem(_Strict):
    task: str = Field(min_length=3, max_length=400)
    owner: Optional[str] = Field(default=None, max_length=80)
    deadline: Optional[str] = Field(default=None, max_length=80, description="Phrase exactly as spoken")
    evidence: list[RawEvidence] = Field(min_length=1, max_length=3)
    confidence: Confidence = "medium"


class RawUncertainty(_Strict):
    field: UncertaintyField = "transcript"
    about: str = Field(default="", max_length=200)
    reason: str = Field(min_length=3, max_length=300)


class ModelOutput(_Strict):
    decisions: list[RawDecision] = Field(default_factory=list)
    action_items: list[RawActionItem] = Field(default_factory=list)
    uncertainties: list[RawUncertainty] = Field(default_factory=list)


# ----------------------------------------------------------------------------- app-facing
class Evidence(_Strict):
    turn_id: int
    speaker: str
    timestamp: Optional[str] = None
    quote: str


class Decision(_Strict):
    id: str
    decision: str
    evidence: list[Evidence]
    confidence: Confidence


class ActionItem(_Strict):
    id: str
    task: str
    owner: Optional[str]
    deadline: Optional[str]
    evidence: list[Evidence]
    confidence: Confidence


class Uncertainty(_Strict):
    item_id: Optional[str] = None
    field: UncertaintyField
    reason: str


class Issue(_Strict):
    code: str
    message: str


class Meta(_Strict):
    provider: str
    model: str
    prompt_version: str
    prompt_sha256: str
    temperature: float
    attempts: int
    used_fallback: bool
    transcript_turns: int


class MeetingSummary(_Strict):
    schema_version: str = SCHEMA_VERSION
    status: Literal["ok", "partial", "failed"]
    decisions: list[Decision] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    uncertainties: list[Uncertainty] = Field(default_factory=list)
    warnings: list[Issue] = Field(default_factory=list)
    errors: list[Issue] = Field(default_factory=list)
    meta: Optional[Meta] = None

    def to_json(self, indent: int = 2) -> str:
        return self.model_dump_json(indent=indent)
