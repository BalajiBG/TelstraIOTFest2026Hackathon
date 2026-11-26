"""Deterministic fictional data. Seed 2026. No real sites, customers or devices."""
import random
from datetime import timedelta

from siteguard.config import RANDOM_SEED, SIM_EPOCH
from siteguard.enums import (
    Classification, ConnectivityStatus, Criticality, HistoricalCause, JobStatus, Mobility,
)
from siteguard.models import (
    Asset, AssetAssignment, ConnectivityEvent, MaintenanceBooking, Site, TransportJob,
)

SITES: list[Site] = [
    Site(site_id="SITE-GEELONG-01", name="Geelong Construction Site", project="Geelong Infrastructure Demonstration",
         region="Victoria", latitude=-38.1330, longitude=144.3500, geofence_radius_m=750),
    Site(site_id="SITE-BALLARAT-01", name="Ballarat Construction Site", project="Ballarat Infrastructure Demonstration",
         region="Victoria", latitude=-37.5480, longitude=143.8300, geofence_radius_m=750),
    Site(site_id="SITE-BENDIGO-01", name="Bendigo Infrastructure Site", project="Bendigo Infrastructure Demonstration",
         region="Victoria", latitude=-36.7700, longitude=144.2700, geofence_radius_m=750),
]

_SITE_CODE = {"SITE-GEELONG-01": "GEE", "SITE-BALLARAT-01": "BAL", "SITE-BENDIGO-01": "BEN"}

_ASSET_TEMPLATES = [
    ("EXC", "Excavator 001", "Connected Excavator", Mobility.MOBILE, Criticality.HIGH),
    ("GEN", "Generator 001", "Mobile Generator", Mobility.MOBILE, Criticality.MEDIUM),
    ("PUMP", "Water Pump 001", "Connected Pump", Mobility.FIXED, Criticality.MEDIUM),
    ("CAM", "Site Camera Gateway", "IoT Gateway", Mobility.FIXED, Criticality.MEDIUM),
    ("SENSOR", "Environmental Sensor 001", "Environmental Sensor", Mobility.FIXED, Criticality.LOW),
]


def build_assets() -> list[Asset]:
    assets: list[Asset] = []
    for site in SITES:
        code = _SITE_CODE[site.site_id]
        for prefix, name, kind, mobility, crit in _ASSET_TEMPLATES:
            assets.append(Asset(asset_id=f"{prefix}-{code}-001", name=name, asset_type=kind,
                                mobility=mobility, criticality=crit, site_id=site.site_id))
    return assets


def build_assignments(assets: list[Asset]) -> dict[str, AssetAssignment]:
    project = {s.site_id: s.project for s in SITES}
    start = SIM_EPOCH - timedelta(days=60)
    return {a.asset_id: AssetAssignment(asset_id=a.asset_id, site_id=a.site_id,
                                        project=project[a.site_id], assigned_from=start) for a in assets}


def build_transport_jobs() -> list[TransportJob]:
    return [
        TransportJob(job_id="TJ-SYN-0001", asset_id="EXC-GEE-001", origin_site_id="SITE-BENDIGO-01",
                     destination_site_id="SITE-GEELONG-01", window_start=SIM_EPOCH - timedelta(days=9, hours=3),
                     window_end=SIM_EPOCH - timedelta(days=9), status=JobStatus.COMPLETED),
        TransportJob(job_id="TJ-SYN-0002", asset_id="GEN-BAL-001", origin_site_id="SITE-GEELONG-01",
                     destination_site_id="SITE-BALLARAT-01", window_start=SIM_EPOCH - timedelta(days=15, hours=4),
                     window_end=SIM_EPOCH - timedelta(days=15), status=JobStatus.COMPLETED),
    ]


