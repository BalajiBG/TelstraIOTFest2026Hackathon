import importlib
import sys

import pandas as pd
import streamlit as st

from siteguard import ESTIMATE_NOTICE
from siteguard.agent.approvals import AUTONOMOUS_ACTIONS, GUARDED_ACTIONS, PROHIBITED_ACTIONS
from siteguard.app_state import reset_all
from siteguard.config import SIM_EPOCH
from siteguard.decision.confidence import MAX_POINTS
from siteguard.enums import AppMode
from siteguard.metrics import compute_metrics
from siteguard.providers.demo_provider import DemoNetworkProvider
from siteguard.providers.factory import ProviderFactory
from siteguard.providers.normalizer import SignalNormalizer
from siteguard.services import scenario_service as ss
from siteguard.ui import charts
from siteguard.ui.components import audit_frame, bootstrap, note, render_header, show_frame
from siteguard.ui.formatters import money, safe_number

repo = bootstrap("Business Impact, Architecture and Settings", "ðŸ“Š")
render_header(compact=True)
st.header("Business Impact, Architecture and Settings")

tab_metrics, tab_arch, tab_prov, tab_settings, tab_export, tab_future = st.tabs(
    ["Business impact", "Architecture and signals", "Providers", "Settings and health", "Exports and reset", "Proposed future capability"])

with tab_metrics:
    m = compute_metrics(repo)
    st.caption(ESTIMATE_NOTICE)
    rows = [
        ("Raw alerts processed", safe_number(m.raw_alerts_processed)),
        ("Signals gathered automatically", safe_number(m.signals_gathered_automatically)),
        ("Alerts correlated", safe_number(m.alerts_correlated)),
        ("Duplicate incidents avoided", safe_number(m.duplicate_incidents_avoided)),
        ("Manual outage checks avoided", safe_number(m.manual_outage_checks_avoided)),
        ("Planned movements correctly explained", safe_number(m.planned_movements_explained)),
        ("Unnecessary field investigations avoided (estimated)", safe_number(m.field_investigations_avoided)),
        ("Manual investigation time saved (estimated)", safe_number(m.manual_minutes_saved / 60, 1, " hours")),
        ("Field-service cost avoided (estimated)", money(m.field_cost_avoided_aud)),
        ("Field-trip emissions avoided (estimated)", safe_number(m.emissions_avoided_kg, 0, " kg CO2e")),
        ("Mean time to classify", safe_number(m.mean_time_to_classify_seconds, 0, " s (simulated)", "Run a scenario to measure")),
        ("Automatic recovery rate", safe_number(m.automatic_recovery_rate_pct, 1, "%")),
        ("Unexpected-location exceptions identified", safe_number(m.unexpected_location_exceptions)),
        ("Incidents referred for human review", safe_number(m.incidents_referred_for_human_review)),
        ("Signal-to-notification time", safe_number(m.signal_to_notification_seconds, 0, " s (simulated)", "Run a scenario to measure")),
    ]
    st.dataframe(pd.DataFrame(rows, columns=["Metric", "Value"]), hide_index=True, width="stretch")
    st.markdown("**Configurable assumptions**")
    a1, a2, a3 = st.columns(3)
    repo.assumptions["manual_minutes_per_alert"] = a1.number_input("Manual investigation (minutes per alert)", 1.0, 240.0, float(repo.assumptions["manual_minutes_per_alert"]), 1.0, key="assume_minutes")
    repo.assumptions["field_investigation_cost_aud"] = a2.number_input("Field investigation (AUD)", 0.0, 10000.0, float(repo.assumptions["field_investigation_cost_aud"]), 50.0, key="assume_cost")
    repo.assumptions["field_trip_emissions_kg"] = a3.number_input("Field-trip emissions (kg CO2e)", 0.0, 1000.0, float(repo.assumptions["field_trip_emissions_kg"]), 1.0, key="assume_co2")
    st.caption("No claim is made about real Telstra customer savings, theft reduction, asset recovery or production performance.")

