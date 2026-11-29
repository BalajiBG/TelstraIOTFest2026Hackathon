"""Regenerates the committed synthetic datasets in data/synthetic/ (seed 2026, deterministic).

Run from the repository root:  python scripts/generate_synthetic_data.py
The app never generates data at runtime. It loads these files at the start of every session.
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from siteguard import synthetic_data as sd  # noqa: E402
from siteguard.config import DATA_DIR, SCENARIO_DIR  # noqa: E402
from siteguard.data_loader import DATASETS, TELEMETRY_DIR  # noqa: E402

SCENARIO_FILES = ("unexpected_excavator_location", "approved_equipment_transfer", "regional_network_outage",
                  "local_site_failure", "individual_asset_failure", "connectivity_degradation", "insufficient_evidence")


def _rows(models: list) -> list[dict]:
    return [m.model_dump(mode="json") for m in models]


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    TELEMETRY_DIR.mkdir(parents=True, exist_ok=True)
    assets = sd.build_assets()
    tables = {
        "sites": _rows(sd.SITES),
        "assets": _rows(assets),
        "asset_assignments": _rows(list(sd.build_assignments(assets).values())),
        "transport_jobs": _rows(sd.build_transport_jobs()),
        "maintenance_bookings": _rows(sd.build_maintenance_bookings()),
        "connectivity_history": _rows(sd.build_history()),
    }
    for key, rows in tables.items():
        frame = pd.DataFrame(rows, columns=list(DATASETS[key].columns))
        frame.to_csv(DATA_DIR / DATASETS[key].file, index=False, lineterminator="\n")
        print(f"{DATASETS[key].file}: {len(frame)} rows")
    for name in SCENARIO_FILES:
        scenario = json.loads((SCENARIO_DIR / f"{name}.json").read_text(encoding="utf-8-sig"))
        rows = sd.build_telemetry(
            scenario["scenario_id"], scenario["site_id"], scenario["unreachable_asset_ids"], scenario["primary_asset_id"],
            degraded=scenario["connectivity"].get("recent_disconnect_alerts", 0) > 0,
            in_transit=scenario.get("transport_job") is not None, assets=assets)
        frame = pd.DataFrame(rows, columns=list(DATASETS["telemetry"].columns))
        frame.to_csv(TELEMETRY_DIR / f"{name}.csv", index=False, lineterminator="\n")
        print(f"telemetry/{name}.csv: {len(frame)} rows")


if __name__ == "__main__":
    main()
