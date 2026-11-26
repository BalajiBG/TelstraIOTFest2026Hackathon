import json
from datetime import timedelta
from functools import lru_cache
from typing import Optional

from siteguard.agent.orchestrator import ResilioAgent, initial_plan
from siteguard.agent.states import set_agent_state
from siteguard.config import SCENARIO_DIR, SIM_EPOCH
from siteguard.enums import AgentState, JobStatus, RunStatus
from siteguard.models import (
    EvidenceBundle, MaintenanceBooking, ScenarioDefinition, ScenarioRun, TransportJob,
)
from siteguard.providers.factory import ProviderFactory
from siteguard.repositories import Repository
from siteguard.services import audit_service

SCENARIO_FILES: list[str] = [
    "unexpected_excavator_location", "approved_equipment_transfer", "regional_network_outage",
    "local_site_failure", "individual_asset_failure", "connectivity_degradation", "insufficient_evidence",
]

def load_scenario(scenario_key: str) -> ScenarioDefinition:
    """Finds a scenario by scenario_id or name."""
    for scenario in list_scenarios():
        if scenario_key in (scenario.scenario_id, scenario.name):
            return scenario
    raise KeyError(f"Unknown scenario: {scenario_key}")


@lru_cache(maxsize=1)
def _load_all() -> tuple[ScenarioDefinition, ...]:
    items = []
    for name in SCENARIO_FILES:
        path = SCENARIO_DIR / f"{name}.json"
        items.append(ScenarioDefinition.model_validate(json.loads(path.read_text(encoding="utf-8-sig"))))
    return tuple(sorted(items, key=lambda s: s.number))


def list_scenarios() -> list[ScenarioDefinition]:
    return list(_load_all())


def get_run(repo: Repository, scenario_id: str) -> Optional[ScenarioRun]:
    return repo.runs.get(scenario_id)


def start_run(repo: Repository, scenario_id: str, auto: bool = True) -> ScenarioRun:
    """Creates a fresh run. Any previous data for the scenario is removed first (replay)."""
    scenario = load_scenario(scenario_id)
    repo.remove_scenario_data(scenario_id)
    count = repo.run_counters.get(scenario_id, 0) + 1
    repo.run_counters[scenario_id] = count
    asset = repo.assets[scenario.primary_asset_id]
    start = SIM_EPOCH
    run = ScenarioRun(
        scenario_id=scenario_id, incident_id=f"INC-S{scenario.number}-{count:02d}", status=RunStatus.RUNNING,
        auto=auto, plan=initial_plan(), sim_time=start, started_at=start,
        evidence=EvidenceBundle(asset_id=asset.asset_id, site_id=scenario.site_id, mobility=asset.mobility,
                                prior_similar_events=scenario.prior_similar_events),
    )
    if scenario.transport_job is not None:
        spec = scenario.transport_job
        repo.transport_jobs.append(TransportJob(
            job_id=f"TJ-SCN-{scenario.number:02d}", asset_id=asset.asset_id, origin_site_id=scenario.site_id,
            destination_site_id=spec.destination_site_id or scenario.site_id,
            window_start=start + timedelta(minutes=spec.start_offset_minutes),
            window_end=start + timedelta(minutes=spec.end_offset_minutes), status=JobStatus.ACTIVE, scenario_id=scenario_id))
    if scenario.maintenance_booking is not None:
        spec = scenario.maintenance_booking
        repo.maintenance_bookings.append(MaintenanceBooking(
            booking_id=f"MB-SCN-{scenario.number:02d}", asset_id=asset.asset_id, site_id=scenario.site_id,
            window_start=start + timedelta(minutes=spec.start_offset_minutes),
            window_end=start + timedelta(minutes=spec.end_offset_minutes), status=JobStatus.ACTIVE,
            description=spec.description, scenario_id=scenario_id))
    repo.runs[scenario_id] = run
    set_agent_state(repo, run, AgentState.EVENT_RECEIVED)
    audit_service.record(repo, "system", "ALERT_RECEIVED",
                         f"Alert received: {asset.asset_id} is unreachable (synthetic scenario: {scenario.name}).",
                         start, run.incident_id, scenario_id)
    return run


def _agent(repo: Repository, run: ScenarioRun) -> ResilioAgent:
    scenario = load_scenario(run.scenario_id)
    provider, notice = ProviderFactory.create(repo.mode, repo.settings, scenario, repo.telematics_enabled)
    run.notice = notice
    return ResilioAgent(repo, run, scenario, provider)


def step_run(repo: Repository, scenario_id: str) -> bool:
    run = repo.runs.get(scenario_id)
    if run is None or run.status in (RunStatus.AWAITING_APPROVAL, RunStatus.WAITING_RECHECK, RunStatus.COMPLETE):
        return False
    return _agent(repo, run).step()


def run_to_completion(repo: Repository, scenario_id: str) -> None:
    run = repo.runs.get(scenario_id)
    if run is not None and run.status in (RunStatus.RUNNING, RunStatus.PAUSED):
        _agent(repo, run).run_to_end()


def pause(repo: Repository, scenario_id: str) -> None:
    run = repo.runs.get(scenario_id)
    if run is not None and run.status == RunStatus.RUNNING:
        run.auto, run.status = False, RunStatus.PAUSED


def resume(repo: Repository, scenario_id: str) -> None:
    run = repo.runs.get(scenario_id)
    if run is not None and run.status in (RunStatus.PAUSED, RunStatus.RUNNING):
        run.auto, run.status = True, RunStatus.RUNNING


def recheck(repo: Repository, scenario_id: str) -> str:
    run = repo.runs.get(scenario_id)
    if run is None:
        return "Start the scenario first."
    return _agent(repo, run).recheck()


def reset(repo: Repository, scenario_id: str) -> None:
    repo.remove_scenario_data(scenario_id)
    audit_service.record(repo, "system", "SCENARIO_RESET", "Scenario reset by user.", SIM_EPOCH, None, scenario_id)
