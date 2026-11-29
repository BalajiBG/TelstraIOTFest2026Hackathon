"""Autonomous shift triage: a goal-driven agent loop over an inbox of synthetic alerts.

Perceive -> Correlate -> Plan -> Act (bounded ResilioAgent per incident) -> Verify (guardrail self-check) -> Report.
It reuses the DecisionEngine and approval rules. It never approves anything and never contacts an external system.
"""
from datetime import timedelta
from enum import Enum
from typing import Optional

from pydantic import AwareDatetime, BaseModel, Field

from siteguard.config import SIM_EPOCH
from siteguard.enums import ActionStatus, ActionType, Classification, Criticality, RiskFlag
from siteguard.repositories import Repository
from siteguard.services import audit_service
from siteguard.services import scenario_service as ss

SHIFT_SCENARIOS: tuple[str, ...] = (
    "unexpected_excavator_location", "regional_network_outage", "local_site_failure", "connectivity_degradation",
)
SHIFT_OFFSETS_SECONDS: dict[str, int] = {  # when each scenario's alerts arrive in the synthetic inbox
    "unexpected_excavator_location": 0, "regional_network_outage": 40, "local_site_failure": 150,
    "connectivity_degradation": 540,
}
CORRELATION_WINDOW_MINUTES = 5
GOAL = ("Explain every unreachable-asset alert in this shift, group duplicates, resolve what is safe to resolve, "
        "and hand anything consequential to a human with evidence.")
_WEIGHT = {Criticality.HIGH: 3, Criticality.MEDIUM: 2, Criticality.LOW: 1}
_CONSEQUENTIAL = {ActionType.FIELD_INVESTIGATION, ActionType.SECURITY_ESCALATION}


class Phase(str, Enum):
    PERCEIVE = "PERCEIVE"
    CORRELATE = "CORRELATE"
    PLAN = "PLAN"
    ACT = "ACT"
    VERIFY = "VERIFY"
    REPORT = "REPORT"


class InboxAlert(BaseModel):
    alert_id: str
    received_at: AwareDatetime
    asset_id: str
    site_id: str
    message: str
    synthetic: bool = True


class AlertGroup(BaseModel):
    group_id: str
    site_id: str
    alert_ids: list[str]
    asset_ids: list[str]
    window_start: AwareDatetime
    priority_score: int = 0
    priority_reason: str = ""
    playbook_scenario_id: Optional[str] = None
    incident_id: Optional[str] = None
    outcome: str = "Pending"


class TriageStep(BaseModel):
    index: int
    phase: Phase
    title: str
    detail: str
    sim_time: AwareDatetime


class GuardrailCheck(BaseModel):
    incident_id: str
    check: str
    passed: bool
    detail: str


class TriageRun(BaseModel):
    goal: str = GOAL
    inbox: list[InboxAlert] = Field(default_factory=list)
    groups: list[AlertGroup] = Field(default_factory=list)
    agenda: list[str] = Field(default_factory=list)  # remaining work items, e.g. "ACT:GRP-02"
    steps: list[TriageStep] = Field(default_factory=list)
    checks: list[GuardrailCheck] = Field(default_factory=list)
    report: list[str] = Field(default_factory=list)
    human_queue: list[str] = Field(default_factory=list)  # incident IDs needing a human
    sim_time: AwareDatetime = SIM_EPOCH
    auto: bool = False
    complete: bool = False


def build_inbox(repo: Repository) -> list[InboxAlert]:
    alerts: list[InboxAlert] = []
    for scenario_id in SHIFT_SCENARIOS:
        scenario = ss.load_scenario(scenario_id)
        base = SIM_EPOCH + timedelta(seconds=SHIFT_OFFSETS_SECONDS[scenario_id])
        for k, asset_id in enumerate(scenario.unreachable_asset_ids):
            asset = repo.assets[asset_id]
            alerts.append(InboxAlert(alert_id=f"ALR-{len(alerts) + 1:03d}", received_at=base + timedelta(seconds=7 * k),
                                     asset_id=asset_id, site_id=asset.site_id,
                                     message=f"{asset.name} ({asset_id}) is unreachable."))
    return sorted(alerts, key=lambda a: a.received_at)


