from datetime import timedelta

from siteguard.enums import AgentState as S
from siteguard.models import ScenarioRun

TOOLS: tuple[str, ...] = (
    "get_device_connectivity", "check_network_availability", "verify_asset_location",
    "get_optional_telematics_location", "check_asset_assignment", "check_transport_job",
    "check_maintenance_booking", "check_related_assets", "correlate_evidence", "classify_incident",
    "create_operational_exception", "execute_asset_diagnostic", "execute_site_diagnostic",
    "create_simulated_notification", "request_site_manager_confirmation", "recommend_field_investigation",
    "request_security_escalation", "schedule_recheck", "perform_recheck", "resolve_incident",
)

# tool -> (default state, reason, simulated seconds consumed)
TOOL_META: dict[str, tuple[S, str, int]] = {
    "get_device_connectivity": (S.GATHERING_SIGNALS, "Confirm the unreachable alert with Loss of Connectivity evidence.", 4),
    "check_asset_assignment": (S.CHECKING_OPERATIONAL_CONTEXT, "Identify where the asset is currently assigned to operate.", 3),
    "check_network_availability": (S.GATHERING_SIGNALS, "Check whether a network outage or degradation could explain the exception.", 6),
    "verify_asset_location": (S.GATHERING_SIGNALS, "Verify whether the device is inside its expected operating area.", 8),
    "get_optional_telematics_location": (S.GATHERING_SIGNALS, "Look for optional customer telematics to corroborate (never treated as Location Verification).", 3),
    "check_transport_job": (S.CHECKING_OPERATIONAL_CONTEXT, "Check whether an approved transport job explains movement.", 3),
    "check_maintenance_booking": (S.CHECKING_OPERATIONAL_CONTEXT, "Check whether a maintenance booking explains movement.", 3),
    "check_related_assets": (S.CHECKING_OPERATIONAL_CONTEXT, "Compare with other assets at the same site.", 5),
    "correlate_evidence": (S.CORRELATING_EVIDENCE, "Combine signals, check freshness and look for contradictions.", 2),
    "classify_incident": (S.CLASSIFYING, "Apply the ordered DecisionEngine rules and compute confidence.", 3),
    "create_operational_exception": (S.EXECUTING_SAFE_ACTIONS, "Record an operational exception (safe, simulated).", 4),
    "execute_asset_diagnostic": (S.EXECUTING_SAFE_ACTIONS, "Run a read-only simulated asset diagnostic.", 6),
    "execute_site_diagnostic": (S.EXECUTING_SAFE_ACTIONS, "Run a read-only simulated site diagnostic.", 6),
    "create_simulated_notification": (S.EXECUTING_SAFE_ACTIONS, "Inform fleet operations (simulated, informational only).", 3),
    "request_site_manager_confirmation": (S.EXECUTING_SAFE_ACTIONS, "Ask the site manager to confirm the asset status (simulated).", 2),
    "recommend_field_investigation": (S.AWAITING_APPROVAL, "Field dispatch is consequential and requires human approval.", 2),
    "request_security_escalation": (S.AWAITING_APPROVAL, "Asset-security escalation is consequential and requires human approval.", 2),
    "schedule_recheck": (S.SCHEDULED_FOR_RECHECK, "Schedule a short-interval recheck to confirm whether the condition persists.", 1),
    "perform_recheck": (S.RECHECKING, "Re-evaluate the condition after the recheck interval.", 60),
    "resolve_incident": (S.RESOLVED, "Close the incident because the condition cleared.", 2),
}

INVESTIGATION_PLAN: list[str] = [
    "get_device_connectivity", "check_asset_assignment", "check_network_availability", "verify_asset_location",
    "get_optional_telematics_location", "check_transport_job", "check_maintenance_booking",
    "check_related_assets", "correlate_evidence", "classify_incident",
]

RUNBOOKS: dict[str, tuple[str, list[str]]] = {
    "UNEXPECTED_ASSET_LOCATION": ("Unexpected location: verify, inform, hold escalation for approval", [
        "create_operational_exception", "create_simulated_notification", "request_site_manager_confirmation",
        "schedule_recheck", "request_security_escalation"]),
    "PLANNED_ASSET_MOVEMENT": ("Planned movement: explain, inform, verify at destination", [
        "create_simulated_notification", "schedule_recheck"]),
    "REGIONAL_NETWORK_OUTAGE": ("Regional outage: group alerts, inform, recheck after restoration", [
        "create_operational_exception", "create_simulated_notification", "schedule_recheck"]),
    "LOCAL_SITE_FAILURE": ("Local site failure: site diagnostic, inform, request site confirmation", [
        "execute_site_diagnostic", "create_operational_exception", "create_simulated_notification",
        "request_site_manager_confirmation", "schedule_recheck"]),
    "INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE": ("Individual device failure: diagnostic, recheck, approval-gated field visit", [
        "execute_asset_diagnostic", "create_operational_exception", "create_simulated_notification",
        "schedule_recheck", "recommend_field_investigation"]),
    "CONNECTIVITY_DEGRADATION": ("Degradation: diagnostic, inform, monitor with rechecks", [
        "execute_asset_diagnostic", "create_simulated_notification", "schedule_recheck"]),
    "RECOVERED_TRANSIENT_EVENT": ("Recovered: close incident", ["resolve_incident"]),
    "INSUFFICIENT_EVIDENCE": ("Insufficient evidence: stop automation, request human review", [
        "create_operational_exception", "schedule_recheck", "request_site_manager_confirmation@HUMAN_REVIEW_REQUIRED"]),
}


def set_agent_state(repo, run: ScenarioRun, state: S) -> None:
    """Moves the run (and its incident) to a new agent state and records the transition."""
    run.agent_state = state
    run.state_history.append((run.sim_time, state))
    incident = repo.incidents.get(run.incident_id)
    if incident is not None:
        incident.agent_state = state
        incident.updated_at = run.sim_time


def advance_clock(run: ScenarioRun, seconds: int) -> None:
    run.sim_time = run.sim_time + timedelta(seconds=seconds)
