"""Evolution API HTTP client."""

import asyncio
import logging
from typing import Any, Dict

from app.config import settings
from app.core.state import AppState

logger = logging.getLogger(__name__)


async def evo_post_json(
    state: AppState, path: str, json_payload: Dict[str, Any]
) -> None:
    """Send a POST request to Evolution API with JSON payload."""
    url = f"{settings.evolution_api_url}{path}/{settings.instance_id}"
    headers = {
        "Content-Type": "application/json",
        "apikey": settings.evolution_api_key.get_secret_value(),
    }
    last_err: BaseException | None = None
    for attempt in range(settings.http_timeout.max_retries + 1):
        try:
            resp = await state.http_client.post(url, json=json_payload, headers=headers)
            resp.raise_for_status()
            return
        except Exception as e:
            last_err = e
            await asyncio.sleep(0.4 * (attempt + 1))
    raise RuntimeError(f"Evolution API POST failed after retries: {last_err}")
