"""Command line interface:  python -m meeting_summarizer summarize samples/valid_checkout.txt"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .pipeline import summarize
from .prompts import DEFAULT_VERSION, available_versions
from .providers import get_provider
from .schema import MeetingSummary


def render_text(s: MeetingSummary) -> str:
    L = [f"STATUS: {s.status.upper()}"]
    for e in s.errors:
        L.append(f"  ERROR   [{e.code}] {e.message}")
    for w in s.warnings:
        L.append(f"  WARNING [{w.code}] {w.message}")
    if s.decisions:
        L.append("\nDECISIONS")
        for d in s.decisions:
            L.append(f"  {d.id} ({d.confidence}) {d.decision}")
            for e in d.evidence:
                L.append(f"      > T{e.turn_id} {e.speaker}: \"{e.quote}\"")
    if s.action_items:
        L.append("\nACTION ITEMS")
        for a in s.action_items:
            L.append(f"  {a.id} ({a.confidence}) {a.task}")
            L.append(f"      owner: {a.owner or 'UNKNOWN'} | deadline: {a.deadline or 'UNKNOWN'}")
            for e in a.evidence:
                L.append(f"      > T{e.turn_id} {e.speaker}: \"{e.quote}\"")
    if s.uncertainties:
        L.append("\nUNCERTAINTIES")
        for u in s.uncertainties:
            L.append(f"  - {u.item_id or '-'} [{u.field}] {u.reason}")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="meeting_summarizer", description="Extract decisions, owners and deadlines with citations.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("summarize", help="summarize a transcript file (or - for stdin)")
    s.add_argument("file")
    s.add_argument("--provider", default="mock", choices=["mock", "ollama", "groq"])
    s.add_argument("--model", default=None)
    s.add_argument("--prompt-version", default=DEFAULT_VERSION, choices=available_versions())
    s.add_argument("--json", action="store_true", help="print the JSON contract instead of text")
    s.add_argument("--no-fallback", action="store_true", help="fail explicitly instead of using the rule-based fallback")
    a = p.parse_args(argv)

    try:
        raw = sys.stdin.read() if a.file == "-" else Path(a.file).read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        raw = "\x00"  # binary file: reported as MALFORMED_INPUT by the pipeline
    except OSError as e:
        print(f"Cannot read {a.file}: {e}", file=sys.stderr)
        return 2
    result = summarize(raw, get_provider(a.provider, a.model), a.prompt_version, allow_fallback=not a.no_fallback)
    print(result.to_json() if a.json else render_text(result))
    return 2 if result.status == "failed" else 0
