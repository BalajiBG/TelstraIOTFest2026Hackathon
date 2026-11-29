from typing import Any, Optional

from pydantic import AwareDatetime, BaseModel, Field

from siteguard.providers.contracts.common import ApiExchange

from siteguard.enums import (
    ActionStatus, ActionType, AgentState, ApprovalStatus, Classification, ConfidenceLabel,
    ConnectivityStatus, Criticality, Freshness, HistoricalCause, IncidentStatus, JobStatus,
    LocationStatus, Mobility, NetworkStatus, RiskFlag, RunStatus, Severity,
)


class Site(BaseModel):
    site_id: str
    name: str
    project: str
    region: str
    suburb: str
    state: str
    postcode: str
    latitude: float
    longitude: float
    geofence_radius_m: int
    synthetic: bool = True


class Asset(BaseModel):
    asset_id: str
    name: str
    asset_type: str
    mobility: Mobility
    criticality: Criticality
    site_id: str
    phone_number: str
    device_identifier_label: str = "Synthetic device identifier"
    synthetic: bool = True


class ConnectivityEvent(BaseModel):
    """Historical synthetic connectivity record."""
    event_id: str
    asset_id: str
    site_id: str
    timestamp: AwareDatetime
    status: ConnectivityStatus
    cause: HistoricalCause
    duration_minutes: int = 0
    auto_recovered: bool = False
    classification: Optional[Classification] = None
    synthetic: bool = True


class ConnectivitySignal(BaseModel):
    asset_id: str
    lost: bool
    confirmations: int = 0
    flap_count: int = 0
    observed_at: AwareDatetime
    age_minutes: float = 0.0
    disconnected_minutes: Optional[float] = None
    reason: Optional[str] = None
    source: str = "Loss of Connectivity"


class NetworkSignal(BaseModel):
    site_id: str
    status: NetworkStatus
    outage_applicable: bool = False
    observed_at: AwareDatetime
    age_minutes: Optional[float] = None
    current_count: int = 0
    planned_count: int = 0
    past_count: int = 0
    causes: list[str] = Field(default_factory=list)
    outage_areas: list[list[tuple[float, float]]] = Field(default_factory=list)
    summary: str = ""
    source: str = "Network Availability"


class LocationVerification(BaseModel):
    asset_id: str
    status: LocationStatus
    verified: Optional[bool] = None
    verification_result: str = ""
    last_location_time: Optional[AwareDatetime] = None
    match_rate: Optional[float] = None
    observed_at: AwareDatetime
    age_minutes: Optional[float] = None
    radius_m: int = 0
    summary: str = ""
    source: str = "Location Verification"


class TelematicsObservation(BaseModel):
    """Optional customer-side coordinate shaped like a Location Retrieval response. Never Location Verification."""
    asset_id: str
    latitude: float
    longitude: float
    area_type: str = "CIRCLE"
    radius_m: Optional[float] = None
    boundary: list[tuple[float, float]] = Field(default_factory=list)
    observed_at: AwareDatetime
    age_minutes: Optional[float] = None
    label: str = "Synthetic customer telematics data"
    source: str = "Customer telematics (optional, synthetic)"


class AssetAssignment(BaseModel):
    asset_id: str
    site_id: str
    project: str
    assigned_from: AwareDatetime
    active: bool = True


class TransportJob(BaseModel):
    job_id: str
    asset_id: str
    origin_site_id: str
    destination_site_id: str
    window_start: AwareDatetime
    window_end: AwareDatetime
    status: JobStatus
    scenario_id: Optional[str] = None


class MaintenanceBooking(BaseModel):
    booking_id: str
    asset_id: str
    site_id: str
    window_start: AwareDatetime
    window_end: AwareDatetime
    status: JobStatus
    description: str = ""
    scenario_id: Optional[str] = None


class ConfidenceFactor(BaseModel):
    name: str
    points: int
    max_points: int
    note: str = ""


