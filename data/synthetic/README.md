# Synthetic data

Every value used by Telstra Resilio comes from the files in this folder, plus `fixtures/` (API responses) and `scenarios/` (scenario definitions). All of it is fictional. There is no real customer, asset, site or device data. The phone numbers are synthetic device identifiers in the style of the sandbox spec example (`+1234567001` to `+1234567015`).

The files were generated once with a fixed seed (2026) and are committed to the repository. The app loads and validates them with Pydantic at the start of every session and never generates data at runtime. To regenerate them byte-for-byte:

```powershell
python scripts/generate_synthetic_data.py
```

You can browse and download every file in the app under **Insights → Synthetic Data**.

## Files

| File | Rows | What it is |
|---|---|---|
| `sites.csv` | 3 | Fictional Geelong, Ballarat and Bendigo sites. Each has the suburb, state and postcode used by Network Availability, and a 750 m expected operating area used by Location Verification. |
| `assets.csv` | 15 | Connected assets, five per site. Each has a SIM-connected telematics unit identified by a synthetic phone number. |
| `asset_assignments.csv` | 15 | Where each asset is currently assigned to operate. |
| `transport_jobs.csv` | 2 | Baseline approved transport jobs, both completed. The Approved Equipment Transfer scenario adds an active job when it runs. |
| `maintenance_bookings.csv` | 2 | Baseline maintenance bookings: one scheduled, one completed. |
| `connectivity_history.csv` | 284 | 30 days of connectivity checks and unreachable events, each with its underlying cause. Drives the Dashboard KPIs, insights and charts. |
| `telemetry/<scenario>.csv` | about 600 each, 7 files | Device heartbeats every 60 s from every device at the scenario's site, for the two hours before the alert. A device that stops reporting is what triggers the investigation. |

## How the telemetry streams line up with the scenarios

| Scenario | What the telemetry shows |
|---|---|
| Unexpected Excavator Location | EXC-GEE-001 goes silent after 02:10:45 UTC; the other Geelong devices keep reporting. |
| Approved Equipment Transfer | EXC-GEE-001's signal weakens for 25 minutes as it drives away, then it goes silent. |
| Regional Network Outage | All five Ballarat devices go silent together. |
| Local Site Failure | Four of the five Bendigo devices go silent together; the environmental sensor keeps reporting. |
| Individual Asset Connectivity Failure | Only PUMP-BAL-001 goes silent. |
| Intermittent Network Degradation | CAM-GEE-001 has weak signal (about -104 dBm) and five heartbeat gaps in the last hour, then goes silent. |
| Incomplete or Conflicting Evidence | EXC-BEN-001 goes silent. |

Column meanings for every file are listed in the app's data dictionary, which reads from `siteguard/data_loader.py`.
