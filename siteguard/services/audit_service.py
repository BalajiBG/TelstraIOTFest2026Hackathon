from datetime import datetime
from typing import Optional

from siteguard.models import AuditEvent
from siteguard.repositories import Repository


def record(repo: Repository, actor: str, event_type: str, summary: str, when: datetime,
           incident_id: Optional[str] = None, scenario_id: Optional[str] = None) -> AuditEvent:
    event = AuditEvent(audit_id=repo.next_id("AUD"), timestamp=when, actor=actor, event_type=event_type,
                       summary=summary, incident_id=incident_id, scenario_id=scenario_id)
    repo.audit.append(event)
    return event
