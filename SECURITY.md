# Security

Telstra Resilio is a prototype, not a production system.

## Synthetic data and no customer information
All sites, assets, coordinates, transport jobs, maintenance bookings and telematics are fictional and deterministic (seed 2026). No real customer, asset, address or device identifier is included.

## Secret handling
- No token, password or API key is stored in code.
- Configuration comes from environment variables, `.env` or Streamlit secrets. `.env` and `.streamlit/secrets.toml` are in `.gitignore`.
- The app shows only "configured" or "not set". Logs pass through a redacting filter, and authorization headers are never logged.
- No endpoint URLs are shipped. Sandbox endpoints come only from configuration.

## Public-deployment considerations
DEMO mode needs no secrets, makes no external call, writes no files and uses no database. Do not put real tokens in a public app's secrets unless access to the app is restricted. Anyone with the URL can use a public demo.

## Provider controls
Timeouts, invalid JSON, 401, 403, 404, 429, 5xx, SSL errors and missing configuration become `ProviderError` with a safe message. Sandbox failures lower confidence and are never replaced by synthetic success. Customer telematics is always deterministic synthetic data.

## Approval controls
Field dispatch and asset-security escalation are created as AWAITING_APPROVAL and cannot complete without a named approver. Low confidence (below 55) stops consequential automation.

## Prohibited actions
Not implemented and not reachable: immobilising equipment, shutting down machinery, disabling a SIM, contacting police or emergency services, sending real email or SMS, modifying any real external system. All actions are labelled simulated.

## Auditability
Every tool call, action, approval and reset is recorded as an audit event and exportable as CSV.

## Limitations
No authentication or authorization. Session state is not durable or tamper-resistant. The audit trail is in memory only.

## Production-hardening requirements
Identity and role-based approval, durable tamper-evident audit storage, secrets management, rate limiting, input validation on real provider payloads, penetration testing, privacy review for location data, and an operational runbook agreed with the asset owner.

## Contract mocks and recorded samples
- Fixtures are synthetic contract mocks (seed 2026). They are labelled "Synthetic mock following the sandbox API contract" and are never presented as live responses.
- Recorded sandbox samples dropped into `fixtures/<api>/recorded/` are labelled "Recorded sandbox sample". Remove tokens, real phone numbers and any personal data before committing a recorded sample.
- Device identifiers are fictional (`+1234567xxx`) and labelled "Synthetic device identifier".
- Request records hold only the method, path, query, body and `x-correlator`. The `Authorization` header is added at send time and is never stored, displayed or logged. Hosts are not displayed; only paths are.
- Sandbox failures (400, 401, 403, 404, 429, 5xx, timeout, invalid JSON, SSL, missing CA bundle, contract mismatch, missing configuration) are controlled errors that lower confidence. They never fall back to synthetic data.

## Assistant and triage agent
- **Assistant:** it uses no AI model and makes no network call. It reads only session state, scenario files and documented rules.
- **Assistant guardrails:** it refuses instruction overrides, prohibited actions and approval commands. It removes emails and non-synthetic phone numbers before storing chat.
- **Assistant tools:** it can run only safe, simulated tools, and only from imperative requests.
- **Triage agent:** it never approves, dispatches or escalates. Its guardrail self-check results are shown on the page and recorded in the audit trail as triage events.
