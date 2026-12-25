from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Callable

class DiscoveryProvider(ABC):
    """
    Abstract Discovery Provider interface as defined in Section 5 of scratchpad.
    Keeps business logic independent of discovery provider implementations.
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier of the provider"""
        pass

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Human-readable name"""
        pass

    @abstractmethod
    async def search(
        self,
        query: str,
        location: str,
        radius: Optional[int] = None,
        max_results: int = 50,
        progress_callback: Optional[Callable[[str, Dict[str, Any]], None]] = None
    ) -> List[Dict[str, Any]]:
        """
        Execute search and return raw provider records.
        """
        pass

    @abstractmethod
    async def get_details(self, provider_business_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve details for a specific business by provider ID.
        """
        pass
