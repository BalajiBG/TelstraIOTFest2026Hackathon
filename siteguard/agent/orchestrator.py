from siteguard.agent.states import INVESTIGATION_PLAN, TOOL_META, advance_clock, set_agent_state
from siteguard.agent.tools import AgentToolbox
from siteguard.enums import AgentState as S
from siteguard.enums import ApprovalStatus, IncidentStatus, RunStatus
from siteguard.models import AgentToolInvocation, ScenarioDefinition, ScenarioRun, ScenarioStep
from siteguard.providers.base import BaseNetworkProvider
from siteguard.repositories import Repository
from siteguard.services import audit_service
from siteguard.services import explanation_service as ex


def initial_plan() -> list[str]:
    return list(INVESTIGATION_PLAN)


class ResilioAgent:
    """Bounded operational agent. Executes one planned tool per step and never exceeds its tool list."""

    def __init__(self, repo: Repository, run: ScenarioRun, scenario: ScenarioDefinition, provider: BaseNetworkProvider) -> None:
        self.repo, self.run, self.scenario = repo, run, scenario
        self.tools = AgentToolbox(repo, run, scenario, provider)

    def _invoke(self, tool: str, state: S) -> str:
        run = self.run
        _, reason, seconds = TOOL_META[tool]
        advance_clock(run, seconds)
        set_agent_state(self.repo, run, state)
        inp, out = self.tools.dispatch[tool]()
        run.tool_invocations.append(AgentToolInvocation(
            timestamp=run.sim_time, tool=tool, input_summary=inp, output_summary=out, reason=reason,
            agent_state=state, incident_id=run.incident_id, scenario_id=run.scenario_id))
        run.steps.append(ScenarioStep(index=len(run.steps) + 1, label=tool.replace("_", " "), tool=tool,
                                      agent_state=state, sim_time=run.sim_time, output_summary=out))
        audit_service.record(self.repo, "ResilioAgent", f"TOOL_{tool.upper()}", out, run.sim_time,
                             run.incident_id, run.scenario_id)
        return out

    def step(self) -> bool:
        """Runs the next planned tool. Returns False when the plan is exhausted."""
        run = self.run
        if run.step_index >= len(run.plan):
            self._finalize()
            return False
        entry = run.plan[run.step_index]
        tool, _, override = entry.partition("@")
        state = S(override) if override else TOOL_META[tool][0]
        run.status = RunStatus.PAUSED if (not run.auto and run.status == RunStatus.PAUSED) else RunStatus.RUNNING
        self._invoke(tool, state)
        if tool == "classify_incident":
            set_agent_state(self.repo, run, S.SELECTING_RUNBOOK)
        run.step_index += 1
        if run.step_index >= len(run.plan):
            self._finalize()
        return True

    def run_to_end(self) -> None:
        more = True
        while more:
            more = self.step()

    def _finalize(self) -> None:
        run = self.run
        incident = self.repo.incidents.get(run.incident_id)
        if incident is None:
            run.status = RunStatus.COMPLETE
            return
        run.auto = False
        if run.pending_action_id:
            run.status = RunStatus.AWAITING_APPROVAL
        elif incident.status == IncidentStatus.RESOLVED:
            run.status = RunStatus.COMPLETE
        elif run.recheck_scheduled:
            run.status = RunStatus.WAITING_RECHECK
        else:
            run.status = RunStatus.COMPLETE
        decision = self.repo.decisions[run.incident_id]
        run.outcome_lines = ex.outcome_lines(decision.classification, run, self.repo)

    def recheck(self) -> str:
        """Performs a user-triggered recheck. Resolves the incident when the condition has cleared."""
        run = self.run
        incident = self.repo.incidents.get(run.incident_id)
        if incident is None or not run.recheck_scheduled or incident.status == IncidentStatus.RESOLVED:
            return "No recheck is available."
        previous = run.agent_state
        out = self._invoke("perform_recheck", S.RECHECKING)
        outcome = run.extras.get("last_recheck_outcome")
        if outcome in ("RECOVERED", "DESTINATION_VERIFIED"):
            self._invoke("resolve_incident", S.RESOLVED)
            run.outcome_lines = ex.outcome_lines(self.repo.decisions[run.incident_id].classification, run, self.repo)
        else:
            if run.pending_action_id:
                back = S.AWAITING_APPROVAL
            elif incident.approval_status in (ApprovalStatus.APPROVED,) and previous == S.ESCALATED:
                back = S.ESCALATED
            elif incident.status == IncidentStatus.HUMAN_REVIEW:
                back = S.HUMAN_REVIEW_REQUIRED
            else:
                back = S.SCHEDULED_FOR_RECHECK
            set_agent_state(self.repo, run, back)
        return out
