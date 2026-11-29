# Design: connected-asset-resilience

## 1. Logical architecture
Streamlit pages -> `ui/` components -> `services/` -> `agent/` (ResilioAgent) -> `providers/` (signals) and `decision/` (correlation, confidence, engine). State lives in a `Repository` held in `st.session_state`.

## 2. Components
| Module | Responsibility |
|---|---|
| `config.py` | pydantic-settings; env, `.env`, optional `st.secrets`; sandbox-configured check; no secret exposure |
| `enums.py`, `models.py` | Enums and Pydantic models |
| `synthetic_data.py` | Seed-2026 sites, assets, assignments, jobs, bookings, 30-day history |
| `repositories.py` | In-memory Repository (incidents, actions, audit, runs, decisions) |
| `app_state.py` | Session-state access (`get_repo`) |
| `providers/*` | Provider abstraction, normalizer, factory |
| `decision/correlation.py` | Freshness, contradictions, missing evidence |
| `decision/confidence.py` | Seven-factor score and penalties |
| `decision/engine.py` | Ordered rules, risk flag, severity, low-confidence guard |
| `agent/*` | States, tools, approvals policy, orchestrator |
| `services/*` | Operational context, incident, action, audit, explanation, scenario lifecycle |
| `metrics.py` | Business metrics from baseline and live incidents |
| `geo.py` | Haversine, geofence polygon |
| `ui/*` | Styles, components, charts, formatters |

## 3. Data models
Site, Asset, ConnectivityEvent, NetworkSignal, LocationVerification, TelematicsObservation, AssetAssignment, TransportJob, MaintenanceBooking, Incident, DecisionRecord, ActionRecord, AuditEvent, BusinessMetricSnapshot, ScenarioDefinition, ScenarioStep, AgentToolInvocation, plus ConfidenceFactor, ConnectivitySignal, EvidenceBundle, ProviderCall and ScenarioRun. Datetimes are `AwareDatetime` (UTC).

## 4. Provider abstraction
`BaseNetworkProvider` (ABC): `get_device_connectivity`, `get_network_availability`, `verify_asset_location`, `get_optional_telematics_location`. Providers return raw dicts or raise `ProviderError(code, safe_message)`. `SignalNormalizer` converts raw dicts to models. `DemoNetworkProvider` reads the scenario definition. `SandboxNetworkProvider` uses HTTPX with Bearer token, timeout, SSL/CA/proxy settings from config and maps every failure to `ProviderError`. Telematics is always deterministic synthetic. `ProviderFactory` returns Demo plus the notice when Sandbox is not configured.

## 5. Decision rules (priority order)
1. PLANNED: active transport or maintenance and location not verified.
2. REGIONAL: network OUTAGE applicable and connectivity lost.
3. LOCAL_SITE: network AVAILABLE and 2 or more assets at the site unreachable.
4. INDIVIDUAL: one asset lost, all related reachable, location verified, network available.
5. UNEXPECTED: mobile, lost, network available, location false, evidence CURRENT (15 min or less), no transport, no maintenance, assignment matches site, all related reachable, no contradiction.
6. DEGRADATION: 3 or more flaps, network DEGRADED, location verified.
7. RECOVERED: connectivity recovered and location not false.
8. INSUFFICIENT: otherwise.
Risk flag only from rule 5. Severity: UNEXPECTED/LOCAL HIGH; REGIONAL/INDIVIDUAL/INSUFFICIENT MEDIUM; PLANNED INFO; others LOW. Confidence below 55 overrides to INSUFFICIENT.

## 6. Confidence calculation
Points per factor, scored against the chosen classification: network (25 if consistent, 10 for insufficient, 5 if inconsistent, 0 unknown); connectivity (20 for 2 or more confirmations or repeated flaps, 15 for 1); location (20 consistent and fresh, 5 inconsistent, 0 unknown or stale; regional unknown 10); context (5 each for assignment, transport records, maintenance records); related (10 x fraction); freshness (5/4/3/2/0 by age 2/5/10/15 min); history (5 for 3+, 3 for 1+ prior similar events). Penalties: provider failure -8, contradiction -15, fallback -5, unavailable record set -5, partial site correlation -5. Primary scenario: 25+20+20+15+10+4+0 = 94.

