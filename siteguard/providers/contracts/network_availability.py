from enum import Enum
from typing import Optional, Union

from pydantic import Field

from siteguard.providers.contracts import unconfirmed_fields as UF
from siteguard.providers.contracts.common import CORRELATOR_HEADER, ApiRequest, Area, ContractModel

API_NAME = "network_availability"
DISPLAY_NAME = "Network Availability"
METHOD = "GET"
PATH = "/network-availability/v1/status"


class NetworkScenario(str, Enum):
    PAST_NETWORK_AVAILABILITY_ISSUE_PRESENT = "PAST_NETWORK_AVAILABILITY_ISSUE_PRESENT"
    PLANNED_NETWORK_AVAILABILITY_ISSUE_PRESENT = "PLANNED_NETWORK_AVAILABILITY_ISSUE_PRESENT"
    CURRENT_NETWORK_AVAILABILITY_ISSUE_PRESENT = "CURRENT_NETWORK_AVAILABILITY_ISSUE_PRESENT"
    NO_NETWORK_AVAILABILITY_RECORDS = "NO_NETWORK_AVAILABILITY_RECORDS"


class OutageRecord(ContractModel):
    cause: Optional[str] = Field(default=None, alias=UF.OUTAGE_CAUSE)
    start_time: Optional[Union[str, int]] = Field(default=None, alias=UF.OUTAGE_START)
    end_time: Optional[Union[str, int]] = Field(default=None, alias=UF.OUTAGE_END)
    affected_areas: Optional[list[Area]] = Field(default=None, alias=UF.OUTAGE_AFFECTED_AREAS)


class NetworkAvailabilityResponse(ContractModel):
    correlation_id: str = Field(alias="correlation-id")
    status: int
    timestamp: int
    past: list[OutageRecord] = Field(default_factory=list)
    current: list[OutageRecord] = Field(default_factory=list)
    near_future: list[OutageRecord] = Field(default_factory=list)
    far_future: list[OutageRecord] = Field(default_factory=list)


def build_request(suburb: str, state: str, postcode: str, correlator: str) -> ApiRequest:
    return ApiRequest(api=API_NAME, display_name=DISPLAY_NAME, operation=None, method=METHOD, path=PATH,
                      params={"suburb": suburb, "state": state, "postcode": postcode},
                      headers={CORRELATOR_HEADER: correlator})
