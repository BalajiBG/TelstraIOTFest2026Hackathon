from siteguard.decision import confidence as conf
from siteguard.enums import Classification as C
from siteguard.models import Asset, DecisionRecord, EvidenceBundle, ScenarioRun, Site
from siteguard.repositories import Repository

CLASS_TITLES: dict[C, str] = {
    C.PLANNED_ASSET_MOVEMENT: "Planned Asset Movement",
    C.REGIONAL_NETWORK_OUTAGE: "Regional Network Outage",
    C.LOCAL_SITE_FAILURE: "Local Site Failure",
    C.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE: "Individual Asset Connectivity Failure",
    C.UNEXPECTED_ASSET_LOCATION: "Unexpected Asset Location",
    C.CONNECTIVITY_DEGRADATION: "Connectivity Degradation",
    C.RECOVERED_TRANSIENT_EVENT: "Recovered Transient Event",
    C.INSUFFICIENT_EVIDENCE: "Insufficient Evidence",
}

_RECOMMENDATIONS: dict[C, str] = {
    C.PLANNED_ASSET_MOVEMENT: "No security action. Verify the asset at its destination.",
    C.REGIONAL_NETWORK_OUTAGE: "Wait for network restoration, then recheck. No field dispatch.",
    C.LOCAL_SITE_FAILURE: "Ask the site manager to check site power and connectivity.",
    C.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE: "Review diagnostics. Field investigation needs human approval.",
    C.UNEXPECTED_ASSET_LOCATION: "Request operational verification. Security escalation needs human approval.",
    C.CONNECTIVITY_DEGRADATION: "Monitor with rechecks. No field dispatch.",
    C.RECOVERED_TRANSIENT_EVENT: "No action. Condition cleared.",
    C.INSUFFICIENT_EVIDENCE: "Human review required. No consequential automation.",
}


def recommendation(c: C) -> str:
    return _RECOMMENDATIONS[c]


def _noun(asset: Asset) -> str:
    return "excavator" if "Excavator" in asset.asset_type else "asset"


def explanation(c: C, b: EvidenceBundle, asset: Asset, site: Site, repo: Repository) -> str:
    noun = _noun(asset)
    if c == C.UNEXPECTED_ASSET_LOCATION:
        return (f"The {noun} became unreachable while mobile-network service remained available. The device could not be "
                "verified inside its assigned operating area, no approved transport or maintenance activity explains the "
                "exception, and other connected assets at the site remain reachable. Resilio classified this as an "
                "unexpected asset-location event requiring operational verification.")
    if c == C.PLANNED_ASSET_MOVEMENT:
        dest = repo.sites.get(b.transport_destination or "")
        return (f"The {noun} became unreachable and could not be verified at {site.name}. An approved transport job to "
                f"{dest.name if dest else 'the destination site'} is active and its window is current, so the movement is expected. "
                "Resilio classified this as planned asset movement. No security incident or field dispatch is needed. "
                "Destination verification is scheduled.")
    if c == C.REGIONAL_NETWORK_OUTAGE:
        return (f"{len(b.affected_asset_ids)} assets became unreachable together while an applicable mobile-network outage was reported. "
                "The outage explains the exceptions, so Resilio grouped them into one operational exception and avoided "
                "separate investigations.")
    if c == C.LOCAL_SITE_FAILURE:
        return (f"{len(b.affected_asset_ids)} assets at {site.name} became unreachable within the correlation window while the "
                "wider network remained available. This points to a local site connectivity or power problem rather than a single device.")
    if c == C.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE:
        return (f"Only the {asset.name} is unreachable. The network is available, related assets are reachable and the location "
                "verifies inside the operating area. This is consistent with an individual telematics-device issue.")
    if c == C.CONNECTIVITY_DEGRADATION:
        return ("Connectivity dropped and recovered repeatedly while the network reported a degraded condition and the location "
                "remained verified. This is consistent with intermittent network degradation.")
    if c == C.RECOVERED_TRANSIENT_EVENT:
        return "The condition cleared before any consequential response and no location risk remains."
    return ("Essential evidence is missing, stale, unavailable or contradictory, so Resilio cannot classify this event safely. "
            "No consequential action was taken and human review is required.")


def insight(c: C) -> str:
    return {
        C.UNEXPECTED_ASSET_LOCATION: "The connectivity exception is inconsistent with the asset's assigned operational context.",
        C.PLANNED_ASSET_MOVEMENT: "The location exception is explained by an approved, current transport record.",
        C.REGIONAL_NETWORK_OUTAGE: "A network-wide condition explains several simultaneous exceptions.",
        C.LOCAL_SITE_FAILURE: "The pattern points to a site-level cause, not individual devices.",
        C.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE: "The evidence isolates the problem to one device.",
        C.CONNECTIVITY_DEGRADATION: "Repeated drops and recoveries match a degraded network, not a movement.",
        C.RECOVERED_TRANSIENT_EVENT: "The condition cleared on its own.",
        C.INSUFFICIENT_EVIDENCE: "The available evidence is not strong enough or consistent enough to decide safely.",
    }[c]


