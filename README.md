# Telstra Resilio: Connected Asset Operational Resilience

> *Know when an asset is unreachable. Understand why. Take the safest next action.*

"Telstra Resilio" is a proposed prototype name. It uses no Telstra logo or brand asset, no internal Telstra information, no real customer or asset data, no real endpoints and no real credentials. All data is synthetic.

## Product overview
An operator gets an alert that a connected excavator is unreachable. That alert alone does not say why. Resilio combines network, location and operational evidence to give a cautious classification, an explainable confidence score and the safest approved next action.

## Business problem
A single "unreachable" alert could mean a network outage, a site power problem, a faulty device, an approved transfer, a maintenance movement, an unexpected asset-location exception, intermittent degradation, or missing and contradictory evidence. Each needs a different response. Treating them all as field incidents wastes time and money and can trigger false security escalations.

## Realistic claim boundaries
| Signal | What it means | What it does not prove |
|---|---|---|
| Loss of Connectivity | The device or telematics unit became unreachable | Asset failure, movement, unauthorised movement or theft |
| Network Availability | Whether an applicable outage or degradation may explain the exception | Anything about the asset itself |
| Location Verification | Whether the device can be verified inside an expected operating area | Continuous GPS tracking. A failed result alone never triggers security escalation |
| Customer telematics (optional) | Customer-provided coordinates, always shown as "Synthetic customer telematics data" | It is not a Location Verification response |
| Operational context | Assignment, transport jobs and maintenance bookings explain whether movement is expected | |

Resilio never classifies an event as theft. The key exception is `UNEXPECTED_ASSET_LOCATION`, with an optional risk flag `POSSIBLE_UNAUTHORISED_MOVEMENT`. "A risk flag indicates that operational verification is required. It is not confirmation of theft or wrongdoing."

## Decision classifications (priority order)
1. PLANNED_ASSET_MOVEMENT 2. REGIONAL_NETWORK_OUTAGE 3. LOCAL_SITE_FAILURE 4. INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE 5. UNEXPECTED_ASSET_LOCATION 6. CONNECTIVITY_DEGRADATION 7. RECOVERED_TRANSIENT_EVENT 8. INSUFFICIENT_EVIDENCE

## Confidence
Integer 0 to 100: Network 25, connectivity 20, location 20, operational context 15, related assets 10, freshness 5, history 5. Stale signals, missing data, provider failures, contradictions, unavailable records, fallback evidence and partial correlation reduce the score. Below 55 the agent stops consequential automation and requests human review. The primary scenario scores 25+20+20+15+10+4+0 = **94** from its evidence.

## Bounded agent and human approvals
`ResilioAgent` is a bounded state machine with 14 states and 20 tools, not a chatbot. It may collect signals, check context, classify, create operational exceptions, run simulated read-only diagnostics, send simulated notifications, request simulated site confirmation, schedule rechecks and close recovered incidents. **Field dispatch and asset-security escalation always require human approval.** Everything is simulated: "Simulated action. No external system was changed."

## Seven scenarios
1. Unexpected Excavator Location (primary judge demo) 2. Approved Equipment Transfer (false-positive prevention) 3. Regional Network Outage 4. Local Site Failure 5. Individual Asset Connectivity Failure 6. Intermittent Network Degradation 7. Incomplete or Conflicting Evidence

Scenarios 1 and 2 use the same failed Location Verification. Scenario 2 is explained by an active transport job, so no security incident or dispatch is created.

## Business metrics
Raw alerts processed, signals gathered, alerts correlated, duplicates avoided, planned movements explained, field investigations avoided, time saved, cost avoided, emissions avoided, mean time to classify, recovery rate and more. Defaults: 20 min per manual investigation, AUD 500 per field investigation, 35 kg CO2e per field trip. *Estimated outcomes based on synthetic scenarios and configurable demonstration assumptions. Production benefits would require validation using customer operational data.*

## How IoT data and the APIs fit together
1. **Devices send telemetry.** Each asset has a SIM-connected telematics unit that sends a heartbeat every 60 s, with signal strength, voltage and temperature.
2. **The heartbeat monitor raises the alert.** When a device misses 3 heartbeats, Resilio raises an unreachable alert. The **Device Telemetry** page shows the heartbeat timeline, signal strength and fleet status.
3. **Network APIs explain it.** Resilio calls Loss of Connectivity, Network Availability and Location Verification *about* that device: by its SIM number, or by its site's suburb, state and postcode. Location Retrieval is optional. The devices never call the APIs themselves.
4. **Context and decision.** Assignment, transport and maintenance records, plus the state of nearby devices, lead to a cautious decision.

