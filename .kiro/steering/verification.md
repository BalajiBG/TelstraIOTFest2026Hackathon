# Verification rules

Do not create automated tests. Verify with non-test checks only:

1. `python -m compileall -q app.py pages siteguard`
2. Import every module.
3. Check every third-party import is in `requirements.txt`.
4. Start `streamlit run app.py` headless and confirm no startup errors.
5. Exercise all seven scenarios, approve, reject, recheck, replay and reset using ad hoc scripts kept outside the repository.
6. Check both CSV exports.
7. Search `*.py` for unfinished-work markers, unimplemented-method errors and `pass` in required code.
8. Check deployment files (`requirements.txt`, `Dockerfile`, `docker-compose.yml`, `.streamlit/config.toml`, `.env.example`, `.gitignore`).
