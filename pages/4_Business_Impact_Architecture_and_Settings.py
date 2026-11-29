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
from siteguard.providers.contracts import unconfirmed_fields as UF
from siteguard.providers.contracts.common import CONFIRMED_CONTRACT
from siteguard.providers.factory import ProviderFactory
from siteguard.providers.preview import APIS as PREVIEW_APIS
from siteguard.providers.preview import fixture_names
from siteguard.providers.preview import preview as run_preview
from siteguard.services import export_service
from siteguard.services import scenario_service as ss
from siteguard.ui import charts
from siteguard.ui.components import bootstrap, note, render_exchange, render_header, show_frame
from siteguard.ui.formatters import money, safe_number

repo = bootstrap("Business Impact, Architecture and Settings", "📊")
render_header(compact=True, page="business")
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
    st.markdown("**AI narration (Amazon Bedrock)**")
    from siteguard.llm import narrator as _narrator
    _u = repo.llm_usage
    show_frame(pd.DataFrame([
        ("Status", _narrator.status(repo)), ("Active model", _narrator.active_model(repo) or "none"),
        ("Primary model", repo.settings.bedrock_model_id or "not set"),
        ("Fallback model", repo.settings.bedrock_fallback_model_id or "not set"),
        ("Calls this session", str(_u.get("calls", 0))),
        ("Tokens in / out", f"{_u.get('input_tokens', 0):,} / {_u.get('output_tokens', 0):,}"),
        ("Rejected by grounding check", str(_u.get("rejected", 0))),
        ("Last error", str(_u.get("last_error", "none"))[:160]),
        ("Role", "Phrases grounded facts only. Never classifies, approves or acts."),
    ], columns=["AI narration", "Value"]), "")
    st.markdown("**API endpoints and contract status**")
    show_frame(pd.DataFrame(ProviderFactory.endpoint_table(repo.settings)), "")
    st.caption("Base URLs come only from configuration. Resilio appends the confirmed paths and never invents a host. "
               "Every request carries an x-correlator header. The token is never shown or logged.")

    st.markdown("**Request and response preview**")
    note("Previews answer contract-shaped requests from fixtures. They are not live API calls.")
    p1, p2, p3 = st.columns(3)
    api = p1.selectbox("API", list(PREVIEW_APIS), format_func=lambda a: PREVIEW_APIS[a], key="preview_api")
    names = fixture_names(api)
    fixture = p2.selectbox("Fixture", names, key=f"preview_fixture_{api}") if names else None
    asset_id = p3.selectbox("Asset", list(repo.assets), key="preview_asset")
    if fixture is None:
        st.info("No fixtures found for this API.")
    else:
        asset = repo.assets[asset_id]
        result = run_preview(api, fixture, repo.sites[asset.site_id], asset, repo.settings.location_max_age_seconds, SIM_EPOCH)
        render_exchange(result.exchange, "preview")
        if result.error:
            st.warning(f"Controlled provider error: {result.error}")
        st.markdown("**Normalised internal signal**")
        if result.normalized:
            st.json(result.normalized, expanded=False)
        else:
            st.caption("No normalised signal for this response.")

    c_conf, c_unconf = st.columns(2)
    with c_conf:
        st.markdown("**Confirmed contract elements**")
        show_frame(pd.DataFrame(CONFIRMED_CONTRACT, columns=["API", "Confirmed"]), "")
    with c_unconf:
        st.markdown("**Unconfirmed assumptions** (verify against real sandbox JSON)")
        show_frame(pd.DataFrame(UF.REGISTRY, columns=["API", "Assumed name or convention", "Meaning"]), "")
    st.caption("To use real sandbox JSON, place it in fixtures/<api>/recorded/<NAME>.json. "
               "Recorded files take priority and are labelled 'Recorded sandbox sample'.")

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
    d1, d2 = st.columns(2)
    d1.download_button("Download incidents CSV", export_service.incidents_csv(repo), "resilio_incidents.csv",
                       "text/csv", key="dl_incidents")
    d2.download_button("Download audit CSV", export_service.audit_csv(repo), "resilio_audit.csv",
                       "text/csv", key="dl_audit")
    st.caption(f"Exports contain synthetic data only: {len(repo.incidents)} incident(s), {len(repo.audit)} audit event(s).")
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