with tab_arch:
    st.markdown("**Architecture**")
    st.graphviz_chart("""
    digraph G { rankdir=LR; node [shape=box, style=rounded, color="#0B5CAD", fontname="Helvetica"];
      Alert [label="Unreachable alert"]; Providers [label="Providers\\n(Demo / Sandbox)"];
      Norm [label="SignalNormalizer"]; Ctx [label="Operational context\\n(assignment, transport, maintenance)"];
      Corr [label="Correlation + freshness"]; Eng [label="DecisionEngine\\n+ confidence"];
      Agent [label="ResilioAgent\\n(bounded)"]; Appr [label="Human approval"]; Act [label="Simulated actions + audit"];
      Alert -> Agent; Agent -> Providers -> Norm -> Corr; Agent -> Ctx -> Corr; Corr -> Eng -> Agent; Agent -> Act; Agent -> Appr -> Act; }
    """)
    st.markdown("**Contribution of each signal to confidence (maximum points)**")
    last = None
    for run in repo.runs.values():
        if run.incident_id in repo.decisions:
            last = repo.decisions[run.incident_id]
    if last is not None:
        st.caption(f"Awarded points shown for incident {last.incident_id}.")
        st.plotly_chart(charts.factors_chart(last.factors), key="biz_factors", width="stretch")
    else:
        st.dataframe(pd.DataFrame(list(MAX_POINTS.items()), columns=["Factor", "Maximum points"]), hide_index=True, width="stretch")
        st.caption("Run a scenario to see awarded points.")
    c1, c2, c3 = st.columns(3)
    c1.markdown("**Safe autonomous actions**\n\n" + "\n".join(f"- {x}" for x in AUTONOMOUS_ACTIONS))
    c2.markdown("**Guarded (human approval)**\n\n" + "\n".join(f"- {x}" for x in GUARDED_ACTIONS))
    c3.markdown("**Prohibited (not implemented)**\n\n" + "\n".join(f"- {x}" for x in PROHIBITED_ACTIONS))

with tab_prov:
    show_frame(pd.DataFrame(ProviderFactory.status_table(repo.mode, repo.settings)), "")
    new_mode = st.selectbox("Operating mode", [m_.value for m_ in AppMode], index=[m_.value for m_ in AppMode].index(repo.mode.value), key="settings_mode")
    repo.mode = AppMode(new_mode)
    if repo.mode == AppMode.SANDBOX and not repo.settings.sandbox_configured:
        note("Sandbox integration is not configured. Running deterministic Demo Mode.", warn=True)
    if repo.mode == AppMode.LIVE_READY:
        note("LIVE_READY is an architecture and documentation status only. It makes no production connectivity claim. A production adaptation would add real provider adapters, customer identity, durable storage and security review.", warn=True)
    if st.button("Check sandbox configuration", key="settings_check_sandbox"):
        missing = repo.settings.missing_sandbox_items()
        if missing:
            st.warning("Missing: " + ", ".join(missing))
        else:
            st.success("All required sandbox values are present. Calls are made only when a scenario runs in SANDBOX mode.")
    show_frame(pd.DataFrame(list(repo.settings.safe_summary().items()), columns=["Setting", "Status (secret values are never shown)"]), "")
    st.markdown("**Normalised response previews (synthetic demo provider, primary scenario)**")
    sc = ss.load_scenario("unexpected_excavator_location")
    prov = DemoNetworkProvider(sc, telematics_enabled=True)
    site = repo.sites[sc.site_id]
    now = SIM_EPOCH
    preview = {
        "connectivity": SignalNormalizer.connectivity(prov.get_device_connectivity(sc.primary_asset_id), sc.primary_asset_id, now).model_dump(mode="json"),
        "network_availability": SignalNormalizer.network(prov.get_network_availability(site.site_id, site.latitude, site.longitude), site.site_id, now).model_dump(mode="json"),
        "location_verification": SignalNormalizer.location(prov.verify_asset_location(sc.primary_asset_id, site.latitude, site.longitude, site.geofence_radius_m), sc.primary_asset_id, now).model_dump(mode="json"),
        "customer_telematics (synthetic, not Location Verification)": SignalNormalizer.telematics(prov.get_optional_telematics_location(sc.primary_asset_id), sc.primary_asset_id, now).model_dump(mode="json"),
    }
    st.json(preview, expanded=False)

