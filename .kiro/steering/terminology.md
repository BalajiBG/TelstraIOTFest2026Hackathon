# Terminology

- **Loss of Connectivity**: the connected device or telematics unit became unreachable. It does not prove asset failure, movement, unauthorised movement or theft.
- **Network Availability**: whether an applicable network outage or degraded condition may explain the exception.
- **Location Verification**: whether a device can be verified inside an expected operating area. It is not continuous GPS tracking.
- **Customer telematics**: optional customer-provided coordinates, always deterministic synthetic data labelled "Synthetic customer telematics data". It is never a Location Verification response.
- **Operational context**: asset assignment, transport jobs and maintenance bookings.
- **Classifications (exactly eight)**: PLANNED_ASSET_MOVEMENT, REGIONAL_NETWORK_OUTAGE, LOCAL_SITE_FAILURE, INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE, UNEXPECTED_ASSET_LOCATION, CONNECTIVITY_DEGRADATION, RECOVERED_TRANSIENT_EVENT, INSUFFICIENT_EVIDENCE.
- **Risk flag**: POSSIBLE_UNAUTHORISED_MOVEMENT. It means operational verification is required.
- Say "unreachable" or "not verified within the approved area". Do not say "stolen".
- **Contract mock**: a fixture that follows a sandbox API's request/response shape. Always labelled "Synthetic mock following the sandbox API contract". Never called a live response.
- **Recorded sandbox sample**: real sandbox JSON pasted into `fixtures/<api>/recorded/`. Labelled "Recorded sandbox sample".
- **Location Retrieval**: used only as the shape for optional synthetic customer telematics. Never presented as Location Verification.
- **Synthetic device identifier**: the fictional `phoneNumber` assigned to each asset.
- **Device telemetry**: heartbeats sent by the SIM-connected telematics unit on each asset (signal strength, voltage, temperature). It is synthetic, and devices never call the network APIs.
- **Heartbeat monitor**: raises an unreachable alert after 3 missed heartbeats. It is the trigger for every investigation.
