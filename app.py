import pandas as pd
import streamlit as st

from siteguard import ESTIMATE_NOTICE
from siteguard.metrics import compute_metrics, distribution_frame, recent_history_frame, trend_frame
from siteguard.services import scenario_service as ss
from siteguard.ui import charts
from siteguard.ui.components import (
    PAGE_LAB, bootstrap, go_to, kpi, note, render_header, render_run_panel, show_frame,
)
from siteguard.ui.formatters import money

JUDGE_ID = "unexpected_excavator_location"
TRANSFER_ID = "approved_equipment_transfer"

repo = bootstrap("Command Center")
render_header()

left, right = st.columns([3, 1])
with left:
    if st.button("RUN JUDGE DEMO", key="home_run_judge", type="primary", width="stretch"):
        ss.start_run(repo, JUDGE_ID, auto=True)
        repo.selected_scenario_id = JUDGE_ID
        st.rerun()
    st.markdown("**Why is the excavator no longer reachable?**")
with right:
    if st.button("Reset Judge Demo", key="home_reset_judge", width="stretch"):
        ss.reset(repo, JUDGE_ID)
        st.rerun()

m = compute_metrics(repo)
cols = st.columns(7)
kpi(cols[0], str(m.active_exceptions), "Active operational exceptions")
kpi(cols[1], str(m.affected_assets), "Affected assets")
kpi(cols[2], str(m.planned_movements_explained), "Planned movements correctly explained")
kpi(cols[3], str(m.alerts_correlated), "Alerts correlated")
kpi(cols[4], str(m.field_investigations_avoided), "Field investigations avoided (est.)")
kpi(cols[5], money(m.field_cost_avoided_aud), "Estimated savings")
kpi(cols[6], str(m.unexpected_location_exceptions), "Unexpected-location exceptions")
st.caption(ESTIMATE_NOTICE)

judge = ss.load_scenario(JUDGE_ID)
if ss.get_run(repo, JUDGE_ID) is not None:
    st.subheader("Judge demo: Unexpected Excavator Location")
    render_run_panel(repo, judge, "home_judge", judge=True)

st.subheader("Signal, Insight, Decision, Action")
c = st.columns(4)
c[0].markdown("**SIGNAL**  \nExcavator unreachable. Network available. Location not verified. No approved movement record. Related site assets reachable.")
c[1].markdown("**INSIGHT**  \nThe connectivity exception is inconsistent with the asset's assigned operational context.")
c[2].markdown("**DECISION**  \nUnexpected Asset Location. Risk flag: Possible Unauthorised Movement. Confidence 94%.")
c[3].markdown("**ACTION**  \nException created, fleet operations notified, site confirmation requested, recheck scheduled, escalation awaiting approval (all simulated).")

st.subheader("Approved transfer comparison")
note("The same failed location verification produces a different decision because approved operational context explains the movement.")
if st.button("Open Scenario Lab comparison", key="home_open_lab"):
    repo.selected_scenario_id = TRANSFER_ID
    go_to(PAGE_LAB)

a, b = st.columns(2)
with a:
    st.markdown("**Incident distribution (synthetic history plus live runs)**")
    st.plotly_chart(charts.distribution_chart(distribution_frame(repo)), key="home_dist", width="stretch")
with b:
    st.markdown("**Recent trend: alerts per day (synthetic, 30 days)**")
    st.plotly_chart(charts.trend_chart(trend_frame(repo)), key="home_trend", width="stretch")

st.subheader("Recent incidents")
live = [i for i in repo.incidents.values()]
if live:
    st.markdown("**Live scenario incidents (simulated)**")
    show_frame(pd.DataFrame([{"Incident": i.incident_id, "Title": i.title, "Classification": i.classification.value,
                              "Severity": i.severity.value, "Confidence": f"{i.confidence_score}%", "Status": i.status.value}
                             for i in live]), "No live incidents.")
st.markdown("**Recent synthetic history**")
show_frame(recent_history_frame(repo), "No history available.")

