from typing import Callable

from slowapi import Limiter
from slowapi.util import get_remote_address

from backend.app.core.config import get_settings

_storage_uri = get_settings().RATE_LIMIT_STORAGE or None

limiter = Limiter(key_func=get_remote_address, storage_uri=_storage_uri)


def rate_limit(setting_name: str) -> Callable[[], str]:
    """Return a per-request callable limit string sourced from settings."""

    def _limit() -> str:
        return getattr(get_settings(), setting_name)

    return _limit