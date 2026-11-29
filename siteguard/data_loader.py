"""Loads the committed synthetic datasets in data/synthetic/ and validates every row with Pydantic."""
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple

import pandas as pd
from pydantic import BaseModel, ValidationError

from siteguard.config import DATA_DIR
from siteguard.models import Asset, AssetAssignment, ConnectivityEvent, MaintenanceBooking, Site, TransportJob

TELEMETRY_DIR = DATA_DIR / "telemetry"


class Dataset(NamedTuple):
    file: str
    title: str
    description: str
    columns: dict[str, str]


DATASETS: dict[str, Dataset] = {
    "sites": Dataset("sites.csv", "Sites", "Three fictional construction sites with a 750 m expected operating area.", {
        "site_id": "Site identifier", "name": "Site name", "project": "Fictional project", "region": "State region",
        "suburb": "Suburb (Network Availability query)", "state": "State (query)", "postcode": "Postcode (query)",
        "latitude": "Site centre latitude (public-area coordinate)", "longitude": "Site centre longitude",
        "geofence_radius_m": "Expected operating area radius in metres", "synthetic": "Always true"}),
    "assets": Dataset("assets.csv", "Connected assets and devices", "15 fictional assets, each with a SIM-connected telematics unit.", {
        "asset_id": "Asset identifier", "name": "Asset name", "asset_type": "Equipment type",
        "mobility": "Mobile or Fixed", "criticality": "High, Medium or Low", "site_id": "Home site",
        "phone_number": "Synthetic device identifier (SIM MSISDN style, not a real number)",
        "device_identifier_label": "Label shown in the UI", "synthetic": "Always true"}),
    "asset_assignments": Dataset("asset_assignments.csv", "Asset assignments", "Where each asset is currently assigned to operate.", {
        "asset_id": "Asset", "site_id": "Assigned site", "project": "Project", "assigned_from": "Assignment start (UTC)",
        "active": "Assignment active"}),
    "transport_jobs": Dataset("transport_jobs.csv", "Approved transport jobs", "Baseline transport jobs. Scenario jobs are added when a scenario runs.", {
        "job_id": "Job identifier", "asset_id": "Asset moved", "origin_site_id": "From site",
        "destination_site_id": "To site", "window_start": "Window start (UTC)", "window_end": "Window end (UTC)",
        "status": "ACTIVE, SCHEDULED, COMPLETED or CANCELLED", "scenario_id": "Scenario that created it (blank for baseline)"}),
    "maintenance_bookings": Dataset("maintenance_bookings.csv", "Maintenance bookings", "Baseline maintenance bookings.", {
        "booking_id": "Booking identifier", "asset_id": "Asset", "site_id": "Site", "window_start": "Window start (UTC)",
        "window_end": "Window end (UTC)", "status": "Booking status", "description": "Work description",
        "scenario_id": "Scenario that created it (blank for baseline)"}),
    "connectivity_history": Dataset("connectivity_history.csv", "30-day connectivity history",
        "Healthy checks and unreachable events over 30 days, with their underlying cause. Drives the Dashboard.", {
        "event_id": "Event identifier", "asset_id": "Asset", "site_id": "Site", "timestamp": "Event time (UTC)",
        "status": "CONNECTED or LOST", "cause": "Underlying cause (synthetic ground truth)",
        "duration_minutes": "How long the device was unreachable", "auto_recovered": "Recovered without action",
        "classification": "How Resilio classified it", "synthetic": "Always true"}),
    "telemetry": Dataset("telemetry/<scenario>.csv", "Device telemetry streams",
        "Heartbeats every 60 s from every device at the scenario's site for the two hours before the alert. "
        "When a device stops sending heartbeats, the heartbeat monitor raises the alert that starts the investigation.", {
        "timestamp": "Heartbeat time (UTC)", "asset_id": "Asset", "phone_number": "Synthetic device identifier",
        "site_id": "Site", "message_type": "HEARTBEAT", "rssi_dbm": "Received signal strength (dBm)",
        "battery_v": "Supply or battery voltage", "temperature_c": "Device temperature (C)",
        "uptime_s": "Seconds since device boot", "synthetic": "Always true"}),
}


class DataFileError(Exception):
    """A synthetic data file is missing or invalid. The message is safe to display."""


def _read(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise DataFileError(f"Synthetic data file {path.name} is missing. Run: python scripts/generate_synthetic_data.py")
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def _load(key: str, model: type[BaseModel]) -> list[Any]:
    frame = _read(DATA_DIR / DATASETS[key].file)
    rows = frame.to_dict(orient="records")
    try:
        return [model.model_validate({k: (v if v != "" else None) for k, v in row.items()}) for row in rows]
    except ValidationError as exc:
        raise DataFileError(f"{DATASETS[key].file} has {exc.error_count()} invalid value(s).") from exc


def load_sites() -> list[Site]:
    return _load("sites", Site)


def load_assets() -> list[Asset]:
    return _load("assets", Asset)


def load_assignments() -> dict[str, AssetAssignment]:
    return {a.asset_id: a for a in _load("asset_assignments", AssetAssignment)}


def load_transport_jobs() -> list[TransportJob]:
    return _load("transport_jobs", TransportJob)


def load_maintenance_bookings() -> list[MaintenanceBooking]:
    return _load("maintenance_bookings", MaintenanceBooking)


def load_history() -> list[ConnectivityEvent]:
    return _load("connectivity_history", ConnectivityEvent)


@lru_cache(maxsize=16)
def _telemetry(scenario_id: str) -> pd.DataFrame:
    frame = _read(TELEMETRY_DIR / f"{scenario_id}.csv")
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True)
    for col in ("rssi_dbm", "battery_v", "temperature_c", "uptime_s"):
        frame[col] = pd.to_numeric(frame[col])
    return frame


def load_telemetry(scenario_id: str) -> pd.DataFrame:
    return _telemetry(scenario_id).copy()


def raw_frame(key: str, scenario_id: str = "") -> pd.DataFrame:
    """Unmodified file contents for the Synthetic Data page."""
    if key == "telemetry":
        return _read(TELEMETRY_DIR / f"{scenario_id}.csv")
    return _read(DATA_DIR / DATASETS[key].file)


def file_path(key: str, scenario_id: str = "") -> Path:
    return TELEMETRY_DIR / f"{scenario_id}.csv" if key == "telemetry" else DATA_DIR / DATASETS[key].file