## 7. Bounded-agent state machine
States: READY, EVENT_RECEIVED, GATHERING_SIGNALS, CHECKING_OPERATIONAL_CONTEXT, CORRELATING_EVIDENCE, CLASSIFYING, SELECTING_RUNBOOK, EXECUTING_SAFE_ACTIONS, AWAITING_APPROVAL, SCHEDULED_FOR_RECHECK, RECHECKING, HUMAN_REVIEW_REQUIRED, RESOLVED, ESCALATED. A fixed investigation plan of ten tool steps runs, then `classify_incident` appends a runbook by classification. Each step calls one tool, records an `AgentToolInvocation` and an audit event, and advances simulated time.

## 8. Scenario state management
JSON files in `scenarios/` define evidence and recheck outcomes. A `ScenarioRun` per scenario is stored in the Repository: plan, step index, simulated time, status (NOT_STARTED, RUNNING, PAUSED, AWAITING_APPROVAL, WAITING_RECHECK, COMPLETE), auto flag, evidence, provider calls, tool calls, signal log. Playback: each rerun executes one step, sleeps about 1.1 s, then `st.rerun()`. Pause clears the auto flag.

## 9. Streamlit pages
`app.py` is the router (`st.navigation` with sections Overview, Operations and Insights). `pages/0_Dashboard.py` shows KPIs, insights (`siteguard/insights.py`) and charts. The other pages are `pages/6_Resilio_Assistant.py`, `1_Scenario_Lab.py`, `2_Incident_Intelligence.py`, `3_Asset_Intelligence_and_Agent_Activity.py`, `5_Autonomous_Shift_Triage.py` and `4_Business_Impact_Architecture_and_Settings.py`. Each calls `bootstrap()` first.

## 10. Session-state design
Key `resilio_repo` holds the Repository (baseline data, runs, incidents, actions, audit, assumptions, mode, telematics toggle). Widget keys are prefixed by page. Selected scenario and incident IDs use `selected_scenario_id` and `selected_incident_id`.

## 11. Public deployment
Entry `app.py`, `requirements.txt`, `.streamlit/config.toml`, Python 3.11, no secrets, relative paths (resolved from `Path(__file__)`), no file writes.

## 12. Security boundaries
Secrets only through env or secrets (never logged, shown as configured yes/no). Prohibited actions are enforced by an allow-list in `agent/approvals.py`. Consequential actions cannot complete without an approval call. Sandbox failures never fall back to success.

## 13. Error handling
`ProviderError` carries a code and safe message. Agent records a provider failure and continues with UNKNOWN evidence. UI wraps scenario actions, shows `st.error` with a safe message, and logs detail.

## 14. Verification strategy
Non-test checks only: compileall, import check, requirements cross-check, headless startup, ad hoc driver scripts outside the repo (and Streamlit AppTest from a temp script), CSV checks, marker search, deployment file checks.

## 15. Contract-faithful provider design (R15)
- **Contracts** (`siteguard/providers/contracts/`):
  - `common.py` holds `ContractModel`, `Point`, `Area`, `Device`, `ApiRequest`, `ApiExchange`, `ProviderResult[T]`, `ProviderSource` and its badges, the seeded correlators, time parsing and the confirmed-contract list.
  - There is one module per API, each with a `build_request(...)` function and response models using Pydantic aliases.
  - `verificationResult` stays a string enum at this layer.
  - `unconfirmed_fields.py` is the only home for assumed names.
