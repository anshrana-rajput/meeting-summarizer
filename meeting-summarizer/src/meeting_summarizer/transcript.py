"""Transcript parsing and input checks. Source data is handled here, never mixed with instructions."""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Optional

MAX_CHARS = 50_000

# "[00:15] Priya Nair: text"  or  "Priya Nair: text"
TURN_RE = re.compile(
    r"^\s*(?:\[(?P<ts>\d{1,2}:\d{2}(?::\d{2})?)\]\s*)?"
    r"(?P<speaker>[A-Za-z][A-Za-z .'\-]{0,39}):\s*(?P<text>\S.*)$"
)
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class InputError(Exception):
    """Raised when the transcript cannot be processed. ``code`` is machine readable."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Turn:
    id: int
    speaker: str
    text: str
    timestamp: Optional[str] = None
    flagged: bool = False  # suspected prompt injection

    def with_flag(self) -> "Turn":
        return replace(self, flagged=True)


def check_input(raw: object) -> str:
    """Return the cleaned transcript text or raise ``InputError``."""
    if not isinstance(raw, str):
        raise InputError("MALFORMED_INPUT", "Transcript must be text.")
    if not raw.strip():
        raise InputError("EMPTY_INPUT", "Transcript is empty.")
    if len(raw) > MAX_CHARS:
        raise InputError("INPUT_TOO_LONG", f"Transcript exceeds {MAX_CHARS} characters.")
    if _CONTROL.search(raw):
        raise InputError("MALFORMED_INPUT", "Transcript contains binary/control characters.")
    return raw.replace("\r\n", "\n").replace("\r", "\n")


def parse_transcript(text: str) -> list[Turn]:
    turns: list[Turn] = []
    for line in text.split("\n"):
        if not line.strip():
            continue
        m = TURN_RE.match(line)
        if m:
            turns.append(
                Turn(
                    id=len(turns) + 1,
                    speaker=m["speaker"].strip(),
                    text=m["text"].strip(),
                    timestamp=m["ts"],
                )
            )
        elif turns:  # continuation of the previous speaker's turn
            prev = turns[-1]
            turns[-1] = replace(prev, text=f"{prev.text} {line.strip()}")
    if not turns:
        raise InputError(
            "MALFORMED_TRANSCRIPT",
            "No 'Speaker: text' lines found. Expected e.g. '[00:15] Priya Nair: We decided to ...'.",
        )
    return turns


def normalize(s: str) -> str:
    """Whitespace/quote/case-insensitive form used only for matching quotes to turns."""
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", s).strip().casefold()
