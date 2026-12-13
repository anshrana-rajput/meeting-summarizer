# Implementation notes: Meeting summarizer (GAI-004)

## Goal
A standalone prototype for a fictional client: read a mock meeting transcript and return **decisions, action-item owners and deadlines**, each backed by a **verbatim transcript excerpt**, with explicit uncertainty and explicit failures. No real company integration; all data is synthetic.

## Pipeline
```
raw text -> check_input -> parse turns -> flag injection -> render prompt (data only in user msg)
         -> provider.complete -> parse JSON + Pydantic -> grounding validator -> MeetingSummary
                         \-> invalid twice / provider down -> rule-based fallback (flagged) or explicit failure
```
| Module | Role |
|---|---|
| `transcript.py` | input checks (empty, binary, too long, no `Speaker: text` lines) and turn parsing |
| `injection.py` | detects instruction-like text; flagged turns are redacted before the model sees them |
| `prompts.py` + `prompts/summarizer_v*.md` | versioned prompts, SHA-256 recorded in every output |
| `providers.py` | `mock` (offline rule-based), `ollama` (local), `groq` (free API); temperature 0, seed 42 |
| `schema.py` | Pydantic output contract (`ModelOutput` for the model, `MeetingSummary` for the app) |
| `validator.py` | grounding checks (below) |
| `pipeline.py` | orchestration, one repair retry, fallback, status |
| `cli.py`, `app.py` | CLI and optional Streamlit form |

## How each mandatory requirement is met
* **Extract decisions, owners, deadlines + cite excerpts:** every decision/action carries 1-3 `evidence` entries (turn id, speaker, timestamp, quote). Speaker and timestamp come from the parsed transcript, not from the model.
* **Small input form or CLI:** both. `python -m meeting_summarizer summarize FILE [--provider ...] [--json]` and `streamlit run app.py`.
* **Versioned prompt:** `prompts/summarizer_v1.md` (baseline) and `v2` (hardened, default). Selected with `--prompt-version`; hash stored in `meta`.
* **Structured output contract:** Pydantic models with `extra="forbid"`; JSON schema is also passed to Ollama for constrained output. Contract version `1.0`.
* **Separate source data from instructions:** instructions live only in the system message file; the transcript goes only inside `<transcript>` in the user message; v2 states that transcript text is data. Suspicious turns are redacted before prompting.
* **Validate output:** JSON parse -> schema -> grounding. Grounding rules: quote must exist in a real, non-flagged turn (else item dropped); owner must be a speaker/name in the transcript (else null); deadline must occur in the item's own quote (else null).
* **Expose uncertainty:** missing owner/deadline always produces an `uncertainties` entry and lowers confidence; status is `ok` / `partial` / `failed`; warnings list every correction the validator made.

## Defence in depth against injection
1. Heuristic detection -> warning `POSSIBLE_PROMPT_INJECTION`.
2. Flagged turn text is replaced by `[REDACTED...]` in the prompt.
3. Prompt v2 declares the transcript untrusted data.
4. The validator rejects evidence found in flagged turns, so even a hijacked model cannot get the injected claim into the output (`test_hijacked_model_cannot_cite_injected_turn`).

## Failure handling
* Malformed/empty/oversized input: `failed` with a specific error code, **no model call**.
* Invalid model JSON: one repair retry, then rule-based fallback marked `used_fallback: true` + warning (or `failed` with `--no-fallback`).
* Provider unreachable/missing key: same path, code `PROVIDER_UNAVAILABLE`.

## Testing
`pytest -q` -> 23 tests: the five required scenarios (2 valid, 1 incomplete, 1 malformed, 1 injection), plus validator, fallback, prompt, schema and CLI tests using fake providers. CI config in `.github/workflows/ci.yml`.

## Honest limitations
* The `mock` provider is a rule-based extractor, not an LLM: it only recognises common English cue phrases ("we decided", "I'll", "X will", "by Friday"). It exists so tests are deterministic and offline.
* Deadlines are kept as spoken ("by Friday"); relative dates are not converted to calendar dates.
* Injection detection is pattern-based and can miss novel phrasing; the grounding validator is the stronger guard but cannot stop a false claim that is genuinely quoted from a real (unflagged) turn.
* Owners are matched to speaker names/first names only; nicknames or pronouns ("she will...") are left null with an uncertainty.
