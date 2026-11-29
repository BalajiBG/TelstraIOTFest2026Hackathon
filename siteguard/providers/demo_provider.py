import copy
from typing import Any, Optional

from pydantic import BaseModel, ValidationError

from siteguard.models import ScenarioDefinition
from siteguard.providers.base import BaseNetworkProvider, ProviderError
from siteguard.providers.contracts import location_retrieval as lr
from siteguard.providers.contracts import location_verification as lv
from siteguard.providers.contracts import loss_of_connectivity as lc
from siteguard.providers.contracts import network_availability as na
from siteguard.providers.contracts import unconfirmed_fields as UF
from siteguard.providers.contracts.common import (
    CORRELATOR_HEADER, ApiExchange, ApiRequest, ProviderResult, ProviderSource, error_details, new_correlator,
)
from siteguard.providers.fixtures import FixtureError, load_fixture


def _echo_identifier(body: dict[str, Any], phone_number: str) -> None:
    """The mock echoes the requested device identifier, as the real API echoes device.phoneNumber."""
    device = body.get("device")
    if isinstance(device, dict) and "phoneNumber" in device:
        device["phoneNumber"] = phone_number
    if UF.LOC_PHONE_NUMBER in body and "device" not in body:
        body[UF.LOC_PHONE_NUMBER] = phone_number


def fixture_exchange(request: ApiRequest, fixture_name: str, model: type[BaseModel],
                     phone_number: Optional[str] = None, envelope: bool = False) -> ProviderResult:
    """Answers a contract request from a fixture. Error fixtures raise ProviderError like a real failure."""
    try:
        fixture = load_fixture(request.api, fixture_name)
    except FixtureError as exc:
        raise ProviderError("FIXTURE_ERROR", str(exc), ApiExchange(
            request=request, source=ProviderSource.SYNTHETIC_CONTRACT_MOCK, correlator=request.correlator)) from exc
    body = copy.deepcopy(fixture.body)
    if phone_number:
        _echo_identifier(body, phone_number)
    exchange = ApiExchange(
        request=request, http_status=fixture.http_status,
        response_headers={CORRELATOR_HEADER: request.correlator} if request.correlator else {},
        response_body=body, correlator=request.correlator, source=fixture.source,
        fixture_name=fixture.name, captured_at=fixture.captured_at,
    )
    if fixture.http_status >= 400:
        code, message = error_details(body)
        raise ProviderError(f"HTTP_{fixture.http_status}",
                            f"{request.display_name} returned HTTP {fixture.http_status} ({code}): {message}", exchange)
    try:
        data = model.model_validate(body)
    except ValidationError as exc:
        raise ProviderError("CONTRACT_MISMATCH", f"{request.display_name} response does not match the expected "
                            f"contract ({exc.error_count()} field error(s)).", exchange) from exc
    if envelope:
        exchange.correlator = getattr(data, "correlation_id", None) or request.correlator
        status = getattr(data, "status", 200)
        if status != 200:
            raise ProviderError(f"ENVELOPE_STATUS_{status}", f"{request.display_name} envelope status was {status}.", exchange)
    return ProviderResult[model](exchange=exchange, data=data)


class DemoNetworkProvider(BaseNetworkProvider):
    """Deterministic provider answering contract-shaped requests from fixtures. Makes no network call."""
    name = "DemoNetworkProvider"

    def __init__(self, scenario: ScenarioDefinition, telematics_enabled: bool = False,
                 correlation_key: str = "demo") -> None:
        self.scenario = scenario
        self.telematics_enabled = telematics_enabled
        self.correlation_key = correlation_key

    def _correlator(self, api: str) -> str:
        return new_correlator(f"{self.correlation_key}:{api}")

    def get_device_connectivity(self, phone_number: str) -> ProviderResult[lc.ConnectivityResponse]:
        request = lc.build_request(phone_number, self._correlator(lc.API_NAME))
        return fixture_exchange(request, self.scenario.connectivity.fixture, lc.ConnectivityResponse, phone_number)

    def get_network_availability(self, suburb: str, state: str, postcode: str) -> ProviderResult[na.NetworkAvailabilityResponse]:
        request = na.build_request(suburb, state, postcode, self._correlator(na.API_NAME))
        return fixture_exchange(request, self.scenario.network.fixture, na.NetworkAvailabilityResponse, envelope=True)

    def verify_asset_location(self, phone_number: str, center_latitude: float, center_longitude: float,
                              radius_meters: int, max_age: int) -> ProviderResult[lv.VerifyLocationResponse]:
        request = lv.build_request(phone_number, center_latitude, center_longitude, radius_meters, max_age,
                                   self._correlator(lv.API_NAME))
        return fixture_exchange(request, self.scenario.location.fixture, lv.VerifyLocationResponse, phone_number)

    def get_optional_telematics_location(self, phone_number: str, max_age: int) -> Optional[ProviderResult[lr.LocationResponse]]:
        spec = self.scenario.telematics
        if spec is None or not (self.telematics_enabled or spec.forced):
            return None
        request = lr.build_request(phone_number, max_age, self._correlator(lr.API_NAME))
        return fixture_exchange(request, spec.fixture, lr.LocationResponse, phone_number)