## Synthetic data (committed files)
All data is fictional and lives in committed files:
- `data/synthetic/`: sites, assets, assignments, transport jobs, maintenance bookings, the 30-day connectivity history (284 records) and 7 device telemetry streams (about 600 heartbeats each).
- `fixtures/`: API responses.
- `scenarios/`: scenario definitions.

The files were generated once with seed 2026 by `scripts/generate_synthetic_data.py`. The app loads and validates them at the start of each session and never generates data at runtime. Browse and download every file under **Insights â†’ Synthetic Data**. See [data/synthetic/README.md](data/synthetic/README.md) for the data dictionary.

## Local setup
Windows PowerShell:
```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
streamlit run app.py
```
If script activation is blocked, run only this process-scoped command first:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```
macOS / Linux:
```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

## Streamlit Community Cloud
1. Push this repository to GitHub (never commit `.env` or `.streamlit/secrets.toml`).
2. In Streamlit Community Cloud choose **New app**, select the repository and branch, set the main file to `app.py`, and choose Python 3.11 in advanced settings.
3. Deploy. No secrets are needed. DEMO mode uses session state only, relative paths and no database.

## Optional Sandbox mode
Set values in `.env` or in Streamlit secrets (see `.env.example`): `APP_MODE`, `NETWORK_API_TOKEN`, `CONNECTIVITY_API_URL`, `NETWORK_AVAILABILITY_API_URL`, `LOCATION_VERIFICATION_API_URL`, `API_TIMEOUT_SECONDS`, `VERIFY_SSL`, `CUSTOM_CA_BUNDLE`, `HTTPS_PROXY`, `HTTP_PROXY`, `NO_PROXY`. Resilio ships no endpoint URLs. If any required value is missing it shows "Sandbox integration is not configured. Running deterministic Demo Mode." Sandbox failures (timeout, invalid JSON, 401, 403, 404, 429, 5xx, SSL) become controlled provider errors that lower confidence. They are never replaced by synthetic success. The base URLs come from configuration. Resilio appends the confirmed paths and sends an `x-correlator` header on every request. `LOCATION_RETRIEVAL_API_URL` (optional), `CONNECTIVITY_API_METHOD` and `LOCATION_MAX_AGE_SECONDS` are also read. A missing `CUSTOM_CA_BUNDLE` file gives an `SSL_CONFIG` error.

**OAuth 2.0 client credentials.** If `OAUTH_TOKEN_URL` (or `TOKEN_URL`), `OAUTH_CLIENT_ID` and `OAUTH_CLIENT_SECRET` are set, Sandbox mode fetches a token. It sends `grant_type=client_credentials`, the client ID and secret, and `OAUTH_SCOPE`. It caches the token until it expires and sends `Authorization: Bearer <token>`. A failed token request is a controlled `AUTH_FAILED` error, and the secret is never stored or shown.

**Partial configuration.** Sandbox mode calls only the APIs that have a URL. The others use labelled synthetic mocks, and the UI says which is which. Example `.env` for Network Availability only:
```
APP_MODE=SANDBOX
API_URL=https://<sandbox host>/.../network-availability/v1/status
TOKEN_URL=https://<sandbox host>/.../openid-connect/token
OAUTH_CLIENT_ID=...
OAUTH_CLIENT_SECRET=...
OAUTH_SCOPE=iot-naap-network-availability:read
```

## Contract-faithful API mocks
DEMO mode answers each provider call with a fixture in `fixtures/<api>/`. The fixtures follow the real request and response shape of the four hackathon sandbox APIs. Every call records the raw request (method, path, query or body, `x-correlator`) and the raw response envelope.

Each call is shown with one of these badges:
- **"Synthetic mock following the sandbox API contract"**: a synthetic fixture answered the call.
- **"Recorded sandbox sample"**: a pasted sandbox response answered the call.
- **"Sandbox API response"**: a real Sandbox-mode call answered it.

Mock output is never labelled as a live call.

| API | Confirmed contract | Fixtures |
|---|---|---|
| Network Availability | `GET /network-availability/v1/status?suburb&state&postcode`; envelope `correlation-id`, `status` 200, `timestamp` (epoch ms); categories `past`, `current`, `near_future`, `far_future` | four sandbox scenarios, `PAST_AND_CURRENT_DEGRADED_SERVICE`, `GENERIC_400` |
| Location Verification (beta) | `POST /location-verification/verify` (`verifyLocation`), `x-correlator`; body `device.phoneNumber`, `area.areaType` `CIRCLE`, `maxAge`; 200 `verificationResult` string `TRUE`/`FALSE`, `lastLocationTime` | `VERIFICATION_TRUE`, `VERIFICATION_FALSE`, `VERIFICATION_TRUE_WITH_DEVICE`, `VERIFICATION_FALSE_STALE` |
| Location Retrieval (beta) | `POST /location-retrieval/retrieve` (`retrieveLocation`), `x-correlator`; body `device.phoneNumber`, `maxAge`; 200 `Location`; 400 `Generic400` | `LOCATION_CIRCLE`, `LOCATION_POLYGON`, `LOCATION_CIRCLE_WITH_DEVICE` |
| Loss of Connectivity | description only, no spec seen | `CONNECTIVITY_CONNECTED`, `CONNECTIVITY_DISCONNECTED` |