def build_evidence(c: C, b: EvidenceBundle) -> tuple[list[str], list[str], list[str]]:
    """Returns (evidence_for, evidence_against, missing_evidence)."""
    pro: list[str] = []
    con: list[str] = []
    if b.connectivity_lost:
        pro.append(f"Loss of Connectivity: device unreachable ({b.connectivity_confirmations} confirmation(s), {b.flap_count} recent flap(s)).")
    pts, _ = conf._network(c, b)
    if b.network_status.value != "UNKNOWN":
        (pro if pts >= 25 else con).append(f"Network Availability: {b.network_status.value}"
                                           f"{' with an applicable outage' if b.network_outage_applicable else ''}.")
    pts, _ = conf._location(c, b)
    if b.location_verified is not None:
        text = "verified inside the operating area" if b.location_verified else "not verified within the approved area"
        (pro if pts >= 20 else con).append(f"Location Verification: {text}.")
    if b.assignment_known and b.assignment_matches_site:
        pro.append("Current asset assignment still points to this site.")
    if b.transport_records_available:
        if b.transport_active:
            (pro if c == C.PLANNED_ASSET_MOVEMENT else con).append("An approved transport job is active.")
        elif c in (C.UNEXPECTED_ASSET_LOCATION, C.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE):
            pro.append("No approved transport job is active.")
    if b.maintenance_records_available:
        if b.maintenance_active:
            (pro if c == C.PLANNED_ASSET_MOVEMENT else con).append("A maintenance booking is active.")
        elif c in (C.UNEXPECTED_ASSET_LOCATION, C.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE):
            pro.append("No maintenance booking is active.")
    if b.related_known and b.related_total:
        down = b.related_total - b.related_reachable
        text = f"{b.related_reachable} of {b.related_total} related site assets reachable."
        if c in (C.LOCAL_SITE_FAILURE, C.REGIONAL_NETWORK_OUTAGE):
            (pro if down else con).append(f"{down} of {b.related_total} related site assets also unreachable.")
        else:
            (pro if down == 0 else con).append(text)
    if b.evidence_age_minutes is not None:
        (pro if b.freshness.value == "CURRENT" else con).append(
            f"Evidence freshness: {b.freshness.value} (oldest signal {b.evidence_age_minutes:.0f} min).")
    con.extend(b.contradictions)
    if c == C.UNEXPECTED_ASSET_LOCATION:
        con.append("Location Verification is not continuous GPS tracking, so a failed verification does not prove movement.")
    if c == C.INSUFFICIENT_EVIDENCE:
        con.append("Evidence is incomplete or inconsistent, so no consequential action is justified.")
    missing = list(b.missing)
    if c == C.UNEXPECTED_ASSET_LOCATION:
        if not b.telematics_observed:
            missing.append("Customer telematics coordinate not supplied (optional).")
        missing.append("Site manager confirmation (requested through simulation, pending).")
        missing.append("Physical confirmation of the asset's location.")
    if c == C.PLANNED_ASSET_MOVEMENT:
        missing.append("Verification at the destination site (scheduled recheck).")
    return pro, con, missing


def action_summary(run: ScenarioRun, actions: list) -> list[str]:
    lines = []
    for a in actions:
        status = a.action_status.value.replace("_", " ").title()
        lines.append(f"{a.action_type.value.replace('_', ' ').title()}: {status} (simulated)")
    return lines


def outcome_lines(c: C, run: ScenarioRun, repo: Repository) -> list[str]:
    a = repo.assumptions
    minutes, cost, co2 = a["manual_minutes_per_alert"], a["field_investigation_cost_aud"], a["field_trip_emissions_kg"]
    n = max(1, len(run.evidence.affected_asset_ids))
    lines: list[str] = []
    if run.classified_at and run.started_at:
        lines.append(f"Time to classify: {(run.classified_at - run.started_at).total_seconds():.0f} s (simulated clock).")
    if run.notification_at and run.started_at:
        lines.append(f"Signal-to-notification: {(run.notification_at - run.started_at).total_seconds():.0f} s (simulated clock).")
    if c == C.PLANNED_ASSET_MOVEMENT:
        lines += [f"Estimated {minutes:.0f} min manual investigation avoided.",
                  f"Estimated AUD {cost:.0f} field investigation and {co2:.0f} kg CO2e avoided.",
                  "False security escalation prevented."]
    elif c in (C.REGIONAL_NETWORK_OUTAGE, C.LOCAL_SITE_FAILURE):
        lines += [f"{n} alerts correlated into 1 operational exception; {n - 1} duplicate incident(s) avoided.",
                  f"Estimated {minutes * n:.0f} min manual triage avoided."]
        if c == C.REGIONAL_NETWORK_OUTAGE:
            lines.append(f"Estimated AUD {cost * n:.0f} field investigation and {co2 * n:.0f} kg CO2e avoided.")
    elif c == C.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE:
        lines += [f"Estimated {minutes:.0f} min manual triage avoided.", "Field dispatch held for human approval."]
    elif c == C.UNEXPECTED_ASSET_LOCATION:
        lines += [f"Estimated {minutes:.0f} min manual triage avoided.",
                  "Security escalation held for human approval. No field dispatch before verification."]
    elif c == C.CONNECTIVITY_DEGRADATION:
        lines += [f"Estimated AUD {cost:.0f} field investigation avoided while monitoring."]
    elif c == C.INSUFFICIENT_EVIDENCE:
        lines += ["Unsafe automation stopped. Human review requested."]
    else:
        lines += [f"Estimated {minutes:.0f} min manual triage avoided."]
    return lines


def decision_chain(decision: DecisionRecord) -> str:
    flag = decision.risk_flag.value if decision.risk_flag else "None"
    return f"{CLASS_TITLES[decision.classification]} | risk flag: {flag} | confidence {decision.confidence_score}%"
