from datetime import datetime
from typing import Optional

from siteguard.enums import JobStatus
from siteguard.models import AssetAssignment, MaintenanceBooking, TransportJob
from siteguard.repositories import Repository


def get_assignment(repo: Repository, asset_id: str) -> Optional[AssetAssignment]:
    return repo.assignments.get(asset_id)


def active_transport(repo: Repository, asset_id: str, now: datetime) -> Optional[TransportJob]:
    for job in repo.transport_jobs:
        if job.asset_id == asset_id and job.status == JobStatus.ACTIVE and job.window_start <= now <= job.window_end:
            return job
    return None


def active_maintenance(repo: Repository, asset_id: str, now: datetime) -> Optional[MaintenanceBooking]:
    for booking in repo.maintenance_bookings:
        if (booking.asset_id == asset_id and booking.status == JobStatus.ACTIVE
                and booking.window_start <= now <= booking.window_end):
            return booking
    return None


def related_status(repo: Repository, primary_asset_id: str, site_id: str, unreachable_ids: list[str]) -> tuple[int, int, list[str]]:
    """Returns (related_total, related_reachable, affected_asset_ids) for assets at the site."""
    others = [a.asset_id for a in repo.assets_at_site(site_id) if a.asset_id != primary_asset_id]
    down = [a for a in others if a in unreachable_ids]
    affected = [primary_asset_id] + down
    return len(others), len(others) - len(down), affected
