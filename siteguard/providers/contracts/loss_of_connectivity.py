"""Loss of Connectivity. No spec has been seen, so every field name comes from unconfirmed_fields."""
from enum import Enum
from typing import Optional

from pydantic import Field

from siteguard.providers.contracts import unconfirmed_fields as UF
from siteguard.providers.contracts.common import CORRELATOR_HEADER, ApiRequest, ContractModel

API_NAME = "loss_of_connectivity"
DISPLAY_NAME = "Loss of Connectivity"
CONFIGURED_PATH_LABEL = "path from CONNECTIVITY_API_URL (unconfirmed)"


class ConnectivityStatusValue(str, Enum):
    CONNECTED = UF.LOC_CONNECTED
    DISCONNECTED = UF.LOC_DISCONNECTED


class ConnectivityExample(str, Enum):
    CONNECTIVITY_CONNECTED = "CONNECTIVITY_CONNECTED"
    CONNECTIVITY_DISCONNECTED = "CONNECTIVITY_DISCONNECTED"


class ConnectivityResponse(ContractModel):
    device_id: Optional[str] = Field(default=None, alias=UF.LOC_DEVICE_ID)
    phone_number: Optional[str] = Field(default=None, alias=UF.LOC_PHONE_NUMBER)
    connectivity_status: ConnectivityStatusValue = Field(alias=UF.LOC_STATUS)
    last_seen: Optional[str] = Field(default=None, alias=UF.LOC_LAST_SEEN)
    disconnected_since: Optional[str] = Field(default=None, alias=UF.LOC_DISCONNECTED_SINCE)
    reason: Optional[str] = Field(default=None, alias=UF.LOC_REASON)


def build_request(phone_number: str, correlator: str, method: str = UF.LOC_DEFAULT_METHOD,
                  path: str = CONFIGURED_PATH_LABEL) -> ApiRequest:
    method = method.upper()
    payload = {UF.LOC_REQUEST_FIELD: phone_number}
    return ApiRequest(api=API_NAME, display_name=DISPLAY_NAME, operation=None, method=method, path=path,
                      params=payload if method == "GET" else {}, body=None if method == "GET" else payload,
                      headers={CORRELATOR_HEADER: correlator})
