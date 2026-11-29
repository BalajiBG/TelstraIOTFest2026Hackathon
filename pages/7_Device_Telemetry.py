import pandas as pd
import streamlit as st

from siteguard.config import SIM_EPOCH
from siteguard.data_loader import DataFileError, load_telemetry
from siteguard.services import scenario_service as ss
from siteguard.telemetry import MISSED_BEATS_FOR_ALERT, fleet_status
from siteguard.ui import charts
from siteguard.ui.components import PAGE_LAB, bootstrap, go_to, render_header, show_frame
from siteguard.ui.formatters import fmt_time

repo = bootstrap("Device Telemetry", "📡")
render_header(compact=True, page="telemetry")
st.header("Device Telemetry")

scenarios = {s.scenario_id: s for s in ss.list_scenarios()}
ids = list(scenarios)
current = repo.selected_scenario_id if repo.selected_scenario_id in scenarios else ids[0]
choice = st.selectbox("Telemetry stream", ids, index=ids.index(current), key="telemetry_select",
                      format_func=lambda i: f"{scenarios[i].number}. {scenarios[i].name} ({repo.sites[scenarios[i].site_id].name})")
scenario = scenarios[choice]

try:
    frame = load_telemetry(choice)
    status = fleet_status(choice, SIM_EPOCH)
except DataFileError as exc:
    st.error(str(exc))
    st.stop()

names = {a: f"{repo.assets[a].name} ({a})" for a in frame["asset_id"].unique()}
silent = [s for s in status if not s.online]
m1, m2, m3, m4 = st.columns(4)
m1.metric("Devices reporting", f"{len(status) - len(silent)} of {len(status)}", border=True)
m2.metric("Silent devices", len(silent), border=True)
m3.metric("Heartbeats in window", f"{len(frame):,}", border=True)
m4.metric("Weakest last signal", f"{min(s.last_rssi_dbm for s in status if s.last_rssi_dbm is not None)} dBm", border=True)

st.subheader("Heartbeat timeline")
st.caption("Each mark is one heartbeat. A device that stops reporting leaves a gap; after "
           f"{MISSED_BEATS_FOR_ALERT} missed heartbeats the monitor raises the alert.")
st.plotly_chart(charts.heartbeat_chart(frame, SIM_EPOCH, names), key="telemetry_timeline", width="stretch")

left, right = st.columns([3, 2])
with left:
    st.subheader("Signal strength")
    st.caption("Shaded band: weak signal (below -100 dBm).")
    st.plotly_chart(charts.rssi_chart(frame, names), key="telemetry_rssi", width="stretch")
with right:
    st.subheader("Fleet status at alert time")
    show_frame(pd.DataFrame([{
        "Device": names[s.asset_id], "SIM (synthetic)": repo.assets[s.asset_id].phone_number,
        "Status": "Online" if s.online else "Silent", "Last heartbeat": fmt_time(s.last_heartbeat),
        "Missed": s.missed_beats, "Gaps (1 h)": s.gaps_last_hour, "RSSI": s.last_rssi_dbm, "Voltage": s.last_battery_v,
    } for s in status]), "No devices.")

if silent:
    st.info(f"{', '.join(s.asset_id for s in silent)} stopped reporting. Investigate why in the Scenario Lab.")
    if st.button(f"Investigate in Scenario Lab: {scenario.name}", key="telemetry_go_lab", type="primary"):
        repo.selected_scenario_id = choice
        go_to(PAGE_LAB)

with st.expander("Raw telemetry rows (latest 50)", expanded=False):
    st.dataframe(frame.sort_values("timestamp", ascending=False).head(50).assign(
        timestamp=lambda d: d["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")), hide_index=True, width="stretch")
