"""Evolution API messaging functions."""

import asyncio
import base64
import logging
import mimetypes
from pathlib import Path
from typing import Any, Dict

from app.config import settings
from app.core.state import AppState
from app.services.evolution.client import evo_post_json

logger = logging.getLogger(__name__)


async def send_text(state: AppState, jid: str, text: str) -> None:
    """Send text message via Evolution API."""
    await evo_post_json(state, "message/sendText", {"number": jid, "text": text})


async def send_typing_indicator(
    state: AppState, jid: str, delay_ms: int | None = None
) -> None:
    """Send a single typing indicator (composing presence) to Evolution API."""
    if delay_ms is None:
        delay_ms = settings.server.typing_indicator_presence_delay_ms
    url = f"{settings.evolution_api_url}chat/sendPresence/{settings.instance_id}"
    headers = {
        "apikey": settings.evolution_api_key.get_secret_value(),
        "Content-Type": "application/json",
    }
    payload = {"number": jid, "delay": delay_ms, "presence": "composing"}
    try:
        resp = await state.http_client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        logger.debug(f"Sent typing indicator to {jid} for {delay_ms}ms")
    except Exception as e:
        # Don't fail if typing indicator fails - it's not critical
        logger.debug(f"Failed to send typing indicator to {jid}: {e}")


async def keep_typing_indicator(
    state: AppState, jid: str, delay_ms: int | None = None
) -> None:
    """Keep sending typing indicators until this task is cancelled.

    Sends indicators repeatedly to maintain the 'typing' status while agent processes.
    Each indicator lasts for delay_ms, so we send slightly before expiry for continuity.
    """
    if delay_ms is None:
        delay_ms = settings.server.typing_indicator_delay_ms
    # Send intervals slightly before the delay expires (90%) to maintain continuity
    send_interval = (delay_ms / 1000) * 0.9  # Convert to seconds and use 90% of delay

    logger.debug(
        f"Starting typing indicator loop for {jid} (interval: {send_interval}s)"
    )
    try:
        while True:
            await send_typing_indicator(state, jid, delay_ms)
            await asyncio.sleep(send_interval)
    except asyncio.CancelledError:
        logger.debug(f"Typing indicator loop cancelled for {jid}")
        raise


def guess_mime(path: Path) -> str:
    """Guess MIME type from file path."""
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "image/jpeg"


async def send_media_image(
    state: AppState, jid: str, image_path: Path, caption: str = ""
) -> None:
    """Send image via Evolution API."""
    raw = await asyncio.to_thread(image_path.read_bytes)
    media_b64 = base64.b64encode(raw).decode("utf-8")
    body = {
        "number": jid,
        "mediatype": "image",
        "mimetype": guess_mime(image_path),
        "caption": caption or "",
        "media": media_b64,
        "fileName": image_path.name,
    }
    await evo_post_json(state, "message/sendMedia", body)


async def send_media_pdf(
    state: AppState, jid: str, pdf_path: Path, caption: str = ""
) -> None:
    """Send PDF via Evolution API."""
    raw = await asyncio.to_thread(pdf_path.read_bytes)
    media_b64 = base64.b64encode(raw).decode("utf-8")
    body = {
        "number": jid,
        "mediatype": "document",
        "mimetype": "application/pdf",
        "caption": caption or "",
        "media": media_b64,
        "fileName": pdf_path.name,
    }
    await evo_post_json(state, "message/sendMedia", body)


async def download_image_via_evolution(
    state: AppState, message_key: Dict[str, Any]
) -> str | None:
    """Download WhatsApp media via Evolution API and return base64 string."""
    try:
        url = f"{settings.evolution_api_url}message/mediaBase64/{settings.instance_id}"
        headers = {
            "Content-Type": "application/json",
            "apikey": settings.evolution_api_key.get_secret_value(),
        }
        payload = {
            "message": {"key": message_key},
            "convertToMp4": False,
        }

        resp = await state.http_client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        result = resp.json()
        base64_str = result.get("base64")
        if base64_str:
            logger.info(
                "Evolution API fallback returned base64 payload (%s chars)",
                len(base64_str),
            )
            return base64_str
        logger.error("Evolution API response missing base64 field: %s", result)
        return None
    except Exception as exc:
        logger.error("Evolution API fallback failed: %s", exc)
        return None
