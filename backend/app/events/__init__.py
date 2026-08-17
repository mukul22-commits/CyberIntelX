import logging
from typing import Any

logger = logging.getLogger(__name__)


async def publish_event(event_type: str, payload: dict[str, Any]) -> None:
    logger.info("Event published: %s", event_type, extra={"event_type": event_type, "payload": payload})


async def subscribe_event(event_type: str, handler) -> None:
    logger.info("Event subscription registered: %s", event_type)