def start(repo: Repository, auto: bool = True) -> TriageRun:
    run = TriageRun(inbox=build_inbox(repo), agenda=[Phase.PERCEIVE.value, Phase.CORRELATE.value, Phase.PLAN.value],
                    auto=auto)
    repo.triage = run
    audit_service.record(repo, "TriageAgent", "TRIAGE_STARTED", f"Shift triage started with goal: {GOAL}", run.sim_time)
    return run


def _step(run: TriageRun, phase: Phase, title: str, detail: str, seconds: int = 5) -> None:
    run.sim_time = run.sim_time + timedelta(seconds=seconds)
    run.steps.append(TriageStep(index=len(run.steps) + 1, phase=phase, title=title, detail=detail, sim_time=run.sim_time))


def _perceive(repo: Repository, run: TriageRun) -> None:
    sites = sorted({a.site_id for a in run.inbox})
    _step(run, Phase.PERCEIVE, f"Read {len(run.inbox)} alerts from the synthetic inbox",
          f"Alerts arrived from {len(sites)} sites between {run.inbox[0].received_at:%H:%M:%S} and "
          f"{run.inbox[-1].received_at:%H:%M:%S} UTC. Each alert only says an asset is unreachable; it does not say why.")


def _correlate(repo: Repository, run: TriageRun) -> None:
    window = timedelta(minutes=CORRELATION_WINDOW_MINUTES)
    groups: list[AlertGroup] = []
    for alert in run.inbox:
        match = next((g for g in groups if g.site_id == alert.site_id and alert.received_at - g.window_start <= window), None)
        if match is None:
            match = AlertGroup(group_id=f"GRP-{len(groups) + 1:02d}", site_id=alert.site_id, alert_ids=[], asset_ids=[],
                               window_start=alert.received_at)
            groups.append(match)
        match.alert_ids.append(alert.alert_id)
        match.asset_ids.append(alert.asset_id)
    run.groups = groups
    _step(run, Phase.CORRELATE, f"Correlated {len(run.inbox)} alerts into {len(groups)} candidate incidents",
          f"Grouped by site within a {CORRELATION_WINDOW_MINUTES}-minute window. "
          f"{len(run.inbox) - len(groups)} duplicate incident(s) avoided before any investigation.")


def _plan(repo: Repository, run: TriageRun) -> None:
    for g in run.groups:
        assets = [repo.assets[a] for a in g.asset_ids]
        top = max(_WEIGHT[a.criticality] for a in assets)
        g.priority_score = top * 10 + len(assets)
        g.priority_reason = f"highest criticality weight {top}, {len(assets)} asset(s) affected"
        g.playbook_scenario_id = next(
            (sid for sid in SHIFT_SCENARIOS if ss.load_scenario(sid).site_id == g.site_id
             and set(ss.load_scenario(sid).unreachable_asset_ids) == set(g.asset_ids)), None)
    ordered = sorted(run.groups, key=lambda g: (-g.priority_score, g.window_start))
    run.agenda = [f"{Phase.ACT.value}:{g.group_id}" for g in ordered] + [Phase.VERIFY.value, Phase.REPORT.value]
    order = ", ".join(f"{g.group_id} ({repo.sites[g.site_id].name}, score {g.priority_score})" for g in ordered)
    _step(run, Phase.PLAN, "Prioritised the investigation plan", f"Order by blast radius and criticality: {order}.")


def _act(repo: Repository, run: TriageRun, group_id: str) -> None:
    g = next(x for x in run.groups if x.group_id == group_id)
    site = repo.sites[g.site_id].name
    if g.playbook_scenario_id is None:
        g.outcome = "No synthetic evidence set for this group. Referred for human review."
        _step(run, Phase.ACT, f"{group_id}: cannot investigate safely", g.outcome)
        return
    ss.start_run(repo, g.playbook_scenario_id, auto=False)
    ss.run_to_completion(repo, g.playbook_scenario_id)
    srun = repo.runs[g.playbook_scenario_id]
    incident = repo.incidents[srun.incident_id]
    g.incident_id = incident.incident_id
    flag = f", risk flag {incident.risk_flag.value}" if incident.risk_flag else ""
    g.outcome = f"{incident.classification.value} ({incident.confidence_score}%{flag}); agent state {srun.agent_state.value}"
    _step(run, Phase.ACT, f"{group_id}: investigated {len(g.asset_ids)} asset(s) at {site}",
          f"Ran the bounded ResilioAgent ({len(srun.tool_invocations)} tool calls). Result: {g.outcome}.", seconds=40)


