from app.services.adapters.base import PlatformAdapter
from app.services.adapters.bing_adapter import BingAdapter
from app.services.adapters.google_adapter import GoogleAdapter
from app.services.adapters.meta_adapter import MetaAdapter

_ADAPTERS: dict[str, type[PlatformAdapter]] = {
    "google": GoogleAdapter,
    "meta": MetaAdapter,
    "bing": BingAdapter,
}


def get_adapter(platform: str) -> PlatformAdapter:
    adapter_cls = _ADAPTERS.get(platform)
    if adapter_cls is None:
        raise ValueError(f"No adapter registered for platform '{platform}'")
    return adapter_cls()
