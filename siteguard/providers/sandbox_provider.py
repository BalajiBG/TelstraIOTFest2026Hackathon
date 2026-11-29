import json
import ssl
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, ValidationError

from siteguard.config import Settings
from siteguard.logging_config import get_logger
from siteguard.providers.base import BaseNetworkProvider, ProviderError
from siteguard.providers.contracts import location_retrieval as lr
from siteguard.providers.contracts import location_verification as lv
from siteguard.providers.contracts import loss_of_connectivity as lc
from siteguard.providers.contracts import network_availability as na
from siteguard.providers.contracts import unconfirmed_fields as UF
from siteguard.providers.contracts.common import (
    CORRELATOR_HEADER, ApiExchange, ApiRequest, ProviderResult, ProviderSource, error_details, new_correlator,
)

logger = get_logger()

_STATUS_MESSAGES = {
    400: "Bad request (400)",
    401: "Authentication failed (401). Check the sandbox token",
    403: "Access denied (403). The token lacks permission for this API",
    404: "Endpoint or resource not found (404). Check the configured base URL",
    429: "Rate limit reached (429). Retry later",
}


def _bypass_proxy(url: str, no_proxy: Optional[str]) -> bool:
    if not no_proxy:
        return False
    host = (urlparse(url).hostname or "").lower()
    for entry in (e.strip().lower().lstrip(".") for e in no_proxy.split(",")):
        if entry and (entry == "*" or host == entry or host.endswith("." + entry)):
            return True
    return False


def join_url(base: Optional[str], path: str) -> Optional[str]:
    """Appends a confirmed path to a configured base URL unless the base already ends with it."""
    if not base:
        return None
    base = base.strip().rstrip("/")
    return base if base.endswith(path) else base + path


