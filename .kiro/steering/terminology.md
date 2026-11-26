# Terminology

- **Loss of Connectivity**: the connected device or telematics unit became unreachable. It does not prove asset failure, movement, unauthorised movement or theft.
- **Network Availability**: whether an applicable network outage or degraded condition may explain the exception.
- **Location Verification**: whether a device can be verified inside an expected operating area. It is not continuous GPS tracking.
- **Customer telematics**: optional customer-provided coordinates, always deterministic synthetic data labelled "Synthetic customer telematics data". It is never a Location Verification response.
- **Operational context**: asset assignment, transport jobs and maintenance bookings.
- **Classifications (exactly eight)**: PLANNED_ASSET_MOVEMENT, REGIONAL_NETWORK_OUTAGE, LOCAL_SITE_FAILURE, INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE, UNEXPECTED_ASSET_LOCATION, CONNECTIVITY_DEGRADATION, RECOVERED_TRANSIENT_EVENT, INSUFFICIENT_EVIDENCE.
- **Risk flag**: POSSIBLE_UNAUTHORISED_MOVEMENT. It means operational verification is required.
- Say "unreachable" or "not verified within the approved area". Do not say "stolen".
