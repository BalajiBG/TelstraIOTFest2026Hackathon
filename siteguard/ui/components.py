import time
from typing import Optional

import pandas as pd
import streamlit as st

from siteguard import (
    PRODUCT_DESCRIPTOR, PRODUCT_NAME, RISK_FLAG_NOTICE, SIMULATED_NOTICE, SYNTHETIC_NOTICE, TAGLINE,
)
from siteguard.app_state import get_repo, reset_all
from siteguard.config import SIM_EPOCH
from siteguard.providers.contracts.common import ApiExchange
from siteguard.providers.preview import fixture_telematics
from siteguard.enums import AppMode, IncidentStatus, RunStatus
from siteguard.logging_config import get_logger
from siteguard.models import DecisionRecord, Incident, ScenarioDefinition, ScenarioRun
from siteguard.repositories import Repository
from siteguard.services import action_service, scenario_service as ss
from siteguard.ui.formatters import badge, bullets, esc, fmt_time, label
from siteguard.ui.styles import apply_styles

logger = get_logger()

PAGE_DASHBOARD = "pages/0_Dashboard.py"
PAGE_ASSISTANT = "pages/6_Resilio_Assistant.py"
PAGE_TRIAGE = "pages/5_Autonomous_Shift_Triage.py"
PAGE_LAB = "pages/1_Scenario_Lab.py"
PAGE_INCIDENTS = "pages/2_Incident_Intelligence.py"
PAGE_ASSETS = "pages/3_Asset_Intelligence_and_Agent_Activity.py"
PAGE_BUSINESS = "pages/4_Business_Impact_Architecture_and_Settings.py"


def bootstrap(page_title: str, icon: str = "🛰️") -> Repository:
    """Must be the first Streamlit call on every page."""
    st.set_page_config(page_title=f"{page_title} | {PRODUCT_NAME}", page_icon=icon, layout="wide")
    apply_styles()
    repo = get_repo()
    _sidebar(repo)
    return repo


def _sidebar(repo: Repository) -> None:
    with st.sidebar:
        st.markdown(f"### {PRODUCT_NAME}")
        st.caption(PRODUCT_DESCRIPTOR)
        st.caption(f"Environment: {repo.mode.value.title()} · synthetic data")
        if repo.mode == AppMode.SANDBOX and not repo.settings.sandbox_configured:
            st.warning("Sandbox integration is not configured. Running deterministic Demo Mode.")
        if repo.settings.llm_configured:
            from siteguard.llm import narrator

            repo.llm_enabled = st.toggle("AI narration (Amazon Bedrock)", value=repo.llm_enabled, key="sidebar_llm")
            model = narrator.active_model(repo)
            st.caption(f"Model: {model}" if model else f"AI narration: {narrator.status(repo)}")
        repo.step_delay_seconds = st.slider("Playback delay per step (s)", 0.2, 2.5, float(repo.step_delay_seconds), 0.1,
                                            key="sidebar_step_delay")
        if st.button("Reset all demo data", key="sidebar_reset_all"):
            reset_all()
            st.rerun()


