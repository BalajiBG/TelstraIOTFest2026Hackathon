from datetime import timedelta
from typing import Optional

from siteguard.agent.approvals import assert_allowed, needs_approval
from siteguard.agent.states import set_agent_state
from siteguard.enums import ActionStatus, ActionType, AgentState, ApprovalStatus, IncidentStatus, RunStatus
from siteguard.models import ActionRecord, ScenarioRun
from siteguard.repositories import Repository
from siteguard.services import audit_service


class ApprovalError(Exception):
    """Raised for invalid approval requests. The message is safe to display."""


def create_action(repo: Repository, run: ScenarioRun, action_type: ActionType, reason: str,
                  payload_preview: str, result_summary: str) -> ActionRecord:
    assert_allowed(action_type)
    gated = needs_approval(action_type)
    action = ActionRecord(
        action_id=repo.next_id("ACT"), incident_id=run.incident_id, action_type=action_type,
        action_status=ActionStatus.AWAITING_APPROVAL if gated else ActionStatus.COMPLETED,
        requested_at=run.sim_time, completed_at=None if gated else run.sim_time, requires_approval=gated,
        payload_preview=payload_preview, result_summary=result_summary, reason=reason,
        agent_state=run.agent_state, simulated=True,
    )
    repo.actions.append(action)
    incident = repo.incidents.get(run.incident_id)
    if gated and incident is not None:
        incident.requires_approval = True
        incident.approval_status = ApprovalStatus.PENDING
        incident.status = IncidentStatus.AWAITING_APPROVAL
        run.pending_action_id = action.action_id
    audit_service.record(repo, "ResilioAgent", f"ACTION_{action_type.value}",
                         f"{action_type.value} {'awaiting human approval' if gated else 'completed'} (simulated).",
                         run.sim_time, run.incident_id, run.scenario_id)
    return action


def decide_approval(repo: Repository, action_id: str, approve: bool, approver: str, comment: str) -> ActionRecord:
    approver = approver.strip()
    if not approver:
        raise ApprovalError("Enter an approver name before approving or rejecting.")
    action: Optional[ActionRecord] = next((a for a in repo.actions if a.action_id == action_id), None)
    if action is None or action.action_status != ActionStatus.AWAITING_APPROVAL:
        raise ApprovalError("This action is not awaiting approval.")
    incident = repo.incidents[action.incident_id]
    run = repo.runs.get(incident.scenario_id)
    now = (run.sim_time if run else incident.updated_at) + timedelta(seconds=30)
    label = action.action_type.value.replace("_", " ").title()
    action.approved_by, action.approval_time, action.approval_comment = approver, now, comment.strip() or None
    if approve:
        action.action_status = ActionStatus.COMPLETED
        action.completed_at = now
        action.result_summary = f"{label} approved by {approver}. Simulated action. No external system was changed."
        incident.approval_status = ApprovalStatus.APPROVED
        incident.status = IncidentStatus.ESCALATED
        incident.current_recommendation = f"{label} approved (simulated). Continue operational verification."
        state = AgentState.ESCALATED if action.action_type == ActionType.SECURITY_ESCALATION else AgentState.SCHEDULED_FOR_RECHECK
    else:
        action.action_status = ActionStatus.REJECTED
        action.completed_at = now
        action.result_summary = f"{label} rejected by {approver}. No escalation was made."
        incident.approval_status = ApprovalStatus.REJECTED
        incident.status = IncidentStatus.MONITORING
        incident.current_recommendation = f"{label} rejected. Continue monitoring and recheck."
        state = AgentState.SCHEDULED_FOR_RECHECK
    incident.updated_at = now
    if run is not None:
        run.sim_time = now
        run.pending_action_id = None
        run.status = RunStatus.WAITING_RECHECK if run.recheck_scheduled else RunStatus.COMPLETE
        run.auto = False
        set_agent_state(repo, run, state)
    audit_service.record(repo, f"human:{approver}", "APPROVAL_APPROVED" if approve else "APPROVAL_REJECTED",
                         f"{label} {'approved' if approve else 'rejected'}. Comment: {action.approval_comment or 'none'}. Simulated.",
                         now, incident.incident_id, incident.scenario_id)
    return action
