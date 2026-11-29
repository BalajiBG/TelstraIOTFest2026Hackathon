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
         region="Victoria", suburb="Geelong", state="VIC", postcode="3220",
         latitude=-38.1330, longitude=144.3500, geofence_radius_m=750),
    Site(site_id="SITE-BALLARAT-01", name="Ballarat Construction Site", project="Ballarat Infrastructure Demonstration",
         region="Victoria", suburb="Ballarat", state="VIC", postcode="3350",
         latitude=-37.5480, longitude=143.8300, geofence_radius_m=750),
    Site(site_id="SITE-BENDIGO-01", name="Bendigo Infrastructure Site", project="Bendigo Infrastructure Demonstration",
         region="Victoria", suburb="Bendigo", state="VIC", postcode="3550",
         latitude=-36.7700, longitude=144.2700, geofence_radius_m=750),
    # Monitored interstate sites: two devices each, shown on the fleet map. No history or scenarios.
    Site(site_id="SITE-PARRAMATTA-01", name="Parramatta Rail Works", project="Western Sydney Rail Demonstration",
         region="New South Wales", suburb="Parramatta", state="NSW", postcode="2150",
         latitude=-33.8150, longitude=151.0030, geofence_radius_m=750),
    Site(site_id="SITE-TOWNSVILLE-01", name="Townsville Port Upgrade", project="Townsville Port Demonstration",
         region="Queensland", suburb="Townsville", state="QLD", postcode="4810",
         latitude=-19.2600, longitude=146.8200, geofence_radius_m=750),
    Site(site_id="SITE-PORTHEDLAND-01", name="Port Hedland Haul Road", project="Pilbara Logistics Demonstration",
         region="Western Australia", suburb="Port Hedland", state="WA", postcode="6721",
         latitude=-20.3100, longitude=118.6000, geofence_radius_m=750),
    Site(site_id="SITE-PORTADELAIDE-01", name="Port Adelaide Wharf Works", project="Port Adelaide Demonstration",
         region="South Australia", suburb="Port Adelaide", state="SA", postcode="5015",
         latitude=-34.8500, longitude=138.5000, geofence_radius_m=750),
]
CORE_SITE_IDS = ("SITE-GEELONG-01", "SITE-BALLARAT-01", "SITE-BENDIGO-01")  # sites with history and scenarios

# Fictional device identifiers in the style of the sandbox spec example. Not real numbers.
SYNTHETIC_PHONE_PREFIX = "+1234567"

_SITE_CODE = {"SITE-GEELONG-01": "GEE", "SITE-BALLARAT-01": "BAL", "SITE-BENDIGO-01": "BEN",
              "SITE-PARRAMATTA-01": "PAR", "SITE-TOWNSVILLE-01": "TSV", "SITE-PORTHEDLAND-01": "PHE",
              "SITE-PORTADELAIDE-01": "PAD"}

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
        templates = _ASSET_TEMPLATES if site.site_id in CORE_SITE_IDS else (_ASSET_TEMPLATES[0], _ASSET_TEMPLATES[4])
        for prefix, name, kind, mobility, crit in templates:
            assets.append(Asset(asset_id=f"{prefix}-{code}-001", name=name, asset_type=kind,
                                mobility=mobility, criticality=crit, site_id=site.site_id,
                                phone_number=f"{SYNTHETIC_PHONE_PREFIX}{len(assets) + 1:03d}"))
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
    assets = [a for a in build_assets() if a.site_id in CORE_SITE_IDS]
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


# ---- Device telemetry streams (one per scenario) ----
TELEMETRY_INTERVAL_SECONDS = 60
TELEMETRY_WINDOW_MINUTES = 120
# Last heartbeat of every device that goes silent. Matches lastSeen in the CONNECTIVITY_DISCONNECTED fixture.
SILENCE_AFTER = SIM_EPOCH - timedelta(minutes=3, seconds=15)
_DEGRADATION_GAPS_MINUTES = (58, 46, 33, 21, 9)  # minutes before SIM_EPOCH when a 3-minute heartbeat gap starts


def build_telemetry(scenario_id: str, site_id: str, unreachable_ids: list[str], primary_id: str,
                    degraded: bool, in_transit: bool, assets: list[Asset]) -> list[dict]:
    """Synthetic heartbeats from every device at the scenario's site for the two hours before the alert."""
    rng = random.Random(f"{RANDOM_SEED}:{scenario_id}")
    site_assets = [a for a in assets if a.site_id == site_id]
    gaps = [(SIM_EPOCH - timedelta(minutes=m), SIM_EPOCH - timedelta(minutes=m - 3)) for m in _DEGRADATION_GAPS_MINUTES]
    rows: list[dict] = []
    tick = SIM_EPOCH - timedelta(minutes=TELEMETRY_WINDOW_MINUTES) + timedelta(seconds=45)
    while tick <= SIM_EPOCH:
        for asset in site_assets:
            if asset.asset_id in unreachable_ids and tick > SILENCE_AFTER:
                continue
            is_primary = asset.asset_id == primary_id
            if degraded and is_primary and any(start <= tick < end for start, end in gaps):
                continue
            rssi = -78 + rng.randint(-6, 6)
            if degraded and is_primary:
                rssi = -104 + rng.randint(-4, 3)
            elif in_transit and is_primary:
                minutes_to_silence = (SILENCE_AFTER - tick).total_seconds() / 60
                rssi = rssi - max(0, int((25 - minutes_to_silence) * 1.2)) if minutes_to_silence < 25 else rssi
            powered = asset.mobility == Mobility.MOBILE or asset.asset_type == "Connected Pump"
            rows.append({
                "timestamp": tick.strftime("%Y-%m-%dT%H:%M:%SZ"), "asset_id": asset.asset_id,
                "phone_number": asset.phone_number, "site_id": site_id, "message_type": "HEARTBEAT",
                "rssi_dbm": rssi,
                "battery_v": round((12.6 if powered else 3.62) + rng.uniform(-0.15, 0.35) * (1 if powered else 0.1), 2),
                "temperature_c": round(26 + rng.uniform(-2.5, 4.5), 1),
                "uptime_s": int((tick - (SIM_EPOCH - timedelta(hours=9))).total_seconds()),
                "synthetic": True,
            })
        tick += timedelta(seconds=TELEMETRY_INTERVAL_SECONDS)
    return rows
