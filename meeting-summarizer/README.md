# Meeting summarizer (GAI-004)

Extracts **decisions, owners and deadlines** from mock meeting transcripts and cites the exact transcript excerpt for each. Synthetic data only.

## Quick start
```bash
pip install -r requirements.txt
pytest -q                                                    # 23 tests
python -m meeting_summarizer summarize samples/valid_checkout.txt          # offline mock model
python -m meeting_summarizer summarize samples/injection.txt --json
streamlit run app.py                                         # optional input form
```
Real models:
```bash
ollama pull llama3.2:3b && python -m meeting_summarizer summarize samples/valid_vendor.txt --provider ollama
export GROQ_API_KEY=...  && python -m meeting_summarizer summarize samples/valid_vendor.txt --provider groq
```
Options: `--prompt-version v1|v2`, `--model NAME`, `--json`, `--no-fallback`. Exit code 2 when status is `failed`.

## Docs
* `docs/IMPLEMENTATION_NOTES.md` : approach, tools, features, limitations
* `docs/EXPECTED_OUTCOMES.md` : Day 1 examples and five expected outcomes
* `docs/MODEL_SETTINGS_AND_LIMITATIONS.md` : Day 3 settings and prompt log
* `docs/DEMO_SCRIPT.md` : demo recording outline