def build_maintenance_bookings() -> list[MaintenanceBooking]:
    return [
        MaintenanceBooking(booking_id="MB-SYN-0001", asset_id="EXC-GEE-001", site_id="SITE-GEELONG-01",
                           window_start=SIM_EPOCH + timedelta(days=6), window_end=SIM_EPOCH + timedelta(days=6, hours=4),
                           status=JobStatus.SCHEDULED, description="Routine service (scheduled next week)"),
        MaintenanceBooking(booking_id="MB-SYN-0002", asset_id="PUMP-BAL-001", site_id="SITE-BALLARAT-01",
                           window_start=SIM_EPOCH - timedelta(days=4), window_end=SIM_EPOCH - timedelta(days=4, hours=-2),
                           status=JobStatus.COMPLETED, description="Seal inspection (completed)"),
    ]


def build_history() -> list[ConnectivityEvent]:
    """About 284 deterministic records across 30 days."""
    rng = random.Random(RANDOM_SEED)
    assets = build_assets()
    end = SIM_EPOCH - timedelta(days=1)
    events: list[ConnectivityEvent] = []
    counter = 0

    def add(asset: Asset, when, status, cause, duration=0, auto=False, cls=None) -> None:
        nonlocal counter
        counter += 1
        events.append(ConnectivityEvent(event_id=f"EV-SYN-{counter:04d}", asset_id=asset.asset_id,
                                        site_id=asset.site_id, timestamp=when, status=status, cause=cause,
                                        duration_minutes=duration, auto_recovered=auto, classification=cls))

    def at(day: float):
        return end - timedelta(days=day, minutes=rng.randint(0, 600))

    for asset in assets:  # healthy checks, every 3 days
        for k in range(10):
            add(asset, end - timedelta(days=3 * k + rng.random(), hours=rng.randint(0, 5)),
                ConnectivityStatus.CONNECTED, HistoricalCause.HEALTHY)
    for _ in range(60):  # brief transient disconnections
        add(rng.choice(assets), at(rng.uniform(0.2, 29.5)), ConnectivityStatus.LOST, HistoricalCause.TRANSIENT,
            rng.randint(1, 4), True, Classification.RECOVERED_TRANSIENT_EVENT)
    flaky = [a for a in assets if a.asset_id in ("CAM-GEE-001", "SENSOR-BAL-001", "CAM-BEN-001")]
    for episode in range(8):  # degraded periods: clusters of five drops
        asset = flaky[episode % len(flaky)]
        base = 3 + episode * 3.4
        for _ in range(5):
            add(asset, at(base) + timedelta(minutes=rng.randint(0, 50)), ConnectivityStatus.LOST,
                HistoricalCause.DEGRADED, rng.randint(2, 6), True, Classification.CONNECTIVITY_DEGRADATION)
    for asset in assets:  # one regional outage (Ballarat and Bendigo)
        if asset.site_id != "SITE-GEELONG-01":
            add(asset, end - timedelta(days=17, hours=6), ConnectivityStatus.LOST, HistoricalCause.REGIONAL_OUTAGE,
                120, True, Classification.REGIONAL_NETWORK_OUTAGE)
    for asset in assets:  # one local site failure (Geelong power)
        if asset.site_id == "SITE-GEELONG-01":
            add(asset, end - timedelta(days=9, hours=2), ConnectivityStatus.LOST, HistoricalCause.LOCAL_SITE_FAILURE,
                90, False, Classification.LOCAL_SITE_FAILURE)
    for i in range(12):  # individual device exceptions
        add(assets[(i * 4 + 2) % len(assets)], at(1 + i * 2.3), ConnectivityStatus.LOST,
            HistoricalCause.DEVICE_EXCEPTION, rng.randint(30, 300), False,
            Classification.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE)
    mobile = [a for a in assets if a.mobility == Mobility.MOBILE]
    for i in range(6):  # approved equipment transport
        add(mobile[i], at(4 + i * 4), ConnectivityStatus.LOST, HistoricalCause.APPROVED_TRANSPORT,
            rng.randint(60, 180), True, Classification.PLANNED_ASSET_MOVEMENT)
    bendigo_exc = next(a for a in assets if a.asset_id == "EXC-BEN-001")  # one unexpected-location exception
    add(bendigo_exc, end - timedelta(days=4, hours=3), ConnectivityStatus.LOST, HistoricalCause.UNEXPECTED_LOCATION,
        240, False, Classification.UNEXPECTED_ASSET_LOCATION)
    events.sort(key=lambda e: e.timestamp)
    return events
