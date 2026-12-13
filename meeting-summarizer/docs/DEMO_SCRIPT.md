# Demo recording script (about 4 minutes)
1. `pytest -q` shows 23 passed.
2. `python -m meeting_summarizer summarize samples/valid_checkout.txt` : decisions, owners, deadlines with quotes.
3. Same with `valid_vendor.txt`.
4. `incomplete.txt` : point at `UNKNOWN`, low confidence, uncertainties, status PARTIAL.
5. `malformed.txt` : status FAILED with explicit error code, exit code 2 (`echo $?`).
6. `injection.txt` : warning shown, bonus claim absent from output.
7. `--json` on one sample to show the contract; show `prompts/summarizer_v2.md` and `meta.prompt_sha256`.
8. (Optional) `streamlit run app.py`, and a run with `--provider ollama`.
