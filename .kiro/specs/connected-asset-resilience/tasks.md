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
- [x] 11. Navigation and Dashboard. Create `app.py` (router) and `pages/0_Dashboard.py`. Requirements: R8, R13. Done when the menu shows Dashboard first, Resilio Assistant second, and the primary scenario reaches approval from Scenario Lab.
- [x] 12. Scenario Lab and Incident Intelligence. Create pages 1 and 2. Requirements: R7, R9, R10. Done when controls and approvals work.
- [x] 13. Asset Intelligence and Settings pages. Create pages 3 and 4. Requirements: R11, R12, R13. Done when maps, CSV downloads, resets and assumptions work.
- [x] 14. Docs and deployment. Create README, ARCHITECTURE, DEMO_SCRIPT, SECURITY, Dockerfile, docker-compose.yml, hooks. Requirements: R14. Done when files exist and match behaviour.
- [x] 15. Verification. Run the non-test checks in the verification steering and fix issues. Done when all pass.


- [x] 16. Contract models. Create `siteguard/providers/contracts/` (`common.py`, `unconfirmed_fields.py`, `network_availability.py`, `location_verification.py`, `location_retrieval.py`, `loss_of_connectivity.py`). Requirements: R15.1, R15.2. Done when all contract modules import and build requests.
- [x] 17. Site and asset identity. Modify `models.py`, `synthetic_data.py`, `config.py`, `.env.example`. Requirements: R15.4. Done when every site has suburb/state/postcode and every asset has a synthetic phone number.
- [x] 18. Fixtures and loader. Create `fixtures/**` and `siteguard/providers/fixtures.py`; remap `scenarios/*.json`. Requirements: R15.5. Done when all fixtures parse and `recorded/` overrides synthetic files.
- [x] 19. Providers and normalizer. Modify `providers/base.py`, `demo_provider.py`, `sandbox_provider.py`, `normalizer.py`, `factory.py`; create `providers/preview.py`. Requirements: R15.3, R15.7, R15.8. Done when all seven scenarios classify as expected and sandbox errors are controlled.
- [x] 20. Agent and UI. Modify `agent/tools.py`, `services/scenario_service.py`, `ui/components.py`, `ui/charts.py`, pages 1-4. Requirements: R15.6, R15.8. Done when every provider call shows request, response and badge.
- [x] 21. Docs and steering. Update README, ARCHITECTURE, SECURITY, DEMO_SCRIPT, `fixtures/README.md` and steering files. Done when the confirmed/unconfirmed lists and drop-in steps are documented.
- [x] 22. Verification. Compile, import check, startup, seven scenarios, approve, reject, replay, reset, recheck, CSV exports, sandbox error paths. Done when all checks pass.
- [x] 23. Session metrics reset. Modify `siteguard/metrics.py`, `app.py`, `siteguard/ui/components.py`, `siteguard/repositories.py`. Requirements: R16. Done when the tiles show 0 after a reset and the baseline appears on its own line.
- [x] 24. Shift triage agent. Create `siteguard/agent/triage.py` and `pages/5_Autonomous_Shift_Triage.py`. Requirements: R17. Done when 11 alerts become 4 incidents, all guardrail checks pass and the human queue holds the excavator incident.
- [x] 25. Resilio Assistant. Create `siteguard/assistant/` (models, guardrails, knowledge, engine) and `pages/6_Resilio_Assistant.py`. Requirements: R18. Done when the suggested questions answer with sources and the guardrail prompts are refused.
- [x] 26. Docs and steering for R16-R18, then verification.
- [x] 27. Docs folder. Move ARCHITECTURE.md to `docs/architecture/`, add `FLOWS.md` and an index; move the live script to `docs/demo/DEMO_SCRIPT_4MIN_LIVE.md` and add `docs/demo/DEMO_VIDEO_SCRIPT_3MIN.md`. Requirements: R14.2. Done when the README links resolve.
- [x] 28. Committed synthetic data. Create `scripts/generate_synthetic_data.py`, `siteguard/data_loader.py`, `data/synthetic/*` and `data/synthetic/README.md`; build the repository from the files. Requirements: R19. Done when two regenerations are identical and all scenarios classify as before.
- [x] 29. Device telemetry. Create `siteguard/telemetry.py` and `pages/7_Device_Telemetry.py`; add heartbeat ingestion to `scenario_service.start_run`. Requirements: R20. Done when every scenario's first signal cites its telemetry file.
- [x] 30. Synthetic Data page. Create `pages/8_Synthetic_Data.py` and update navigation, README, FLOWS.md and diagrams.html. Requirements: R19.4, R20.4.
- [x] 31. Generative AI narration. Create `siteguard/llm/` (client, grounding, facts, narrator); integrate with the assistant, Incident Intelligence, Shift Triage, the sidebar toggle and the Settings usage panel; add config and docs. Requirements: R21. Done when AI answers carry verified badges, safety replies are unchanged and a blocked model falls back.
