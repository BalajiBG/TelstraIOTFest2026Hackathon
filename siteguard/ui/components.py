import time
from typing import Optional

import pandas as pd
import streamlit as st

from siteguard import (
    DISCLAIMER, PRODUCT_DESCRIPTOR, PRODUCT_NAME, RISK_FLAG_NOTICE, SIMULATED_NOTICE, SYNTHETIC_NOTICE, TAGLINE,
)
from siteguard.app_state import get_repo, reset_all
from siteguard.enums import AppMode, IncidentStatus, RunStatus
from siteguard.logging_config import get_logger
from siteguard.models import DecisionRecord, Incident, ScenarioDefinition, ScenarioRun
from siteguard.repositories import Repository
from siteguard.services import action_service, scenario_service as ss
from siteguard.ui.formatters import badge, bullets, esc, fmt_time, label
from siteguard.ui.styles import apply_styles

logger = get_logger()

PAGE_COMMAND = "app.py"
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
        st.markdown(badge(f"{repo.mode.value} MODE", "teal") + badge("SYNTHETIC DATA", "charcoal"), unsafe_allow_html=True)
        if repo.mode == AppMode.SANDBOX and not repo.settings.sandbox_configured:
            st.warning("Sandbox integration is not configured. Running deterministic Demo Mode.")
        st.caption(DISCLAIMER)
        repo.step_delay_seconds = st.slider("Playback delay per step (s)", 0.2, 2.5, float(repo.step_delay_seconds), 0.1,
                                            key="sidebar_step_delay")
        if st.button("Reset all demo data", key="sidebar_reset_all"):
            reset_all()
            st.rerun()


def render_header(compact: bool = False) -> None:
    repo = get_repo()
    st.markdown(
        f'<div class="rs-hero"><div class="desc">{esc(PRODUCT_DESCRIPTOR)}</div><h1>{esc(PRODUCT_NAME)}</h1>'
        f'<div class="tag">{esc(TAGLINE)}</div></div>', unsafe_allow_html=True)
    st.markdown(badge(f"{repo.mode.value} MODE", "teal") + badge("SYNTHETIC DATA", "charcoal") + badge("SIMULATED ACTIONS", "blue")
                + f' <span style="font-size:.95rem">{esc(DISCLAIMER)}</span>', unsafe_allow_html=True)
    if not compact:
        st.caption(SYNTHETIC_NOTICE)


def note(text: str, warn: bool = False) -> None:
    st.markdown(f'<div class="{"rs-warn" if warn else "rs-note"}">{esc(text)}</div>', unsafe_allow_html=True)


def kpi(column, value: str, text: str) -> None:
    column.markdown(f'<div class="rs-kpi"><div class="v">{esc(value)}</div><div class="l">{esc(text)}</div></div>', unsafe_allow_html=True)


def go_to(page: str) -> None:
    st.switch_page(page)


def telematics_for(repo: Repository, scenario: ScenarioDefinition) -> Optional[dict]:
    spec = scenario.telematics
    if spec is None or not (repo.telematics_enabled or spec.forced):
        return None
    return {"latitude": spec.latitude, "longitude": spec.longitude, "path": [tuple(p) for p in spec.path]}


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
                          "Data": "Synthetic" if s.synthetic else "Provider error"} for s in run.signal_log])


def tools_frame(run: ScenarioRun) -> pd.DataFrame:
    return pd.DataFrame([{"Time": fmt_time(t.timestamp), "Agent state": t.agent_state.value, "Tool": t.tool,
                          "Input": t.input_summary, "Output": t.output_summary, "Reason": t.reason,
                          "Incident": t.incident_id, "Scenario": t.scenario_id} for t in run.tool_invocations])


def provider_frame(run: ScenarioRun) -> pd.DataFrame:
    return pd.DataFrame([{"Time": fmt_time(p.timestamp), "Provider": p.provider, "Method": p.method,
                          "Status": p.status, "Summary": p.summary} for p in run.provider_calls])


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


def render_run_panel(repo: Repository, scenario: ScenarioDefinition, kp: str, judge: bool = False) -> None:
    sid = scenario.scenario_id
    run = ss.get_run(repo, sid)
    status = run.status if run else RunStatus.NOT_STARTED
    incident = repo.incidents.get(run.incident_id) if run else None
    resolved = incident is not None and incident.status == IncidentStatus.RESOLVED
    can_recheck = bool(run and run.recheck_scheduled and not resolved and status in
                       (RunStatus.WAITING_RECHECK, RunStatus.AWAITING_APPROVAL, RunStatus.COMPLETE))
    stepping = status in (RunStatus.RUNNING, RunStatus.PAUSED)
    names = (["Pause Demo", "Continue Demo", "Recheck", "Review Incident", "Replay Demo", "Reset Demo"] if judge else
             ["Start", "Next Step", "Run to Completion", "Pause", "Continue", "Recheck", "Reset"])
    cols = st.columns(len(names))
    clicked: Optional[str] = None
    for idx, (col, name) in enumerate(zip(cols, names)):
        disabled = {
            "Pause Demo": status != RunStatus.RUNNING, "Pause": status != RunStatus.RUNNING,
            "Continue Demo": status != RunStatus.PAUSED, "Continue": status != RunStatus.PAUSED,
            "Recheck": not can_recheck, "Review Incident": incident is None,
            "Replay Demo": run is None, "Reset Demo": run is None, "Reset": run is None,
            "Start": run is not None, "Next Step": not stepping, "Run to Completion": not stepping,
        }[name]
        if col.button(name, key=f"{kp}_btn_{idx}", disabled=disabled):
            clicked = name
    if clicked:
        try:
            if clicked == "Start":
                ss.start_run(repo, sid, auto=True)
            elif clicked == "Replay Demo":
                ss.start_run(repo, sid, auto=True)
            elif clicked == "Next Step":
                ss.pause(repo, sid)
                ss.step_run(repo, sid)
            elif clicked == "Run to Completion":
                ss.run_to_completion(repo, sid)
            elif clicked in ("Pause", "Pause Demo"):
                ss.pause(repo, sid)
            elif clicked in ("Continue", "Continue Demo"):
                ss.resume(repo, sid)
            elif clicked == "Recheck":
                ss.recheck(repo, sid)
            elif clicked in ("Reset", "Reset Demo"):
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
            render_approval_controls(repo, incident, f"{kp}_appr", "Approve Escalation" if judge else "Approve",
                                     "Reject Escalation" if judge else "Reject")
        elif incident.approval_status.value in ("APPROVED", "REJECTED"):
            st.success(f"Escalation decision recorded: {incident.approval_status.value.title()}. {SIMULATED_NOTICE}")
    tabs = st.tabs(["Raw signals", "Operational context", "Provider calls", "Agent tool calls", "Confidence and evidence"])
    with tabs[0]:
        show_frame(signals_frame(run), "No signals gathered yet.")
    with tabs[1]:
        show_frame(context_frame(run), "No context checked yet.")
    with tabs[2]:
        show_frame(provider_frame(run), "No provider calls yet.")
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