class DecisionRecord(BaseModel):
    decision_id: str
    incident_id: str
    classification: Classification
    risk_flag: Optional[RiskFlag] = None
    severity: Severity
    confidence_score: int
    confidence_label: ConfidenceLabel
    selected_rule: str
    rule_trace: list[str] = Field(default_factory=list)
    factors: list[ConfidenceFactor] = Field(default_factory=list)
    penalties: list[ConfidenceFactor] = Field(default_factory=list)
    evidence_for: list[str] = Field(default_factory=list)
    evidence_against: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    requires_human_review: bool = False
    decided_at: AwareDatetime


class Incident(BaseModel):
    incident_id: str
    title: str
    classification: Classification
    risk_flag: Optional[RiskFlag] = None
    status: IncidentStatus
    severity: Severity
    confidence_score: int
    confidence_label: ConfidenceLabel
    created_at: AwareDatetime
    updated_at: AwareDatetime
    resolved_at: Optional[AwareDatetime] = None
    site_id: str
    affected_asset_ids: list[str]
    primary_asset_id: str
    probable_condition: str
    current_recommendation: str
    requires_approval: bool = False
    approval_status: ApprovalStatus = ApprovalStatus.NOT_REQUIRED
    explanation: str
    scenario_id: str
    agent_state: AgentState


class ActionRecord(BaseModel):
    action_id: str
    incident_id: str
    action_type: ActionType
    action_status: ActionStatus
    requested_at: AwareDatetime
    completed_at: Optional[AwareDatetime] = None
    requires_approval: bool = False
    approved_by: Optional[str] = None
    approval_time: Optional[AwareDatetime] = None
    approval_comment: Optional[str] = None
    payload_preview: str = ""
    result_summary: str = ""
    reason: str = ""
    agent_state: AgentState
    simulated: bool = True


class AuditEvent(BaseModel):
    audit_id: str
    timestamp: AwareDatetime
    actor: str
    event_type: str
    summary: str
    incident_id: Optional[str] = None
    scenario_id: Optional[str] = None
    simulated: bool = True


class AgentToolInvocation(BaseModel):
    timestamp: AwareDatetime
    tool: str
    input_summary: str
    output_summary: str
    reason: str
    agent_state: AgentState
    incident_id: str
    scenario_id: str


class ProviderCall(BaseModel):
    timestamp: AwareDatetime
    provider: str
    api: str = ""
    method: str
    status: str
    summary: str
    source_badge: str = ""
    correlator: Optional[str] = None
    exchange: Optional[ApiExchange] = None


class BusinessMetricSnapshot(BaseModel):
    raw_alerts_processed: int = 0
    signals_gathered_automatically: int = 0
    alerts_correlated: int = 0
    duplicate_incidents_avoided: int = 0
    manual_outage_checks_avoided: int = 0
    planned_movements_explained: int = 0
    field_investigations_avoided: int = 0
    manual_minutes_saved: float = 0.0
    field_cost_avoided_aud: float = 0.0
    emissions_avoided_kg: float = 0.0
    mean_time_to_classify_seconds: Optional[float] = None
    automatic_recovery_rate_pct: float = 0.0
    unexpected_location_exceptions: int = 0
    incidents_referred_for_human_review: int = 0
    signal_to_notification_seconds: Optional[float] = None
    active_exceptions: int = 0
    affected_assets: int = 0


# ---- Scenario definition (loaded from JSON) ----

class ConnectivitySpec(BaseModel):
    """Loss of Connectivity fixture name plus the synthetic count of recent disconnect alerts."""
    fixture: str = "CONNECTIVITY_DISCONNECTED"
    recent_disconnect_alerts: int = 0


class NetworkSpec(BaseModel):
    fixture: str = "NO_NETWORK_AVAILABILITY_RECORDS"


class LocationSpec(BaseModel):
    fixture: str = "VERIFICATION_FALSE"


class TelematicsSpec(BaseModel):
    """Location Retrieval-shaped fixture used only as synthetic customer telematics."""
    fixture: str
    forced: bool = False


