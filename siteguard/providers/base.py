from abc import ABC, abstractmethod
from typing import Optional

from siteguard.providers.contracts.common import ApiExchange, ProviderResult
from siteguard.providers.contracts.location_retrieval import LocationResponse
from siteguard.providers.contracts.location_verification import VerifyLocationResponse
from siteguard.providers.contracts.loss_of_connectivity import ConnectivityResponse
from siteguard.providers.contracts.network_availability import NetworkAvailabilityResponse


class ProviderError(Exception):
    """Controlled provider failure. The message is safe to show. The exchange never holds credentials."""

    def __init__(self, code: str, message: str, exchange: Optional[ApiExchange] = None) -> None:
        super().__init__(message)
        self.code = code
        self.safe_message = message
        self.exchange = exchange


class BaseNetworkProvider(ABC):
    """Every method returns a ProviderResult whose exchange carries the x-correlator or correlation-id."""
    name: str = "base"

    @abstractmethod
    def get_device_connectivity(self, phone_number: str) -> ProviderResult[ConnectivityResponse]:
        """Loss of Connectivity evidence for a device."""

    @abstractmethod
    def get_network_availability(self, suburb: str, state: str, postcode: str) -> ProviderResult[NetworkAvailabilityResponse]:
        """Network Availability outage records for an area."""

    @abstractmethod
    def verify_asset_location(self, phone_number: str, center_latitude: float, center_longitude: float,
                              radius_meters: int, max_age: int) -> ProviderResult[VerifyLocationResponse]:
        """Location Verification: is the device inside the CIRCLE area?"""

    @abstractmethod
    def get_optional_telematics_location(self, phone_number: str, max_age: int) -> Optional[ProviderResult[LocationResponse]]:
        """Optional customer telematics shaped like Location Retrieval. Never a Location Verification response."""