class SandboxNetworkProvider(BaseNetworkProvider):
    """HTTPX client for the configured sandbox. Only configured hosts are called; failures are never masked."""
    name = "SandboxNetworkProvider"

    def __init__(self, settings: Settings, telematics_enabled: bool = False,
                 mock: Optional[BaseNetworkProvider] = None) -> None:
        self.settings = settings
        self.telematics_enabled = telematics_enabled
        # APIs without a configured URL are answered by the demo provider and labelled as synthetic mocks.
        self.mock = mock
        self._token: Optional[str] = None
        self._token_expires: Optional[datetime] = None

    def _client_options(self, url: str) -> dict[str, Any]:
        s = self.settings
        verify: Any = s.custom_ca_bundle if (s.verify_ssl and s.custom_ca_bundle) else s.verify_ssl
        proxy = None if _bypass_proxy(url, s.no_proxy) else (s.https_proxy or s.http_proxy)
        return {"timeout": s.api_timeout_seconds, "verify": verify, "proxy": proxy}

    def _fetch_token(self) -> str:
        """OAuth 2.0 client-credentials grant. The secret is never stored in the exchange record or logs."""
        s = self.settings
        url = s.oauth_token_url or ""
        body = {"grant_type": "client_credentials", **({"scope": s.oauth_scope} if s.oauth_scope else {})}
        record = ApiRequest(api="oauth_token", display_name="OAuth token", method="POST", path=urlparse(url).path or "/",
                            body={**body, "client_id": "[configured]", "client_secret": "[configured]"})
        exchange = ApiExchange(request=record, source=ProviderSource.SANDBOX_RESPONSE)
        form = {**body, "client_id": s.oauth_client_id.get_secret_value(),
                "client_secret": s.oauth_client_secret.get_secret_value()}
        try:
            with httpx.Client(**self._client_options(url)) as client:
                response = client.post(url, data=form, headers={"Accept": "application/json"})
        except (httpx.HTTPError, ssl.SSLError, OSError, ValueError) as exc:
            logger.warning("OAuth token request failure: %s", type(exc).__name__)
            raise ProviderError("AUTH_FAILED", "The OAuth token request could not be completed. Check OAUTH_TOKEN_URL, "
                                "proxy and SSL settings.", exchange) from exc
        try:
            data = response.json()
        except (json.JSONDecodeError, UnicodeDecodeError):
            data = {}
        exchange.http_status = response.status_code
        if response.status_code != 200 or not isinstance(data, dict) or "access_token" not in data:
            error = str(data.get("error", "no access_token")) if isinstance(data, dict) else "invalid response"
            exchange.response_body = {"error": error[:60]}
            raise ProviderError("AUTH_FAILED", f"OAuth token request failed (HTTP {response.status_code}, {error[:60]}). "
                                "Check OAUTH_CLIENT_ID, OAUTH_CLIENT_SECRET and OAUTH_SCOPE.", exchange)
        expires_in = data.get("expires_in", 300)
        seconds = expires_in if isinstance(expires_in, (int, float)) and expires_in > 0 else 300
        self._token = str(data["access_token"])
        self._token_expires = datetime.now(timezone.utc) + timedelta(seconds=max(30, seconds - 30))
        return self._token

    def _authorization(self) -> str:
        s = self.settings
        if s.uses_oauth:
            now = datetime.now(timezone.utc)
            token = self._token if (self._token and self._token_expires and now < self._token_expires) else self._fetch_token()
            return f"Bearer {token}"
        return f"{UF.AUTH_SCHEME} {s.network_api_token.get_secret_value()}"

    def _send(self, request: ApiRequest, url: Optional[str], model: type[BaseModel], envelope: bool = False) -> ProviderResult:
        s = self.settings
        empty = ApiExchange(request=request, source=ProviderSource.SANDBOX_RESPONSE, correlator=request.correlator)
        if not url or not s.has_credentials:
            raise ProviderError("NOT_CONFIGURED", f"{request.display_name} is not configured for Sandbox mode.", empty)
        if s.verify_ssl and s.custom_ca_bundle and not Path(s.custom_ca_bundle).is_file():
            raise ProviderError("SSL_CONFIG", "CUSTOM_CA_BUNDLE does not point to a readable file.", empty)
        headers = {**request.headers, "Accept": "application/json", UF.AUTH_HEADER: self._authorization()}
        try:
            with httpx.Client(**self._client_options(url)) as client:
                response = client.request(request.method, url, params=request.params or None,
                                          json=request.body, headers=headers)
        except httpx.TimeoutException as exc:
            raise ProviderError("TIMEOUT", f"{request.display_name} did not respond within the timeout.", empty) from exc
        except (ssl.SSLError, httpx.ConnectError) as exc:
            logger.warning("Sandbox connection or SSL failure for %s: %s", request.api, type(exc).__name__)
            raise ProviderError("CONNECTION_OR_SSL", "Connection or SSL configuration error. Check the base URL, CA bundle and proxy.", empty) from exc
        except (httpx.HTTPError, OSError, ValueError) as exc:
            logger.warning("Sandbox request failure for %s: %s", request.api, type(exc).__name__)
            raise ProviderError("REQUEST_ERROR", f"{request.display_name} request could not be completed.", empty) from exc

        returned = response.headers.get(CORRELATOR_HEADER)
        exchange = ApiExchange(request=request, http_status=response.status_code,
                               response_headers={CORRELATOR_HEADER: returned} if returned else {},
                               correlator=returned or request.correlator, source=ProviderSource.SANDBOX_RESPONSE,
                               captured_at=datetime.now(timezone.utc))
        try:
            body = response.json() if response.content else None
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ProviderError("INVALID_JSON", f"{request.display_name} returned a response that is not valid JSON.", exchange) from exc
        exchange.response_body = body
        if response.status_code >= 400:
            code, message = error_details(body)
            prefix = _STATUS_MESSAGES.get(response.status_code) or (
                f"Provider server error ({response.status_code})" if response.status_code >= 500
                else f"Provider rejected the request ({response.status_code})")
            raise ProviderError(f"HTTP_{response.status_code}", f"{request.display_name}: {prefix}. {code}: {message}", exchange)
        if not isinstance(body, dict):
            raise ProviderError("INVALID_JSON", f"{request.display_name} returned an unexpected JSON structure.", exchange)
        try:
            data = model.model_validate(body)
        except ValidationError as exc:
            raise ProviderError("CONTRACT_MISMATCH", f"{request.display_name} response does not match the expected "
                                f"contract ({exc.error_count()} field error(s)).", exchange) from exc
        if envelope:
            exchange.correlator = getattr(data, "correlation_id", None) or exchange.correlator
            status = getattr(data, "status", 200)
            if status != 200:
                raise ProviderError(f"ENVELOPE_STATUS_{status}", f"{request.display_name} envelope status was {status}.", exchange)
        return ProviderResult[model](exchange=exchange, data=data)

    def get_device_connectivity(self, phone_number: str) -> ProviderResult[lc.ConnectivityResponse]:
        url = self.settings.connectivity_api_url
        if not url and self.mock is not None:
            return self.mock.get_device_connectivity(phone_number)
        path = urlparse(url).path or "/" if url else lc.CONFIGURED_PATH_LABEL
        request = lc.build_request(phone_number, new_correlator(), self.settings.connectivity_api_method, path)
        return self._send(request, url, lc.ConnectivityResponse)

    def get_network_availability(self, suburb: str, state: str, postcode: str) -> ProviderResult[na.NetworkAvailabilityResponse]:
        if not self.settings.network_availability_api_url and self.mock is not None:
            return self.mock.get_network_availability(suburb, state, postcode)
        request = na.build_request(suburb, state, postcode, new_correlator())
        return self._send(request, join_url(self.settings.network_availability_api_url, na.PATH),
                          na.NetworkAvailabilityResponse, envelope=True)

    def verify_asset_location(self, phone_number: str, center_latitude: float, center_longitude: float,
                              radius_meters: int, max_age: int) -> ProviderResult[lv.VerifyLocationResponse]:
        if not self.settings.location_verification_api_url and self.mock is not None:
            return self.mock.verify_asset_location(phone_number, center_latitude, center_longitude, radius_meters, max_age)
        request = lv.build_request(phone_number, center_latitude, center_longitude, radius_meters, max_age, new_correlator())
        return self._send(request, join_url(self.settings.location_verification_api_url, lv.PATH), lv.VerifyLocationResponse)

    def get_optional_telematics_location(self, phone_number: str, max_age: int) -> Optional[ProviderResult[lr.LocationResponse]]:
        if not self.settings.location_retrieval_api_url:
            return self.mock.get_optional_telematics_location(phone_number, max_age) if self.mock is not None else None
        if not self.telematics_enabled:
            return None
        request = lr.build_request(phone_number, max_age, new_correlator())
        return self._send(request, join_url(self.settings.location_retrieval_api_url, lr.PATH), lr.LocationResponse)
