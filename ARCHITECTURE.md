# Architecture

Telstra Resilio is an independent hackathon prototype. The application does not depend on Mermaid rendering. These diagrams are documentation only.

## System context
```mermaid
flowchart LR
  Operator([Operations user]) --> App[Resilio Streamlit app]
  App --> Providers[Providers: Demo or Sandbox]
  Providers -. optional, configured .-> Sandbox[(Sandbox network APIs)]
  App --> Ctx[Synthetic operational context]
  App --> Session[(Streamlit session state)]
```

## Component architecture
```mermaid
flowchart TB
  UI[app.py + pages + ui/] --> Services[services/]
  Services --> Agent[agent/ ResilioAgent + tools]
  Agent --> Providers[providers/ Base, Demo, Sandbox, Normalizer, Factory]
  Agent --> Decision[decision/ correlation, confidence, engine]
  Services --> Repo[(repositories.py in session state)]
  Agent --> Repo
```

## Primary investigation sequence
```mermaid
sequenceDiagram
  participant U as User
  participant A as ResilioAgent
  participant P as Provider
  participant C as Operational context
  participant D as DecisionEngine
  U->>A: Run Judge Demo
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
  Browser --> HTTPS[Streamlit Community Cloud] --> App[app.py, Python 3.11]
  App --> State[(Session state, no database)]
  Local[docker compose] --> Container[python:3.11-slim, non-root, :8501]
```
