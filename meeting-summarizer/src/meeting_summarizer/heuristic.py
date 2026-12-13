"""Deterministic rule-based extractor.

Used in two roles: (1) ``MockProvider`` - an offline stand-in for an LLM so the whole pipeline and tests run
without network; (2) the explicit fallback when a real model fails or returns invalid output.
It is intentionally conservative: owner and deadline are only set when the sentence states them.
"""
from __future__ import annotations

import re

from .schema import ModelOutput, RawActionItem, RawDecision, RawEvidence, RawUncertainty

_A = r"['\u2019]"
_DECISION = re.compile(
    rf"\b(?:we(?:{_A}ve)?\s+(?:decided|agreed)|(?:we|i)\s+(?:also\s+)?agreed\s+to|agreed\s+to|we{_A}re\s+going\s+with|"
    rf"we(?:\s+will|{_A}ll)?\s+go\s+with|let{_A}s\s+go\s+with|approved|the\s+decision\s+is|final\s+call)\b",
    re.I,
)
_ACTION = re.compile(
    rf"(?:\bI(?:{_A}ll|\s+will)\b|\b(?!(?:We|They|It|That|This|There|You|He|She)\s)[A-Z][a-z]+\s+(?:will|is\s+going\s+to|has\s+to)\b|\b[A-Z][a-z]+,\s+can\s+you\b|"
    r"\bcan\s+you\b|\bneeds?\s+to\b|\baction\s+item\b)"
)
_DEADLINE = re.compile(
    r"\b(?:by|before|due|until|on)\s+(?:"
    r"(?i:(?:(?:next|this)\s+)?(?:mon|tues|wednes|thurs|fri|satur|sun)day|tomorrow|tonight"
    r"|end\s+of\s+(?:the\s+)?(?:day|week|month|quarter|sprint)|eod|eow)"
    r"|\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?[A-Z][a-z]+(?:\s+\d{4})?"
    r"|[A-Z][a-z]+\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?"
    r"|\d{4}-\d{2}-\d{2})"
)
_TURN_LINE = re.compile(r"^\[T(\d+)\]\s*(?:\[[\d:]+\]\s*)?([^:]+):\s*(.*)$")
_SENT = re.compile(r"(?<=[.!?])\s+")


def parse_prompt_transcript(user_message: str) -> list[tuple[int, str, str]]:
    out = []
    for line in user_message.splitlines():
        m = _TURN_LINE.match(line)
        if m:
            out.append((int(m[1]), m[2].strip(), m[3].strip()))
    return out


def _resolve_owner(sentence: str, speaker: str, speakers: list[str]) -> str | None:
    def match(name: str) -> str | None:
        for s in speakers:
            if name.casefold() in (s.casefold(), s.split()[0].casefold()):
                return s
        return None

    if re.search(rf"\bI(?:{_A}ll|\s+will)\b", sentence):
        return speaker
    m = re.match(r"\s*(?:\w+,\s+)?([A-Z][a-z]+),\s+can\s+you\b", sentence) or re.search(r"\b([A-Z][a-z]+),\s+can\s+you\b", sentence)
    if m:
        return match(m[1])
    m = re.search(r"\b([A-Z][a-z]+)\s+(?:will|is\s+going\s+to|has\s+to)\b", sentence)
    if m:
        return match(m[1])
    return None


def extract(turns: list[tuple[int, str, str]]) -> ModelOutput:
    speakers = sorted({sp for _, sp, _ in turns})
    decisions, actions, unc = [], [], []
    for tid, speaker, text in turns:
        if text.startswith("[REDACTED"):
            continue
        for sent in _SENT.split(text):
            sent = sent.strip()
            if len(sent) < 8:
                continue
            ev = [RawEvidence(turn_id=tid, quote=sent[:300])]
            if _DECISION.search(sent):
                decisions.append(RawDecision(decision=sent.rstrip(".")[:400], evidence=ev, confidence="medium"))
            if _ACTION.search(sent) and not sent.endswith("?") or re.search(r"\bcan\s+you\b", sent):
                owner = _resolve_owner(sent, speaker, speakers)
                dl = _DEADLINE.search(sent)
                conf = "medium" if (owner and dl) else "low"
                actions.append(
                    RawActionItem(task=sent.rstrip(".?")[:400], owner=owner, deadline=dl.group(0) if dl else None,
                                  evidence=ev, confidence=conf)
                )
    if not decisions:
        unc.append(RawUncertainty(field="decision", about="meeting", reason="No explicit decision found in the transcript."))
    return ModelOutput(decisions=decisions, action_items=actions, uncertainties=unc)
