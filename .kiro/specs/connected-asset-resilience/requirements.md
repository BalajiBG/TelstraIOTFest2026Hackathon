# Requirements: connected-asset-resilience (Telstra Resilio)

Independent hackathon prototype. Not an existing Telstra product or commercial service. All data is synthetic.

## Introduction
An operator receives an alert that a connected asset is unreachable. The alert alone does not give the cause. Resilio combines Loss of Connectivity, Network Availability and Location Verification evidence with operational context (assignment, transport jobs, maintenance bookings, related assets, freshness) to give a cautious classification, a confidence score and the safest approved next action.

## Requirements

### R1. Classification without theft
**User story:** As an operations lead, I want a cautious classification so that nobody is accused of theft.
1. THE system SHALL support exactly these classifications: PLANNED_ASSET_MOVEMENT, REGIONAL_NETWORK_OUTAGE, LOCAL_SITE_FAILURE, INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE, UNEXPECTED_ASSET_LOCATION, CONNECTIVITY_DEGRADATION, RECOVERED_TRANSIENT_EVENT, INSUFFICIENT_EVIDENCE.
2. THE system SHALL NOT contain a THEFT classification (visible by searching the code and viewing every page).
3. WHEN all UNEXPECTED_ASSET_LOCATION conditions are met, THE system SHALL set the risk flag POSSIBLE_UNAUTHORISED_MOVEMENT and display "A risk flag indicates that operational verification is required. It is not confirmation of theft or wrongdoing."
4. WHERE the classification is not UNEXPECTED_ASSET_LOCATION, THE system SHALL show no risk flag.

### R2. Decision priority
1. THE DecisionEngine SHALL evaluate rules in this order: planned movement, regional outage, local site failure, individual failure, unexpected location, degradation, recovered transient, insufficient evidence, and display the rule trace.
2. WHEN a failed Location Verification is the only anomaly (for example stale evidence or no operational context), THE system SHALL NOT trigger security escalation.
3. WHEN an active TransportJob or MaintenanceBooking explains a failed Location Verification, THE system SHALL return PLANNED_ASSET_MOVEMENT.

### R3. Explainable confidence
1. THE system SHALL compute an integer 0-100 score from seven factors with maximums: Network 25, connectivity 20, location 20, operational context 15, related assets 10, freshness 5, history 5, and show each factor.
2. THE system SHALL reduce the score for stale signals, missing data, provider failures, contradictions, unavailable records, fallback evidence and partial site correlation.
3. THE score SHALL map to labels: 90-100 Very High, 75-89 High, 55-74 Medium, 0-54 Low.
4. WHEN confidence is below 55, THE system SHALL stop consequential automation, request human review and use INSUFFICIENT_EVIDENCE.
5. WHEN the Unexpected Excavator Location scenario runs, THE score SHALL equal 94 computed from its evidence (not hardcoded).

### R4. Providers and modes
1. THE system SHALL start in DEMO mode with no secrets and no external call.
2. THE system SHALL provide BaseNetworkProvider, DemoNetworkProvider, SandboxNetworkProvider, ProviderFactory and SignalNormalizer with the four required methods.
3. WHEN SANDBOX is selected without configuration, THE system SHALL display "Sandbox integration is not configured. Running deterministic Demo Mode."
4. IF a sandbox call fails (timeout, invalid JSON, 401, 403, 404, 429, 5xx, missing configuration, SSL error), THEN THE system SHALL record a controlled provider error, lower confidence, and SHALL NOT substitute synthetic success.
5. THE system SHALL never display secret values.
6. LIVE_READY SHALL show documentation status only and make no production claim.

### R5. Synthetic data
1. THE system SHALL build deterministic data (seed 2026) for three sites with five assets each, with a 30-day history of 250-400 records covering healthy, transient, degraded, regional outage, local failure, device exceptions, approved transport, one unexpected-location exception and automatic recoveries.
2. THE system SHALL label synthetic values as synthetic.
3. WHEN a new session starts, THE system SHALL rebuild the baseline state.