class OperationalRecordSpec(BaseModel):
    destination_site_id: Optional[str] = None
    start_offset_minutes: int = -30
    end_offset_minutes: int = 180
    description: str = ""


class ScenarioDefinition(BaseModel):
    scenario_id: str
    number: int
    name: str
    summary: str
    business_question: str
    primary_asset_id: str
    site_id: str
    expected_classification: Classification
    unreachable_asset_ids: list[str]
    connectivity: ConnectivitySpec = Field(default_factory=ConnectivitySpec)
    network: NetworkSpec = Field(default_factory=NetworkSpec)
    location: LocationSpec = Field(default_factory=LocationSpec)
    telematics: Optional[TelematicsSpec] = None
    transport_job: Optional[OperationalRecordSpec] = None
    maintenance_booking: Optional[OperationalRecordSpec] = None
    records_unavailable: list[str] = Field(default_factory=list)
    prior_similar_events: int = 0
    recheck_outcomes: list[str] = Field(default_factory=lambda: ["STILL_EXCEPTION"])
    diagnostic_summary: str = ""
    comparison_note: str = ""


class ScenarioStep(BaseModel):
    index: int
    label: str
    tool: str
    agent_state: AgentState
    sim_time: AwareDatetime
    output_summary: str


class SignalItem(BaseModel):
    label: str
    value: str
    source: str
    sim_time: AwareDatetime
    synthetic: bool = True
    origin: str = "Synthetic"


class EvidenceBundle(BaseModel):
    asset_id: str
    site_id: str
    mobility: Mobility = Mobility.MOBILE
    connectivity_lost: Optional[bool] = None
    connectivity_confirmations: int = 0
    flap_count: int = 0
    connectivity_age_minutes: Optional[float] = None
    network_status: NetworkStatus = NetworkStatus.UNKNOWN
    network_outage_applicable: bool = False
    network_age_minutes: Optional[float] = None
    location_verified: Optional[bool] = None
    location_age_minutes: Optional[float] = None
    assignment_known: bool = False
    assignment_matches_site: Optional[bool] = None
    transport_records_available: bool = False
    transport_active: bool = False
    transport_destination: Optional[str] = None
    maintenance_records_available: bool = False
    maintenance_active: bool = False
    related_known: bool = False
    related_total: int = 0
    related_reachable: int = 0
    affected_asset_ids: list[str] = Field(default_factory=list)
    recovered: bool = False
    prior_similar_events: int = 0
    telematics_inside_geofence: Optional[bool] = None
    telematics_observed: bool = False
    provider_failures: list[str] = Field(default_factory=list)
    fallback_used: bool = False
    contradictions: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    partial_site_correlation: bool = False
    evidence_age_minutes: Optional[float] = None
    freshness: Freshness = Freshness.UNKNOWN


class ScenarioRun(BaseModel):
    scenario_id: str
    incident_id: str
    status: RunStatus = RunStatus.NOT_STARTED
    auto: bool = False
    plan: list[str] = Field(default_factory=list)
    step_index: int = 0
    sim_time: AwareDatetime
    started_at: Optional[AwareDatetime] = None
    agent_state: AgentState = AgentState.READY
    state_history: list[tuple[AwareDatetime, AgentState]] = Field(default_factory=list)
    evidence: EvidenceBundle
    steps: list[ScenarioStep] = Field(default_factory=list)
    signal_log: list[SignalItem] = Field(default_factory=list)
    provider_calls: list[ProviderCall] = Field(default_factory=list)
    tool_invocations: list[AgentToolInvocation] = Field(default_factory=list)
    selected_runbook: str = ""
    classified_at: Optional[AwareDatetime] = None
    notification_at: Optional[AwareDatetime] = None
    recheck_scheduled: bool = False
    recheck_count: int = 0
    pending_action_id: Optional[str] = None
    insight_text: str = ""
    outcome_lines: list[str] = Field(default_factory=list)
    notice: str = ""
    extras: dict[str, Any] = Field(default_factory=dict)
