# Contract-shaped fixtures

These files drive DEMO mode. Each one follows the request and response shape of a hackathon sandbox API. Each one is a **synthetic contract mock**, not a live API response.

| Folder | API | Names |
|---|---|---|
| `network_availability/` | GET /network-availability/v1/status | the four sandbox scenarios, `PAST_AND_CURRENT_DEGRADED_SERVICE` (combined variant), `GENERIC_400` |
| `location_verification/` | POST /location-verification/verify | `VERIFICATION_TRUE`, `VERIFICATION_FALSE`, `VERIFICATION_TRUE_WITH_DEVICE`, `VERIFICATION_FALSE_STALE` (variant) |
| `location_retrieval/` | POST /location-retrieval/retrieve | `LOCATION_CIRCLE`, `LOCATION_POLYGON`, `LOCATION_CIRCLE_WITH_DEVICE` |
| `loss_of_connectivity/` | path from `CONNECTIVITY_API_URL` (no spec seen) | `CONNECTIVITY_CONNECTED`, `CONNECTIVITY_DISCONNECTED` |

Format: the raw response body plus a top-level `_meta` object, which the loader strips before parsing. The `_meta` object holds:
- `source`
- `http_status` (default 200)
- optional `captured_at`, `note` and `unconfirmed_fields`

Values are deterministic (seed 2026). `correlation-id` values come from the seed, `timestamp` is epoch milliseconds, and other times are ISO-8601 UTC.

## Dropping in recorded sandbox JSON
1. Copy a real sandbox response body into `fixtures/<api>/recorded/<NAME>.json`. Use the same name as the synthetic file, for example `fixtures/location_verification/recorded/VERIFICATION_FALSE.json`.
2. Add `"_meta": {"source": "recorded_sandbox_sample", "captured_at": "<ISO-8601 UTC time the sample was captured>", "http_status": 200}`.
3. Restart the app. The recorded file is used instead of the synthetic one and is labelled "Recorded sandbox sample".

`captured_at` is the reference time for judging freshness. Without it, ages are measured against the simulated clock and an old sample will look stale.

Never paste tokens, real phone numbers or customer data into a fixture. If a recorded sample does not match the expected field names, the app reports a `CONTRACT_MISMATCH` provider error. To fix it, correct the names in `siteguard/providers/contracts/unconfirmed_fields.py`.
