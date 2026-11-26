from typing import Any, Optional

from siteguard.models import ScenarioDefinition
from siteguard.providers.base import BaseNetworkProvider, ProviderError


class DemoNetworkProvider(BaseNetworkProvider):
    """Deterministic provider driven by a scenario definition. No network access."""
    name = "DemoNetworkProvider"

    def __init__(self, scenario: ScenarioDefinition, telematics_enabled: bool = False) -> None:
        self.scenario = scenario
        self.telematics_enabled = telematics_enabled

    def get_device_connectivity(self, asset_id: str) -> dict[str, Any]:
        spec = self.scenario.connectivity
        lost = asset_id in self.scenario.unreachable_asset_ids and spec.lost
        return {
            "asset_id": asset_id,
            "connectivity": "LOST" if lost else "CONNECTED",
            "consecutive_confirmations": spec.confirmations if lost else 0,
            "recent_flaps": spec.flap_count,
            "observed_age_minutes": spec.observed_age_minutes,
        }

    def get_network_availability(self, site_id: str, latitude: float, longitude: float) -> dict[str, Any]:
        spec = self.scenario.network
        if spec.provider_error:
            raise ProviderError(spec.provider_error, "Simulated provider failure: Network Availability did not respond.")
        return {
            "site_id": site_id,
            "network_status": spec.status.value,
            "outage_applicable": spec.outage_applicable,
            "observed_age_minutes": spec.observed_age_minutes,
            "summary": spec.summary,
        }

    def verify_asset_location(self, asset_id: str, expected_latitude: float, expected_longitude: float,
                              geofence_radius_meters: int) -> dict[str, Any]:
        spec = self.scenario.location
        if spec.provider_error:
            raise ProviderError(spec.provider_error, "Simulated provider failure: Location Verification did not respond.")
        return {
            "asset_id": asset_id,
            "verified": spec.verified,
            "radius_m": geofence_radius_meters,
            "observed_age_minutes": spec.observed_age_minutes,
            "summary": spec.summary,
        }

    def get_optional_telematics_location(self, asset_id: str) -> Optional[dict[str, Any]]:
        spec = self.scenario.telematics
        if spec is None or not (self.telematics_enabled or spec.forced):
            return None
        return {"asset_id": asset_id, "latitude": spec.latitude, "longitude": spec.longitude,
                "observed_age_minutes": spec.observed_age_minutes}
