import math
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Generic, Optional, TypeVar

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from siteguard.config import RANDOM_SEED
from siteguard.providers.contracts import unconfirmed_fields as UF

CORRELATOR_HEADER = "x-correlator"  # confirmed for Location Verification and Location Retrieval
_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_OID, f"resilio-seed-{RANDOM_SEED}")


class ProviderSource(str, Enum):
    SYNTHETIC_CONTRACT_MOCK = "synthetic_contract_mock"
    RECORDED_SANDBOX_SAMPLE = "recorded_sandbox_sample"
    SANDBOX_RESPONSE = "sandbox_response"


SOURCE_BADGES: dict[ProviderSource, str] = {
    ProviderSource.SYNTHETIC_CONTRACT_MOCK: "Synthetic mock following the sandbox API contract",
    ProviderSource.RECORDED_SANDBOX_SAMPLE: "Recorded sandbox sample",
    ProviderSource.SANDBOX_RESPONSE: "Sandbox API response",
}


class ContractModel(BaseModel):
    """Base for contract models: accepts aliases or field names and keeps unknown fields."""
    model_config = ConfigDict(populate_by_name=True, extra="allow")


class Point(ContractModel):
    latitude: float = Field(alias=UF.AREA_LATITUDE)
    longitude: float = Field(alias=UF.AREA_LONGITUDE)


class Area(ContractModel):
    area_type: str = Field(alias="areaType")
    center: Optional[Point] = Field(default=None, alias=UF.AREA_CIRCLE_CENTER)
    radius: Optional[float] = Field(default=None, alias=UF.AREA_CIRCLE_RADIUS)
    boundary: Optional[list[Point]] = Field(default=None, alias=UF.AREA_POLYGON_BOUNDARY)


class Device(ContractModel):
    phone_number: Optional[str] = Field(default=None, alias="phoneNumber")


class ApiRequest(BaseModel):
    """A request record. Holds the x-correlator but never the authorization header."""
    api: str
    display_name: str
    operation: Optional[str] = None
    method: str
    path: str
    params: dict[str, Any] = Field(default_factory=dict)
    body: Optional[dict[str, Any]] = None
    headers: dict[str, str] = Field(default_factory=dict)

    @property
    def correlator(self) -> Optional[str]:
        return self.headers.get(CORRELATOR_HEADER)


class ApiExchange(BaseModel):
    request: ApiRequest
    http_status: Optional[int] = None
    response_headers: dict[str, str] = Field(default_factory=dict)
    response_body: Optional[Any] = None
    correlator: Optional[str] = None
    source: ProviderSource
    fixture_name: Optional[str] = None
    captured_at: Optional[AwareDatetime] = None

    @property
    def badge(self) -> str:
        return SOURCE_BADGES[self.source]


T = TypeVar("T", bound=BaseModel)


class ProviderResult(BaseModel, Generic[T]):
    exchange: ApiExchange
    data: T

    @property
    def correlator(self) -> Optional[str]:
        return self.exchange.correlator


def new_correlator(key: Optional[str] = None) -> str:
    """Deterministic UUID for demo calls (seeded); random UUID for sandbox calls."""
    return str(uuid.uuid5(_NAMESPACE, key)) if key else str(uuid.uuid4())


def parse_time(value: Any) -> Optional[datetime]:
    """Accepts ISO-8601 strings or epoch milliseconds. Returns a UTC-aware datetime or None."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            return None
        return datetime.fromtimestamp(value / 1000.0, tz=timezone.utc)
    if isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def minutes_between(later: datetime, earlier: Optional[datetime]) -> Optional[float]:
    if earlier is None:
        return None
    return max(0.0, (later - earlier).total_seconds() / 60.0)


def error_details(body: Any) -> tuple[str, str]:
    """Extracts a short, safe (code, message) pair from an error body."""
    if not isinstance(body, dict):
        return "UNKNOWN", "No error details were returned."
    code = str(body.get(UF.ERROR_CODE, "UNKNOWN"))[:60]
    message = str(body.get(UF.ERROR_MESSAGE, "No error message was returned."))[:200]
    return code, message


def dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(by_alias=True, exclude_none=True, mode="json")


CONFIRMED_CONTRACT: tuple[tuple[str, str], ...] = (
    ("Network Availability", "GET /network-availability/v1/status with query suburb, state, postcode"),
    ("Network Availability", "Envelope: correlation-id (UUID), status (200), timestamp (epoch ms)"),
    ("Network Availability", "Categories: past, current, near_future, far_future; each record has a cause and start/end times"),
    ("Network Availability", "Sandbox scenarios: PAST, PLANNED, CURRENT _NETWORK_AVAILABILITY_ISSUE_PRESENT, NO_NETWORK_AVAILABILITY_RECORDS"),
    ("Location Verification", "POST /location-verification/verify (verifyLocation), x-correlator header"),
    ("Location Verification", "Body device.phoneNumber, area.areaType CIRCLE, maxAge; 200: verificationResult string TRUE/FALSE, lastLocationTime"),
    ("Location Retrieval", "POST /location-retrieval/retrieve (retrieveLocation), x-correlator header, body device.phoneNumber, maxAge"),
    ("Location Retrieval", "200: Location (examples LOCATION_CIRCLE, LOCATION_POLYGON, LOCATION_CIRCLE_WITH_DEVICE); 400: Generic400"),
    ("Loss of Connectivity", "Description only: alerts when IoT devices disconnect. No spec seen; shape is assumed."),
)
