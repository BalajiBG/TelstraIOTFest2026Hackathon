import json
import ssl
from typing import Any, Optional
from urllib.parse import urlparse

import httpx

from siteguard.config import Settings
from siteguard.logging_config import get_logger
from siteguard.models import ScenarioDefinition
from siteguard.providers.base import BaseNetworkProvider, ProviderError
from siteguard.providers.demo_provider import DemoNetworkProvider

logger = get_logger()

_STATUS_MESSAGES = {
    401: ("HTTP_401", "Authentication failed (401). Check the sandbox token."),
    403: ("HTTP_403", "Access denied (403). The token lacks permission for this API."),
    404: ("HTTP_404", "Endpoint not found (404). Check the configured URL."),
    429: ("HTTP_429", "Rate limit reached (429). Retry later."),
}


def _bypass_proxy(url: str, no_proxy: Optional[str]) -> bool:
    if not no_proxy:
        return False
    host = (urlparse(url).hostname or "").lower()
    for entry in (e.strip().lower().lstrip(".") for e in no_proxy.split(",")):
        if entry and (host == entry or host.endswith("." + entry) or entry == "*"):
            return True
    return False


class SandboxNetworkProvider(BaseNetworkProvider):
    """HTTPX integration using only configured endpoints. Failures raise ProviderError and are never masked."""
    name = "SandboxNetworkProvider"

    def __init__(self, settings: Settings, scenario: ScenarioDefinition, telematics_enabled: bool = False) -> None:
        self.settings = settings
        # Customer telematics is always deterministic synthetic data, never an API response.
        self._telematics = DemoNetworkProvider(scenario, telematics_enabled)

    def _post(self, url: Optional[str], payload: dict[str, Any]) -> dict[str, Any]:
        s = self.settings
        if not url or s.network_api_token is None:
            raise ProviderError("NOT_CONFIGURED", "Sandbox integration is not configured for this call.")
        verify: Any = s.custom_ca_bundle if (s.verify_ssl and s.custom_ca_bundle) else s.verify_ssl
        proxy = None if _bypass_proxy(url, s.no_proxy) else (s.https_proxy or s.http_proxy)
        headers = {"Authorization": f"Bearer {s.network_api_token.get_secret_value()}", "Accept": "application/json"}
        try:
            with httpx.Client(timeout=s.api_timeout_seconds, verify=verify, proxy=proxy) as client:
                response = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise ProviderError("TIMEOUT", "The provider did not respond within the timeout.") from exc
        except (ssl.SSLError, httpx.ConnectError) as exc:
            logger.warning("Sandbox connection or SSL failure: %s", type(exc).__name__)
            raise ProviderError("CONNECTION_OR_SSL", "Connection or SSL configuration error. Check URL, CA bundle and proxy.") from exc
        except (httpx.HTTPError, OSError, ValueError) as exc:
            logger.warning("Sandbox request failure: %s", type(exc).__name__)
            raise ProviderError("REQUEST_ERROR", "The provider request could not be completed.") from exc
        if response.status_code in _STATUS_MESSAGES:
            code, message = _STATUS_MESSAGES[response.status_code]
            raise ProviderError(code, message)
        if response.status_code >= 500:
            raise ProviderError(f"HTTP_{response.status_code}", f"Provider server error ({response.status_code}).")
        if response.status_code >= 400:
            raise ProviderError(f"HTTP_{response.status_code}", f"Provider rejected the request ({response.status_code}).")
        try:
            data = response.json()
        except json.JSONDecodeError as exc:
            raise ProviderError("INVALID_JSON", "The provider returned a response that is not valid JSON.") from exc
        if not isinstance(data, dict):
            raise ProviderError("INVALID_JSON", "The provider returned an unexpected JSON structure.")
        return data

    def get_device_connectivity(self, asset_id: str) -> dict[str, Any]:
        return self._post(self.settings.connectivity_api_url, {"assetId": asset_id})

    def get_network_availability(self, site_id: str, latitude: float, longitude: float) -> dict[str, Any]:
        data = self._post(self.settings.network_availability_api_url,
                          {"siteId": site_id, "latitude": latitude, "longitude": longitude})
        data.setdefault("site_id", site_id)
        return data

    def verify_asset_location(self, asset_id: str, expected_latitude: float, expected_longitude: float,
                              geofence_radius_meters: int) -> dict[str, Any]:
        data = self._post(self.settings.location_verification_api_url,
                          {"assetId": asset_id, "latitude": expected_latitude, "longitude": expected_longitude,
                           "radiusMeters": geofence_radius_meters})
        data.setdefault("radius_m", geofence_radius_meters)
        return data

    def get_optional_telematics_location(self, asset_id: str) -> Optional[dict[str, Any]]:
        return self._telematics.get_optional_telematics_location(asset_id)
