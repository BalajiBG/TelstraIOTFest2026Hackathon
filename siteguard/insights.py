"""Data-driven insights for the Dashboard. Every statement is computed from session data, never written by hand."""
from collections import Counter

from pydantic import BaseModel

from siteguard.enums import ActionStatus, ConnectivityStatus, HistoricalCause as H
from siteguard.metrics import CAUSE_LABELS
from siteguard.repositories import Repository


class Insight(BaseModel):
    title: str
    detail: str
    kind: str = "info"  # info, success, attention
    source: str = "30-day synthetic history"


def _pct(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "0%"


def dashboard_insights(repo: Repository) -> list[Insight]:
    lost = [e for e in repo.history if e.status == ConnectivityStatus.LOST]
    total = len(lost)
    insights: list[Insight] = []
    pending = [a for a in repo.actions if a.action_status == ActionStatus.AWAITING_APPROVAL]
    if pending:
        ids = sorted({a.incident_id for a in pending})
        insights.append(Insight(kind="attention", source="Live session",
                                title=f"{len(pending)} decision(s) waiting for a human",
                                detail=f"Incidents {', '.join(ids)} have field dispatch or security escalation prepared. "
                                       "Nothing happens until a named approver decides."))
    if not total:
        return insights
    causes = Counter(e.cause for e in lost)
    top_cause, top_n = causes.most_common(1)[0]
    recovered = sum(1 for e in lost if e.auto_recovered)
    insights.append(Insight(title=f"{_pct(top_n, total)} of unreachable alerts were {CAUSE_LABELS[top_cause.value].lower()}s",
                            detail=f"{top_n} of {total} alerts in 30 days. {recovered} alerts ({_pct(recovered, total)}) "
                                   "recovered on their own, so a field visit would have been wasted."))
    explained = causes[H.REGIONAL_OUTAGE] + causes[H.APPROVED_TRANSPORT] + causes[H.DEGRADED]
    insights.append(Insight(kind="success", title=f"{explained} alerts were explained by network or operational context",
                            detail=f"{causes[H.REGIONAL_OUTAGE]} by a regional outage, {causes[H.DEGRADED]} by network "
                                   f"degradation and {causes[H.APPROVED_TRANSPORT]} by approved transport jobs. "
                                   "None of these needed a security response."))
    by_site = Counter(e.site_id for e in lost)
    site_id, site_n = by_site.most_common(1)[0]
    insights.append(Insight(title=f"{repo.sites[site_id].name} generates the most alerts",
                            detail=f"{site_n} of {total} alerts ({_pct(site_n, total)}). Worth reviewing site power "
                                   "and coverage before adding more connected assets there."))
    by_asset = Counter(e.asset_id for e in lost if e.cause in (H.DEVICE_EXCEPTION, H.DEGRADED))
    if by_asset:
        asset_id, asset_n = by_asset.most_common(1)[0]
        insights.append(Insight(title=f"{repo.assets[asset_id].name} ({asset_id}) is the most alert-prone device",
                                detail=f"{asset_n} device or degradation alerts in 30 days. A planned maintenance check "
                                       "could prevent repeat investigations."))
    if causes[H.UNEXPECTED_LOCATION]:
        insights.append(Insight(kind="attention", title=f"{causes[H.UNEXPECTED_LOCATION]} unexpected-location exception in 30 days",
                                detail="Mobile asset not verified within its approved area, with no transport or "
                                       "maintenance record. Always routed to human verification, never treated as theft."))
    return insights
