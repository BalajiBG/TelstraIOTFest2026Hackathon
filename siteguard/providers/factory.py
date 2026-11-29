from siteguard import SANDBOX_FALLBACK_NOTICE
from siteguard.config import Settings
from siteguard.enums import AppMode
from siteguard.models import ScenarioDefinition
from siteguard.providers.base import BaseNetworkProvider
from siteguard.providers.contracts import location_retrieval as lr
from siteguard.providers.contracts import location_verification as lv
from siteguard.providers.contracts import loss_of_connectivity as lc
from siteguard.providers.contracts import network_availability as na
from siteguard.providers.demo_provider import DemoNetworkProvider
from siteguard.providers.sandbox_provider import SandboxNetworkProvider


class ProviderFactory:
    @staticmethod
    def create(mode: AppMode, settings: Settings, scenario: ScenarioDefinition, telematics_enabled: bool = False,
               correlation_key: str = "demo") -> tuple[BaseNetworkProvider, str]:
        """Returns the provider and a user-facing notice (empty when none applies)."""
        if mode == AppMode.SANDBOX:
            mock = DemoNetworkProvider(scenario, telematics_enabled, correlation_key)
            if settings.sandbox_configured:
                live = settings.configured_apis()
                notice = ""
                if len(live) < 4:
                    notice = (f"Sandbox mode: {', '.join(live)} call the configured sandbox. Other APIs are not configured "
                              "and use labelled synthetic contract mocks.")
                return SandboxNetworkProvider(settings, telematics_enabled, mock=mock), notice
            return mock, SANDBOX_FALLBACK_NOTICE
        return DemoNetworkProvider(scenario, telematics_enabled, correlation_key), ""

    @staticmethod
    def status_table(mode: AppMode, settings: Settings) -> list[dict[str, str]]:
        sandbox_active = mode == AppMode.SANDBOX and settings.sandbox_configured
        return [
            {"Provider": "DemoNetworkProvider", "Status": "Always available. Answers from contract-shaped fixtures.",
             "Active": str(not sandbox_active)},
            {"Provider": "SandboxNetworkProvider", "Status": "Configured" if settings.sandbox_configured else "Not configured",
             "Active": str(sandbox_active)},
            {"Provider": "LIVE_READY adapter", "Status": "Documentation only. No production connectivity.", "Active": "False"},
        ]

    @staticmethod
    def endpoint_table(settings: Settings) -> list[dict[str, str]]:
        def state(value: object, optional: bool = False) -> str:
            return ("Configured" if value else "Not set") + (" (optional)" if optional else "")
        return [
            {"API": na.DISPLAY_NAME, "Method": na.METHOD, "Path": na.PATH, "Contract": "Confirmed",
             "Base URL": state(settings.network_availability_api_url)},
            {"API": lv.DISPLAY_NAME, "Method": lv.METHOD, "Path": lv.PATH, "Contract": "Confirmed (beta)",
             "Base URL": state(settings.location_verification_api_url)},
            {"API": lr.DISPLAY_NAME, "Method": lr.METHOD, "Path": lr.PATH, "Contract": "Confirmed (beta)",
             "Base URL": state(settings.location_retrieval_api_url, optional=True)},
            {"API": lc.DISPLAY_NAME, "Method": settings.connectivity_api_method.upper(), "Path": lc.CONFIGURED_PATH_LABEL,
             "Contract": "Description only. Shape assumed.", "Base URL": state(settings.connectivity_api_url)},
        ]
