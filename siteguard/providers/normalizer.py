from datetime import datetime
from typing import Any, Optional

from siteguard.enums import LocationStatus, NetworkStatus
from siteguard.models import (
    ConnectivitySignal, LocationVerification, NetworkSignal, TelematicsObservation,
)

_LOST_VALUES = {"LOST", "UNREACHABLE", "DISCONNECTED", "OFFLINE", "FALSE"}


def _num(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if number == number and abs(number) != float("inf") else default


def _flag(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in {"true", "false"}:
        return value.strip().lower() == "true"
    return None


class SignalNormalizer:
    """Converts raw provider dictionaries into typed models."""

    @staticmethod
    def connectivity(raw: dict[str, Any], asset_id: str, now: datetime) -> ConnectivitySignal:
        value = str(raw.get("connectivity", raw.get("status", raw.get("connectivityStatus", "")))).upper()
        return ConnectivitySignal(
            asset_id=asset_id, lost=value in _LOST_VALUES,
            confirmations=int(_num(raw.get("consecutive_confirmations", raw.get("confirmations", 1)), 1)),
            flap_count=int(_num(raw.get("recent_flaps", 0))),
            observed_at=now, age_minutes=_num(raw.get("observed_age_minutes")),
        )

    @staticmethod
    def network(raw: dict[str, Any], site_id: str, now: datetime) -> NetworkSignal:
        value = str(raw.get("network_status", raw.get("networkStatus", raw.get("status", "UNKNOWN")))).upper()
        status = NetworkStatus(value) if value in NetworkStatus.__members__ else NetworkStatus.UNKNOWN
        applicable = _flag(raw.get("outage_applicable", raw.get("outageApplicable")))
        return NetworkSignal(
            site_id=site_id, status=status,
            outage_applicable=bool(applicable) if applicable is not None else status == NetworkStatus.OUTAGE,
            observed_at=now, age_minutes=_num(raw.get("observed_age_minutes")),
            summary=str(raw.get("summary", ""))[:200],
        )

    @staticmethod
    def location(raw: dict[str, Any], asset_id: str, now: datetime) -> LocationVerification:
        verified = _flag(raw.get("verified", raw.get("verificationResult")))
        status = (LocationStatus.UNKNOWN if verified is None
                  else LocationStatus.VERIFIED if verified else LocationStatus.NOT_VERIFIED)
        return LocationVerification(
            asset_id=asset_id, status=status, verified=verified, observed_at=now,
            age_minutes=_num(raw.get("observed_age_minutes")), radius_m=int(_num(raw.get("radius_m"))),
            summary=str(raw.get("summary", ""))[:200],
        )

    @staticmethod
    def telematics(raw: Optional[dict[str, Any]], asset_id: str, now: datetime) -> Optional[TelematicsObservation]:
        if not raw:
            return None
        return TelematicsObservation(
            asset_id=asset_id, latitude=_num(raw.get("latitude")), longitude=_num(raw.get("longitude")),
            observed_at=now, age_minutes=_num(raw.get("observed_age_minutes")),
        )
