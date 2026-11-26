# Security

Telstra Resilio is an independent hackathon prototype, not a production system.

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
