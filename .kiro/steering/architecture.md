# Architecture rules

- Stack: Python 3.11, Streamlit, Pydantic, pydantic-settings, Pandas, Plotly, HTTPX, python-dotenv, logging, stdlib.
- Package `siteguard/` holds all logic. `app.py` and `pages/` only compose UI.
- Layers: `providers/` (signals) -> `decision/` (correlation, confidence, rules) -> `agent/` (bounded orchestration) -> `services/` (incidents, actions, audit, explanations, scenarios) -> `ui/`.
- Runtime repository is Streamlit session state (`siteguard/app_state.py`). The baseline synthetic state is rebuilt for each new session (seed 2026).
- Provider abstraction: `BaseNetworkProvider`, `DemoNetworkProvider`, `SandboxNetworkProvider`, `ProviderFactory`, `SignalNormalizer`.
- Decision rules are applied in a fixed priority order. The DecisionEngine is the only place that classifies.
- The agent is a bounded state machine with a fixed tool list. It is not a chatbot and uses no AI model.
- No background threads. Scenario playback uses session state and controlled `st.rerun()`.
- Forbidden: React, Node.js, Kubernetes, Kafka, Redis, Celery, RabbitMQ, external database, authentication.
- Provider contracts live in `siteguard/providers/contracts/`. Assumed field names live only in `contracts/unconfirmed_fields.py`, each marked "UNCONFIRMED - verify against real sandbox JSON".
- Demo and Sandbox providers build the same contract requests. Demo answers from `fixtures/<api>/` (files in `recorded/` win). `SignalNormalizer` is the only place contract values are interpreted.
- Provider methods: `get_device_connectivity(phone_number)`, `get_network_availability(suburb, state, postcode)`, `verify_asset_location(phone_number, center_latitude, center_longitude, radius_meters, max_age)`, `get_optional_telematics_location(phone_number, max_age)`. Each returns a `ProviderResult` with the exchange and correlator.
- `siteguard/agent/triage.py` is a goal-driven loop (perceive, correlate, plan, act, verify, report) that reuses ResilioAgent and the DecisionEngine. It never classifies on its own.
- `siteguard/assistant/` is a rule-based conversational layer (guardrails, then safe tools, then intents, then knowledge, then out-of-scope). It uses no AI model and reads only session state, scenario files and documented rules.
- Baseline data is loaded from committed files in `data/synthetic/` by `siteguard/data_loader.py`, never generated at runtime. Regenerate with `python scripts/generate_synthetic_data.py` (seed 2026) and commit the result.
- Device telemetry streams (`data/synthetic/telemetry/<scenario>.csv`) feed `siteguard/telemetry.py`. The heartbeat monitor raises the alert that starts every scenario.
- `siteguard/llm/` is optional generative narration (Amazon Bedrock Converse over HTTPX). It receives only fact packs from `llm/facts.py`, and every output passes `llm/grounding.py` (figures and IDs in the facts, no theft wording, no action claims) or is discarded. It never classifies, approves or acts. The bounded agent and the DecisionEngine use no AI model. With no LLM configuration the app behaves exactly as before.
