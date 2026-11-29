from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pydantic import AliasChoices, Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from siteguard.enums import AppMode
from siteguard.logging_config import get_logger

logger = get_logger()

ROOT_DIR = Path(__file__).resolve().parent.parent
SCENARIO_DIR = ROOT_DIR / "scenarios"
RANDOM_SEED = 2026
# Fixed simulated clock so every session is deterministic.
SIM_EPOCH = datetime(2026, 11, 18, 2, 14, 0, tzinfo=timezone.utc)

FIXTURE_DIR = ROOT_DIR / "fixtures"
DATA_DIR = ROOT_DIR / "data" / "synthetic"

SETTING_KEYS = (
    "app_mode", "network_api_token", "connectivity_api_url", "connectivity_api_method",
    "network_availability_api_url", "location_verification_api_url", "location_retrieval_api_url",
    "location_max_age_seconds", "api_timeout_seconds", "verify_ssl", "custom_ca_bundle",
    "https_proxy", "http_proxy", "no_proxy", "oauth_token_url", "oauth_client_id", "oauth_client_secret", "oauth_scope",
    "llm_provider", "bedrock_region", "bedrock_model_id", "aws_bearer_token_bedrock",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", populate_by_name=True)

    app_mode: AppMode = AppMode.DEMO
    network_api_token: Optional[SecretStr] = None
    # OAuth 2.0 client credentials. The short names (TOKEN_URL, CLIENT_ID, ...) are accepted as aliases.
    oauth_token_url: Optional[str] = Field(default=None, validation_alias=AliasChoices("OAUTH_TOKEN_URL", "TOKEN_URL"))
    oauth_client_id: Optional[SecretStr] = Field(default=None, validation_alias=AliasChoices("OAUTH_CLIENT_ID", "CLIENT_ID"))
    oauth_client_secret: Optional[SecretStr] = Field(default=None,
                                                     validation_alias=AliasChoices("OAUTH_CLIENT_SECRET", "CLIENT_SECRET"))
    oauth_scope: Optional[str] = Field(default=None, validation_alias=AliasChoices("OAUTH_SCOPE", "SCOPE"))
    # Optional LLM (Amazon Bedrock). It only phrases grounded facts; it never classifies or acts.
    llm_provider: Optional[str] = None
    bedrock_region: Optional[str] = None
    bedrock_model_id: Optional[str] = None
    bedrock_fallback_model_id: Optional[str] = None  # used when the primary model is blocked (access or billing)
    aws_bearer_token_bedrock: Optional[SecretStr] = None
    llm_max_tokens: int = 450
    llm_timeout_seconds: float = 25.0
    connectivity_api_url: Optional[str] = None
    connectivity_api_method: str = "POST"
    network_availability_api_url: Optional[str] = Field(
        default=None, validation_alias=AliasChoices("NETWORK_AVAILABILITY_API_URL", "API_URL"))
    location_verification_api_url: Optional[str] = None
    location_retrieval_api_url: Optional[str] = None
    location_max_age_seconds: int = 900
    api_timeout_seconds: float = 15.0
    verify_ssl: bool = True
    custom_ca_bundle: Optional[str] = None
    https_proxy: Optional[str] = None
    http_proxy: Optional[str] = None
    no_proxy: Optional[str] = None

    @field_validator(
        "network_api_token", "connectivity_api_url", "network_availability_api_url",
        "location_verification_api_url", "location_retrieval_api_url", "custom_ca_bundle",
        "https_proxy", "http_proxy", "no_proxy", "oauth_token_url", "oauth_client_id", "oauth_client_secret",
        "oauth_scope", "llm_provider", "bedrock_region", "bedrock_model_id", "aws_bearer_token_bedrock",
        mode="before",
    )
    @classmethod
    def _blank_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def llm_configured(self) -> bool:
        return bool((self.llm_provider or "").lower() == "bedrock" and self.bedrock_region and self.bedrock_model_id
                    and self.aws_bearer_token_bedrock)

    @property
    def uses_oauth(self) -> bool:
        return bool(self.oauth_token_url and self.oauth_client_id and self.oauth_client_secret)

    @property
    def has_credentials(self) -> bool:
        return self.uses_oauth or self.network_api_token is not None

    def configured_apis(self) -> list[str]:
        urls = {"Loss of Connectivity": self.connectivity_api_url, "Network Availability": self.network_availability_api_url,
                "Location Verification": self.location_verification_api_url,
                "Location Retrieval": self.location_retrieval_api_url}
        return [name for name, url in urls.items() if url]

    def missing_sandbox_items(self) -> list[str]:
        missing: list[str] = []
        if not self.has_credentials:
            missing.append("NETWORK_API_TOKEN, or OAUTH_TOKEN_URL + OAUTH_CLIENT_ID + OAUTH_CLIENT_SECRET")
        if not self.configured_apis():
            missing.append("at least one API URL (for example NETWORK_AVAILABILITY_API_URL)")
        return missing

    @property
    def sandbox_configured(self) -> bool:
        """Credentials plus at least one API URL. APIs without a URL use labelled synthetic mocks."""
        return not self.missing_sandbox_items()

    def safe_summary(self) -> dict[str, str]:
        """Configuration status without any secret values."""
        return {
            "APP_MODE": self.app_mode.value,
            "NETWORK_API_TOKEN": "configured" if self.network_api_token else "not set",
            "OAUTH_TOKEN_URL": "configured" if self.oauth_token_url else "not set",
            "OAUTH_CLIENT_ID": "configured" if self.oauth_client_id else "not set",
            "OAUTH_CLIENT_SECRET": "configured" if self.oauth_client_secret else "not set",
            "OAUTH_SCOPE": self.oauth_scope or "not set",
            "LLM_PROVIDER": self.llm_provider or "not set (template answers only)",
            "BEDROCK_MODEL_ID": self.bedrock_model_id or "not set",
            "AWS_BEARER_TOKEN_BEDROCK": "configured" if self.aws_bearer_token_bedrock else "not set",
            "CONNECTIVITY_API_URL": "configured" if self.connectivity_api_url else "not set",
            "NETWORK_AVAILABILITY_API_URL": "configured" if self.network_availability_api_url else "not set",
            "LOCATION_VERIFICATION_API_URL": "configured" if self.location_verification_api_url else "not set",
            "LOCATION_RETRIEVAL_API_URL": "configured (optional)" if self.location_retrieval_api_url else "not set (optional)",
            "CONNECTIVITY_API_METHOD": self.connectivity_api_method.upper(),
            "LOCATION_MAX_AGE_SECONDS": str(self.location_max_age_seconds),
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
