# Flow diagrams

Step-by-step flows through Telstra Resilio. For the structural views (components, providers, deployment), see [ARCHITECTURE.md](ARCHITECTURE.md). All data is synthetic and every external action is simulated.

## IoT data flow (devices, network APIs, Resilio)
```mermaid
flowchart LR
  D["IoT device on the asset<br/>SIM-connected telematics unit"] -- "Heartbeat every 60 s<br/>(signal, voltage, temperature)" --> T["Device telemetry stream<br/>data/synthetic/telemetry"]
  T --> HM{"Heartbeat monitor<br/>3 missed heartbeats?"}
  HM -- "Yes" --> AL["Unreachable alert"]
  AL --> RA["Resilio agent"]
  RA -- "By SIM number" --> LC["Loss of Connectivity API"]
  RA -- "By suburb, state, postcode" --> NA["Network Availability API"]
  RA -- "By SIM number + area" --> LV["Location Verification API"]
  RA -. "Optional" .-> LR["Location Retrieval API<br/>(customer telematics stand-in)"]
  RA --> OC["Operational context<br/>assignments, transport, maintenance"]
  LC --> DE["DecisionEngine"]
  NA --> DE
  LV --> DE
  OC --> DE
```
The devices never call the network APIs. Resilio calls them about a device, using its SIM number or its site's location.

## 1. End-to-end business flow (Signal to Outcome)
```mermaid
flowchart LR
  S["SIGNAL<br/>Loss of Connectivity<br/>Network Availability<br/>Location Verification"] --> C["CONTEXT<br/>Assignment, transport job,<br/>maintenance, related assets"]
  C --> I["INSIGHT<br/>Correlate and check freshness,<br/>contradictions, missing data"]
  I --> D["DECISION<br/>DecisionEngine: 8 ordered rules<br/>+ explainable confidence"]
  D --> A["ACTION<br/>Safe simulated actions;<br/>consequential ones wait for a human"]
  A --> O["OUTCOME<br/>Recheck, resolve or escalate;<br/>estimated time and cost avoided"]
```

## 2. Primary investigation: Unexpected Excavator Location
```mermaid
flowchart TD
  A["EXC-GEE-001 unreachable"] --> B["Assignment: Geelong site"]
  B --> C{"Network Availability"}
  C -- "No current outage" --> D{"Location Verification"}
  D -- "FALSE" --> E{"Approved transport or maintenance?"}
  E -- "None active" --> F{"Related site assets"}
  F -- "4 of 4 reachable" --> G{"Evidence fresh?"}
  G -- "Current" --> H["UNEXPECTED_ASSET_LOCATION<br/>Risk flag: POSSIBLE_UNAUTHORISED_MOVEMENT<br/>Confidence 94%, severity HIGH"]
  H --> I["Simulated: exception, fleet notification,<br/>site confirmation, recheck"]
  I --> J["Security escalation prepared"]
  J --> K{"Named human approver"}
  K -- "Approve" --> L["ESCALATED (simulated)"]
  K -- "Reject" --> M["Monitoring with recheck"]
  E -- "Active transport job" --> N["PLANNED_ASSET_MOVEMENT<br/>No escalation; verify at destination"]
```

## 3. Confidence calculation (primary scenario)
```mermaid
flowchart LR
  N["Network Availability<br/>25 of 25"] --> T(("94"))
  L["Loss of Connectivity<br/>20 of 20"] --> T
  V["Location Verification<br/>20 of 20"] --> T
  O["Operational context<br/>15 of 15"] --> T
  R["Related assets<br/>10 of 10"] --> T
  F["Freshness<br/>4 of 5"] --> T
  H["History<br/>0 of 5"] --> T
```
A score below 55 stops consequential automation and sends the case to human review as INSUFFICIENT_EVIDENCE.

## 4. Autonomous shift triage (agent loop)
```mermaid
flowchart LR
  P["PERCEIVE<br/>Read 11 synthetic alerts"] --> C["CORRELATE<br/>Group by site within 5 min<br/>11 alerts to 4 incidents"]
  C --> PL["PLAN<br/>Order by criticality<br/>and blast radius"]
  PL --> A["ACT<br/>Run bounded ResilioAgent<br/>per incident"]
  A --> V["VERIFY<br/>5 guardrail checks<br/>per incident"]
  V --> R["REPORT<br/>Shift handover and<br/>human decision queue"]
  A -. "next incident" .-> A
```

