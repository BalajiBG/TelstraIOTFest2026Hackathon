from enum import Enum
from typing import Optional

from pydantic import Field

from siteguard.providers.contracts import unconfirmed_fields as UF
from siteguard.providers.contracts.common import (
    CORRELATOR_HEADER, ApiRequest, Area, ContractModel, Device, Point, dump,
)

API_NAME = "location_verification"
DISPLAY_NAME = "Location Verification"
OPERATION = "verifyLocation"
METHOD = "POST"
PATH = "/location-verification/verify"


class VerificationResult(str, Enum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = UF.VERIFICATION_RESULT_UNKNOWN
    PARTIAL = UF.VERIFICATION_RESULT_PARTIAL


class VerificationExample(str, Enum):
    VERIFICATION_TRUE = "VERIFICATION_TRUE"
    VERIFICATION_FALSE = "VERIFICATION_FALSE"
    VERIFICATION_TRUE_WITH_DEVICE = "VERIFICATION_TRUE_WITH_DEVICE"


class VerifyLocationRequest(ContractModel):
    device: Device
    area: Area
    max_age: Optional[int] = Field(default=None, alias="maxAge")


class VerifyLocationResponse(ContractModel):
    verification_result: VerificationResult = Field(alias="verificationResult")
    last_location_time: Optional[str] = Field(default=None, alias="lastLocationTime")
    device: Optional[Device] = None
    match_rate: Optional[float] = Field(default=None, alias=UF.VERIFICATION_MATCH_RATE)


def build_request(phone_number: str, center_latitude: float, center_longitude: float, radius_meters: int,
                  max_age: int, correlator: str) -> ApiRequest:
    body = VerifyLocationRequest(
        device=Device(phone_number=phone_number),
        area=Area(area_type="CIRCLE", center=Point(latitude=center_latitude, longitude=center_longitude), radius=radius_meters),
        max_age=max_age,
    )
    return ApiRequest(api=API_NAME, display_name=DISPLAY_NAME, operation=OPERATION, method=METHOD, path=PATH,
                      body=dump(body), headers={CORRELATOR_HEADER: correlator})