- **Fixtures** (`fixtures/<api>/<NAME>.json`): the raw body plus `_meta` (`source`, `http_status`, optional `captured_at`). `providers/fixtures.py` loads `recorded/` first. Error fixtures (`http_status` >= 400) raise `ProviderError` exactly like a real failure.
- **Demo provider**: builds the same request as Sandbox, answers it from the scenario's fixture, echoes the requested device identifier and validates against the contract model. A mismatch raises `CONTRACT_MISMATCH`.
- **Sandbox provider**: joins the configured base URL with the confirmed path and sends `x-correlator` plus the auth header from `unconfirmed_fields`. It maps every failure to `ProviderError` with the exchange attached and never falls back to synthetic data.
- **Normalizer**:
  - Loss of Connectivity: DISCONNECTED for at least 2 minutes counts as a confirmed loss. Recent disconnect alerts (synthetic alert history) become the flap count.
  - Network Availability: `current` records give OUTAGE, or DEGRADED when the cause matches a degradation keyword. No current records gives AVAILABLE. Age is taken from `timestamp`.
  - Location Verification: TRUE and FALSE map to verified and not verified. Any other value is not decisive. Age is taken from `lastLocationTime`.
  - Telematics: the circle centre, or the polygon centroid.
- **Scenario mapping**:

  | Scenario | Connectivity | Network | Location | Telematics |
  |---|---|---|---|---|
  | 1 | DISCONNECTED | NO_RECORDS | VERIFICATION_FALSE | none |
  | 2 | DISCONNECTED | NO_RECORDS | VERIFICATION_FALSE | LOCATION_POLYGON (optional) |
  | 3 | DISCONNECTED | CURRENT | VERIFICATION_TRUE | none |
  | 4 and 5 | DISCONNECTED | NO_RECORDS | VERIFICATION_TRUE | none |
  | 6 | DISCONNECTED, 5 alerts | PAST_AND_CURRENT_DEGRADED_SERVICE | VERIFICATION_TRUE | none |
  | 7 | DISCONNECTED | GENERIC_400 | VERIFICATION_FALSE_STALE | LOCATION_CIRCLE (forced, contradicting) |

  Scenario 2 also has an active transport job. Scenario 7 also has transport records unavailable.
- **Primary confidence** is unchanged: 25 + 20 + 20 + 15 + 10 + 4 + 0 = 94.
- **UI**: provider calls tab and Settings preview render `ApiExchange` with its badge. The map draws the geofence, Network Availability outage polygons and, when supplied, the telematics area with an approximate straight-line displacement.

## 16. Session metrics (R16)
`compute_metrics(repo, include_baseline)` adds the 30-day synthetic history only when `include_baseline` is true. The Dashboard shows the totals, with this session's contribution as the metric delta.

## 17. Autonomous shift triage (R17)
`siteguard/agent/triage.py` holds a `TriageRun` in `Repository.triage` and works through an agenda of PERCEIVE, CORRELATE and PLAN, then one ACT per group, then VERIFY and REPORT.
- **Inbox:** built from the unreachable assets of four shift scenarios, with seeded arrival offsets.
- **Correlation:** alerts are grouped by site within a 5-minute window.
- **Plan:** groups are ordered by score = 10 × highest criticality weight + number of assets. Each group is matched to the scenario whose site and unreachable-asset set equal the group's, which supplies the synthetic evidence.
- **ACT:** each group runs `scenario_service.start_run` plus `run_to_completion`.
- **VERIFY:** five guardrail checks run per incident.
- **REPORT:** the shift handover and human queue are written.
- **Playback:** the page plays one agenda item per rerun, like scenario playback, with no threads.

## 18. Resilio Assistant (R18)
`siteguard/assistant/` contains these parts:
- `guardrails.check` runs first.
- Imperative safe tools follow (scenario, recheck, triage).
- Then the theft question handler.
- Then intent handlers that resolve a focus incident: an explicit incident ID first, then an asset ID, scenario words, the selected incident, and finally the most recent incident.
- Then the documented knowledge entries, and finally an explicit out-of-scope reply.

Replies are `AssistantReply(text, citations, intent, grounded, guardrail, action_taken)`. Chat history is `Repository.chat` and is redacted before storage. No model, no network, no secrets.
