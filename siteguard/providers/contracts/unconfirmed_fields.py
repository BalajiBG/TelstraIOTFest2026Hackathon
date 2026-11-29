"""Assumed field names and conventions that are NOT yet confirmed by a sandbox spec.

This module is the only place that holds them. Every constant is marked UNCONFIRMED.
When real sandbox JSON is available, correct the values here; contract models pick them up via aliases.
"""

# ---- Location area shapes (Location Verification request, Location Retrieval response) ----
AREA_CIRCLE_CENTER = "center"  # UNCONFIRMED - verify against real sandbox JSON
AREA_LATITUDE = "latitude"  # UNCONFIRMED - verify against real sandbox JSON
AREA_LONGITUDE = "longitude"  # UNCONFIRMED - verify against real sandbox JSON
AREA_CIRCLE_RADIUS = "radius"  # UNCONFIRMED - verify against real sandbox JSON (assumed metres)
AREA_POLYGON_BOUNDARY = "boundary"  # UNCONFIRMED - verify against real sandbox JSON (list of {latitude, longitude})
AREA_TYPE_POLYGON = "POLYGON"  # UNCONFIRMED - verify against real sandbox JSON ("CIRCLE" is confirmed)

# ---- Location Verification extras ----
VERIFICATION_MATCH_RATE = "matchRate"  # UNCONFIRMED - verify against real sandbox JSON (assumed percent)
VERIFICATION_RESULT_UNKNOWN = "UNKNOWN"  # UNCONFIRMED - verify against real sandbox JSON ("TRUE"/"FALSE" confirmed)
VERIFICATION_RESULT_PARTIAL = "PARTIAL"  # UNCONFIRMED - verify against real sandbox JSON

# ---- maxAge ----
MAX_AGE_UNIT = "seconds"  # UNCONFIRMED - verify against real sandbox JSON

# ---- Error body ----
ERROR_STATUS = "status"  # UNCONFIRMED - verify against real sandbox JSON
ERROR_CODE = "code"  # UNCONFIRMED - verify against real sandbox JSON
ERROR_MESSAGE = "message"  # UNCONFIRMED - verify against real sandbox JSON

# ---- Authentication ----
AUTH_HEADER = "Authorization"  # UNCONFIRMED - verify against real sandbox JSON (token from NETWORK_API_TOKEN)
AUTH_SCHEME = "Bearer"  # UNCONFIRMED - verify against real sandbox JSON

# ---- Network Availability outage record fields (categories past/current/near_future/far_future are confirmed) ----
OUTAGE_CAUSE = "cause"  # UNCONFIRMED - verify against real sandbox JSON
OUTAGE_START = "startTime"  # UNCONFIRMED - verify against real sandbox JSON (ISO-8601 UTC or epoch ms accepted)
OUTAGE_END = "endTime"  # UNCONFIRMED - verify against real sandbox JSON
OUTAGE_AFFECTED_AREAS = "affectedAreas"  # UNCONFIRMED - verify against real sandbox JSON (list of polygon areas)
DEGRADATION_CAUSE_KEYWORDS = ("degrad", "intermittent", "reduced capacity")  # UNCONFIRMED - verify against real sandbox JSON

# ---- Loss of Connectivity (no spec seen; whole shape assumed) ----
LOC_DEFAULT_METHOD = "POST"  # UNCONFIRMED - verify against real sandbox JSON (path comes from CONNECTIVITY_API_URL)
LOC_REQUEST_FIELD = "phoneNumber"  # UNCONFIRMED - verify against real sandbox JSON
LOC_DEVICE_ID = "deviceId"  # UNCONFIRMED - verify against real sandbox JSON
LOC_PHONE_NUMBER = "phoneNumber"  # UNCONFIRMED - verify against real sandbox JSON
LOC_STATUS = "connectivityStatus"  # UNCONFIRMED - verify against real sandbox JSON
LOC_CONNECTED = "CONNECTED"  # UNCONFIRMED - verify against real sandbox JSON
LOC_DISCONNECTED = "DISCONNECTED"  # UNCONFIRMED - verify against real sandbox JSON
LOC_LAST_SEEN = "lastSeen"  # UNCONFIRMED - verify against real sandbox JSON (ISO-8601 UTC)
LOC_DISCONNECTED_SINCE = "disconnectedSince"  # UNCONFIRMED - verify against real sandbox JSON (ISO-8601 UTC)
LOC_REASON = "reason"  # UNCONFIRMED - verify against real sandbox JSON (optional)

# Display registry for the Settings page (same values as above, no new assumptions).
REGISTRY: tuple[tuple[str, str, str], ...] = (
    ("Location areas", f"area.{AREA_CIRCLE_CENTER}.{{{AREA_LATITUDE}, {AREA_LONGITUDE}}}", "Circle centre"),
    ("Location areas", f"area.{AREA_CIRCLE_RADIUS}", "Circle radius, assumed metres"),
    ("Location areas", f"area.{AREA_POLYGON_BOUNDARY}[]", f"Polygon points; areaType {AREA_TYPE_POLYGON}"),
    ("Location Verification", VERIFICATION_MATCH_RATE, "Match rate, assumed percent"),
    ("Location Verification", f"{VERIFICATION_RESULT_UNKNOWN}, {VERIFICATION_RESULT_PARTIAL}", "Extra verificationResult values"),
    ("All location APIs", f"maxAge unit: {MAX_AGE_UNIT}", "Unit of maxAge"),
    ("All APIs", f"{{{ERROR_STATUS}, {ERROR_CODE}, {ERROR_MESSAGE}}}", "Error body shape"),
    ("All APIs", f"{AUTH_HEADER}: {AUTH_SCHEME} <NETWORK_API_TOKEN>", "Authentication header"),
    ("Network Availability", f"{OUTAGE_CAUSE}, {OUTAGE_START}, {OUTAGE_END}, {OUTAGE_AFFECTED_AREAS}", "Outage record field names"),
    ("Network Availability", ", ".join(DEGRADATION_CAUSE_KEYWORDS), "Cause words treated as degradation"),
    ("Loss of Connectivity", f"{LOC_DEFAULT_METHOD} to CONNECTIVITY_API_URL with {LOC_REQUEST_FIELD}", "Request method and body"),
    ("Loss of Connectivity", f"{LOC_DEVICE_ID} or {LOC_PHONE_NUMBER}, {LOC_STATUS} ({LOC_CONNECTED}/{LOC_DISCONNECTED})", "Response identity and status"),
    ("Loss of Connectivity", f"{LOC_LAST_SEEN}, {LOC_DISCONNECTED_SINCE}, {LOC_REASON}", "Response times and optional reason"),
)
