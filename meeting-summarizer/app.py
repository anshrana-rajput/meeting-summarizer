"""Optional input form:  streamlit run app.py"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from meeting_summarizer import summarize  # noqa: E402
from meeting_summarizer.prompts import available_versions, DEFAULT_VERSION  # noqa: E402
from meeting_summarizer.providers import get_provider  # noqa: E402

SAMPLES = {p.stem: p.read_text(encoding="utf-8") for p in sorted((Path(__file__).parent / "samples").glob("*.txt"))}

st.set_page_config(page_title="Meeting summarizer", layout="wide")
st.title("Meeting summarizer (GAI-004 prototype)")
st.caption("Synthetic transcripts only. Every item is cited to a verbatim transcript excerpt.")

with st.sidebar:
    provider = st.selectbox("Provider", ["mock", "ollama", "groq"])
    model = st.text_input("Model override (optional)")
    version = st.selectbox("Prompt version", available_versions(), index=available_versions().index(DEFAULT_VERSION))
    fallback = st.checkbox("Allow rule-based fallback", value=True)
    sample = st.selectbox("Load sample", ["(none)"] + list(SAMPLES))

text = st.text_area("Transcript  ([00:15] Name: text)", value=SAMPLES.get(sample, ""), height=260)
if st.button("Summarize", type="primary"):
    r = summarize(text, get_provider(provider, model or None), version, allow_fallback=fallback)
    {"ok": st.success, "partial": st.warning, "failed": st.error}[r.status](f"Status: {r.status.upper()}")
    for e in r.errors:
        st.error(f"{e.code}: {e.message}")
    for w in r.warnings:
        st.warning(f"{w.code}: {w.message}")
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Decisions")
        for d in r.decisions:
            st.markdown(f"**{d.id}** ({d.confidence}) {d.decision}")
            for e in d.evidence:
                st.caption(f"T{e.turn_id} {e.speaker}: “{e.quote}”")
    with c2:
        st.subheader("Action items")
        for a in r.action_items:
            st.markdown(f"**{a.id}** ({a.confidence}) {a.task}  \nOwner: `{a.owner or 'UNKNOWN'}` · Deadline: `{a.deadline or 'UNKNOWN'}`")
            for e in a.evidence:
                st.caption(f"T{e.turn_id} {e.speaker}: “{e.quote}”")
    if r.uncertainties:
        st.subheader("Uncertainties")
        st.table([u.model_dump() for u in r.uncertainties])
    with st.expander("Raw JSON output"):
        st.json(r.model_dump())