def _page_status(repo: Repository, page: str) -> list[tuple[str, str]]:
    """Live, page-specific status items shown under the header, like an operations console."""
    incidents = list(repo.incidents.values())
    open_ = sum(1 for i in incidents if i.status != IncidentStatus.RESOLVED)
    pending = sum(1 for a in repo.actions if a.action_status.value == "AWAITING_APPROVAL")
    resolved = len(incidents) - open_
    if page == "lab":
        return [("Scenarios", str(len(ss.list_scenarios()))), ("Run this session", str(len(repo.runs))),
                ("Awaiting approval", str(pending)), ("Replay", "Deterministic")]
    if page == "incidents":
        return [("Open incidents", str(open_)), ("Awaiting approval", str(pending)), ("Resolved", str(resolved)),
                ("Audit events", str(len(repo.audit)))]
    if page == "assets":
        mobile = sum(1 for a in repo.assets.values() if a.mobility.value == "Mobile")
        return [("Sites", str(len(repo.sites))), ("Connected assets", str(len(repo.assets))), ("Mobile assets", str(mobile)),
                ("Geofence", "750 m"), ("Customer telematics", "On" if repo.telematics_enabled else "Off")]
    if page == "business":
        a = repo.assumptions
        return [("Manual check", f"{a['manual_minutes_per_alert']:.0f} min"),
                ("Field visit", f"AUD {a['field_investigation_cost_aud']:,.0f}"),
                ("Trip emissions", f"{a['field_trip_emissions_kg']:.0f} kg CO2e"), ("Provider", repo.mode.value.title())]
    if page == "triage":
        t = repo.triage
        if t is None:
            return [("Inbox", "Not started"), ("Correlation window", "5 min"), ("Human decisions", "0")]
        passed = sum(c.passed for c in t.checks)
        return [("Inbox", f"{len(t.inbox)} alerts"), ("Incidents", str(len(t.groups))),
                ("Guardrail checks", f"{passed}/{len(t.checks)}" if t.checks else "Pending"),
                ("Human decisions", str(len(t.human_queue))), ("Status", "Complete" if t.complete else "Running")]
    if page == "telemetry":
        return [("Devices", str(len(repo.assets))), ("Heartbeat", "every 60 s"), ("Alert after", "3 missed"),
                ("Source", "Synthetic telemetry files")]
    if page == "data":
        return [("Sites", str(len(repo.sites))), ("Assets", str(len(repo.assets))), ("History records", str(len(repo.history))),
                ("Seed", "2026"), ("Storage", "Committed files")]
    if page == "assistant":
        return [("Answers", "Grounded"), ("Sources", "On every reply"), ("Approvals", "Human only"),
                ("Conversation", f"{len(repo.chat) // 2} question(s)")]
    return [("Sites monitored", str(len(repo.sites))), ("Connected assets", str(len(repo.assets))),
            ("Open incidents", str(open_)), ("Awaiting approval", str(pending)), ("Environment", repo.mode.value.title())]


def render_header(compact: bool = False, page: str = "command") -> None:
    repo = get_repo()
    st.markdown(
        f'<div class="rs-hero"><div class="desc">{esc(PRODUCT_DESCRIPTOR)}</div><h1>{esc(PRODUCT_NAME)}</h1>'
        f'<div class="tag">{esc(TAGLINE)}</div></div>', unsafe_allow_html=True)
    pills = "".join(f'<span class="rs-pill"><span class="k">{esc(k)}</span><span class="val">{esc(v)}</span></span>'
                    for k, v in _page_status(repo, page))
    st.markdown(f'<div class="rs-status">{pills}</div>', unsafe_allow_html=True)
    if not compact:
        st.caption(SYNTHETIC_NOTICE)


def ai_badges(model: str, figures: int) -> str:
    return (badge(f"AI-phrased · {model} on Amazon Bedrock", "blue")
            + badge(f"Grounding check passed · {figures} figure(s) verified", "teal"))


def render_narration(repo: Repository, key: str, title: str, button: str, facts_fn, task_fn) -> None:
    """A one-click AI narration (briefing or handover) built only from session facts, with a grounding check."""
    from siteguard.llm import narrator

    state = narrator.status(repo)
    if state == "not configured":
        st.caption(f"{title}: add Amazon Bedrock settings to .env to enable AI narration.")
        return
    if state != "active":
        st.caption(f"{title}: AI narration is {state}.")
        return
    cached = repo.narrations.get(key)
    if st.button(button if cached is None else f"Regenerate {title.lower()}", key=f"narrate_{key}"):
        with st.spinner("Writing from the evidence..."):
            result = task_fn(repo, facts_fn())
        repo.narrations[key] = result if result is not None else "FAILED"
        st.rerun()
    if cached == "FAILED":
        st.warning("The AI text did not pass the grounding check or the model was unavailable, so nothing is shown. "
                   "The evidence above is complete without it.")
    elif cached is not None:
        with st.container(border=True):
            st.markdown(f"**{title}**")
            st.markdown(cached.text)
            st.markdown(ai_badges(cached.label, cached.check.checked_figures), unsafe_allow_html=True)
            st.caption("Written by the model only from this incident's recorded evidence. It cannot take actions. "
                       "Approvals stay with a named human.")
            with st.expander("Facts the model was given", expanded=False):
                st.text(facts_fn())


