import json
from datetime import datetime
from typing import Any, Callable, Optional

from siteguard import TELEMATICS_LABEL
from siteguard.agent.states import RUNBOOKS, set_agent_state
from siteguard.decision.correlation import correlate
from siteguard.decision.engine import DecisionEngine
from siteguard.enums import ActionType, ApprovalStatus, Classification, IncidentStatus, NetworkStatus, RunStatus
from siteguard.geo import haversine_m, inside_geofence
from siteguard.models import ProviderCall, ScenarioDefinition, ScenarioRun, SignalItem
from siteguard.providers.base import BaseNetworkProvider, ProviderError
from siteguard.providers.contracts.common import ProviderResult
from siteguard.providers.normalizer import SignalNormalizer
from siteguard.repositories import Repository
from siteguard.services import action_service, explanation_service as ex, incident_service
from siteguard.services import operational_context_service as ctx

ToolResult = tuple[str, str]  # (input_summary, output_summary)


class AgentToolbox:
    """The only operations the agent may perform. Every tool is simulated or read-only."""

    def __init__(self, repo: Repository, run: ScenarioRun, scenario: ScenarioDefinition, provider: BaseNetworkProvider) -> None:
        self.repo, self.run, self.scenario, self.provider = repo, run, scenario, provider
        self.b = run.evidence
        self.asset = repo.assets[scenario.primary_asset_id]
        self.site = repo.sites[scenario.site_id]
        self.dispatch: dict[str, Callable[[], ToolResult]] = {
            name: getattr(self, name) for name in (
                "get_device_connectivity", "check_network_availability", "verify_asset_location",
                "get_optional_telematics_location", "check_asset_assignment", "check_transport_job",
                "check_maintenance_booking", "check_related_assets", "correlate_evidence", "classify_incident",
                "create_operational_exception", "execute_asset_diagnostic", "execute_site_diagnostic",
                "create_simulated_notification", "request_site_manager_confirmation",
                "recommend_field_investigation", "request_security_escalation", "schedule_recheck",
                "perform_recheck", "resolve_incident")}

    # ---- helpers ----
    def _signal(self, label: str, value: str, source: str, origin: str = "Synthetic", synthetic: bool = True) -> None:
        self.run.signal_log.append(SignalItem(label=label, value=value, source=source, sim_time=self.run.sim_time,
                                              synthetic=synthetic, origin=origin))

    def _call(self, api_label: str, method: str, fn: Callable[[], Optional[ProviderResult]]) -> Optional[ProviderResult]:
        try:
            result = fn()
        except ProviderError as exc:
            ex_ = exc.exchange
            self.run.provider_calls.append(ProviderCall(
                timestamp=self.run.sim_time, provider=self.provider.name, api=api_label, method=method,
                status=f"ERROR {exc.code}", summary=exc.safe_message, source_badge=ex_.badge if ex_ else "",
                correlator=ex_.correlator if ex_ else None, exchange=ex_))
            raise
        if result is not None:
            ex_ = result.exchange
            self.run.provider_calls.append(ProviderCall(
                timestamp=self.run.sim_time, provider=self.provider.name, api=api_label, method=method,
                status=f"HTTP {ex_.http_status}", summary=f"{ex_.badge}. Parsed against the contract and normalised.",
                source_badge=ex_.badge, correlator=ex_.correlator, exchange=ex_))
        return result

    def _reference(self, result: ProviderResult) -> datetime:
        """Freshness reference: capture time of recorded or sandbox responses, otherwise the simulated clock."""
        return result.exchange.captured_at or self.run.sim_time

    def _fail(self, label: str, exc: ProviderError) -> str:
        self.b.provider_failures.append(f"{label}: {exc.code}")
        self._signal(label, f"Unavailable ({exc.code}): {exc.safe_message}", label, origin="Provider error", synthetic=False)
        return f"{label} failed with {exc.code}. Evidence marked unavailable; confidence reduced."

    @property
    def _max_age(self) -> int:
        return self.repo.settings.location_max_age_seconds

    # ---- signal tools ----
    def get_device_connectivity(self) -> ToolResult:
        phone = self.asset.phone_number
        inp = f"phoneNumber={phone} (synthetic device identifier)"
        try:
            res = self._call("Loss of Connectivity", "get_device_connectivity",
                             lambda: self.provider.get_device_connectivity(phone))
        except ProviderError as exc:
            return inp, self._fail("Loss of Connectivity", exc)
        sig = SignalNormalizer.connectivity(res.data, self.asset.asset_id, self._reference(res),
                                            self.scenario.connectivity.recent_disconnect_alerts)
        self.b.connectivity_lost, self.b.connectivity_confirmations = sig.lost, sig.confirmations
        self.b.flap_count, self.b.connectivity_age_minutes = sig.flap_count, sig.age_minutes
        if sig.lost:
            since = f" for about {sig.disconnected_minutes:.0f} min" if sig.disconnected_minutes is not None else ""
            text = f"{self.asset.name} unreachable (connectivityStatus {res.data.connectivity_status.value}{since})"
        else:
            text = f"{self.asset.name} connected (connectivityStatus {res.data.connectivity_status.value})"
        if sig.flap_count:
            text += f". {sig.flap_count} disconnect alerts in the last hour (synthetic alert history)"
        self._signal("Loss of Connectivity", text + ".", "Loss of Connectivity", res.exchange.badge)
        return inp, f"{text}. x-correlator {res.correlator}."

    def check_network_availability(self) -> ToolResult:
        s = self.site
        inp = f"suburb={s.suburb}, state={s.state}, postcode={s.postcode}"
        try:
            res = self._call("Network Availability", "get_network_availability",
                             lambda: self.provider.get_network_availability(s.suburb, s.state, s.postcode))
        except ProviderError as exc:
            self.b.network_status = NetworkStatus.UNKNOWN
            return inp, self._fail("Network Availability", exc)
        sig = SignalNormalizer.network(res.data, s.site_id, self._reference(res))
        self.b.network_status, self.b.network_outage_applicable = sig.status, sig.outage_applicable
        self.b.network_age_minutes = sig.age_minutes
        self.run.extras["outage_areas"] = sig.outage_areas
        text = {NetworkStatus.AVAILABLE: "AVAILABLE. No applicable mobile-network outage identified.",
                NetworkStatus.OUTAGE: "OUTAGE. An applicable mobile-network outage is reported.",
                NetworkStatus.DEGRADED: "DEGRADED. Network degradation reported.",
                NetworkStatus.UNKNOWN: "UNKNOWN."}[sig.status]
        if sig.causes:
            text += f" Cause: {'; '.join(sig.causes)}."
        text += f" {sig.summary}"
        self._signal("Network Availability", text, "Network Availability", res.exchange.badge)
        return inp, f"{text} correlation-id {res.correlator}."

    def verify_asset_location(self) -> ToolResult:
        s = self.site
        inp = f"phoneNumber={self.asset.phone_number}, area CIRCLE radius {s.geofence_radius_m} m, maxAge {self._max_age}"
        try:
            res = self._call("Location Verification", "verify_asset_location", lambda: self.provider.verify_asset_location(
                self.asset.phone_number, s.latitude, s.longitude, s.geofence_radius_m, self._max_age))
        except ProviderError as exc:
            return inp, self._fail("Location Verification", exc)
        sig = SignalNormalizer.location(res.data, self.asset.asset_id, self._reference(res), s.geofence_radius_m)
        self.b.location_verified = sig.verified
        self.b.location_age_minutes = sig.age_minutes if sig.verified is not None else None
        when = f", lastLocationTime {sig.last_location_time.strftime('%H:%M:%S UTC')}" if sig.last_location_time else ""
        if sig.verified is None:
            text = f"UNAVAILABLE. Result not decisive ({sig.summary}{when})."
        elif sig.verified:
            text = f"TRUE. Asset verified within its assigned operating area ({sig.summary}{when})."
        else:
            text = f"FALSE. Asset not verified within its assigned operating area ({sig.summary}{when})."
        self._signal("Location Verification", text, "Location Verification", res.exchange.badge)
        return inp, f"{text} x-correlator {res.correlator}."

    def get_optional_telematics_location(self) -> ToolResult:
        inp = f"phoneNumber={self.asset.phone_number}, maxAge {self._max_age} (optional customer data)"
        try:
            res = self._call("Customer telematics", "get_optional_telematics_location",
                             lambda: self.provider.get_optional_telematics_location(self.asset.phone_number, self._max_age))
        except ProviderError as exc:
            return inp, self._fail("Customer telematics", exc)
        obs = SignalNormalizer.telematics(res.data, self.asset.asset_id, self._reference(res)) if res else None
        if obs is None:
            self._signal("Customer telematics", "Not supplied (optional)", "Customer telematics")
            return inp, "No telematics supplied. Evidence continues without it."
        s = self.site
        dist = haversine_m(obs.latitude, obs.longitude, s.latitude, s.longitude)
        inside = inside_geofence(obs.latitude, obs.longitude, s.latitude, s.longitude, s.geofence_radius_m)
        self.b.telematics_observed, self.b.telematics_inside_geofence = True, inside
        self.run.extras["telematics_distance_m"] = round(dist)
        self.run.extras["telematics"] = {"latitude": obs.latitude, "longitude": obs.longitude, "radius_m": obs.radius_m,
                                         "boundary": obs.boundary, "source": res.exchange.badge}
        text = (f"{TELEMATICS_LABEL} ({obs.area_type} area, Location Retrieval-shaped): about {dist / 1000:.1f} km from the "
                f"site centre ({'inside' if inside else 'outside'} geofence). Not a Location Verification result.")
        self._signal("Customer telematics", text, "Customer telematics", res.exchange.badge)
        return inp, text

    # ---- operational context tools ----
    def check_asset_assignment(self) -> ToolResult:
        inp = f"asset_id={self.asset.asset_id}"
        assignment = ctx.get_assignment(self.repo, self.asset.asset_id)
        if assignment is None or "assignment" in self.scenario.records_unavailable:
            return inp, "Assignment record unavailable."
        self.b.assignment_known = True
        self.b.assignment_matches_site = assignment.active and assignment.site_id == self.scenario.site_id
        text = f"Assigned to {self.site.name} ({assignment.project})."
        self._signal("Asset assignment", text, "Operational context")
        return inp, text

    def check_transport_job(self) -> ToolResult:
        inp = f"asset_id={self.asset.asset_id}, at simulated time"
        if "transport" in self.scenario.records_unavailable:
            self._signal("Approved transport job", "UNAVAILABLE (records could not be read)", "Operational context")
            return inp, "Transport records unavailable."
        self.b.transport_records_available = True
        job = ctx.active_transport(self.repo, self.asset.asset_id, self.run.sim_time)
        if job is None:
            self._signal("Approved transport job", "NONE ACTIVE", "Operational context")
            return inp, "NONE ACTIVE."
        self.b.transport_active, self.b.transport_destination = True, job.destination_site_id
        dest = self.repo.sites[job.destination_site_id].name
        text = f"ACTIVE ({job.job_id}) to {dest}. Transport window is current."
        self._signal("Approved transport job", text, "Operational context")
        return inp, text

    def check_maintenance_booking(self) -> ToolResult:
        inp = f"asset_id={self.asset.asset_id}"
        if "maintenance" in self.scenario.records_unavailable:
            self._signal("Maintenance booking", "UNAVAILABLE (records could not be read)", "Operational context")
            return inp, "Maintenance records unavailable."
        self.b.maintenance_records_available = True
        booking = ctx.active_maintenance(self.repo, self.asset.asset_id, self.run.sim_time)
        if booking is None:
            self._signal("Maintenance booking", "NONE ACTIVE", "Operational context")
            return inp, "NONE ACTIVE."
        self.b.maintenance_active = True
        self._signal("Maintenance booking", f"ACTIVE ({booking.booking_id})", "Operational context")
        return inp, f"ACTIVE ({booking.booking_id})."

    def check_related_assets(self) -> ToolResult:
        inp = f"site_id={self.site.site_id}"
        total, reachable, affected = ctx.related_status(self.repo, self.asset.asset_id, self.site.site_id,
                                                        self.scenario.unreachable_asset_ids)
        self.b.related_known, self.b.related_total, self.b.related_reachable = True, total, reachable
        self.b.affected_asset_ids = affected
        text = f"{reachable} of {total} related assets remain reachable." if reachable else f"None of {total} related assets are reachable."
        self._signal("Related site assets", text, "Operational context")
        return inp, text

    def correlate_evidence(self) -> ToolResult:
        correlate(self.b)
        age = f"{self.b.evidence_age_minutes:.0f} min" if self.b.evidence_age_minutes is not None else "unknown"
        text = (f"Freshness {self.b.freshness.value} (oldest signal {age}); {len(self.b.contradictions)} contradiction(s); "
                f"{len(self.b.missing)} missing item(s).")
        self._signal("Evidence freshness", f"{self.b.freshness.value} (oldest signal {age})", "Correlation")
        self.run.insight_text = "Evidence correlated. Applying decision rules."
        return "all gathered signals and context", text

    # ---- classification ----
    def classify_incident(self) -> ToolResult:
        decision = DecisionEngine.decide(self.b, self.run.incident_id, self.repo.next_id("DEC"), self.run.sim_time)
        decision.evidence_for, decision.evidence_against, decision.missing_evidence = ex.build_evidence(decision.classification, self.b)
        self.repo.decisions[self.run.incident_id] = decision
        incident = incident_service.create_incident(self.repo, self.run, self.scenario, decision)
        self.run.classified_at = self.run.sim_time
        self.run.insight_text = ex.insight(decision.classification)
        name, steps = RUNBOOKS[decision.classification.value]
        self.run.selected_runbook = name
        self.run.plan.extend(steps)
        return ("evidence bundle", f"{decision.classification.value}; confidence {decision.confidence_score}% ({decision.confidence_label.value}); "
                f"severity {decision.severity.value}; {decision.selected_rule}. Incident {incident.incident_id} created.")

    # ---- safe actions ----
    def _act(self, action_type: ActionType, payload: dict[str, Any], result: str) -> str:
        reason = f"Runbook: {self.run.selected_runbook}"
        action_service.create_action(self.repo, self.run, action_type, reason, json.dumps(payload, indent=2), result)
        return result

    def create_operational_exception(self) -> ToolResult:
        inc = self.repo.incidents[self.run.incident_id]
        result = "Operational exception created (simulated)."
        payload = {"incident": inc.incident_id, "assets": inc.affected_asset_ids, "classification": inc.classification.value, "simulated": True}
        return "incident summary", self._act(ActionType.OPERATIONAL_EXCEPTION, payload, result)

    def create_simulated_notification(self) -> ToolResult:
        inc = self.repo.incidents[self.run.incident_id]
        self.run.notification_at = self.run.sim_time
        payload = {"to": "fleet-operations (simulated)", "subject": inc.title, "classification": inc.classification.value, "simulated": True}
        return "notification draft", self._act(ActionType.FLEET_NOTIFICATION, payload, "Fleet operations notified through simulation. No real message was sent.")

    def request_site_manager_confirmation(self) -> ToolResult:
        payload = {"to": f"{self.site.name} site manager (simulated)", "question": f"Please confirm the status of {self.asset.name}.", "simulated": True}
        return "confirmation request", self._act(ActionType.SITE_CONFIRMATION_REQUEST, payload, "Site confirmation requested through simulation. Response pending.")

    def execute_asset_diagnostic(self) -> ToolResult:
        text = self.scenario.diagnostic_summary or "Read-only diagnostic completed. No anomalies beyond the reported exception."
        return f"asset_id={self.asset.asset_id} (read-only)", self._act(ActionType.ASSET_DIAGNOSTIC, {"asset": self.asset.asset_id, "mode": "read-only", "simulated": True}, f"Simulated diagnostic: {text}")

    def execute_site_diagnostic(self) -> ToolResult:
        text = self.scenario.diagnostic_summary or "Read-only site diagnostic completed."
        return f"site_id={self.site.site_id} (read-only)", self._act(ActionType.SITE_DIAGNOSTIC, {"site": self.site.site_id, "mode": "read-only", "simulated": True}, f"Simulated diagnostic: {text}")

    def schedule_recheck(self) -> ToolResult:
        self.run.recheck_scheduled = True
        incident = self.repo.incidents[self.run.incident_id]
        if incident.status == IncidentStatus.OPEN:
            incident.status = IncidentStatus.MONITORING
        what = "destination verification" if incident.classification == Classification.PLANNED_ASSET_MOVEMENT else "short-interval recheck"
        return "interval=60 s", self._act(ActionType.RECHECK_SCHEDULED, {"interval_seconds": 60, "purpose": what, "simulated": True}, f"{what.capitalize()} scheduled in 60 seconds.")

    # ---- guarded actions ----
    def recommend_field_investigation(self) -> ToolResult:
        payload = {"asset": self.asset.asset_id, "site": self.site.name, "type": "field investigation", "simulated": True}
        result = "Field investigation recommended. Awaiting human approval. No dispatch occurs."
        self.repo.incidents[self.run.incident_id].current_recommendation = "Field investigation awaiting human approval."
        return "dispatch request draft", self._act(ActionType.FIELD_INVESTIGATION, payload, result)

    def request_security_escalation(self) -> ToolResult:
        payload = {"asset": self.asset.asset_id, "site": self.site.name, "risk_flag": "POSSIBLE_UNAUTHORISED_MOVEMENT",
                   "note": "Risk flag requires operational verification. It is not confirmation of theft or wrongdoing.", "simulated": True}
        self.repo.incidents[self.run.incident_id].current_recommendation = "Security escalation prepared. Awaiting human approval."
        return "escalation package draft", self._act(ActionType.SECURITY_ESCALATION, payload, "Asset-security escalation prepared. Awaiting human approval. Nothing was sent.")

    # ---- recheck and resolution ----
    def perform_recheck(self) -> ToolResult:
        outcomes = self.scenario.recheck_outcomes or ["STILL_EXCEPTION"]
        outcome = outcomes[min(self.run.recheck_count, len(outcomes) - 1)]
        self.run.recheck_count += 1
        self.run.extras["last_recheck_outcome"] = outcome
        text = {"STILL_EXCEPTION": "Recheck: exception persists.",
                "RECOVERED": "Recheck: connectivity restored and condition cleared.",
                "DESTINATION_VERIFIED": "Recheck: asset verified at the destination site."}.get(outcome, "Recheck completed.")
        return f"recheck #{self.run.recheck_count}", text

    def resolve_incident(self) -> ToolResult:
        incident = self.repo.incidents[self.run.incident_id]
        for action in self.repo.actions_for(incident.incident_id):
            if action.action_status.value == "AWAITING_APPROVAL":
                action.action_status = type(action.action_status).CANCELLED
                action.result_summary = "Cancelled because the condition cleared. No action was taken."
        incident.status = IncidentStatus.RESOLVED
        incident.resolved_at = self.run.sim_time
        incident.current_recommendation = "Resolved. No further action."
        if incident.approval_status == ApprovalStatus.PENDING:
            incident.approval_status = ApprovalStatus.NOT_REQUIRED
            incident.requires_approval = False
        self.run.pending_action_id = None
        self.run.status = RunStatus.COMPLETE
        action_service.create_action(self.repo, self.run, ActionType.INCIDENT_RESOLUTION, "Condition cleared.",
                                     json.dumps({"incident": incident.incident_id, "simulated": True}),
                                     "Incident resolved after successful recheck (simulated).")
        set_agent_state(self.repo, self.run, type(self.run.agent_state).RESOLVED)
        return f"incident={incident.incident_id}", "Incident resolved."
