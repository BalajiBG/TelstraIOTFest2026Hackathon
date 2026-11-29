"""Loads contract-shaped fixtures. Files in fixtures/<api>/recorded/ win over synthetic ones."""
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel

from siteguard.config import FIXTURE_DIR
from siteguard.providers.contracts.common import ProviderSource, parse_time

META_KEY = "_meta"
RECORDED_DIR = "recorded"


class FixtureError(Exception):
    """A fixture is missing or unreadable. The message is safe to display."""


class Fixture(BaseModel):
    api: str
    name: str
    body: Any
    meta: dict[str, Any]
    source: ProviderSource
    http_status: int = 200
    captured_at: Optional[datetime] = None


def _path_for(api: str, name: str) -> tuple[Path, ProviderSource]:
    recorded = FIXTURE_DIR / api / RECORDED_DIR / f"{name}.json"
    if recorded.is_file():
        return recorded, ProviderSource.RECORDED_SANDBOX_SAMPLE
    return FIXTURE_DIR / api / f"{name}.json", ProviderSource.SYNTHETIC_CONTRACT_MOCK


def load_fixture(api: str, name: str) -> Fixture:
    path, source = _path_for(api, name)
    if not path.is_file():
        raise FixtureError(f"No fixture named {name} for {api}.")
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FixtureError(f"Fixture {name} for {api} is not valid JSON ({type(exc).__name__}).") from exc
    if not isinstance(raw, dict):
        raise FixtureError(f"Fixture {name} for {api} must be a JSON object.")
    meta = raw.pop(META_KEY, {}) or {}
    if not isinstance(meta, dict):
        meta = {}
    status = meta.get("http_status", 200)
    return Fixture(api=api, name=name, body=raw, meta=meta, source=source,
                   http_status=status if isinstance(status, int) else 200,
                   captured_at=parse_time(meta.get("captured_at")))


def list_fixtures(api: str) -> list[tuple[str, ProviderSource]]:
    """Fixture names for an API with the source that would be used (recorded preferred)."""
    folder = FIXTURE_DIR / api
    names = {p.stem for p in folder.glob("*.json")} | {p.stem for p in (folder / RECORDED_DIR).glob("*.json")}
    return [(name, _path_for(api, name)[1]) for name in sorted(names)]
