"""Maps contract responses to internal signal models. The only place contract values are interpreted."""
from datetime import datetime
from typing import Optional

from siteguard.enums import LocationStatus, NetworkStatus
from siteguard.models import ConnectivitySignal, LocationVerification, NetworkSignal, TelematicsObservation
from siteguard.providers.contracts import unconfirmed_fields as UF
from siteguard.providers.contracts.common import Area, minutes_between, parse_time
from siteguard.providers.contracts.location_retrieval import LocationResponse
from siteguard.providers.contracts.location_verification import VerificationResult, VerifyLocationResponse
from siteguard.providers.contracts.loss_of_connectivity import ConnectivityResponse, ConnectivityStatusValue
from siteguard.providers.contracts.network_availability import NetworkAvailabilityResponse, OutageRecord

CONFIRMED_DISCONNECT_MINUTES = 2.0  # a disconnection lasting this long counts as confirmed


def _is_degradation(record: OutageRecord) -> bool:
    cause = (record.cause or "").lower()
    return any(word in cause for word in UF.DEGRADATION_CAUSE_KEYWORDS)


def _polygon(area: Area) -> list[tuple[float, float]]:
    return [(p.latitude, p.longitude) for p in (area.boundary or [])]


class SignalNormalizer:

    @staticmethod
    def connectivity(resp: ConnectivityResponse, asset_id: str, reference: datetime,
                     recent_disconnect_alerts: int = 0) -> ConnectivitySignal:
        lost = resp.connectivity_status == ConnectivityStatusValue.DISCONNECTED
        minutes = minutes_between(reference, parse_time(resp.disconnected_since)) if lost else None
        confirmations = 0 if not lost else (2 if minutes is not None and minutes >= CONFIRMED_DISCONNECT_MINUTES else 1)
        return ConnectivitySignal(asset_id=asset_id, lost=lost, confirmations=confirmations,
                                  flap_count=recent_disconnect_alerts, observed_at=reference, age_minutes=0.0,
                                  disconnected_minutes=minutes, reason=resp.reason)

    @staticmethod
    def network(resp: NetworkAvailabilityResponse, site_id: str, reference: datetime) -> NetworkSignal:
        current = resp.current
        if not current:
            status = NetworkStatus.AVAILABLE
        elif all(_is_degradation(r) for r in current):
            status = NetworkStatus.DEGRADED
        else:
            status = NetworkStatus.OUTAGE
        areas = [_polygon(a) for r in current for a in (r.affected_areas or []) if a.boundary]
        planned = len(resp.near_future) + len(resp.far_future)
        summary = (f"{len(current)} current, {planned} planned and {len(resp.past)} past outage record(s) "
                   f"for the queried area.")
        return NetworkSignal(site_id=site_id, status=status, outage_applicable=status == NetworkStatus.OUTAGE,
                             observed_at=reference, age_minutes=minutes_between(reference, parse_time(resp.timestamp)),
                             current_count=len(current), planned_count=planned, past_count=len(resp.past),
                             causes=[r.cause for r in current if r.cause], outage_areas=areas, summary=summary)

    @staticmethod
    def location(resp: VerifyLocationResponse, asset_id: str, reference: datetime, radius_m: int) -> LocationVerification:
        result = resp.verification_result
        verified: Optional[bool] = {VerificationResult.TRUE: True, VerificationResult.FALSE: False}.get(result)
        status = (LocationStatus.UNKNOWN if verified is None
                  else LocationStatus.VERIFIED if verified else LocationStatus.NOT_VERIFIED)
        last = parse_time(resp.last_location_time)
        summary = f'verificationResult "{result.value}"'
        if resp.match_rate is not None:
            summary += f", match rate {resp.match_rate:.0f}%"
        return LocationVerification(asset_id=asset_id, status=status, verified=verified, verification_result=result.value,
                                    last_location_time=last, match_rate=resp.match_rate, observed_at=reference,
                                    age_minutes=minutes_between(reference, last), radius_m=radius_m, summary=summary)

    @staticmethod
    def telematics(resp: LocationResponse, asset_id: str, reference: datetime) -> Optional[TelematicsObservation]:
        area = resp.area
        boundary = _polygon(area)
        if area.center is not None:
            lat, lon = area.center.latitude, area.center.longitude
        elif boundary:
            lat = sum(p[0] for p in boundary) / len(boundary)
            lon = sum(p[1] for p in boundary) / len(boundary)
        else:
            return None
        last = parse_time(resp.last_location_time)
        return TelematicsObservation(asset_id=asset_id, latitude=lat, longitude=lon, area_type=area.area_type,
                                     radius_m=area.radius, boundary=boundary, observed_at=reference,
                                     age_minutes=minutes_between(reference, last))
