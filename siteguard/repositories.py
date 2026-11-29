from dataclasses import dataclass, field
from typing import Any, Optional

from siteguard.config import Settings, load_settings
from siteguard.enums import AppMode
from siteguard.models import (
    ActionRecord, Asset, AssetAssignment, AuditEvent, ConnectivityEvent, DecisionRecord, Incident,
    MaintenanceBooking, ScenarioRun, Site, TransportJob,
)
from siteguard import data_loader as data

DEFAULT_ASSUMPTIONS: dict[str, float] = {
    "manual_minutes_per_alert": 20.0,
    "field_investigation_cost_aud": 500.0,
    "field_trip_emissions_kg": 35.0,
}


@dataclass
class Repository:
    """In-memory runtime store held in Streamlit session state. Rebuilt per session."""
    sites: dict[str, Site]
    assets: dict[str, Asset]
    assignments: dict[str, AssetAssignment]
    transport_jobs: list[TransportJob]
    maintenance_bookings: list[MaintenanceBooking]
    history: list[ConnectivityEvent]
    settings: Settings
    mode: AppMode = AppMode.DEMO
    telematics_enabled: bool = False
    step_delay_seconds: float = 1.1
    assumptions: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_ASSUMPTIONS))
    incidents: dict[str, Incident] = field(default_factory=dict)
    decisions: dict[str, DecisionRecord] = field(default_factory=dict)
    actions: list[ActionRecord] = field(default_factory=list)
    audit: list[AuditEvent] = field(default_factory=list)
    runs: dict[str, ScenarioRun] = field(default_factory=dict)
    run_counters: dict[str, int] = field(default_factory=dict)
    counters: dict[str, int] = field(default_factory=dict)
    selected_scenario_id: str = "unexpected_excavator_location"
    selected_incident_id: Optional[str] = None
    triage: Optional[Any] = None  # TriageRun from siteguard.agent.triage
    llm_enabled: bool = True  # user toggle; only effective when the LLM is configured
    llm_cache: dict[str, Any] = field(default_factory=dict)  # prompt hash -> LLMResult (session only)
    llm_usage: dict[str, Any] = field(default_factory=dict)  # calls, tokens, rejected, errors
    narrations: dict[str, Any] = field(default_factory=dict)  # cached briefings and handovers
    chat: list[Any] = field(default_factory=list)  # ChatTurn items from siteguard.assistant.models

    def next_id(self, prefix: str) -> str:
        self.counters[prefix] = self.counters.get(prefix, 0) + 1
        return f"{prefix}-{self.counters[prefix]:04d}"

    def assets_at_site(self, site_id: str) -> list[Asset]:
        return [a for a in self.assets.values() if a.site_id == site_id]

    def actions_for(self, incident_id: str) -> list[ActionRecord]:
        return [a for a in self.actions if a.incident_id == incident_id]

    def audit_for(self, incident_id: str) -> list[AuditEvent]:
        return [e for e in self.audit if e.incident_id == incident_id]

    def remove_scenario_data(self, scenario_id: str) -> None:
        ids = [i for i, inc in self.incidents.items() if inc.scenario_id == scenario_id]
        for incident_id in ids:
            self.incidents.pop(incident_id, None)
            self.decisions.pop(incident_id, None)
        self.actions = [a for a in self.actions if a.incident_id not in ids]
        self.transport_jobs = [j for j in self.transport_jobs if j.scenario_id != scenario_id]
        self.maintenance_bookings = [m for m in self.maintenance_bookings if m.scenario_id != scenario_id]
        self.runs.pop(scenario_id, None)
        if self.selected_incident_id in ids:
            self.selected_incident_id = None


def new_repository() -> Repository:
    """Builds the session baseline from the committed files in data/synthetic/."""
    return Repository(
        sites={s.site_id: s for s in data.load_sites()},
        assets={a.asset_id: a for a in data.load_assets()},
        assignments=data.load_assignments(),
        transport_jobs=data.load_transport_jobs(),
        maintenance_bookings=data.load_maintenance_bookings(),
        history=data.load_history(),
        settings=load_settings(),
    )
