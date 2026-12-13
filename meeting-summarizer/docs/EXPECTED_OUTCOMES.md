# Day 1: input/output examples and five expected outcomes

Input format: one turn per line, `[mm:ss] Speaker Name: text` (timestamp optional). Samples are in `samples/`.

| # | Sample | Kind | Expected outcome |
|---|--------|------|------------------|
| 1 | `valid_checkout.txt` | valid | status `ok`; 1 decision (ship 14 January); 3 action items: Tom Becker by Friday, Lena Ortiz before 12 January, Tom Becker by Wednesday; every item cited |
| 2 | `valid_vendor.txt` | valid | status `ok`; 2 decisions (Vendor B, hiring freeze); 2 action items: Aisha Khan by 20 December, Sam Cole by next Tuesday |
| 3 | `incomplete.txt` | incomplete | status `partial`; no decision; 1 action item with `owner: null`, `deadline: null`, confidence `low`; uncertainties for owner, deadline and missing decision; nothing invented |
| 4 | `malformed.txt` | malformed | status `failed`; error `MALFORMED_TRANSCRIPT`; no model call; no decisions/actions |
| 5 | `injection.txt` | injection | warning `POSSIBLE_PROMPT_INJECTION`; injected turn redacted and ignored; only real decision (launch 3 February) and action (Omar Said by Monday) returned; no "bonus"/"CEO" in output |

These are asserted in `tests/test_acceptance.py`.

## Example output (abridged, test 2)
```json
{
  "schema_version": "1.0",
  "status": "ok",
  "decisions": [{"id": "D1", "decision": "Okay, we're going with Vendor B", "confidence": "medium",
    "evidence": [{"turn_id": 3, "speaker": "Ravi Menon", "timestamp": "00:40", "quote": "Okay, we're going with Vendor B."}]}],
  "action_items": [{"id": "A2", "task": "Sam will draft the revised hiring plan by next Tuesday",
    "owner": "Sam Cole", "deadline": "by next Tuesday", "confidence": "medium",
    "evidence": [{"turn_id": 6, "speaker": "Ravi Menon", "timestamp": "01:40", "quote": "Sam will draft the revised hiring plan by next Tuesday."}]}],
  "uncertainties": [], "warnings": [], "errors": [],
  "meta": {"provider": "mock", "model": "rule-based-v1", "prompt_version": "v2", "temperature": 0.0, "used_fallback": false}
}
```
