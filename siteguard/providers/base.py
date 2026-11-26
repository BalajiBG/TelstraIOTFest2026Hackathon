from abc import ABC, abstractmethod
from typing import Any, Optional


class ProviderError(Exception):
    """Controlled provider failure. The message is safe to show to users."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.safe_message = message


class BaseNetworkProvider(ABC):
    name: str = "base"

    @abstractmethod
    def get_device_connectivity(self, asset_id: str) -> dict[str, Any]:
        """Loss of Connectivity evidence for a device."""

    @abstractmethod
    def get_network_availability(self, site_id: str, latitude: float, longitude: float) -> dict[str, Any]:
        """Network Availability evidence for a site area."""

    @abstractmethod
    def verify_asset_location(self, asset_id: str, expected_latitude: float, expected_longitude: float,
                              geofence_radius_meters: int) -> dict[str, Any]:
        """Location Verification evidence (inside or outside the expected area)."""

    @abstractmethod
    def get_optional_telematics_location(self, asset_id: str) -> Optional[dict[str, Any]]:
        """Optional customer telematics coordinate. Not a Location Verification response."""
