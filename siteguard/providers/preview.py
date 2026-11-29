"""Fixture previews for the Settings page and the map. Uses the same request builders and normalizer as the agent."""
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel

from siteguard.models import Asset, Site
from siteguard.providers.base import ProviderError
from siteguard.providers.contracts import location_retrieval as lr
from siteguard.providers.contracts import location_verification as lv
from siteguard.providers.contracts import loss_of_connectivity as lc
from siteguard.providers.contracts import network_availability as na
from siteguard.providers.contracts.common import ApiExchange, new_correlator
from siteguard.providers.demo_provider import fixture_exchange
from siteguard.providers.fixtures import list_fixtures
from siteguard.providers.normalizer import SignalNormalizer

APIS: dict[str, str] = {
    lc.API_NAME: lc.DISPLAY_NAME,
    na.API_NAME: na.DISPLAY_NAME,
    lv.API_NAME: lv.DISPLAY_NAME,
    lr.API_NAME: f"{lr.DISPLAY_NAME} (synthetic customer telematics only)",
}


class PreviewResult(BaseModel):
    exchange: Optional[ApiExchange] = None
    normalized: Optional[dict[str, Any]] = None
    error: Optional[str] = None


def fixture_names(api: str) -> list[str]:
    return [name for name, _ in list_fixtures(api)]


def preview(api: str, fixture_name: str, site: Site, asset: Asset, max_age: int, now: datetime) -> PreviewResult:
    key = f"preview:{api}:{fixture_name}"
    phone = asset.phone_number
    try:
        if api == lc.API_NAME:
            res = fixture_exchange(lc.build_request(phone, new_correlator(key)), fixture_name, lc.ConnectivityResponse, phone)
            norm = SignalNormalizer.connectivity(res.data, asset.asset_id, res.exchange.captured_at or now)
        elif api == na.API_NAME:
            res = fixture_exchange(na.build_request(site.suburb, site.state, site.postcode, new_correlator(key)),
                                   fixture_name, na.NetworkAvailabilityResponse, envelope=True)
            norm = SignalNormalizer.network(res.data, site.site_id, res.exchange.captured_at or now)
        elif api == lv.API_NAME:
            req = lv.build_request(phone, site.latitude, site.longitude, site.geofence_radius_m, max_age, new_correlator(key))
            res = fixture_exchange(req, fixture_name, lv.VerifyLocationResponse, phone)
            norm = SignalNormalizer.location(res.data, asset.asset_id, res.exchange.captured_at or now, site.geofence_radius_m)
        elif api == lr.API_NAME:
            res = fixture_exchange(lr.build_request(phone, max_age, new_correlator(key)), fixture_name, lr.LocationResponse, phone)
            norm = SignalNormalizer.telematics(res.data, asset.asset_id, res.exchange.captured_at or now)
        else:
            return PreviewResult(error=f"Unknown API {api}.")
    except ProviderError as exc:
        return PreviewResult(exchange=exc.exchange, error=f"{exc.code}: {exc.safe_message}")
    return PreviewResult(exchange=res.exchange, normalized=norm.model_dump(mode="json") if norm else None)


def fixture_telematics(fixture_name: str, site: Site, asset: Asset, max_age: int, now: datetime) -> Optional[dict[str, Any]]:
    """Map data from a Location Retrieval-shaped fixture, labelled as synthetic customer telematics."""
    result = preview(lr.API_NAME, fixture_name, site, asset, max_age, now)
    if result.normalized is None or result.exchange is None:
        return None
    n = result.normalized
    return {"latitude": n["latitude"], "longitude": n["longitude"], "radius_m": n.get("radius_m"),
            "boundary": [tuple(p) for p in n.get("boundary", [])], "source": result.exchange.badge}
