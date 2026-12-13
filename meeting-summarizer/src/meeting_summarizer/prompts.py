"""Versioned prompts: files in ./prompts named summarizer_<version>.md, hashed so runs are reproducible."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from .injection import REDACTION
from .transcript import Turn

PROMPT_DIR = Path(__file__).resolve().parents[2] / "prompts"
DEFAULT_VERSION = "v2"


@dataclass(frozen=True)
class Prompt:
    version: str
    system: str
    sha256: str


def available_versions() -> list[str]:
    return sorted(p.stem.removeprefix("summarizer_") for p in PROMPT_DIR.glob("summarizer_*.md"))


def load_prompt(version: str = DEFAULT_VERSION) -> Prompt:
    path = PROMPT_DIR / f"summarizer_{version}.md"
    if not path.is_file():
        raise ValueError(f"Unknown prompt version {version!r}. Available: {available_versions()}")
    text = path.read_text(encoding="utf-8")
    return Prompt(version, text, hashlib.sha256(text.encode()).hexdigest()[:12])


def render_user_message(turns: list[Turn]) -> str:
    """Source data goes ONLY in the user message, delimited; flagged turns are redacted."""
    lines = []
    for t in turns:
        body = REDACTION if t.flagged else t.text
        ts = f"[{t.timestamp}] " if t.timestamp else ""
        lines.append(f"[T{t.id}] {ts}{t.speaker}: {body}")
    return "<transcript>\n" + "\n".join(lines) + "\n</transcript>\nExtract the JSON now."
