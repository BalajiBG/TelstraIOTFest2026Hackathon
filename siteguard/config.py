from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pydantic import SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from siteguard.enums import AppMode
from siteguard.logging_config import get_logger

logger = get_logger()

ROOT_DIR = Path(__file__).resolve().parent.parent
SCENARIO_DIR = ROOT_DIR / "scenarios"
RANDOM_SEED = 2026
# Fixed simulated clock so every session is deterministic.
SIM_EPOCH = datetime(2026, 11, 18, 2, 14, 0, tzinfo=timezone.utc)

SETTING_KEYS = (
    "app_mode", "network_api_token", "connectivity_api_url", "network_availability_api_url",
    "location_verification_api_url", "api_timeout_seconds", "verify_ssl", "custom_ca_bundle",
    "https_proxy", "http_proxy", "no_proxy",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_mode: AppMode = AppMode.DEMO
    network_api_token: Optional[SecretStr] = None
    connectivity_api_url: Optional[str] = None
    network_availability_api_url: Optional[str] = None
    location_verification_api_url: Optional[str] = None
    api_timeout_seconds: float = 15.0
    verify_ssl: bool = True
    custom_ca_bundle: Optional[str] = None
    https_proxy: Optional[str] = None
    http_proxy: Optional[str] = None
    no_proxy: Optional[str] = None

    @field_validator(
        "network_api_token", "connectivity_api_url", "network_availability_api_url",
        "location_verification_api_url", "custom_ca_bundle", "https_proxy", "http_proxy", "no_proxy",
        mode="before",
    )
    @classmethod
    def _blank_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    def missing_sandbox_items(self) -> list[str]:
        missing: list[str] = []
        if self.network_api_token is None:
            missing.append("NETWORK_API_TOKEN")
        if not self.connectivity_api_url:
            missing.append("CONNECTIVITY_API_URL")
        if not self.network_availability_api_url:
            missing.append("NETWORK_AVAILABILITY_API_URL")
        if not self.location_verification_api_url:
            missing.append("LOCATION_VERIFICATION_API_URL")
        return missing

    @property
    def sandbox_configured(self) -> bool:
        return not self.missing_sandbox_items()

    def safe_summary(self) -> dict[str, str]:
        """Configuration status without any secret values."""
        return {
            "APP_MODE": self.app_mode.value,
            "NETWORK_API_TOKEN": "configured" if self.network_api_token else "not set",
            "CONNECTIVITY_API_URL": "configured" if self.connectivity_api_url else "not set",
            "NETWORK_AVAILABILITY_API_URL": "configured" if self.network_availability_api_url else "not set",
            "LOCATION_VERIFICATION_API_URL": "configured" if self.location_verification_api_url else "not set",
            "API_TIMEOUT_SECONDS": str(self.api_timeout_seconds),
            "VERIFY_SSL": str(self.verify_ssl).lower(),
            "CUSTOM_CA_BUNDLE": "configured" if self.custom_ca_bundle else "not set",
            "PROXY": "configured" if (self.https_proxy or self.http_proxy) else "not set",
        }


def _secrets_overrides() -> dict[str, object]:
    """Reads optional Streamlit secrets. Absent secrets are normal in DEMO mode."""
    try:
        import streamlit as st

        raw = dict(st.secrets)
    except FileNotFoundError:
        return {}
    return {k.lower(): v for k, v in raw.items() if k.lower() in SETTING_KEYS}


def load_settings() -> Settings:
    try:
        return Settings(**_secrets_overrides())
    except ValidationError:
        logger.warning("Configuration values were invalid. Using defaults for DEMO mode.")
        return Settings.model_construct()
