import streamlit as st

from siteguard.assistant import engine, guardrails
from siteguard.assistant.models import ChatTurn
from siteguard.ui.components import bootstrap, note, render_header
from siteguard.ui.formatters import badge

repo = bootstrap("Resilio Assistant", "💬")
render_header(compact=True, page="assistant")
st.header("Resilio Assistant")
from siteguard.llm import narrator as _narrator  # noqa: E402

_model = _narrator.active_model(repo)
if _model:
    note(f"Grounded answers only. Resilio first assembles the facts from this session's incidents, decisions, evidence "
         f"and audit trail, with sources. {_model} on Amazon Bedrock then phrases them conversationally. Every figure "
         "and identifier it writes is checked against those facts, and anything that fails falls back to the plain "
         "answer. Safety replies are never rewritten. The assistant cannot approve, dispatch or escalate, and never "
         "confirms theft.")
else:
    note("Grounded answers only. Every reply is built from this session's incidents, decisions, evidence and audit "
         "trail, or from documented product rules, and lists its sources. AI narration is off, so answers use the "
         "rule-based templates. The assistant cannot approve, dispatch or escalate, and never confirms theft.")


def ask(question: str) -> None:
    reply = engine.answer(repo, question)
    repo.chat.append(ChatTurn(role="user", text=guardrails.redact(question)))
    repo.chat.append(ChatTurn(role="assistant", text=reply.text, reply=reply))


st.caption("Suggested questions")
cols = st.columns(4)
for idx, question in enumerate(engine.SUGGESTIONS):
    if cols[idx % 4].button(question, key=f"assistant_suggest_{idx}"):
        ask(question)
        st.rerun()

if not repo.chat:
    st.info("Ask a question below, or press a suggestion. If no scenario has run yet, try 'Run the shift triage' first.")
for turn_idx, turn in enumerate(repo.chat):
    with st.chat_message(turn.role, avatar="🧑‍💼" if turn.role == "user" else "🛰️"):
        st.markdown(turn.text)
        r = turn.reply
        if r is None:
            continue
        tags = [badge("Grounded" if r.grounded else "No grounded answer", "teal" if r.grounded else "grey")]
        if r.ai_model:
            tags.append(badge(f"AI-phrased · {r.ai_model}", "blue"))
            tags.append(badge(f"{r.verified_figures} figure(s) verified", "teal"))
        if r.guardrail:
            tags.append(badge(f"Guardrail: {r.guardrail}", "amber"))
        if r.action_taken:
            tags.append(badge(f"Tool run: {r.action_taken}", "blue"))
        st.markdown(" ".join(tags), unsafe_allow_html=True)
        if r.citations:
            with st.expander(f"Sources ({len(r.citations)})", expanded=False):
                for c in r.citations:
                    st.markdown(f"- `{c.source}`" + (f": {c.detail}" if c.detail else ""))
        if r.source_facts:
            with st.expander("Grounded facts the AI was given", expanded=False):
                st.text(r.source_facts)

prompt = st.chat_input("Ask about an incident, evidence, confidence, next steps, APIs or data", key="assistant_input")
if prompt:
    ask(prompt)
    st.rerun()

if repo.chat and st.button("Clear conversation", key="assistant_clear"):
    repo.chat = []
    st.rerun()
