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
`app.py` Command Center (Judge Demo, KPIs, charts, recent incidents). `pages/1_Scenario_Lab.py`, `2_Incident_Intelligence.py`, `3_Asset_Intelligence_and_Agent_Activity.py`, `4_Business_Impact_Architecture_and_Settings.py`. Each calls `bootstrap()` first.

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
