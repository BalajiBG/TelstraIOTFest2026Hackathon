"""Heartbeat monitoring over synthetic device telemetry. This is what raises the unreachable alert."""
from datetime import datetime
from typing import Optional

import pandas as pd
from pydantic import AwareDatetime, BaseModel

from siteguard.data_loader import load_telemetry

HEARTBEAT_INTERVAL_SECONDS = 60
MISSED_BEATS_FOR_ALERT = 3


class HeartbeatStatus(BaseModel):
    asset_id: str
    last_heartbeat: Optional[AwareDatetime] = None
    missed_beats: int = 0
    online: bool = True
    last_rssi_dbm: Optional[int] = None
    last_battery_v: Optional[float] = None
    gaps_last_hour: int = 0


def heartbeat_status(frame: pd.DataFrame, asset_id: str, at: datetime) -> HeartbeatStatus:
    rows = frame[(frame["asset_id"] == asset_id) & (frame["timestamp"] <= at)].sort_values("timestamp")
    if rows.empty:
        return HeartbeatStatus(asset_id=asset_id, online=False)
    last = rows.iloc[-1]
    last_time = last["timestamp"].to_pydatetime()
    missed = int((at - last_time).total_seconds() // HEARTBEAT_INTERVAL_SECONDS)
    recent = rows[rows["timestamp"] >= at - pd.Timedelta(minutes=60)]["timestamp"]
    gaps = int((recent.diff().dt.total_seconds() > 2 * HEARTBEAT_INTERVAL_SECONDS).sum())
    return HeartbeatStatus(asset_id=asset_id, last_heartbeat=last_time, missed_beats=missed,
                           online=missed < MISSED_BEATS_FOR_ALERT, last_rssi_dbm=int(last["rssi_dbm"]),
                           last_battery_v=float(last["battery_v"]), gaps_last_hour=gaps)


def fleet_status(scenario_id: str, at: datetime) -> list[HeartbeatStatus]:
    frame = load_telemetry(scenario_id)
    return [heartbeat_status(frame, asset_id, at) for asset_id in sorted(frame["asset_id"].unique())]
