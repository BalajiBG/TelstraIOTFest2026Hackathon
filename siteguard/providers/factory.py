from siteguard import SANDBOX_FALLBACK_NOTICE
from siteguard.config import Settings
from siteguard.enums import AppMode
from siteguard.models import ScenarioDefinition
from siteguard.providers.base import BaseNetworkProvider
from siteguard.providers.demo_provider import DemoNetworkProvider
from siteguard.providers.sandbox_provider import SandboxNetworkProvider


class ProviderFactory:
    @staticmethod
    def create(mode: AppMode, settings: Settings, scenario: ScenarioDefinition,
               telematics_enabled: bool = False) -> tuple[BaseNetworkProvider, str]:
        """Returns the provider and a user-facing notice (empty when none applies)."""
        if mode == AppMode.SANDBOX:
            if settings.sandbox_configured:
                return SandboxNetworkProvider(settings, scenario, telematics_enabled), ""
            return DemoNetworkProvider(scenario, telematics_enabled), SANDBOX_FALLBACK_NOTICE
        return DemoNetworkProvider(scenario, telematics_enabled), ""

    @staticmethod
    def status_table(mode: AppMode, settings: Settings) -> list[dict[str, str]]:
        sandbox_ready = "Configured" if settings.sandbox_configured else "Not configured"
        active = "DemoNetworkProvider"
        if mode == AppMode.SANDBOX and settings.sandbox_configured:
            active = "SandboxNetworkProvider"
        return [
            {"Provider": "DemoNetworkProvider", "Status": "Always available", "Active": str(active == "DemoNetworkProvider")},
            {"Provider": "SandboxNetworkProvider", "Status": sandbox_ready, "Active": str(active == "SandboxNetworkProvider")},
            {"Provider": "LIVE_READY adapter", "Status": "Documentation only. No production connectivity.", "Active": "False"},
        ]
