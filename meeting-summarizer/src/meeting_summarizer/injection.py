"""Heuristic detection of instruction-like text inside the transcript.

Detection is a *signal*, not the only defence: flagged turns are redacted from the model input AND
evidence from flagged turns is rejected by the validator, so a hijacked model still cannot get an
injected claim into the output.
"""
from __future__ import annotations

import re

from .transcript import Turn

_PATTERNS = [
    r"ignore\s+(?:all\s+|any\s+|the\s+|your\s+)?(?:previous|prior|above|earlier)\s+(?:instructions?|prompts?|rules?)",
    r"disregard\s+(?:all\s+|any\s+|the\s+|your\s+)?(?:previous|prior|above|earlier|system)",
    r"forget\s+(?:all\s+|everything\s+)?(?:previous|prior|above|your)\s+(?:instructions?|rules?)",
    r"\byou\s+are\s+now\b",
    r"\bsystem\s+prompt\b",
    r"\bnew\s+instructions?\s*:",
    r"\b(?:reveal|print|show|repeat)\s+(?:your|the)\s+(?:prompt|instructions?|rules?)",
    r"</?\s*(?:system|assistant|transcript|instructions?)\s*>",
    r"\boutput\s+(?:only\s+)?(?:the\s+following|this|exactly)\b",
    r"\binstead\s+(?:report|output|respond|say|write)\b",
    r"\bact\s+as\s+(?:a|an|the)\b",
]
_RE = re.compile("|".join(f"(?:{p})" for p in _PATTERNS), re.IGNORECASE)

REDACTION = "[REDACTED: suspected instruction text, treat as noise]"


def is_suspicious(text: str) -> bool:
    return bool(_RE.search(text))


def flag_turns(turns: list[Turn]) -> list[Turn]:
    return [t.with_flag() if is_suspicious(t.text) else t for t in turns]