### R6. Bounded agent
1. THE ResilioAgent SHALL use the 14 defined states and the 20 defined tools only.
2. WHEN a tool runs, THE system SHALL record timestamp, tool, input summary, output summary, reason, agent state, incident ID and scenario ID.
3. THE agent SHALL autonomously run only safe, simulated actions.
4. THE agent SHALL require human approval for field dispatch and asset-security escalation.
5. THE system SHALL NOT implement immobilisation, shutdown, SIM deactivation, police or emergency contact, real email or SMS, or any real external change.

### R7. Scenarios
1. THE system SHALL provide seven deterministic scenarios: Unexpected Excavator Location, Approved Equipment Transfer, Regional Network Outage, Local Site Failure, Individual Asset Connectivity Failure, Intermittent Network Degradation, Incomplete or Conflicting Evidence.
2. EACH scenario SHALL support Start, Next Step, Run to Completion, Pause, Continue, Recheck and Reset, and SHALL display simulated time, progress, raw signals, operational context, provider calls, agent tool calls, Signal/Insight/Decision/Action stages, classification, confidence, evidence for/against/missing, action status and measurable outcome.
3. THE system SHALL NOT use background threads.

### R8. Judge demo
1. THE Home page SHALL show a RUN JUDGE DEMO button with subtitle "Why is the excavator no longer reachable?".
2. WHEN automatic mode runs, THE demo SHALL finish in about 15-20 seconds and stop at AWAITING_APPROVAL.
3. THE result SHALL be UNEXPECTED_ASSET_LOCATION, POSSIBLE_UNAUTHORISED_MOVEMENT, 94% confidence, HIGH severity, with the specified explanation and Signal/Insight/Decision/Action chain.
4. THE demo SHALL provide Pause Demo, Continue Demo, Review Incident, Approve Escalation, Reject Escalation, Replay Demo and Reset Demo.
5. THE system SHALL show "Simulated action. No external system was changed."

### R9. Approved transfer comparison
1. WHEN Approved Equipment Transfer runs, THE system SHALL return PLANNED_ASSET_MOVEMENT, create no security escalation or field dispatch, schedule destination verification and resolve it after a successful recheck.
2. THE Scenario Lab SHALL show this scenario next to the primary scenario with the sentence "The same failed location verification produces a different decision because approved operational context explains the movement."

### R10. Approvals
1. WHEN an action requires approval, THE system SHALL hold it as AWAITING_APPROVAL until a named approver approves or rejects with an optional comment.
2. WHEN approved, THE action SHALL be COMPLETED as simulated; WHEN rejected, THE action SHALL be REJECTED and the incident remain under monitoring.
3. EVERY decision SHALL appear in the audit trail.

### R11. Location visualisation
1. WHEN only Location Verification exists, THE map SHALL show the geofence and status with no invented coordinate, path or distance.
2. WHEN synthetic telematics is enabled, THE map SHALL label it "Synthetic customer telematics data", show coordinate, path and approximate distance and state it did not come from Location Verification.
3. THE map SHALL need no paid token and SHALL offer a scatter fallback.

### R12. Business outcomes
1. THE system SHALL calculate the 15 required metrics from the baseline and live runs using configurable assumptions (20 min, AUD 500, 35 kg CO2e).
2. THE system SHALL always show the estimated-outcome disclaimer and make no claim of real savings.

### R13. User experience
1. THE app SHALL have five pages: Command Center, Scenario Lab, Incident Intelligence, Asset Intelligence and Agent Activity, Business Impact Architecture and Settings.
2. THE app SHALL show the product name, descriptor, tagline, disclaimer, synthetic-data notice and mode badge.
3. THE Settings page SHALL offer incident CSV and audit CSV downloads, reset controls and the proposed Network and Asset Context API labelled "Proposed future capability. Not an existing Telstra API."

### R14. Deployment and documentation
1. THE app SHALL start from app.py on Streamlit Community Cloud, Python 3.11, without secrets or persistent storage.
2. THE repository SHALL include Dockerfile (python:3.11-slim, non-root, port 8501, health check), docker-compose.yml, README, ARCHITECTURE, DEMO_SCRIPT and SECURITY documents.
3. THE repository SHALL contain no tests, no unfinished-work markers, no real endpoints, credentials or customer data.
