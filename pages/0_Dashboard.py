import pandas as pd
import streamlit as st

from siteguard import ESTIMATE_NOTICE
from siteguard.enums import IncidentStatus
from siteguard.insights import dashboard_insights
from siteguard.metrics import (
    alerts_by_site_frame, compute_metrics, distribution_frame, site_map_frame, trend_by_cause_frame,
)
from siteguard.ui import charts
from siteguard.ui.components import (
    PAGE_ASSISTANT, PAGE_INCIDENTS, PAGE_LAB, PAGE_TRIAGE, bootstrap, go_to, render_header, show_frame,
)
from siteguard.ui.formatters import label, money, safe_number

repo = bootstrap("Dashboard", "📊")
render_header()

total = compute_metrics(repo)
live = compute_metrics(repo, include_baseline=False)


def delta(value: float, fmt: str = "{:+.0f}") -> str | None:
    return f"{fmt.format(value)} this session" if value else None


st.subheader("Operational KPIs")
st.caption("Last 30 days of synthetic operations plus this session. The small figure shows what this session added.")
r1 = st.columns(4)
r1[0].metric("Alerts processed", safe_number(total.raw_alerts_processed), delta(live.raw_alerts_processed), border=True)
r1[1].metric("Alerts correlated", safe_number(total.alerts_correlated), delta(live.alerts_correlated), border=True)
r1[2].metric("Duplicate incidents avoided", safe_number(total.duplicate_incidents_avoided),
             delta(live.duplicate_incidents_avoided), border=True)
r1[3].metric("Planned movements explained", safe_number(total.planned_movements_explained),
             delta(live.planned_movements_explained), border=True)
r2 = st.columns(4)
r2[0].metric("Field investigations avoided (est.)", safe_number(total.field_investigations_avoided),
             delta(live.field_investigations_avoided), border=True)
r2[1].metric("Estimated savings", money(total.field_cost_avoided_aud),
             f"+{money(live.field_cost_avoided_aud)} this session" if live.field_cost_avoided_aud else None, border=True)
r2[2].metric("Manual time saved (est.)", safe_number(total.manual_minutes_saved / 60, 0, " h"),
             delta(live.manual_minutes_saved / 60, "{:+.1f} h") if live.manual_minutes_saved else None, border=True)
r2[3].metric("Automatic recovery rate", safe_number(total.automatic_recovery_rate_pct, 0, "%"), border=True)
st.caption(ESTIMATE_NOTICE)

st.subheader("Fleet map")
sites = site_map_frame(repo)
m1, m2 = st.columns([3, 2])
view = m1.radio("View", ["Australia", "Victoria"], horizontal=True, key="dash_map_view")
tiles = m2.radio("Map style", ["Street map", "Offline (no tiles)"], horizontal=True, key="dash_map_tiles") == "Street map"
map_col, side_col = st.columns([3, 1])
with map_col:
    st.plotly_chart(charts.australia_map(sites, view, tiles), key="dash_map", width="stretch")
    st.caption("Marker size = connected devices at the site. Colour = live status (teal normal, amber open incident, "
               "red needs a human decision). Devices are shown at their site; exact device positions are not invented. "
               "All sites are fictional and synthetic.")
with side_col:
    by_state = sites.groupby("state", as_index=False)[["devices", "open_incidents", "alerts_30d"]].sum()
    st.markdown("**By state**")
    show_frame(by_state.rename(columns={"state": "State", "devices": "Devices", "open_incidents": "Open",
                                        "alerts_30d": "Alerts (30 d)"}), "No sites.")
    st.markdown("**By site**")
    for r in sites.itertuples():
        icon = {"Normal": "🟢", "Open incident": "🟠", "Needs decision": "🔴"}[r.status]
        st.markdown(f"{icon} **{r.site}**  \n{r.suburb} {r.state} {r.postcode} · {r.devices} devices · {r.latest}")

left, right = st.columns([2, 1])
with left:
    st.subheader("Insights")
    icons = {"attention": "⚠️", "success": "✅", "info": "💡"}
    insights = dashboard_insights(repo)
    if not insights:
        st.caption("No insights yet.")
    for idx, item in enumerate(insights):
        with st.container(border=True):
            st.markdown(f"{icons[item.kind]} **{item.title}**  \n{item.detail}")
            st.caption(f"Source: {item.source}")
with right:
    st.subheader("Needs attention")
    pending = [i for i in repo.incidents.values() if i.approval_status.value == "PENDING"]
    open_incidents = [i for i in repo.incidents.values() if i.status != IncidentStatus.RESOLVED]
    with st.container(border=True):
        st.metric("Open incidents", len(open_incidents))
        if pending:
            for inc in pending:
                st.markdown(f"**{inc.incident_id}** · {label(inc.classification)} · {inc.confidence_score}%")
                if st.button("Review and decide", key=f"dash_review_{inc.incident_id}", type="primary"):
                    repo.selected_incident_id = inc.incident_id
                    go_to(PAGE_INCIDENTS)
        else:
            st.caption("Nothing is waiting for a human decision.")
    st.subheader("Quick actions")
    if st.button("Ask Resilio Assistant", key="dash_go_assistant", width="stretch"):
        go_to(PAGE_ASSISTANT)
    if st.button("Investigate a scenario", key="dash_go_lab", width="stretch"):
        go_to(PAGE_LAB)
    if st.button("Run autonomous shift triage", key="dash_go_triage", width="stretch"):
        go_to(PAGE_TRIAGE)

c1, c2 = st.columns([2, 1])
with c1:
    st.subheader("Why assets became unreachable")
    st.plotly_chart(charts.stacked_trend_chart(trend_by_cause_frame(repo)), key="dash_trend", width="stretch")
with c2:
    st.subheader("Decision mix")
    st.plotly_chart(charts.donut_chart(distribution_frame(repo)), key="dash_donut", width="stretch")

c3, c4 = st.columns([1, 2])
with c3:
    st.subheader("Alerts by site")
    st.plotly_chart(charts.site_chart(alerts_by_site_frame(repo)), key="dash_sites", width="stretch")
with c4:
    st.subheader("Recent incidents")
    show_frame(pd.DataFrame([{"Incident": i.incident_id, "Asset": i.primary_asset_id, "Decision": label(i.classification),
                              "Confidence": f"{i.confidence_score}%", "Severity": i.severity.value, "Status": label(i.status)}
                             for i in reversed(list(repo.incidents.values()))]),
               "No incidents in this session yet. Use Scenario Lab or Shift Triage to investigate alerts.")
