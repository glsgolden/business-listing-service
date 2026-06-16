from abc import ABC, abstractmethod
from typing import Any


class PlatformAdapter(ABC):
    """
    Common interface every platform adapter (Google, Meta, Bing, ...) must
    implement. Adapters are responsible for: transforming canonical business
    data into the platform's payload shape, enforcing that platform's payload
    limits, and making the actual API call.
    """

    platform_name: str

    @abstractmethod
    def transform_payload(self, business_data: dict[str, Any], fields_to_sync: list[str]) -> dict[str, Any]:
        """Convert canonical fields into this platform's expected request body."""
        ...

    @abstractmethod
    async def push(self, location_id: str, access_token: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Make the actual API call. Returns the raw platform response."""
        ...

    def validate_payload(self, payload: dict[str, Any]) -> None:
        """Optional hook for platform-specific payload validation before sending."""
        return None
