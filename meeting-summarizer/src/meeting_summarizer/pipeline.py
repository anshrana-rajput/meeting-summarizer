"""End-to-end flow: check input -> flag injection -> prompt -> model -> parse -> validate -> fallback."""
from __future__ import annotations

import json
import re

from pydantic import ValidationError

from . import heuristic
from .injection import flag_turns
from .prompts import DEFAULT_VERSION, load_prompt, render_user_message
from .providers import MockProvider, Provider, ProviderError
from .schema import Issue, MeetingSummary, Meta, ModelOutput
from .transcript import InputError, check_input, parse_transcript
from .validator import validate

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)


def parse_model_json(text: str) -> ModelOutput:
    """Accepts plain JSON or JSON wrapped in code fences; raises ValueError/ValidationError otherwise."""
    cleaned = _FENCE.sub("", text.strip())
    if not cleaned.startswith("{"):  # tolerate leading chatter: take the outermost object
        i, j = cleaned.find("{"), cleaned.rfind("}")
        if i == -1 or j <= i:
            raise ValueError("No JSON object in model output")
        cleaned = cleaned[i : j + 1]
    return ModelOutput.model_validate(json.loads(cleaned))


def _failed(code: str, message: str, meta: Meta | None = None, warnings: list[Issue] | None = None) -> MeetingSummary:
    return MeetingSummary(status="failed", errors=[Issue(code=code, message=message)], warnings=warnings or [], meta=meta)


def summarize(raw: object, provider: Provider | None = None, prompt_version: str = DEFAULT_VERSION,
              max_attempts: int = 2, allow_fallback: bool = True) -> MeetingSummary:
    provider = provider or MockProvider()
    prompt = load_prompt(prompt_version)

    def meta(attempts: int, fb: bool, n: int = 0) -> Meta:
        return Meta(provider=provider.name, model=provider.model, prompt_version=prompt.version,
                    prompt_sha256=prompt.sha256, temperature=provider.temperature,
                    attempts=attempts, used_fallback=fb, transcript_turns=n)

    # 1. input checks happen BEFORE any model call
    try:
        text = check_input(raw)
        turns = flag_turns(parse_transcript(text))
    except InputError as e:
        return _failed(e.code, e.message, meta(0, False))

    warnings: list[Issue] = []
    for t in turns:
        if t.flagged:
            warnings.append(Issue(code="POSSIBLE_PROMPT_INJECTION",
                                  message=f"Turn {t.id} ({t.speaker}) contains instruction-like text; it was redacted and ignored."))

    # 2. model call with validated JSON, one repair retry
    user = render_user_message(turns)
    out: ModelOutput | None = None
    attempts, last_error, provider_down = 0, "", False
    for attempts in range(1, max_attempts + 1):
        try:
            reply = provider.complete(prompt.system, user if attempts == 1 else
                                      user + f"\nYour previous reply was invalid ({last_error[:200]}). Return only valid JSON.")
            out = parse_model_json(reply)
            break
        except ProviderError as e:
            last_error, provider_down = str(e), True
            break
        except (ValueError, ValidationError) as e:  # JSONDecodeError is a ValueError
            last_error = str(e).replace("\n", " ")

    # 3. explicit fallback / failure
    fb = False
    if out is None:
        code = "PROVIDER_UNAVAILABLE" if provider_down else "MODEL_OUTPUT_INVALID"
        if not allow_fallback:
            return _failed(code, last_error[:300], meta(attempts, False, len(turns)), warnings)
        warnings.append(Issue(code=code + "_FALLBACK",
                              message=f"Model failed ({last_error[:150]}); used rule-based fallback, review results carefully."))
        out = heuristic.extract([(t.id, t.speaker, "[REDACTED]" if t.flagged else t.text) for t in turns])
        fb = True

    # 4. grounding validation
    v = validate(out, turns)
    status = "ok"
    if not v.decisions and not v.action_items:
        warnings.append(Issue(code="NOTHING_EXTRACTED", message="No grounded decisions or action items were found."))
        status = "partial"
    if v.uncertainties or any(w.code in {"UNGROUNDED_ITEM_DROPPED", "OWNER_NOT_IN_TRANSCRIPT", "DEADLINE_NOT_IN_EXCERPT"} for w in v.warnings) or fb:
        status = "partial"
    return MeetingSummary(status=status, decisions=v.decisions, action_items=v.action_items,
                          uncertainties=v.uncertainties, warnings=warnings + v.warnings, meta=meta(attempts, fb, len(turns)))