def note(text: str, warn: bool = False) -> None:
    st.markdown(f'<div class="{"rs-warn" if warn else "rs-note"}">{esc(text)}</div>', unsafe_allow_html=True)


def kpi(column, value: str, text: str, sub: str = "") -> None:
    sub_html = f'<div class="l" style="opacity:.75;margin-top:.2rem">{esc(sub)}</div>' if sub else ""
    column.markdown(f'<div class="rs-kpi"><div class="v">{esc(value)}</div><div class="l">{esc(text)}</div>{sub_html}</div>',
                    unsafe_allow_html=True)


def go_to(page: str) -> None:
    st.switch_page(page)


def telematics_for(repo: Repository, scenario: ScenarioDefinition, run: Optional[ScenarioRun] = None) -> Optional[dict]:
    """Telematics observed in the run, or the scenario's Location Retrieval-shaped fixture in DEMO mode."""
    if run is not None and run.extras.get("telematics"):
        return run.extras["telematics"]
    spec = scenario.telematics
    if spec is None or not (repo.telematics_enabled or spec.forced) or repo.mode == AppMode.SANDBOX:
        return None
    site, asset = repo.sites[scenario.site_id], repo.assets[scenario.primary_asset_id]
    return fixture_telematics(spec.fixture, site, asset, repo.settings.location_max_age_seconds, SIM_EPOCH)


def render_exchange(exchange: Optional[ApiExchange], kp: str) -> None:
    """Raw request and response envelope with an honest source badge. The authorization header is never stored."""
    if exchange is None:
        st.caption("No request was sent.")
        return
    kind = {"synthetic_contract_mock": "teal", "recorded_sandbox_sample": "blue", "sandbox_response": "charcoal"}
    st.markdown(badge(exchange.badge, kind[exchange.source.value]), unsafe_allow_html=True)
    if exchange.fixture_name:
        st.caption(f"Fixture: {exchange.request.api}/{exchange.fixture_name}. This is not a live API call.")
    left, right = st.columns(2)
    req = exchange.request
    with left:
        st.markdown("**Request**")
        st.json({"method": req.method, "path": req.path, "operationId": req.operation or "not published",
                 "query": req.params or None, "headers": req.headers, "body": req.body}, expanded=True)
    with right:
        st.markdown(f"**Response** (HTTP {exchange.http_status if exchange.http_status is not None else 'n/a'})")
        st.json({"headers": exchange.response_headers, "body": exchange.response_body}, expanded=True)


# ---------- decision details ----------

def render_decision_details(decision: DecisionRecord, key_prefix: str) -> None:
    c1, c2, c3 = st.columns(3)
    c1.metric("Classification", label(decision.classification))
    c2.metric("Confidence", f"{decision.confidence_score}% ({decision.confidence_label.value})")
    c3.metric("Severity", decision.severity.value)
    if decision.risk_flag:
        st.markdown(badge("RISK FLAG: " + label(decision.risk_flag), "red"), unsafe_allow_html=True)
        note(RISK_FLAG_NOTICE, warn=True)
    st.caption(f"Selected: {decision.selected_rule}")
    left, right = st.columns(2)
    with left:
        df = pd.DataFrame([{"Factor": f.name, "Points": f.points, "Max": f.max_points, "Why": f.note} for f in decision.factors])
        st.markdown("**Confidence factors**")
        st.dataframe(df, hide_index=True, width="stretch")
        if decision.penalties:
            st.markdown("**Confidence reductions**")
            st.dataframe(pd.DataFrame([{"Reason": p.name, "Points": p.points, "Detail": p.note} for p in decision.penalties]),
                         hide_index=True, width="stretch")
        total = sum(f.points for f in decision.factors) + sum(p.points for p in decision.penalties)
        st.caption(f"Total = sum of factors and reductions = {max(0, min(100, total))}")
    with right:
        st.markdown("**Evidence for**")
        st.markdown(bullets(decision.evidence_for), unsafe_allow_html=True)
        st.markdown("**Evidence against**")
        st.markdown(bullets(decision.evidence_against), unsafe_allow_html=True)
        st.markdown("**Missing evidence**")
        st.markdown(bullets(decision.missing_evidence), unsafe_allow_html=True)
    with st.expander("Decision rule trace", expanded=False):
        for line in decision.rule_trace:
            st.write(line)