with tab_settings:
    st.markdown("**Application health**")
    checks = []
    for pkg in ("streamlit", "pydantic", "pydantic_settings", "pandas", "plotly", "httpx", "dotenv"):
        try:
            importlib.import_module(pkg)
            checks.append((f"Package {pkg}", "OK"))
        except ImportError:
            checks.append((f"Package {pkg}", "Missing"))
    checks += [("Python", sys.version.split()[0]), ("Scenarios loaded", str(len(ss.list_scenarios()))),
               ("Synthetic history records", str(len(repo.history))), ("Mode", repo.mode.value),
               ("External database", "None (session state only)")]
    show_frame(pd.DataFrame(checks, columns=["Check", "Result"]), "")

with tab_export:
    inc_df = pd.DataFrame([{
        "incident_id": i.incident_id, "title": i.title, "classification": i.classification.value,
        "risk_flag": i.risk_flag.value if i.risk_flag else "", "status": i.status.value, "severity": i.severity.value,
        "confidence_score": i.confidence_score, "confidence_label": i.confidence_label.value,
        "created_at": i.created_at.isoformat(), "updated_at": i.updated_at.isoformat(),
        "resolved_at": i.resolved_at.isoformat() if i.resolved_at else "", "site_id": i.site_id,
        "affected_asset_ids": ";".join(i.affected_asset_ids), "primary_asset_id": i.primary_asset_id,
        "requires_approval": i.requires_approval, "approval_status": i.approval_status.value,
        "scenario_id": i.scenario_id, "agent_state": i.agent_state.value, "synthetic": True,
    } for i in repo.incidents.values()])
    if inc_df.empty:
        inc_df = pd.DataFrame(columns=["incident_id", "title", "classification", "risk_flag", "status", "severity", "confidence_score"])
    audit_df = audit_frame(repo)
    if audit_df.empty:
        audit_df = pd.DataFrame(columns=["Time", "Actor", "Event", "Summary", "Incident", "Scenario", "Simulated"])
    d1, d2 = st.columns(2)
    d1.download_button("Download incidents CSV", inc_df.to_csv(index=False), "resilio_incidents.csv", "text/csv", key="dl_incidents")
    d2.download_button("Download audit CSV", audit_df.to_csv(index=False), "resilio_audit.csv", "text/csv", key="dl_audit")
    st.caption("Exports contain synthetic data only.")
    r1, r2 = st.columns(2)
    if r1.button("Reset all scenarios", key="settings_reset_scenarios"):
        for scenario in ss.list_scenarios():
            ss.reset(repo, scenario.scenario_id)
        st.rerun()
    if r2.button("Reset everything to baseline", key="settings_reset_all"):
        reset_all()
        st.rerun()

with tab_future:
    st.markdown("### Network and Asset Context API")
    note("Proposed future capability. Not an existing Telstra API.", warn=True)
    st.json({"assetId": "EXC-GEE-001", "connectivity": "LOST", "networkStatus": "AVAILABLE", "locationVerified": False,
             "approvedMovementStatus": "NONE", "relatedAssetsReachable": True, "operationalContext": "UNEXPECTED_ASSET_LOCATION",
             "riskFlag": "POSSIBLE_UNAUTHORISED_MOVEMENT", "confidence": 94,
             "recommendedAction": "REQUEST_OPERATIONAL_VERIFICATION", "recheckSeconds": 60})
    st.write("This capability could combine device reachability, network condition, verified location and customer-supplied "
             "operational context into a reusable operational assessment.")

