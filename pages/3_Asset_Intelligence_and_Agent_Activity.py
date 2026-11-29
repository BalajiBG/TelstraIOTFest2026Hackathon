import pandas as pd
import streamlit as st

from siteguard import TELEMATICS_LABEL
from siteguard.agent.approvals import AUTONOMOUS_ACTIONS, GUARDED_ACTIONS
from siteguard.geo import haversine_m
from siteguard.services import scenario_service as ss
from siteguard.ui import charts
from siteguard.ui.components import bootstrap, note, render_header, show_frame, telematics_for, tools_frame
from siteguard.ui.formatters import fmt_time, label

repo = bootstrap("Asset Intelligence and Agent Activity", "🛰️")
render_header(compact=True, page="assets")
st.header("Asset Intelligence and Agent Activity")

scenarios = ss.list_scenarios()
by_id = {s.scenario_id: s for s in scenarios}
ids = list(by_id)
current = repo.selected_scenario_id if repo.selected_scenario_id in by_id else ids[0]
choice = st.selectbox("Scenario", ids, index=ids.index(current), key="asset_select",
                      format_func=lambda i: f"{by_id[i].number}. {by_id[i].name}")
repo.selected_scenario_id = choice
scenario = by_id[choice]
site = repo.sites[scenario.site_id]
asset = repo.assets[scenario.primary_asset_id]
run = ss.get_run(repo, choice)

st.subheader("Site map and Location Verification")
t1, t2 = st.columns(2)
repo.telematics_enabled = t1.checkbox("Include optional synthetic customer telematics", value=repo.telematics_enabled, key="asset_telematics")
tiles = t2.radio("Map view", ["Map tiles", "Coordinate scatter (fallback)"], horizontal=True, key="asset_map_mode") == "Map tiles"
tele = telematics_for(repo, scenario, run)
outages = run.extras.get("outage_areas") if run else None

left, right = st.columns([3, 2])
with left:
    st.plotly_chart(charts.site_map(site, tele, tiles, outages), key="asset_map", width="stretch")
with right:
    b = run.evidence if run else None
    if b is None or b.location_verified is None:
        verification = "Not yet verified. Start the scenario to run Location Verification." if run is None else "Location Verification result unavailable."
    else:
        verification = "Verified within approved area" if b.location_verified else "Not verified within approved area"
    st.markdown(f"**Asset:** {asset.name} ({asset.asset_id})  \n**Device identifier:** {asset.phone_number} "
                f"({asset.device_identifier_label})  \n**Site:** {site.name}, {site.suburb} {site.state} {site.postcode}  \n"
                f"**Geofence:** {site.geofence_radius_m} m  \n**Location Verification:** {verification}")
    st.markdown("**Source labels**")
    show_frame(pd.DataFrame([
        ("Geofence and site centre", "Fictional site configuration (synthetic)"),
        ("Verification status", "Location Verification (not continuous GPS tracking)"),
        ("Outage area", "Network Availability current outage polygon" if outages else "Not shown. No current outage area."),
        ("Telematics area, marker, line, distance",
         f"{TELEMATICS_LABEL} ({tele['source']}, Location Retrieval shape)" if tele else "Not shown. No telematics supplied."),
    ], columns=["Map element", "Source"]), "")
    if tele:
        dist = haversine_m(site.latitude, site.longitude, tele["latitude"], tele["longitude"])
        note(f"{TELEMATICS_LABEL}. Approximate straight-line distance from site centre: {dist / 1000:.1f} km. "
             "This coordinate did not come from Location Verification.", warn=True)
    else:
        note("Only Location Verification is shown. No coordinates, path or distance are invented.")

st.markdown("**Signal freshness**")
if run is None:
    st.caption("No signals yet for this scenario.")
else:
    b = run.evidence
    ages = [("Loss of Connectivity", b.connectivity_age_minutes), ("Network Availability", b.network_age_minutes),
            ("Location Verification", b.location_age_minutes)]
    show_frame(pd.DataFrame([{"Signal": n, "Age (min)": "n/a" if a is None else f"{a:.0f}"} for n, a in ages]
                            + [{"Signal": "Overall freshness", "Age (min)": b.freshness.value}]), "")

st.subheader("Agent activity")
if run is None:
    st.info("This scenario has not run. Run it to see agent states, tools and reasons.")
    if st.button("Run this scenario to completion", key="asset_run_now"):
        ss.start_run(repo, choice, auto=False)
        ss.run_to_completion(repo, choice)
        st.rerun()
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Current agent state", label(run.agent_state))
c2.metric("Selected runbook", "Pending" if not run.selected_runbook else "Selected")
c3.metric("Rechecks performed", run.recheck_count)
c4.metric("Recheck scheduled", "Yes" if run.recheck_scheduled else "No")
decision = repo.decisions.get(run.incident_id)
if decision:
    st.markdown(f"**Selected rule:** {decision.selected_rule}  \n**Runbook:** {run.selected_runbook}")
st.markdown("**State progression**")
show_frame(pd.DataFrame([{"Simulated time": fmt_time(t), "Agent state": s.value} for t, s in run.state_history]), "No states yet.")
st.markdown("**Tools invoked (reason, input and output)**")
show_frame(tools_frame(run), "No tools invoked yet.")
a, g = st.columns(2)
with a:
    st.markdown("**Safe autonomous actions**")
    for item in AUTONOMOUS_ACTIONS:
        st.write(f"- {item}")
with g:
    st.markdown("**Guarded actions (need human approval)**")
    for item in GUARDED_ACTIONS:
        st.write(f"- {item}")
st.caption(f"Final or current state: {label(run.agent_state)}")
