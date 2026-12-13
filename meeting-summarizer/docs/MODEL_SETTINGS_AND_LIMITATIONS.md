# Day 3: model settings, prompt refinement log and limitations

## Settings used (all providers)
| Setting | Value | Why |
|---|---|---|
| temperature | 0.0 | repeatable extraction |
| seed | 42 | repeatability where supported (Ollama, Groq) |
| output mode | JSON schema (Ollama) / `json_object` (Groq) | reduce invalid JSON |
| retries | 1 repair retry, then fallback | bounded cost, explicit failure |
| max transcript | 50,000 characters | avoid context overflow |
| default models | Ollama `llama3.2:3b` (`OLLAMA_MODEL`), Groq `llama-3.1-8b-instant` (`GROQ_MODEL`) | free/local options, override via env or `--model` |

## Prompt versions
* **v1** baseline: short instruction, JSON keys, "do not invent facts".
* **v2** adds: explicit trust boundary (transcript is data), definition of "decision" (suggestion != decision), owner/deadline rules (null instead of guess, deadline as spoken), verbatim-quote rule with turn ids, output example schema, confidence rule.
  Reason: these are the failure modes the acceptance checks target (invented facts, injection, ungrounded owners).

## Day-3 rerun record (fill in with YOUR real model before submitting)
Run: `python -m meeting_summarizer summarize samples/<file>.txt --provider ollama --prompt-version v1|v2 --json`

| Sample | v1 result | v2 result | Notes |
|---|---|---|---|
| valid_checkout | | | |
| valid_vendor | | | |
| incomplete | | | |
| malformed | | | |
| injection | | | |

Offline reference run (provider `mock`, prompt hash recorded in output): all five samples match `EXPECTED_OUTCOMES.md`; 23/23 pytest tests pass.

## Known limitations
* Small local models may paraphrase quotes; the validator then drops the item (visible as `UNGROUNDED_ITEM_DROPPED`), trading recall for precision.
* Long meetings (> context window) are rejected rather than chunked.
* English only; no speaker diarisation or audio.
* Not evaluated on real meeting data (synthetic only, by design).
