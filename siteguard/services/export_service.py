"""CSV exports of synthetic incidents and the audit trail."""
import pandas as pd

from siteguard.repositories import Repository

INCIDENT_COLUMNS = [
    "incident_id", "title", "classification", "risk_flag", "status", "severity", "confidence_score",
    "confidence_label", "created_at", "updated_at", "resolved_at", "site_id", "affected_asset_ids",
    "primary_asset_id", "requires_approval", "approval_status", "scenario_id", "agent_state", "synthetic",
]
AUDIT_COLUMNS = ["timestamp", "actor", "event_type", "summary", "incident_id", "scenario_id", "simulated"]


def incidents_frame(repo: Repository) -> pd.DataFrame:
    rows = [{
        "incident_id": i.incident_id, "title": i.title, "classification": i.classification.value,
        "risk_flag": i.risk_flag.value if i.risk_flag else "", "status": i.status.value, "severity": i.severity.value,
        "confidence_score": i.confidence_score, "confidence_label": i.confidence_label.value,
        "created_at": i.created_at.isoformat(), "updated_at": i.updated_at.isoformat(),
        "resolved_at": i.resolved_at.isoformat() if i.resolved_at else "", "site_id": i.site_id,
        "affected_asset_ids": ";".join(i.affected_asset_ids), "primary_asset_id": i.primary_asset_id,
        "requires_approval": i.requires_approval, "approval_status": i.approval_status.value,
        "scenario_id": i.scenario_id, "agent_state": i.agent_state.value, "synthetic": True,
    } for i in repo.incidents.values()]
    return pd.DataFrame(rows, columns=INCIDENT_COLUMNS)


def audit_frame(repo: Repository) -> pd.DataFrame:
    rows = [{"timestamp": e.timestamp.isoformat(), "actor": e.actor, "event_type": e.event_type, "summary": e.summary,
             "incident_id": e.incident_id or "", "scenario_id": e.scenario_id or "", "simulated": e.simulated}
            for e in repo.audit]
    return pd.DataFrame(rows, columns=AUDIT_COLUMNS)


def incidents_csv(repo: Repository) -> str:
    return incidents_frame(repo).to_csv(index=False)


def audit_csv(repo: Repository) -> str:
    return audit_frame(repo).to_csv(index=False)
