from enum import Enum
from typing import Optional

from pydantic import Field

from siteguard.providers.contracts.common import CORRELATOR_HEADER, ApiRequest, Area, ContractModel, Device, dump

API_NAME = "location_retrieval"
DISPLAY_NAME = "Location Retrieval"
OPERATION = "retrieveLocation"
METHOD = "POST"
PATH = "/location-retrieval/retrieve"


class RetrievalExample(str, Enum):
    LOCATION_CIRCLE = "LOCATION_CIRCLE"
    LOCATION_POLYGON = "LOCATION_POLYGON"
    LOCATION_CIRCLE_WITH_DEVICE = "LOCATION_CIRCLE_WITH_DEVICE"


class RetrieveLocationRequest(ContractModel):
    device: Device
    max_age: Optional[int] = Field(default=None, alias="maxAge")


class LocationResponse(ContractModel):
    """Schema 'Location'."""
    last_location_time: Optional[str] = Field(default=None, alias="lastLocationTime")
    area: Area
    device: Optional[Device] = None


def build_request(phone_number: str, max_age: int, correlator: str) -> ApiRequest:
    body = RetrieveLocationRequest(device=Device(phone_number=phone_number), max_age=max_age)
    return ApiRequest(api=API_NAME, display_name=DISPLAY_NAME, operation=OPERATION, method=METHOD, path=PATH,
                      body=dump(body), headers={CORRELATOR_HEADER: correlator})
