from collections import Counter

import pandas as pd

from siteguard.enums import Classification as C
from siteguard.enums import ConnectivityStatus, HistoricalCause as H, IncidentStatus
from siteguard.models import BusinessMetricSnapshot
from siteguard.repositories import Repository

SIGNAL_TOOLS = {"get_device_connectivity", "check_network_availability", "verify_asset_location",
                "get_optional_telematics_location", "check_asset_assignment", "check_transport_job",
                "check_maintenance_booking", "check_related_assets"}
BASELINE_GROUPS = 2  # one regional outage and one local site failure in the synthetic history


def compute_metrics(repo: Repository, include_baseline: bool = True) -> BusinessMetricSnapshot:
    """Live demo-session metrics, optionally added to the 30-day synthetic baseline history."""
    lost = [e for e in repo.history if e.status == ConnectivityStatus.LOST] if include_baseline else []
    causes = Counter(e.cause for e in lost)
    alerts = len(lost)
    signals = alerts * 4
    correlated = causes[H.REGIONAL_OUTAGE] + causes[H.LOCAL_SITE_FAILURE]
    duplicates = max(0, correlated - BASELINE_GROUPS) if include_baseline else 0
    manual_checks = correlated + causes[H.DEGRADED]
    planned = causes[H.APPROVED_TRANSPORT]
    avoided = planned + causes[H.REGIONAL_OUTAGE]
    recovered = sum(1 for e in lost if e.auto_recovered)
    unexpected = causes[H.UNEXPECTED_LOCATION]
    review = causes[H.UNEXPECTED_LOCATION] + causes[H.DEVICE_EXCEPTION]
    classify_secs: list[float] = []
    notify_secs: list[float] = []
    active_assets: set[str] = set()
    active = 0

    for incident in repo.incidents.values():
        run = repo.runs.get(incident.scenario_id)
        n = max(1, len(incident.affected_asset_ids))
        alerts += n
        cls = incident.classification
        if run is not None:
            signals += sum(1 for t in run.tool_invocations if t.tool in SIGNAL_TOOLS)
            if run.classified_at and run.started_at:
                classify_secs.append((run.classified_at - run.started_at).total_seconds())
            if run.notification_at and run.started_at:
                notify_secs.append((run.notification_at - run.started_at).total_seconds())
        if cls in (C.REGIONAL_NETWORK_OUTAGE, C.LOCAL_SITE_FAILURE):
            correlated += n
            duplicates += n - 1
            manual_checks += n
        if cls == C.PLANNED_ASSET_MOVEMENT:
            planned += 1
            avoided += 1
        elif cls == C.REGIONAL_NETWORK_OUTAGE:
            avoided += n
        elif cls == C.CONNECTIVITY_DEGRADATION:
            avoided += 1
            manual_checks += 1
        if cls == C.UNEXPECTED_ASSET_LOCATION:
            unexpected += 1
        if cls in (C.UNEXPECTED_ASSET_LOCATION, C.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE, C.INSUFFICIENT_EVIDENCE):
            review += 1
        if incident.status == IncidentStatus.RESOLVED:
            recovered += n
        else:
            active += 1
            active_assets.update(incident.affected_asset_ids)

    a = repo.assumptions
    return BusinessMetricSnapshot(
        raw_alerts_processed=alerts, signals_gathered_automatically=signals, alerts_correlated=correlated,
        duplicate_incidents_avoided=duplicates, manual_outage_checks_avoided=manual_checks,
        planned_movements_explained=planned, field_investigations_avoided=avoided,
        manual_minutes_saved=alerts * a["manual_minutes_per_alert"],
        field_cost_avoided_aud=avoided * a["field_investigation_cost_aud"],
        emissions_avoided_kg=avoided * a["field_trip_emissions_kg"],
        mean_time_to_classify_seconds=(sum(classify_secs) / len(classify_secs)) if classify_secs else None,
        automatic_recovery_rate_pct=round(100 * recovered / alerts, 1) if alerts else 0.0,
        unexpected_location_exceptions=unexpected, incidents_referred_for_human_review=review,
        signal_to_notification_seconds=(sum(notify_secs) / len(notify_secs)) if notify_secs else None,
        active_exceptions=active, affected_assets=len(active_assets),
    )