# ---------- approval ----------

def render_approval_controls(repo: Repository, incident: Incident, kp: str, approve_label: str = "Approve",
                             reject_label: str = "Reject") -> None:
    pending = [a for a in repo.actions_for(incident.incident_id) if a.action_status.value == "AWAITING_APPROVAL"]
    if not pending:
        st.info("No action is awaiting approval for this incident.")
        return
    action = pending[0]
    st.markdown(f"**Awaiting human approval:** {label(action.action_type)}")
    with st.expander("Payload preview (simulated, nothing is sent)", expanded=False):
        st.code(action.payload_preview, language="json")
    name = st.text_input("Approver name", value="", key=f"{kp}_approver", placeholder="Enter your name")
    comment = st.text_input("Approval comment", value="", key=f"{kp}_comment")
    a, r = st.columns(2)
    for column, approve, text in ((a, True, approve_label), (r, False, reject_label)):
        if column.button(text, key=f"{kp}_{'approve' if approve else 'reject'}_{action.action_id}", type="primary" if approve else "secondary"):
            try:
                action_service.decide_approval(repo, action.action_id, approve, name, comment)
            except action_service.ApprovalError as exc:
                st.error(str(exc))
            else:
                st.rerun()
    st.caption(SIMULATED_NOTICE)


# ---------- tables ----------

def signals_frame(run: ScenarioRun) -> pd.DataFrame:
    return pd.DataFrame([{"Time": fmt_time(s.sim_time), "Signal": s.label, "Value": s.value, "Source": s.source,
                          "Data origin": s.origin} for s in run.signal_log])


def tools_frame(run: ScenarioRun) -> pd.DataFrame:
    return pd.DataFrame([{"Time": fmt_time(t.timestamp), "Agent state": t.agent_state.value, "Tool": t.tool,
                          "Input": t.input_summary, "Output": t.output_summary, "Reason": t.reason,
                          "Incident": t.incident_id, "Scenario": t.scenario_id} for t in run.tool_invocations])


def provider_frame(run: ScenarioRun) -> pd.DataFrame:
    return pd.DataFrame([{"Time": fmt_time(p.timestamp), "API": p.api, "Request": (
        f"{p.exchange.request.method} {p.exchange.request.path}" if p.exchange else p.method),
        "Status": p.status, "Correlator": p.correlator or "n/a", "Source": p.source_badge or "n/a",
        "Provider": p.provider} for p in run.provider_calls])


def render_provider_calls(run: ScenarioRun, kp: str) -> None:
    df = provider_frame(run)
    if df.empty:
        st.caption("No provider calls yet.")
        return
    st.dataframe(df, hide_index=True, width="stretch")
    options = list(range(len(run.provider_calls)))
    pick = st.selectbox("Show raw request and response", options, key=f"{kp}_prov_pick",
                        format_func=lambda i: f"{run.provider_calls[i].api}: {run.provider_calls[i].status}")
    render_exchange(run.provider_calls[pick].exchange, f"{kp}_prov_{pick}")


def context_frame(run: ScenarioRun) -> pd.DataFrame:
    b = run.evidence
    rows = [
        ("Current assignment", "Matches site" if b.assignment_matches_site else ("Does not match" if b.assignment_known else "Unavailable")),
        ("Approved transport job", ("ACTIVE" if b.transport_active else "NONE ACTIVE") if b.transport_records_available else "Unavailable"),
        ("Maintenance booking", ("ACTIVE" if b.maintenance_active else "NONE ACTIVE") if b.maintenance_records_available else "Unavailable"),
        ("Related assets reachable", f"{b.related_reachable} of {b.related_total}" if b.related_known else "Unavailable"),
        ("Evidence freshness", b.freshness.value),
    ]
    return pd.DataFrame(rows, columns=["Operational context", "Result"])


