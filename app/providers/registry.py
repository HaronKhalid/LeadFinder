from typing import Dict, Type
from app.providers.base import DiscoveryProvider
from app.providers.local_scraper import LocalScraperProvider
from app.providers.mock_provider import MockProvider

class ProviderRegistry:
    """
    Central registry for Discovery Providers (Section 5 & 47).
    Allows plugging in new providers without altering business logic.
    """
    _providers: Dict[str, Type[DiscoveryProvider]] = {
        "local_scraper": LocalScraperProvider,
        "mock": MockProvider,
    }

    @classmethod
    def register(cls, name: str, provider_cls: Type[DiscoveryProvider]):
        cls._providers[name] = provider_cls

    @classmethod
    def get(cls, name: str) -> DiscoveryProvider:
        provider_cls = cls._providers.get(name)
        if not provider_cls:
            # Fallback to local_scraper if available, else mock
            provider_cls = cls._providers.get("local_scraper") or MockProvider
        return provider_cls()

    @classmethod
    def list_available(cls) -> Dict[str, str]:
        return {
            name: p_cls().display_name 
            for name, p_cls in cls._providers.items()
        }

provider_registry = ProviderRegistry()
