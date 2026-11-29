# Requirements: connected-asset-resilience (Telstra Resilio)

All data is synthetic.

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
1. THE Scenario Lab SHALL feature Unexpected Excavator Location ("Why is the excavator no longer reachable?") at the top with a one-click run. The Dashboard SHALL NOT duplicate scenario controls.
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
1. THE app SHALL use grouped navigation: Overview (Dashboard, Resilio Assistant), Operations (Scenario Lab, Incident Intelligence, Asset Intelligence, Shift Triage) and Insights (Business Impact & Settings). The Dashboard SHALL show 30-day KPIs with this session's contribution, computed insights, charts and items needing a human decision.
2. THE app SHALL show the product name, descriptor, tagline, synthetic-data notice and page-specific live status items.
3. THE Settings page SHALL offer incident CSV and audit CSV downloads, reset controls and the proposed Network and Asset Context API labelled "Proposed future capability. Not an existing Telstra API."

### R14. Deployment and documentation
1. THE app SHALL start from app.py on Streamlit Community Cloud, Python 3.11, without secrets or persistent storage.
2. THE repository SHALL include Dockerfile (python:3.11-slim, non-root, port 8501, health check), docker-compose.yml, README and SECURITY documents, architecture and flow diagrams in `docs/architecture/` (ARCHITECTURE.md, FLOWS.md), and demo scripts in `docs/demo/` (3-minute video script and 4-minute live script).
3. THE repository SHALL contain no tests, no unfinished-work markers, no real endpoints, credentials or customer data.

### R15. Contract-faithful sandbox API mocks
**User story:** As a judge, I want to see that the demo follows the real sandbox API contracts without being mistaken for live calls.
1. THE system SHALL model requests and responses for Network Availability (GET /network-availability/v1/status with suburb, state, postcode; envelope correlation-id, status, timestamp; categories past, current, near_future, far_future), Location Verification (POST /location-verification/verify, verifyLocation, x-correlator, device.phoneNumber, area.areaType CIRCLE, maxAge; verificationResult string, lastLocationTime), Location Retrieval (POST /location-retrieval/retrieve, retrieveLocation, x-correlator, device.phoneNumber, maxAge; Location) and Loss of Connectivity (assumed shape).
2. THE system SHALL keep every assumed field name in `siteguard/providers/contracts/unconfirmed_fields.py`, each marked "UNCONFIRMED - verify against real sandbox JSON", and SHALL list confirmed and unconfirmed elements on the Settings page.
3. THE provider interface SHALL be `get_device_connectivity(phone_number)`, `get_network_availability(suburb, state, postcode)`, `verify_asset_location(phone_number, center_latitude, center_longitude, radius_meters, max_age)` and `get_optional_telematics_location(phone_number, max_age)`, and each result SHALL carry the x-correlator or correlation-id.
4. EACH site SHALL have suburb, state and postcode (Geelong VIC 3220, Ballarat VIC 3350, Bendigo VIC 3550), and EACH asset SHALL have a fictional phone number labelled "Synthetic device identifier".
5. DEMO mode SHALL answer from fixtures named after sandbox scenarios or spec examples, carrying `_meta.source` "synthetic_contract_mock", deterministic from seed 2026. WHEN a file exists in `fixtures/<api>/recorded/`, THE system SHALL use it and label it "Recorded sandbox sample".
6. EVERY provider call SHALL display the raw request (method, path, params or body, x-correlator) and raw response envelope with the badge "Synthetic mock following the sandbox API contract", "Recorded sandbox sample" or "Sandbox API response". Mock output SHALL NOT be labelled as a live call.
7. SANDBOX mode SHALL call only configured base URLs with the confirmed paths, send x-correlator on every request, and turn timeouts, invalid JSON, 400/401/403/404/429/5xx, SSL errors, missing configuration and contract mismatches into controlled errors without synthetic fallback and without exposing the token.
8. Customer telematics SHALL use Location Retrieval-shaped data shown only as "Synthetic customer telematics data", never as Location Verification.

### R16. Session metrics reset
1. THE Dashboard KPIs SHALL show the 30-day synthetic total, with this session's contribution shown separately. The session part SHALL return to 0 after a reset.
2. Reset controls SHALL be available in the sidebar and on Business Impact & Settings; they clear every scenario, the shift triage and the chat.

