# Coding standards

1. Python 3.11 with type hints.
2. Pydantic models and enums for all domain data.
3. UTC-aware datetimes only.
4. Small, cohesive modules.
5. No global mutable data outside controlled Streamlit session state.
6. No `eval` or `exec`.
7. No broad silent exception handlers. Catch specific exceptions and record or surface them.
8. Never show raw stack traces to users. Show a short safe message and log the detail.
9. Every Streamlit control has a stable, unique `key`.
10. Every visible button performs a real action.
11. Charts handle empty data safely.
12. Never display NaN, Infinity, undefined or unhandled null values.
13. No unfinished-work markers, unimplemented-method errors or placeholder methods. No `pass` in required code.
14. No test files and no pytest.
15. Every third-party import appears in `requirements.txt`.
