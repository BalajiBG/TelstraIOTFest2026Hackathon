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