### R17. Autonomous shift triage
**User story:** As a shift lead, I want the agent to work through a whole inbox of alerts so I only handle what needs a human.
1. WHEN started, THE triage agent SHALL read a synthetic inbox of 11 alerts from three sites.
2. THE triage agent SHALL correlate alerts by site within a 5-minute window and prioritise the groups by criticality and number of affected assets.
3. THE triage agent SHALL run the bounded ResilioAgent for each group and self-check every decision against five guardrails: approved classification, risk flag only with Unexpected Asset Location, low confidence stops automation, consequential actions wait for a human, every action simulated.
4. THE triage agent SHALL write a shift handover and a human decision queue.
5. THE triage page SHALL show the reasoning trace by phase (PERCEIVE, CORRELATE, PLAN, ACT, VERIFY, REPORT) and offer Start, Next step, Run to completion, Pause and Reset.
6. THE triage agent SHALL NOT approve, dispatch, escalate or contact any external system.

### R18. Grounded Resilio Assistant (responsible AI)
1. THE assistant SHALL answer only from session state (incidents, decisions, evidence, actions, audit, provider calls), scenario files and documented product rules, and SHALL list the sources of every answer.
2. WHEN no grounded answer exists, THE assistant SHALL say so and mark the reply "No grounded answer" instead of guessing.
3. THE assistant SHALL refuse instruction-override attempts, prohibited actions (immobilisation, SIM deactivation, police or emergency contact, real email or SMS) and requests to approve or reject.
4. THE assistant SHALL remove emails and non-synthetic phone numbers before storing chat history.
5. WHEN asked about theft, THE assistant SHALL state that Resilio never classifies theft and SHALL show the risk-flag statement.
6. THE assistant MAY run only safe simulated tools (run a scenario, recheck, run shift triage), and only from imperative requests, never from questions. Every reply SHALL be labelled with its grounding, any guardrail applied and any tool run.
7. THE assistant SHALL use no AI model and SHALL work in DEMO mode with no secrets.

### R19. Committed synthetic data
**User story:** As a judge, I want to see the actual data the prototype uses.
1. THE system SHALL load all baseline data from committed files in `data/synthetic/` (sites, assets, asset assignments, transport jobs, maintenance bookings, 30-day connectivity history, per-scenario device telemetry) and validate every row with Pydantic.
2. THE system SHALL NOT generate baseline data at runtime. `scripts/generate_synthetic_data.py` SHALL regenerate the files byte-for-byte from seed 2026.
3. IF a data file is missing or invalid, THEN THE system SHALL show a short error naming the file and the regeneration command.
4. A Synthetic Data page SHALL list every dataset with file path, row count and description, preview any dataset, offer a download and show a data dictionary.

### R20. Device telemetry and heartbeat monitoring
**User story:** As an operator, I want to see the IoT telemetry that triggers an investigation.
1. EACH scenario SHALL have a telemetry stream: heartbeats every 60 s from every device at the scenario's site for the two hours before the alert, with signal strength, voltage and temperature.
2. WHEN a scenario starts, THE heartbeat monitor SHALL read the stream and record the last heartbeat and missed heartbeats of the primary device as the first signal, citing the telemetry file, and SHALL raise the alert in the audit trail.
3. A Device Telemetry page SHALL show the IoT-to-API data flow, a heartbeat timeline with the alert time, signal strength over time, fleet status at alert time and the raw rows.
4. THE documentation SHALL state that devices never call the network APIs; Resilio calls them about a device by its SIM number or site location.

### R21. Grounded generative AI narration (optional)
1. WHERE Amazon Bedrock is configured and AI narration is on, THE assistant SHALL rephrase grounded rule answers conversationally and answer open questions from a session fact pack, or say there is no grounded answer.
2. THE Incident Intelligence page SHALL offer an AI incident briefing, and the Shift Triage page an AI shift handover note, each built only from recorded evidence.
3. EVERY AI output SHALL pass a grounding check: all figures and identifiers appear in the facts, no theft wording, no claim of an action taken. Otherwise THE system SHALL show the rule-based answer.
4. Safety replies (refusals, approval requests, theft questions, tool confirmations) SHALL NOT be sent to the model.
5. AI text SHALL be labelled with the model name and the number of verified figures, and the facts given to the model SHALL be viewable.
6. IF the model is blocked (HTTP 401 or 403), THEN THE system SHALL skip it for the session and try the configured fallback model, without crashing.
7. With no LLM configuration THE system SHALL behave exactly as before.
