# Architecture

Structural views of the system. For step-by-step flows (business journey, triage agent loop, assistant, approvals), see [FLOWS.md](FLOWS.md). The application does not depend on Mermaid rendering. These diagrams are documentation only and render on GitHub and in the Kiro or VS Code Markdown preview.

## System context
```mermaid
flowchart LR
  Operator(["Operations user (browser)"]) --> App["Resilio Streamlit app on AWS EC2"]
  Devices["IoT device telemetry<br/>(synthetic heartbeats)"] --> App
  App --> Providers["Network API providers<br/>Demo mocks or Sandbox"]
  Providers -. "OAuth, configured" .-> Sandbox[("Sandbox network APIs")]
  App --> Ctx["Operational context<br/>assignments, transport, maintenance"]
  App -. "optional narration" .-> Bedrock[("Amazon Bedrock<br/>Nova 2 Lite")]
  App --> Session[("Streamlit session state")]
  App --> Files[("Committed synthetic data files")]
```

## Component architecture
```mermaid
flowchart TB
  UI["app.py router + 9 pages + ui/"] --> Services["services/ scenarios, incidents, actions, audit, export"]
  UI --> Assistant["assistant/ guardrails, intents, knowledge"]
  Services --> Agent["agent/ ResilioAgent + 20 tools; triage loop"]
  Agent --> Providers["providers/ contracts, Demo, Sandbox (OAuth), Normalizer"]
  Agent --> Decision["decision/ correlation, confidence, engine"]
  Services --> Telemetry["telemetry.py heartbeat monitor"]
  Assistant --> LLM["llm/ Bedrock client, fact packs, grounding check"]
  Services --> Repo[("repositories.py in session state")]
  Repo --> Data["data_loader.py: data/synthetic/*.csv"]
```

## Primary investigation sequence
```mermaid
sequenceDiagram
  participant U as User
  participant A as ResilioAgent
  participant P as Provider
  participant C as Operational context
  participant D as DecisionEngine
  U->>A: Run Unexpected Excavator Location (Scenario Lab)
  A->>P: connectivity, network availability, location verification
  A->>C: assignment, transport, maintenance, related assets
  A->>D: correlated evidence
  D-->>A: UNEXPECTED_ASSET_LOCATION, 94, risk flag
  A->>A: exception, notification, site confirmation, recheck (simulated)
  A-->>U: escalation awaiting approval
  U->>A: Approve or Reject
```

## Planned-transfer comparison
```mermaid
sequenceDiagram
  participant A as ResilioAgent
  participant C as Transport context
  participant D as DecisionEngine
  A->>A: Location Verification FALSE at original site
  A->>C: active transport job to Ballarat
  C-->>A: ACTIVE, window current
  A->>D: evidence
  D-->>A: PLANNED_ASSET_MOVEMENT
  A->>A: schedule destination verification, no escalation
```

## Decision hierarchy
```mermaid
flowchart TB
  S[Evidence] --> R1{1 Transport or maintenance explains?}
  R1 -- yes --> P[PLANNED_ASSET_MOVEMENT]
  R1 -- no --> R2{2 Applicable outage?}
  R2 -- yes --> RO[REGIONAL_NETWORK_OUTAGE]
  R2 -- no --> R3{3 Several site assets down, network up?}
  R3 -- yes --> LS[LOCAL_SITE_FAILURE]
  R3 -- no --> R4{4 One asset, location verified?}
  R4 -- yes --> IA[INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE]
  R4 -- no --> R5{5 All unexpected-location evidence aligns?}
  R5 -- yes --> UL[UNEXPECTED_ASSET_LOCATION + risk flag]
  R5 -- no --> R6{6 Repeated drops, degraded network?}
  R6 -- yes --> CD[CONNECTIVITY_DEGRADATION]
  R6 -- no --> R7{7 Cleared, no location risk?}
  R7 -- yes --> RT[RECOVERED_TRANSIENT_EVENT]
  R7 -- no --> IE[INSUFFICIENT_EVIDENCE]
```

## Agent state machine
```mermaid
stateDiagram-v2
  [*] --> READY
  READY --> EVENT_RECEIVED
  EVENT_RECEIVED --> GATHERING_SIGNALS
  GATHERING_SIGNALS --> CHECKING_OPERATIONAL_CONTEXT
  CHECKING_OPERATIONAL_CONTEXT --> CORRELATING_EVIDENCE
  CORRELATING_EVIDENCE --> CLASSIFYING
  CLASSIFYING --> SELECTING_RUNBOOK
  SELECTING_RUNBOOK --> EXECUTING_SAFE_ACTIONS
  EXECUTING_SAFE_ACTIONS --> SCHEDULED_FOR_RECHECK
  SCHEDULED_FOR_RECHECK --> AWAITING_APPROVAL
  AWAITING_APPROVAL --> ESCALATED: approved
  AWAITING_APPROVAL --> SCHEDULED_FOR_RECHECK: rejected
  SCHEDULED_FOR_RECHECK --> RECHECKING
  RECHECKING --> RESOLVED: cleared
  RECHECKING --> HUMAN_REVIEW_REQUIRED: unclear
  RECHECKING --> SCHEDULED_FOR_RECHECK: persists
  SELECTING_RUNBOOK --> HUMAN_REVIEW_REQUIRED: low confidence
```

## Deployment architecture
```mermaid
flowchart LR
  Browser --> Nginx["AWS EC2 t3.small, Sydney<br/>nginx :80 (WebSocket proxy)"]
  Nginx --> Container["Docker: python:3.11-slim, non-root<br/>Streamlit :8501 on 127.0.0.1"]
  Container --> State[("Session state, no database")]
  Container -. "HTTPS, Bedrock API key" .-> Bedrock[("Amazon Bedrock ap-southeast-2<br/>Nova 2 Lite")]
  Dev["Developer PC"] -- "deploy.py: tar + scp + setup.sh" --> Nginx
```

## Contract-faithful provider layer
```mermaid
flowchart LR
  Agent["ResilioAgent tools"] --> Builders["Contract request builders<br/>method, path, params or body, x-correlator"]
  Builders --> Demo["DemoNetworkProvider"]
  Builders --> Sandbox["SandboxNetworkProvider<br/>HTTPX to configured base URL + confirmed path"]
  Demo --> Loader["Fixture loader<br/>recorded samples win over synthetic"]
  Loader --> Fixtures[("fixtures folder (JSON per API)")]
  Demo --> Exchange["ApiExchange + source badge"]
  Sandbox --> Exchange
  Exchange --> Contract["Contract models<br/>Pydantic aliases; assumed names in unconfirmed_fields.py"]
  Contract --> Normalizer["SignalNormalizer"]
  Normalizer --> Evidence["EvidenceBundle to DecisionEngine"]
```
- `siteguard/providers/contracts/` holds the request and response models for Network Availability, Location Verification, Location Retrieval and Loss of Connectivity. `unconfirmed_fields.py` is the only home for assumed names.
- Each provider method returns a `ProviderResult` with the parsed contract response and an `ApiExchange`. The exchange holds the request, HTTP status, response headers and body, correlator, source and capture time. The authorization header is never stored.
- `SignalNormalizer` is the only place where contract values are interpreted, for example `verificationResult` "TRUE"/"FALSE" or outage categories.
- Freshness uses the response's own timestamps. The reference time is `captured_at` for recorded samples and sandbox responses, and the simulated clock for synthetic fixtures.