def actions_frame(repo: Repository, incident_id: str) -> pd.DataFrame:
    return pd.DataFrame([{"Requested": fmt_time(a.requested_at), "Action": label(a.action_type), "Status": label(a.action_status),
                          "Needs approval": "Yes" if a.requires_approval else "No", "Approved by": a.approved_by or "n/a",
                          "Result": a.result_summary, "Simulated": "Yes" if a.simulated else "No"}
                         for a in repo.actions_for(incident_id)])


def audit_frame(repo: Repository, incident_id: Optional[str] = None) -> pd.DataFrame:
    events = repo.audit_for(incident_id) if incident_id else repo.audit
    return pd.DataFrame([{"Time": e.timestamp.strftime("%Y-%m-%d %H:%M:%S"), "Actor": e.actor, "Event": e.event_type,
                          "Summary": e.summary, "Incident": e.incident_id or "", "Scenario": e.scenario_id or "",
                          "Simulated": "Yes" if e.simulated else "No"} for e in events])


def show_frame(df: pd.DataFrame, empty: str) -> None:
    if df.empty:
        st.caption(empty)
    else:
        st.dataframe(df, hide_index=True, width="stretch")


# ---------- scenario runner ----------

def _stage_card(title: str, body_html: str) -> str:
    return f'<div class="rs-card"><h4>{esc(title)}</h4>{body_html}</div>'


def render_chain(repo: Repository, run: ScenarioRun) -> None:
    decision = repo.decisions.get(run.incident_id)
    signal_items = [f"{s.label}: {s.value}" for s in run.signal_log]
    insight = run.insight_text or "Waiting for correlated evidence."
    if decision:
        flag = label(decision.risk_flag) if decision.risk_flag else "No risk flag"
        decision_html = (f"<ul><li><b>{esc(label(decision.classification))}</b></li><li>Risk flag: {esc(flag)}</li>"
                         f"<li>Confidence: {decision.confidence_score}% ({esc(decision.confidence_label.value)})</li>"
                         f"<li>Severity: {esc(decision.severity.value)}</li></ul>")
    else:
        decision_html = "<ul><li>Pending</li></ul>"
    actions = repo.actions_for(run.incident_id)
    action_items = [f"{label(a.action_type)}: {label(a.action_status)}" for a in actions]
    action_html = bullets(action_items, "Pending") + (f'<p style="font-size:.9rem;margin:.3rem 0 0 0"><i>{esc(SIMULATED_NOTICE)}</i></p>' if actions else "")
    outcome_html = bullets(run.outcome_lines, "Available when the run finishes")
    cols = st.columns(5)
    cards = [("Signal", bullets(signal_items, "Waiting for signals")), ("Insight", f"<p style='font-size:1rem'>{esc(insight)}</p>"),
             ("Decision", decision_html), ("Action", action_html), ("Outcome", outcome_html)]
    for col, (title, body) in zip(cols, cards):
        col.markdown(_stage_card(title, body), unsafe_allow_html=True)
    if run.outcome_lines:
        st.caption("Estimated outcomes use configurable demonstration assumptions on synthetic scenarios.")


