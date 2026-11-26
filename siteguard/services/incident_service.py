from siteguard.enums import Classification as C
from siteguard.enums import IncidentStatus
from siteguard.models import DecisionRecord, Incident, ScenarioDefinition, ScenarioRun
from siteguard.repositories import Repository
from siteguard.services import explanation_service as ex


def create_incident(repo: Repository, run: ScenarioRun, scenario: ScenarioDefinition, decision: DecisionRecord) -> Incident:
    b = run.evidence
    asset = repo.assets[scenario.primary_asset_id]
    site = repo.sites[scenario.site_id]
    status = IncidentStatus.HUMAN_REVIEW if decision.requires_human_review else IncidentStatus.OPEN
    if decision.classification == C.PLANNED_ASSET_MOVEMENT:
        status = IncidentStatus.MONITORING
    incident = Incident(
        incident_id=run.incident_id,
        title=f"{ex.CLASS_TITLES[decision.classification]}: {asset.name} ({asset.asset_id})",
        classification=decision.classification, risk_flag=decision.risk_flag, status=status,
        severity=decision.severity, confidence_score=decision.confidence_score,
        confidence_label=decision.confidence_label, created_at=run.sim_time, updated_at=run.sim_time,
        site_id=site.site_id, affected_asset_ids=list(b.affected_asset_ids), primary_asset_id=asset.asset_id,
        probable_condition=ex.CLASS_TITLES[decision.classification],
        current_recommendation=ex.recommendation(decision.classification),
        requires_approval=False, explanation=ex.explanation(decision.classification, b, asset, site, repo),
        scenario_id=scenario.scenario_id, agent_state=run.agent_state,
    )
    repo.incidents[incident.incident_id] = incident
    return incident
