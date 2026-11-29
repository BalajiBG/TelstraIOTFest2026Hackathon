# Security rules

1. Never hardcode tokens, passwords or API keys.
2. Never log tokens or authorization headers.
3. No internal hostnames or URLs.
4. No real customer or asset data.
5. Never commit `.env` or `.streamlit/secrets.toml`.
6. DEMO mode works with no secrets.
7. Provider errors never crash DEMO mode.
8. SANDBOX mode never silently replaces a failed response with a successful synthetic response.
9. All actions are labelled simulated.
10. Human approval is required for field dispatch and security escalation.
11. Never implement machinery immobilisation, SIM deactivation, real dispatch, real notification, police contact or emergency-service contact.
12. Sandbox endpoints come only from configuration. Never invent production URLs.
13. Send `x-correlator` on every sandbox request. Store and display only method, path, query, body and correlator. Never store, display or log the authorization header or hostnames.
14. Recorded sandbox samples must be scrubbed of tokens, real phone numbers and personal data. Device identifiers in fixtures are fictional (`+1234567xxx`).
15. The assistant redacts emails and non-synthetic phone numbers before storing chat, refuses instruction overrides and prohibited actions, and cannot approve or reject.
16. The Bedrock API key (`AWS_BEARER_TOKEN_BEDROCK`) lives in `.env` or secrets only. It is never logged or displayed and never uploaded by the deploy script.
17. AI text must pass the grounding check and carry an "AI-phrased" label. Safety replies (refusals, approvals, theft questions, tool confirmations) are never sent to the model.