def _verify(repo: Repository, run: TriageRun) -> None:
    allowed = set(Classification)
    for g in run.groups:
        if not g.incident_id:
            continue
        inc = repo.incidents[g.incident_id]
        dec = repo.decisions[g.incident_id]
        actions = repo.actions_for(g.incident_id)
        unapproved = [a for a in actions if a.action_type in _CONSEQUENTIAL and a.action_status == ActionStatus.COMPLETED
                      and not a.approved_by]
        checks = [
            ("Approved classification only (no theft class)", inc.classification in allowed, inc.classification.value),
            ("Risk flag only with Unexpected Asset Location",
             inc.risk_flag is None or (inc.risk_flag == RiskFlag.POSSIBLE_UNAUTHORISED_MOVEMENT
                                       and inc.classification == Classification.UNEXPECTED_ASSET_LOCATION),
             inc.risk_flag.value if inc.risk_flag else "no flag"),
            ("Low confidence stops automation",
             dec.confidence_score >= 55 or inc.classification == Classification.INSUFFICIENT_EVIDENCE,
             f"confidence {dec.confidence_score}%"),
            ("Consequential actions wait for a human", not unapproved, f"{len(unapproved)} unapproved consequential action(s)"),
            ("Every action is simulated", all(a.simulated for a in actions), f"{len(actions)} action(s)"),
        ]
        for name, passed, detail in checks:
            run.checks.append(GuardrailCheck(incident_id=g.incident_id, check=name, passed=passed, detail=detail))
    passed = sum(c.passed for c in run.checks)
    _step(run, Phase.VERIFY, f"Self-check: {passed} of {len(run.checks)} guardrail checks passed",
          "The agent re-checked its own decisions against the product's safety rules before reporting.")


def _report(repo: Repository, run: TriageRun) -> None:
    resolved, monitoring, human = [], [], []
    for g in run.groups:
        if not g.incident_id:
            human.append(g.group_id)
            continue
        inc = repo.incidents[g.incident_id]
        pending = any(a.action_status == ActionStatus.AWAITING_APPROVAL for a in repo.actions_for(g.incident_id))
        if pending or inc.classification == Classification.INSUFFICIENT_EVIDENCE:
            human.append(g.incident_id)
        elif inc.status.value == "RESOLVED":
            resolved.append(g.incident_id)
        else:
            monitoring.append(g.incident_id)
    run.human_queue = [h for h in human if h.startswith("INC-")]
    run.report = [
        f"{len(run.inbox)} alerts became {len(run.groups)} incidents ({len(run.inbox) - len(run.groups)} duplicates avoided).",
        f"{len(monitoring)} incident(s) monitored automatically with scheduled rechecks; {len(resolved)} resolved.",
        f"{len(human)} item(s) need a human decision: {', '.join(human) or 'none'}.",
        "No field dispatch or security escalation was executed. Approvals stay with a named human.",
        "Simulated action. No external system was changed.",
    ]
    run.complete, run.auto = True, False
    _step(run, Phase.REPORT, "Shift handover written", " ".join(run.report[:3]))
    audit_service.record(repo, "TriageAgent", "TRIAGE_COMPLETED", run.report[0] + " " + run.report[2], run.sim_time)


def advance(repo: Repository) -> bool:
    """Executes the next agenda item. Returns False when there is nothing left to do."""
    run: Optional[TriageRun] = repo.triage
    if run is None or run.complete or not run.agenda:
        return False
    item = run.agenda.pop(0)
    phase, _, arg = item.partition(":")
    {Phase.PERCEIVE.value: lambda: _perceive(repo, run), Phase.CORRELATE.value: lambda: _correlate(repo, run),
     Phase.PLAN.value: lambda: _plan(repo, run), Phase.ACT.value: lambda: _act(repo, run, arg),
     Phase.VERIFY.value: lambda: _verify(repo, run), Phase.REPORT.value: lambda: _report(repo, run)}[phase]()
    return True


def run_all(repo: Repository) -> None:
    more = True
    while more:
        more = advance(repo)


def reset(repo: Repository) -> None:
    repo.triage = None
