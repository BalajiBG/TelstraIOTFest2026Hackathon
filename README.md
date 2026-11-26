# Telstra Resilio: Connected Asset Operational Resilience

> *Know when an asset is unreachable. Understand why. Take the safest next action.*

**Independent hackathon prototype. Not an existing Telstra product or commercial service.**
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

## Synthetic data rationale
Three fictional Victorian sites (Geelong, Ballarat, Bendigo), 15 fictional assets, and 284 deterministic history records over 30 days (seed 2026). This keeps the demo safe, repeatable and free of customer data. The baseline is rebuilt for each new session.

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
Set values in `.env` or in Streamlit secrets (see `.env.example`): `APP_MODE`, `NETWORK_API_TOKEN`, `CONNECTIVITY_API_URL`, `NETWORK_AVAILABILITY_API_URL`, `LOCATION_VERIFICATION_API_URL`, `API_TIMEOUT_SECONDS`, `VERIFY_SSL`, `CUSTOM_CA_BUNDLE`, `HTTPS_PROXY`, `HTTP_PROXY`, `NO_PROXY`. Resilio ships no endpoint URLs. If any required value is missing it shows "Sandbox integration is not configured. Running deterministic Demo Mode." Sandbox failures (timeout, invalid JSON, 401, 403, 404, 429, 5xx, SSL) become controlled provider errors that lower confidence. They are never replaced by synthetic success. The request body shape (`assetId`, `siteId`, `latitude`, `longitude`, `radiusMeters`) is an adapter assumption to adjust for your sandbox.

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
[ARCHITECTURE.md](ARCHITECTURE.md), [DEMO_SCRIPT.md](DEMO_SCRIPT.md), [SECURITY.md](SECURITY.md), and the Kiro spec in `.kiro/specs/connected-asset-resilience/`.
