"""Grounding validation: turns untrusted ``ModelOutput`` into a trustworthy ``MeetingSummary`` body.

Rules (each failure is reported, never silent):
* every evidence quote must appear verbatim (normalised) in a real, non-flagged turn, else the item is dropped;
* speaker/timestamp come from the transcript, not from the model;
* owner must be a speaker or a name spoken in the transcript, else owner = null;
* deadline must appear inside one of the item's quotes, else deadline = null;
* missing owner/deadline always yields an explicit uncertainty.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .schema import (ActionItem, Decision, Evidence, Issue, ModelOutput, RawEvidence, Uncertainty)
from .transcript import Turn, normalize


@dataclass
class Validated:
    decisions: list[Decision] = field(default_factory=list)
    action_items: list[ActionItem] = field(default_factory=list)
    uncertainties: list[Uncertainty] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)


def _ground(ev: RawEvidence, turns: list[Turn]) -> Evidence | None:
    q = normalize(ev.quote)
    by_id = {t.id: t for t in turns}
    order = ([by_id[ev.turn_id]] if ev.turn_id in by_id else []) + [t for t in turns if t.id != ev.turn_id]
    for t in order:  # claimed turn first, then relocate if the model cited the wrong number
        if q in normalize(t.text):
            if t.flagged:
                return None
            return Evidence(turn_id=t.id, speaker=t.speaker, timestamp=t.timestamp, quote=ev.quote.strip())
    return None


def _known_name(owner: str, turns: list[Turn]) -> str | None:
    o = normalize(owner)
    for t in turns:
        if t.flagged:
            continue
        s = normalize(t.speaker)
        if o == s or o == s.split()[0]:
            return t.speaker
    for t in turns:  # named in speech, e.g. "Dan will review"
        if not t.flagged and f" {o} " in f" {normalize(t.text)} ".replace(",", " ").replace(".", " "):
            return owner.strip()
    return None


def validate(out: ModelOutput, turns: list[Turn]) -> Validated:
    v = Validated()
    for i, d in enumerate(out.decisions, 1):
        ev = [e for e in (_ground(x, turns) for x in d.evidence) if e]
        if not ev:
            v.warnings.append(Issue(code="UNGROUNDED_ITEM_DROPPED", message=f"Decision dropped, quote not found in transcript: {d.decision[:80]!r}"))
            continue
        v.decisions.append(Decision(id=f"D{len(v.decisions)+1}", decision=d.decision.strip(), evidence=ev, confidence=d.confidence))

    for a in out.action_items:
        ev = [e for e in (_ground(x, turns) for x in a.evidence) if e]
        if not ev:
            v.warnings.append(Issue(code="UNGROUNDED_ITEM_DROPPED", message=f"Action item dropped, quote not found in transcript: {a.task[:80]!r}"))
            continue
        item_id = f"A{len(v.action_items)+1}"
        owner, deadline, conf = a.owner, a.deadline, a.confidence
        if owner:
            resolved = _known_name(owner, turns)
            if not resolved:
                v.warnings.append(Issue(code="OWNER_NOT_IN_TRANSCRIPT", message=f"{item_id}: owner {owner!r} never appears in transcript; set to null."))
            owner = resolved
        if deadline and not any(normalize(deadline) in normalize(e.quote) for e in ev):
            v.warnings.append(Issue(code="DEADLINE_NOT_IN_EXCERPT", message=f"{item_id}: deadline {deadline!r} not in cited excerpt; set to null."))
            deadline = None
        if not owner:
            v.uncertainties.append(Uncertainty(item_id=item_id, field="owner", reason="No clear owner stated in the cited excerpt."))
            conf = "low"
        if not deadline:
            v.uncertainties.append(Uncertainty(item_id=item_id, field="deadline", reason="No deadline stated in the cited excerpt."))
            conf = "low" if conf == "high" else conf
        v.action_items.append(ActionItem(id=item_id, task=a.task.strip(), owner=owner, deadline=deadline, evidence=ev, confidence=conf))

    seen = {(u.item_id, u.field, u.reason) for u in v.uncertainties}
    for u in out.uncertainties:
        key = (None, u.field, u.reason)
        if key not in seen:
            v.uncertainties.append(Uncertainty(item_id=None, field=u.field, reason=(f"{u.about}: " if u.about else "") + u.reason))
    return v
