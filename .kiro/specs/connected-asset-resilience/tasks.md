# Tasks: connected-asset-resilience

- [x] 1. Project scaffolding. Create `requirements.txt`, `.gitignore`, `.env.example`, `.streamlit/config.toml`, `siteguard/__init__.py`, `config.py`, `logging_config.py`, `enums.py`. Requirements: R4, R14. Done when settings load with no secrets.
- [x] 2. Domain models. Create `siteguard/models.py`. Requirements: R5, R6, R7. Done when all models import.
- [x] 3. Synthetic data and geo. Create `synthetic_data.py`, `geo.py`, `repositories.py`, `app_state.py`. Requirements: R5. Done when history has 250-400 records and rebuilds deterministically.
- [x] 4. Providers. Create `providers/` (base, demo, sandbox, normalizer, factory). Requirements: R4. Done when demo calls return normalised signals and sandbox without config returns the notice.
- [x] 5. Decision logic. Create `decision/correlation.py`, `confidence.py`, `engine.py`. Requirements: R1, R2, R3. Done when scenario evidence gives the expected class and 94 for the primary scenario.
- [x] 6. Services. Create `services/` (audit, action, incident, operational context, explanation). Requirements: R6, R10. Done when actions and audit records are created and approvals enforced.
- [x] 7. Agent. Create `agent/states.py`, `tools.py`, `approvals.py`, `orchestrator.py`. Requirements: R6. Done when a run reaches its final state with recorded tool calls.
- [x] 8. Scenarios. Create seven JSON files and `services/scenario_service.py`. Requirements: R7, R8, R9. Done when all seven scenarios run to completion headlessly.
- [x] 9. Metrics. Create `metrics.py`. Requirements: R12. Done when metrics update after a run.
- [x] 10. UI kit. Create `ui/styles.py`, `formatters.py`, `charts.py`, `components.py`. Requirements: R11, R13. Done when components render without errors.
- [x] 11. Command Center. Create `app.py`. Requirements: R8, R13. Done when Run Judge Demo reaches approval.
- [x] 12. Scenario Lab and Incident Intelligence. Create pages 1 and 2. Requirements: R7, R9, R10. Done when controls and approvals work.
- [x] 13. Asset Intelligence and Settings pages. Create pages 3 and 4. Requirements: R11, R12, R13. Done when maps, CSV downloads, resets and assumptions work.
- [x] 14. Docs and deployment. Create README, ARCHITECTURE, DEMO_SCRIPT, SECURITY, Dockerfile, docker-compose.yml, hooks. Requirements: R14. Done when files exist and match behaviour.
- [x] 15. Verification. Run the non-test checks in the verification steering and fix issues. Done when all pass.


