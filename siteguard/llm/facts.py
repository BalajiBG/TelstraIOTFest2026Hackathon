"""Builds the fact packs given to the model. Everything here is read from session state; nothing is inferred."""
from siteguard import RISK_FLAG_NOTICE, SIMULATED_NOTICE
from siteguard.repositories import Repository
from siteguard.ui.formatters import label


def incident_facts(repo: Repository, incident_id: str) -> str:
    inc = repo.incidents[incident_id]
    dec = repo.decisions.get(incident_id)
    asset = repo.assets[inc.primary_asset_id]
    site = repo.sites[inc.site_id]
    lines = [
        f"Incident {inc.incident_id}: {inc.title}",
        f"Asset: {asset.name} ({asset.asset_id}), {asset.mobility.value.lower()}, {asset.criticality.value.lower()} criticality",
        f"Site: {site.name}, {site.suburb} {site.state} {site.postcode}",
        f"Classification: {label(inc.classification)}",
        f"Risk flag: {label(inc.risk_flag) if inc.risk_flag else 'none'}",
        f"Confidence: {inc.confidence_score}% ({inc.confidence_label.value})",
        f"Severity: {inc.severity.value}",
        f"Status: {label(inc.status)}; approval status: {label(inc.approval_status)}",
        f"Explanation: {inc.explanation}",
        f"Current recommendation: {inc.current_recommendation}",
    ]
    if dec:
        lines.append("Confidence factors: " + "; ".join(f"{f.name} {f.points} of {f.max_points}" for f in dec.factors))
        if dec.penalties:
            lines.append("Confidence reductions: " + "; ".join(f"{p.name} {p.points}" for p in dec.penalties))
        lines.append("Evidence for: " + " | ".join(dec.evidence_for or ["none"]))
        lines.append("Evidence against: " + " | ".join(dec.evidence_against or ["none"]))
        lines.append("Missing evidence: " + " | ".join(dec.missing_evidence or ["none"]))
        lines.append(f"Rule applied: {dec.selected_rule}")
    actions = repo.actions_for(incident_id)
    if actions:
        lines.append("Actions (all simulated): " + "; ".join(f"{label(a.action_type)} {label(a.action_status)}" for a in actions))
    run = repo.runs.get(inc.scenario_id)
    if run and run.signal_log:
        lines.append("Signals: " + " | ".join(f"{s.label}: {s.value}" for s in run.signal_log))
    if inc.risk_flag:
        lines.append(RISK_FLAG_NOTICE)
    lines.append(SIMULATED_NOTICE)
    return "\n".join(lines)


def session_facts(repo: Repository) -> str:
    """Overview of the session for open questions: incidents, pending approvals and the 30-day baseline."""
    from siteguard.metrics import compute_metrics  # local import avoids a cycle at module load

    m = compute_metrics(repo)
    lines = [f"Sites: {', '.join(f'{s.name} ({s.suburb} {s.state})' for s in repo.sites.values())}",
             f"Connected assets: {len(repo.assets)}",
             f"30-day synthetic history plus this session: {m.raw_alerts_processed} alerts processed, "
             f"{m.alerts_correlated} correlated, {m.duplicate_incidents_avoided} duplicate incidents avoided, "
             f"{m.planned_movements_explained} planned movements explained, {m.field_investigations_avoided} field "
             f"investigations avoided (estimated), automatic recovery rate {m.automatic_recovery_rate_pct:.0f}%"]
    if not repo.incidents:
        lines.append("No incidents have been investigated in this session yet.")
    for inc in repo.incidents.values():
        lines.append(f"Incident {inc.incident_id}: {label(inc.classification)}, {inc.confidence_score}% confidence, "
                     f"{label(inc.status)}, asset {inc.primary_asset_id} at {repo.sites[inc.site_id].name}. "
                     f"Recommendation: {inc.current_recommendation}")
    pending = [a for a in repo.actions if a.action_status.value == "AWAITING_APPROVAL"]
    lines.append(f"Actions waiting for a human decision: {len(pending)}")
    lines.append("Resilio never classifies theft. Field dispatch and security escalation need a named human approver. "
                 + SIMULATED_NOTICE)
    return "\n".join(lines)


def triage_facts(repo: Repository) -> str:
    run = repo.triage
    lines = [f"Goal: {run.goal}", f"Alerts in inbox: {len(run.inbox)}", f"Incidents after correlation: {len(run.groups)}"]
    for g in run.groups:
        lines.append(f"{g.group_id} at {repo.sites[g.site_id].name}: {len(g.asset_ids)} asset(s) "
                     f"({', '.join(g.asset_ids)}); incident {g.incident_id or 'none'}; outcome {g.outcome}")
    passed = sum(c.passed for c in run.checks)
    lines.append(f"Guardrail checks passed: {passed} of {len(run.checks)}")
    lines.append(f"Needs a human decision: {', '.join(run.human_queue) or 'none'}")
    lines += run.report
    return "\n".join(lines)
