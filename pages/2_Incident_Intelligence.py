import pandas as pd
import streamlit as st

from siteguard import SIMULATED_NOTICE
from siteguard.enums import Classification, Severity
from siteguard.ui.components import (
    actions_frame, audit_frame, bootstrap, context_frame, note, render_approval_controls, render_decision_details,
    render_header, show_frame, tools_frame,
)
from siteguard.llm import narrator
from siteguard.llm.facts import incident_facts
from siteguard.ui.components import render_narration
from siteguard.ui.formatters import badge, fmt_datetime, label, severity_kind

repo = bootstrap("Incident Intelligence", "🔎")
render_header(compact=True, page="incidents")
st.header("Incident Intelligence")

incidents = list(repo.incidents.values())
if not incidents:
    st.info("No incidents yet. Run a scenario in the Scenario Lab, start Shift Triage, or ask the Resilio Assistant to run one.")
    st.stop()

f1, f2, f3, f4, f5 = st.columns(5)
cls_f = f1.multiselect("Classification", [c.value for c in Classification], key="inc_f_cls")
sev_f = f2.multiselect("Severity", [s.value for s in Severity], key="inc_f_sev")
status_f = f3.multiselect("Status", sorted({i.status.value for i in incidents}), key="inc_f_status")
site_f = f4.multiselect("Assigned site", sorted({i.site_id for i in incidents}), key="inc_f_site")
asset_f = f5.text_input("Asset contains", key="inc_f_asset").strip().lower()

filtered = [i for i in incidents
            if (not cls_f or i.classification.value in cls_f) and (not sev_f or i.severity.value in sev_f)
            and (not status_f or i.status.value in status_f) and (not site_f or i.site_id in site_f)
            and (not asset_f or any(asset_f in a.lower() for a in i.affected_asset_ids))]
if not filtered:
    st.warning("No incidents match the filters.")
    st.stop()

ids = [i.incident_id for i in filtered]
default = ids.index(repo.selected_incident_id) if repo.selected_incident_id in ids else 0
chosen = st.selectbox("Incident", ids, index=default, key="inc_select",
                      format_func=lambda i: f"{i} - {repo.incidents[i].title}")
repo.selected_incident_id = chosen
inc = repo.incidents[chosen]
run = repo.runs.get(inc.scenario_id)
decision = repo.decisions.get(chosen)

st.markdown(badge(inc.severity.value, severity_kind(inc.severity)) + badge(label(inc.status), "blue")
            + badge(f"Approval: {label(inc.approval_status)}", "charcoal") + badge("SYNTHETIC", "grey"), unsafe_allow_html=True)
st.subheader(inc.title)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Primary asset", inc.primary_asset_id)
c2.metric("Assigned site", repo.sites[inc.site_id].name)
c3.metric("Created", fmt_datetime(inc.created_at))
c4.metric("Agent state", label(inc.agent_state))
st.markdown(f"**Probable condition:** {inc.probable_condition}  \n**Current recommendation:** {inc.current_recommendation}")
st.markdown(f"**Affected assets:** {', '.join(inc.affected_asset_ids)}")
primary = repo.assets[inc.primary_asset_id]
st.caption(f"Device identifier {primary.phone_number}: {primary.device_identifier_label}. "
           "Provider evidence comes from contract-shaped fixtures unless labelled otherwise.")
st.markdown(f"**Explanation.** {inc.explanation}")
render_narration(repo, f"brief_{inc.incident_id}_{inc.updated_at.isoformat()}", "AI incident briefing",
                 "Generate AI incident briefing", lambda: incident_facts(repo, inc.incident_id), narrator.incident_briefing)

if run is not None:
    b = run.evidence
    st.markdown("#### Signals and operational context")
    conn = "UNREACHABLE" if b.connectivity_lost else ("CONNECTED" if b.connectivity_lost is False else "Unavailable")
    loc = {True: "VERIFIED", False: "NOT VERIFIED", None: "Unavailable"}[b.location_verified]
    rows = pd.DataFrame([("Connectivity (Loss of Connectivity)", conn), ("Network status (Network Availability)", b.network_status.value),
                         ("Location Verification", loc)], columns=["Signal", "Result"])
    left, right = st.columns(2)
    with left:
        show_frame(rows, "")
    with right:
        show_frame(context_frame(run), "")

if decision is not None:
    st.markdown("#### Decision, confidence and evidence")
    render_decision_details(decision, "inc")

tl, ag = st.columns(2)
with tl:
    st.markdown("#### Action timeline")
    show_frame(actions_frame(repo, chosen), "No actions yet.")
with ag:
    st.markdown("#### Agent timeline")
    if run is not None:
        show_frame(tools_frame(run)[["Time", "Agent state", "Tool", "Output"]] if run.tool_invocations else tools_frame(run), "No tool calls yet.")

st.markdown("#### Approval controls")
render_approval_controls(repo, inc, "inc_appr")
note(SIMULATED_NOTICE)
if inc.approval_status.value in ("APPROVED", "REJECTED"):
    st.success(f"Decision recorded: {inc.approval_status.value.title()}.")

st.markdown("#### Audit trail")
show_frame(audit_frame(repo, chosen), "No audit events.")
