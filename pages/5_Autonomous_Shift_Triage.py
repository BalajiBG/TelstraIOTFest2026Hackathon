import time

import pandas as pd
import streamlit as st

from siteguard import SIMULATED_NOTICE
from siteguard.agent import triage
from siteguard.llm import narrator
from siteguard.llm.facts import triage_facts
from siteguard.ui.components import PAGE_INCIDENTS, bootstrap, go_to, note, render_header, render_narration, show_frame
from siteguard.ui.formatters import badge, esc, fmt_time

PHASE_KIND = {"PERCEIVE": "blue", "CORRELATE": "teal", "PLAN": "charcoal", "ACT": "blue", "VERIFY": "amber", "REPORT": "teal"}

repo = bootstrap("Auto-Investigate Alerts", "🤖")
render_header(compact=True, page="triage")
st.header("Auto-Investigate Alerts")
st.markdown(f"**Agent goal:** {triage.GOAL}")
st.caption("One click investigates every alert in the inbox: the agent groups duplicate alerts into incidents, "
           "ranks them, investigates each one and checks its own decisions against the safety rules. The agent itself "
           "is rule-based; it decides with fixed rules, not AI. Amazon Nova AI is used only to write the optional "
           "handover note. Nothing is approved automatically.")

run = repo.triage
b1, b2, b3, b4, b5 = st.columns(5)
clicked = None
for col, name, disabled in (
        (b1, "Start auto-investigation", run is not None),
        (b2, "Next step", run is None or run.complete),
        (b3, "Run to completion", run is None or run.complete),
        (b4, "Pause", run is None or not run.auto),
        (b5, "Reset triage", run is None)):
    if col.button(name, key=f"triage_btn_{name.split()[0].lower()}", disabled=disabled):
        clicked = name
if clicked:
    if clicked == "Start auto-investigation":
        triage.start(repo, auto=True)
    elif clicked == "Next step":
        repo.triage.auto = False
        triage.advance(repo)
    elif clicked == "Run to completion":
        triage.run_all(repo)
    elif clicked == "Pause":
        repo.triage.auto = False
    elif clicked == "Reset triage":
        triage.reset(repo)
    st.rerun()

if run is None:
    st.info("Press Start auto-investigation. The agent will read 11 synthetic alerts from three sites. "
            "Starting replays the scenarios it investigates.")
    st.stop()

note("Existing runs of the investigated scenarios are replaced by the triage results. " + SIMULATED_NOTICE)
done = len(run.steps)
st.progress(min(1.0, done / max(1, done + len(run.agenda))), text=f"{done} steps done, {len(run.agenda)} remaining")

left, right = st.columns([3, 2])
with left:
    st.subheader("Agent reasoning trace")
    if not run.steps:
        st.caption("No steps yet.")
    for s in reversed(run.steps):
        st.markdown(f"{badge(s.phase.value, PHASE_KIND[s.phase.value])} <b>{esc(s.title)}</b> "
                    f"<span style='opacity:.7'>{fmt_time(s.sim_time)}</span><br>{esc(s.detail)}", unsafe_allow_html=True)
with right:
    st.subheader("Synthetic alert inbox")
    show_frame(pd.DataFrame([{"Alert": a.alert_id, "Received": fmt_time(a.received_at), "Asset": a.asset_id,
                              "Site": repo.sites[a.site_id].name} for a in run.inbox]), "Inbox empty.")
    if run.agenda:
        st.markdown("**Remaining plan:** " + ", ".join(run.agenda))

if run.groups:
    st.subheader("Correlated incidents and outcomes")
    show_frame(pd.DataFrame([{"Group": g.group_id, "Site": repo.sites[g.site_id].name, "Alerts": len(g.alert_ids),
                              "Priority": g.priority_score or "pending", "Why": g.priority_reason or "pending",
                              "Incident": g.incident_id or "pending", "Outcome": g.outcome} for g in run.groups]), "")

if run.checks:
    st.subheader("Guardrail self-check")
    show_frame(pd.DataFrame([{"Incident": c.incident_id, "Check": c.check, "Result": "Passed" if c.passed else "FAILED",
                              "Detail": c.detail} for c in run.checks]), "")

if run.complete:
    st.subheader("Handover summary")
    for line in run.report:
        st.write(f"- {line}")
    render_narration(repo, f"handover_{len(run.steps)}_{run.sim_time.isoformat()}", "AI handover note",
                     "Write AI handover note", lambda: triage_facts(repo), narrator.shift_handover)
    if run.human_queue:
        st.markdown("**Human decision queue**")
        cols = st.columns(len(run.human_queue))
        for col, incident_id in zip(cols, run.human_queue):
            if col.button(f"Review {incident_id}", key=f"triage_review_{incident_id}"):
                repo.selected_incident_id = incident_id
                go_to(PAGE_INCIDENTS)

if run.auto and not run.complete:
    time.sleep(repo.step_delay_seconds)
    triage.advance(repo)
    st.rerun()
