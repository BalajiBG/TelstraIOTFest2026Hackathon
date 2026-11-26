from siteguard.enums import Freshness, NetworkStatus
from siteguard.models import EvidenceBundle

CURRENT_MAX_MINUTES = 15.0
AGING_MAX_MINUTES = 30.0


def correlate(bundle: EvidenceBundle) -> EvidenceBundle:
    """Derives freshness, contradictions, missing evidence and partial correlation."""
    ages = [a for a in (bundle.connectivity_age_minutes, bundle.network_age_minutes, bundle.location_age_minutes)
            if a is not None]
    bundle.evidence_age_minutes = max(ages) if ages else None
    if bundle.evidence_age_minutes is None:
        bundle.freshness = Freshness.UNKNOWN
    elif bundle.evidence_age_minutes <= CURRENT_MAX_MINUTES:
        bundle.freshness = Freshness.CURRENT
    elif bundle.evidence_age_minutes <= AGING_MAX_MINUTES:
        bundle.freshness = Freshness.AGING
    else:
        bundle.freshness = Freshness.STALE

    contradictions: list[str] = []
    if bundle.telematics_observed and bundle.telematics_inside_geofence is not None:
        if bundle.location_verified is False and bundle.telematics_inside_geofence:
            contradictions.append("Location Verification says not verified, but customer telematics places the asset inside the geofence.")
        if bundle.location_verified is True and not bundle.telematics_inside_geofence:
            contradictions.append("Location Verification says verified, but customer telematics places the asset outside the geofence.")
    bundle.contradictions = contradictions

    missing: list[str] = []
    if bundle.network_status == NetworkStatus.UNKNOWN:
        missing.append("Network Availability evidence is unavailable.")
    if bundle.location_verified is None:
        missing.append("Location Verification result is unavailable.")
    if bundle.connectivity_lost is None:
        missing.append("Loss of Connectivity evidence is unavailable.")
    if not bundle.assignment_known:
        missing.append("Asset assignment record is unavailable.")
    if not bundle.transport_records_available:
        missing.append("Transport job records are unavailable.")
    if not bundle.maintenance_records_available:
        missing.append("Maintenance booking records are unavailable.")
    if not bundle.related_known:
        missing.append("Related site asset status is unavailable.")
    if bundle.freshness == Freshness.STALE:
        missing.append(f"Signals are stale ({bundle.evidence_age_minutes:.0f} minutes old). A fresh verification is needed.")
    bundle.missing = missing

    others_down = max(0, len(bundle.affected_asset_ids) - 1)
    bundle.partial_site_correlation = bool(
        len(bundle.affected_asset_ids) >= 2 and bundle.related_total > 0
        and others_down / bundle.related_total < 0.5
    )
    return bundle