def render_run_panel(repo: Repository, scenario: ScenarioDefinition, kp: str) -> None:
    sid = scenario.scenario_id
    run = ss.get_run(repo, sid)
    status = run.status if run else RunStatus.NOT_STARTED
    incident = repo.incidents.get(run.incident_id) if run else None
    resolved = incident is not None and incident.status == IncidentStatus.RESOLVED
    can_recheck = bool(run and run.recheck_scheduled and not resolved and status in
                       (RunStatus.WAITING_RECHECK, RunStatus.AWAITING_APPROVAL, RunStatus.COMPLETE))
    stepping = status in (RunStatus.RUNNING, RunStatus.PAUSED)
    names = ["Start" if run is None else "Replay", "Next Step", "Run to Completion", "Pause", "Continue", "Recheck",
             "Review Incident", "Reset"]
    cols = st.columns(len(names))
    clicked: Optional[str] = None
    for idx, (col, name) in enumerate(zip(cols, names)):
        disabled = {
            "Start": False, "Replay": False, "Next Step": not stepping, "Run to Completion": not stepping,
            "Pause": status != RunStatus.RUNNING, "Continue": status != RunStatus.PAUSED,
            "Recheck": not can_recheck, "Review Incident": incident is None, "Reset": run is None,
        }[name]
        if col.button(name, key=f"{kp}_btn_{idx}", disabled=disabled, type="primary" if idx == 0 else "secondary"):
            clicked = name
    if clicked:
        try:
            if clicked in ("Start", "Replay"):
                ss.start_run(repo, sid, auto=True)
            elif clicked == "Next Step":
                ss.pause(repo, sid)
                ss.step_run(repo, sid)
            elif clicked == "Run to Completion":
                ss.run_to_completion(repo, sid)
            elif clicked == "Pause":
                ss.pause(repo, sid)
            elif clicked == "Continue":
                ss.resume(repo, sid)
            elif clicked == "Recheck":
                ss.recheck(repo, sid)
            elif clicked == "Reset":
                ss.reset(repo, sid)
            elif clicked == "Review Incident" and incident is not None:
                repo.selected_incident_id = incident.incident_id
                go_to(PAGE_INCIDENTS)
        except (KeyError, ValueError) as exc:
            logger.exception("Scenario control failed: %s", clicked)
            st.error(f"The action '{clicked}' could not be completed ({type(exc).__name__}). See the server log.")
        else:
            st.rerun()

    run = ss.get_run(repo, sid)
    if run is None:
        st.markdown(f"**{scenario.name}.** {scenario.summary}")
        st.caption(f"Business question: {scenario.business_question}")
        st.info("Press Start to begin. All data is synthetic and every action is simulated.")
        return
    incident = repo.incidents.get(run.incident_id)
    if run.notice:
        note(run.notice, warn=True)
    done, total = min(run.step_index, len(run.plan)), max(1, len(run.plan))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Simulated time", fmt_time(run.sim_time))
    m2.metric("Run status", label(run.status))
    m3.metric("Agent state", label(run.agent_state))
    m4.metric("Progress", f"{done} of {total} steps")
    st.progress(min(1.0, done / total))
    render_chain(repo, run)
    decision = repo.decisions.get(run.incident_id)
    if incident is not None and decision is not None:
        st.markdown(f"**Explanation.** {incident.explanation}")
        if decision.risk_flag:
            note(RISK_FLAG_NOTICE, warn=True)
        if run.pending_action_id:
            st.markdown("---")
            pending = next((a for a in repo.actions_for(incident.incident_id) if a.action_id == run.pending_action_id), None)
            noun = " Escalation" if pending is not None and pending.action_type.value == "SECURITY_ESCALATION" else ""
            render_approval_controls(repo, incident, f"{kp}_appr", f"Approve{noun}", f"Reject{noun}")
        elif incident.approval_status.value in ("APPROVED", "REJECTED"):
            st.success(f"Escalation decision recorded: {incident.approval_status.value.title()}. {SIMULATED_NOTICE}")
    tabs = st.tabs(["Raw signals", "Operational context", "Provider calls", "Agent tool calls", "Confidence and evidence"])
    with tabs[0]:
        show_frame(signals_frame(run), "No signals gathered yet.")
    with tabs[1]:
        show_frame(context_frame(run), "No context checked yet.")
    with tabs[2]:
        render_provider_calls(run, kp)
    with tabs[3]:
        show_frame(tools_frame(run), "No tool calls yet.")
    with tabs[4]:
        if decision:
            render_decision_details(decision, kp)
        else:
            st.caption("Available after classification.")

    if run.auto and run.status == RunStatus.RUNNING:
        time.sleep(repo.step_delay_seconds)
        try:
            ss.step_run(repo, sid)
        except (KeyError, ValueError) as exc:
            logger.exception("Automatic step failed")
            ss.pause(repo, sid)
            st.error(f"The step could not be completed ({type(exc).__name__}). Playback was paused.")
        else:
            st.rerun()