**Unconfirmed assumptions** are kept in one file, `siteguard/providers/contracts/unconfirmed_fields.py`, with each line marked "UNCONFIRMED - verify against real sandbox JSON". They cover:
- Area names: `center {latitude, longitude}`, `radius` (metres) and polygon `boundary`.
- `matchRate` and the extra `verificationResult` values `UNKNOWN` and `PARTIAL`.
- The `maxAge` unit (seconds).
- The error body shape (`status`, `code`, `message`).
- The `Authorization: Bearer` scheme.
- Outage record field names (`cause`, `startTime`, `endTime`, `affectedAreas`).
- The whole Loss of Connectivity shape.

The Settings page lists the confirmed elements and the unconfirmed assumptions side by side.

**How the decision logic uses the contract values:**
- `SignalNormalizer` maps `verificationResult` `TRUE` to verified and `FALSE` to not verified. `UNKNOWN` and `PARTIAL` are treated as not decisive.
- A `current` outage record means OUTAGE. If its cause indicates degradation, it means DEGRADED instead.
- No current records means AVAILABLE.
- Freshness comes from `lastLocationTime` and `timestamp`.

**Optional telematics** uses Location Retrieval-shaped fixtures. It is shown only as "Synthetic customer telematics data", never as Location Verification. In Sandbox mode it is called only when `LOCATION_RETRIEVAL_API_URL` is set and telematics is switched on.

**Device identifiers** are fictional (`+1234567001` to `+1234567015`) and labelled "Synthetic device identifier".

**Dropping in recorded sandbox JSON:**
1. Paste the response body into `fixtures/<api>/recorded/<NAME>.json`.
2. Add `"_meta": {"source": "recorded_sandbox_sample", "captured_at": "<ISO-8601 UTC>"}`.
3. Restart the app.

Recorded files take priority over synthetic ones. Freshness is measured from `captured_at`. A sample that does not fit the contract raises a visible `CONTRACT_MISMATCH` error, which you fix in `unconfirmed_fields.py`. See `fixtures/README.md`.

## Docker backup
```bash
docker compose up --build
```
Open http://localhost:8501. The image uses python:3.11-slim, a non-root user, port 8501 and a Streamlit health check, in DEMO mode with no database.

## Security
See [SECURITY.md](SECURITY.md). Highlights: no secrets in code, no secret logging, simulated actions only, approvals required for consequential actions, prohibited actions not implemented.

## Limitations
Synthetic data and simulated clock. No real network integration is verified. Session-state storage resets per session. Location Verification is represented as a yes/no result. Estimated outcomes are illustrative. No authentication.

## Production evolution
Real provider adapters behind the same interface, customer identity and roles, durable storage and audit retention, integration with real transport and maintenance systems, validated thresholds, monitoring and a security review. A proposed "Network and Asset Context API" is shown in the app and is not an existing Telstra API.

## Documents
- **Architecture and flow diagrams:** [docs/architecture/](docs/architecture/README.md). [diagrams.html](docs/architecture/diagrams.html) shows all 17 diagrams on one offline page with SVG download. [ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) and [FLOWS.md](docs/architecture/FLOWS.md) are the Markdown sources.
- **Demo scripts:** [3-minute video script](docs/demo/DEMO_VIDEO_SCRIPT_3MIN.md) and [4-minute live script](docs/demo/DEMO_SCRIPT_4MIN_LIVE.md).
- **Other:** [SECURITY.md](SECURITY.md), [fixtures/README.md](fixtures/README.md), and the Kiro spec in `.kiro/specs/connected-asset-resilience/`.

## Autonomous shift triage (agentic workflow)
The **Auto-Investigate Alerts** page gives the agent a goal:

> "Explain every unreachable-asset alert in this shift, group duplicates, resolve what is safe to resolve, and hand anything consequential to a human with evidence."

It then works through an inbox of 11 synthetic alerts from three sites:
1. **Perceive:** reads the inbox.
2. **Correlate:** groups alerts by site within a 5-minute window. In the demo, 11 alerts become 4 incidents and 7 duplicates are avoided.
3. **Plan:** prioritises by criticality and blast radius.
4. **Act:** runs the bounded ResilioAgent with its 20 tools for each incident.
5. **Verify:** self-checks every decision against five guardrails (approved class, risk flag scope, low-confidence stop, human approval, simulated actions).
6. **Report:** writes a shift handover and a human decision queue.

