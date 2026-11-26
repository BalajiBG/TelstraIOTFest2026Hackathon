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