def trend_frame(repo: Repository) -> pd.DataFrame:
    """Daily alert counts for the synthetic 30-day history."""
    rows = [{"date": e.timestamp.date(), "alerts": 1} for e in repo.history if e.status == ConnectivityStatus.LOST]
    if not rows:
        return pd.DataFrame({"date": [], "alerts": []})
    df = pd.DataFrame(rows).groupby("date", as_index=False).sum()
    return df.sort_values("date")


def distribution_frame(repo: Repository) -> pd.DataFrame:
    counts: Counter[str] = Counter()
    for e in repo.history:
        if e.classification is not None:
            counts[e.classification.value] += 1
    for incident in repo.incidents.values():
        counts[incident.classification.value] += 1
    return pd.DataFrame({"classification": list(counts.keys()), "count": list(counts.values())})


def recent_history_frame(repo: Repository, limit: int = 8) -> pd.DataFrame:
    lost = [e for e in repo.history if e.status == ConnectivityStatus.LOST]
    lost = sorted(lost, key=lambda e: e.timestamp, reverse=True)[:limit]
    return pd.DataFrame([{"Time (UTC)": e.timestamp.strftime("%Y-%m-%d %H:%M"), "Asset": e.asset_id,
                          "Classification": e.classification.value if e.classification else "n/a",
                          "Duration (min)": e.duration_minutes, "Data": "Synthetic"} for e in lost])



CAUSE_LABELS: dict[str, str] = {
    "TRANSIENT": "Brief transient drop", "DEGRADED": "Network degradation", "REGIONAL_OUTAGE": "Regional outage",
    "LOCAL_SITE_FAILURE": "Local site failure", "DEVICE_EXCEPTION": "Device exception",
    "APPROVED_TRANSPORT": "Approved transport", "UNEXPECTED_LOCATION": "Unexpected location",
}


def trend_by_cause_frame(repo: Repository) -> pd.DataFrame:
    """Daily unreachable alerts in the synthetic 30-day history, split by underlying cause."""
    rows = [{"date": e.timestamp.date(), "cause": CAUSE_LABELS.get(e.cause.value, e.cause.value), "alerts": 1}
            for e in repo.history if e.status == ConnectivityStatus.LOST]
    if not rows:
        return pd.DataFrame({"date": [], "cause": [], "alerts": []})
    return pd.DataFrame(rows).groupby(["date", "cause"], as_index=False)["alerts"].sum().sort_values("date")


def alerts_by_site_frame(repo: Repository) -> pd.DataFrame:
    counts: Counter[str] = Counter(repo.sites[e.site_id].name for e in repo.history if e.status == ConnectivityStatus.LOST)
    for incident in repo.incidents.values():
        counts[repo.sites[incident.site_id].name] += max(1, len(incident.affected_asset_ids))
    return pd.DataFrame({"site": list(counts.keys()), "alerts": list(counts.values())}).sort_values("alerts")


def site_map_frame(repo: Repository) -> pd.DataFrame:
    """One row per site with device counts, live incident status and 30-day alerts, for the fleet map."""
    lost = Counter(e.site_id for e in repo.history if e.status == ConnectivityStatus.LOST)
    rows = []
    for site in repo.sites.values():
        incidents = [i for i in repo.incidents.values() if i.site_id == site.site_id]
        open_ = [i for i in incidents if i.status != IncidentStatus.RESOLVED]
        pending = [i for i in open_ if i.approval_status.value == "PENDING"]
        affected = {a for i in open_ for a in i.affected_asset_ids}
        status = "Needs decision" if pending else ("Open incident" if open_ else "Normal")
        rows.append({
            "site": site.name, "site_id": site.site_id, "suburb": site.suburb, "state": site.state,
            "postcode": site.postcode, "latitude": site.latitude, "longitude": site.longitude,
            "devices": len(repo.assets_at_site(site.site_id)), "devices_affected": len(affected),
            "open_incidents": len(open_), "awaiting_approval": len(pending), "alerts_30d": lost[site.site_id],
            "status": status,
            "latest": (f"{open_[-1].incident_id} {open_[-1].classification.value.replace('_', ' ').title()}"
                       if open_ else "No open incident"),
        })
    return pd.DataFrame(rows)