## 5. Bounded agent state machine
```mermaid
stateDiagram-v2
  [*] --> EVENT_RECEIVED
  EVENT_RECEIVED --> GATHERING_SIGNALS
  GATHERING_SIGNALS --> CHECKING_OPERATIONAL_CONTEXT
  CHECKING_OPERATIONAL_CONTEXT --> CORRELATING_EVIDENCE
  CORRELATING_EVIDENCE --> CLASSIFYING
  CLASSIFYING --> SELECTING_RUNBOOK
  SELECTING_RUNBOOK --> EXECUTING_SAFE_ACTIONS
  SELECTING_RUNBOOK --> HUMAN_REVIEW_REQUIRED: confidence below 55
  EXECUTING_SAFE_ACTIONS --> SCHEDULED_FOR_RECHECK
  SCHEDULED_FOR_RECHECK --> AWAITING_APPROVAL: consequential action
  AWAITING_APPROVAL --> ESCALATED: human approves
  AWAITING_APPROVAL --> SCHEDULED_FOR_RECHECK: human rejects
  SCHEDULED_FOR_RECHECK --> RECHECKING
  RECHECKING --> RESOLVED: condition cleared
  RECHECKING --> SCHEDULED_FOR_RECHECK: still present
```

## 6. Resilio Assistant request flow (grounded, responsible AI)
```mermaid
flowchart TD
  Q["User message"] --> G{"Guardrails"}
  G -- "Instruction override, prohibited action,<br/>approval command, personal data" --> RF["Refuse or redact,<br/>explain the rule"]
  G -- "Passes" --> T{"Imperative safe tool?"}
  T -- "Run scenario, recheck, shift triage" --> TR["Run simulated tool,<br/>report the result"]
  T -- "No" --> TH{"Theft question?"}
  TH -- "Yes" --> RS["Risk-flag statement +<br/>grounded incident facts"]
  TH -- "No" --> IN{"Intent"}
  IN --> FA["Answer from session data:<br/>incidents, decisions, evidence,<br/>provider calls, audit trail"]
  IN --> KB["Answer from documented rules"]
  IN --> OS["No grounded answer: say so"]
  FA --> NV{"AI narration on?"}
  KB --> NV
  NV -- "Yes" --> NOVA["Nova 2 Lite on Bedrock<br/>phrases the facts only"]
  NOVA --> GC{"Grounding check<br/>figures and IDs in facts,<br/>no theft, no action claims"}
  GC -- "Pass" --> SRC["Reply + sources + AI badge"]
  GC -- "Fail" --> SRC2["Plain grounded reply"]
  NV -- "No" --> SRC2
  TR --> SRC
  RS --> SRC
```

## 7. Human approval flow
```mermaid
sequenceDiagram
  participant Ag as ResilioAgent
  participant In as Incident
  participant Hu as Named approver
  participant Au as Audit trail
  Ag->>In: Prepare security escalation (AWAITING_APPROVAL)
  Ag->>Au: ACTION_SECURITY_ESCALATION awaiting approval
  Hu->>In: Approve or Reject, with name and comment
  In->>Au: APPROVAL_APPROVED or APPROVAL_REJECTED
  Note over In: Simulated action. No external system was changed.
```

## 8. Provider data flow (Demo, recorded sample, Sandbox)
```mermaid
flowchart LR
  R["Contract request<br/>method, path, body, x-correlator"] --> M{"Mode"}
  M -- "DEMO" --> F{"Recorded sample exists?"}
  F -- "Yes" --> RS["Recorded sandbox sample"]
  F -- "No" --> SM["Synthetic contract mock"]
  M -- "SANDBOX (configured)" --> HX["HTTPX to configured base URL"]
  HX -- "Success" --> SR["Sandbox API response"]
  HX -- "Error" --> PE["Controlled provider error<br/>lowers confidence, no synthetic fallback"]
  RS --> NZ["Contract validation, then SignalNormalizer"]
  SM --> NZ
  SR --> NZ
```