Every phase is shown in a reasoning trace. The agent never approves, dispatches or escalates.

## Resilio Assistant (grounded, responsible AI)
The **Resilio Assistant** page is a chat interface. It answers questions about incidents, confidence, evidence, next steps, APIs and data.
- **Grounded:** answers are assembled only from session state, scenario files and documented rules, and every reply lists its sources. If there is no grounded answer, it says so.
- **No model:** no AI model generates text, so it cannot hallucinate, and it needs no API key.
- **Guardrails:** it refuses instruction-override attempts, prohibited actions and approval commands. It removes emails and real phone numbers from chat history. It answers theft questions with the risk-flag statement and never confirms theft.
- **Agentic tools:** on an imperative request it can run safe, simulated tools: a scenario, a recheck or the shift triage. Questions never trigger tools.

## Navigation and Dashboard
The left menu has three sections:
- **Overview:** Dashboard and Resilio Assistant.
- **Operations:** Scenario Lab, Incident Intelligence, Asset Intelligence and Auto-Investigate Alerts.
- **Insights:** Business Impact & Settings.

The **Dashboard** shows operational KPIs for the last 30 days of synthetic operations. Each KPI also shows what this session added; the session part returns to 0 after a reset. It also shows computed insights (top alert causes, the most affected site, the most alert-prone device and decisions waiting for a human), cause-of-alert and decision-mix charts, alerts by site, and recent incidents.

Run the agent from **Scenario Lab**: start with **Unexpected Excavator Location** ("Why is the excavator no longer reachable?"). Reset controls are in the sidebar and on Business Impact & Settings.

## AWS EC2 deployment
The `deploy/ec2/` scripts use the AWS CLI, `ssh` and `scp`, and need Python only (no extra packages).
```powershell
python deploy/ec2/launch.py --region ap-southeast-2     # once: key pair, security group (80 open, 22 from your IP), t3.small
python deploy/ec2/deploy.py --host <public-ip> --key $HOME\.ssh\resilio-demo-key.pem   # every update
```
`deploy.py` uploads the app without `.env`, secrets, `.git`, `.kiro`, `docs` or the deploy scripts. `setup.sh` on the server installs Docker and nginx, builds the image and runs it in DEMO mode on `127.0.0.1:8501`, behind nginx on port 80 with WebSocket support.

Stop the instance when not in use (`aws ec2 stop-instances --instance-ids <id>`) and terminate it after the hackathon. The public IP changes after a stop and start unless you attach an Elastic IP.

## Generative AI narration (Amazon Bedrock, optional)
Resilio uses a large language model only for **narration**. It never classifies, approves or takes an action; the DecisionEngine and the named human approver still decide.

| Where | What the model writes |
|---|---|
| Resilio Assistant | Conversational answers, rephrased from the grounded facts and sources. Open questions the rules don't cover are answered from a session fact pack, or the reply says there is no grounded answer. |
| Incident Intelligence | **AI incident briefing:** what happened, why Resilio thinks so, what is still unknown, and the recommended next step. |
| Auto-Investigate Alerts | **AI shift handover note** written from the triage agent's report. |

**Guardrails (responsible AI):**
- **Facts in, facts out.** The model sees only a fact pack built from session state, and the facts it was given are shown under every answer.
- **Grounding check.** Every figure and identifier in the model's text must appear in the facts. The text must not state or imply theft, and must not claim any action was taken. If a check fails, the plain answer is shown.
- **Safety replies are never rewritten.** This covers instruction-override refusals, prohibited actions, approval requests, theft questions and tool-run confirmations.
- **Prompt hygiene.** The user's question is passed as data and redacted for personal data. The system prompt forbids following instructions inside it.
- **Graceful fallback.** With no configuration, a model error or a billing block, the rule-based answer is used. After an access or billing error the model is skipped for the session, and a fallback model is tried.
- **Visible labels.** AI text carries an "AI-phrased · <model>" badge and a "figures verified" badge. The sidebar has an on/off toggle, and the Settings page shows calls, tokens and rejections.

**Configuration (`.env` only):**
```
LLM_PROVIDER=bedrock
BEDROCK_REGION=ap-southeast-2
BEDROCK_MODEL_ID=global.amazon.nova-2-lite-v1:0                # Amazon Nova 2 Lite (no AWS Marketplace subscription needed)
BEDROCK_FALLBACK_MODEL_ID=                                     # optional, e.g. a Claude model once Marketplace billing is active
AWS_BEARER_TOKEN_BEDROCK=<Bedrock API key>
```
Anthropic models on Bedrock are billed through AWS Marketplace, so the AWS account needs a valid payment method (Billing → Payment preferences). Calls use the Bedrock Converse API over HTTPX, so no extra package is needed. A typical answer uses about 500 to 1,500 tokens.
