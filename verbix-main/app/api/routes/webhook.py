"""Webhook endpoint for WhatsApp messages."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict

from fastapi import APIRouter, Request

from app.api.schemas.webhook import WebhookEnvelope
from app.core.message_processor import (
    await_task_completion,
    ensure_jid_state,
    message_has_audio,
    message_has_image,
    message_text,
    process_debounced_messages,
    process_image_message,
)
from app.core.session import reset_thread
from app.core.state import AppState
from app.services.evolution.messaging import send_text
from app.services.media.transcribe import transcribe

logger = logging.getLogger(__name__)

router = APIRouter()


def _get_state_from_request(request: Request) -> AppState:
    """Get AppState from request."""
    return request.app.state.state


@router.post("/webhook")
async def webhook(envelope: WebhookEnvelope, request: Request):
    """Handle incoming WhatsApp webhook messages."""
    key = envelope.data.key
    msg = envelope.data.message
    push_name = envelope.data.pushName
    data_base64 = envelope.data.base64  # Image base64 is at data level.
    logger.debug(f"Received push_name: {push_name}")

    logger.info(
        f"Received webhook from JID: {key.remoteJid}, fromMe: {key.fromMe}, push_name: {push_name}"
    )

    if key.fromMe:
        logger.debug("Message from me, ignoring")
        return {"status": "ok"}

    jid = key.remoteJid
    text: str = ""
    is_audio_msg = False

    state = _get_state_from_request(request)
    st = await ensure_jid_state(state, jid)

    if message_has_audio(msg):
        logger.info(f"Processing audio message from {jid}")
        async with state.lock:
            st.pending_audio_count += 1
        audio_payload = getattr(msg, "audioMessage", None)
        transcript = await transcribe(audio_payload)  # type: ignore[arg-type]
        if transcript:
            text = transcript
            is_audio_msg = True
            logger.info(f"Audio transcribed successfully: {text}")
        else:
            logger.error(f"Audio transcription failed for {jid}")
            await send_text(
                state,
                jid,
                "Desculpe, não consegui processar seu áudio. Por favor, tente novamente ou envie uma mensagem de texto.",
            )
            async with state.lock:
                st.pending_audio_count = max(0, st.pending_audio_count - 1)
            return {"status": "failed", "reason": "transcription_failed"}
    elif message_has_image(msg):
        logger.info(f"Processing image message from {jid}")

        # Extract the COMPLETE image message object
        image_message = getattr(msg, "imageMessage", None)
        image_base64 = getattr(msg, "base64", None) or data_base64

        if not image_message:
            logger.error("No imageMessage data provided in webhook")
            await send_text(
                state,
                jid,
                "Desculpe, não consegui processar sua imagem. Por favor, tente novamente.",
            )
            return {"status": "failed", "reason": "missing_image_message"}

        # Prepare message key for Evolution API fallback
        message_key_payload: Dict[str, Any] = {
            "remoteJid": key.remoteJid,
            "fromMe": key.fromMe,
            "id": key.id,
        }
        if key.previousRemoteJid:
            message_key_payload["previousRemoteJid"] = key.previousRemoteJid

        # Create image payload - include ALL fields from imageMessage and message key
        image_payload = {
            **image_message,  # Includes url, mediaKey, width, height, mimetype
            "base64": image_base64,  # Fallback thumbnail
            "message_key": message_key_payload,
        }

        logger.debug(f"Image payload keys: {list(image_payload.keys())}")

        # Process image asynchronously to avoid blocking webhook response
        task = asyncio.create_task(
            process_image_message(state, jid, image_payload, push_name)
        )

        # Track the task so it can be cancelled if needed
        async with state.lock:
            st.pending_image_count += 1
            st.image_processing_tasks.append(task)

        # Return immediately to acknowledge webhook
        return {"status": "ok", "note": "image_processing"}
    elif message_text(msg):
        text = message_text(msg)
        logger.info(f"Processing text message from {jid}: {text[:100]}...")

    if not text:
        return {"status": "ok"}

    message_lower = text.strip().lower()

    if message_lower == "/reset":
        logger.info(f"Resetting conversation for {jid}")
        async with state.lock:
            if st.debounce_task and not st.debounce_task.done():
                st.debounce_task.cancel()
            if st.processing_task and not st.processing_task.done():
                st.processing_task.cancel()
            # Cancel all image processing tasks
            for img_task in st.image_processing_tasks:
                if not img_task.done():
                    img_task.cancel()
            st.image_processing_tasks.clear()
            st.queue.clear()
            st.inflight_payload.clear()
            st.pending_audio_count = 0
            st.pending_image_count = 0
            st.debounce_task = None
            st.processing_task = None
            st.push_name = None
        reset_thread(jid, state)
        await send_text(
            state,
            jid,
            "Conversa reiniciada. Iniciando uma nova conversa.",
        )
        logger.info(f"Conversation reset complete for {jid}")
        return {"status": "ok"}

    if message_lower == "/followup":
        logger.info(f"Sending followup message for {jid}")
        # Replace the original text with the followup marker
        text = "[[FOLLOWUP REQUIRED]]"
        # Continue processing as a normal message by not returning here
        # The message will be processed below in the normal flow

    existing_processing: asyncio.Task | None = None
    async with state.lock:
        if st.processing_task and not st.processing_task.done():
            logger.debug(f"Cancelling existing processing task for {jid}")
            existing_processing = st.processing_task
            st.processing_task.cancel()

        if st.debounce_task and not st.debounce_task.done():
            logger.debug(f"Cancelling existing debounce task for {jid}")
            st.debounce_task.cancel()

        # Update push_name if provided (keep existing if not provided in this message)
        if push_name:
            st.push_name = push_name

        new_queue: list[str] = []
        if st.inflight_payload:
            new_queue.extend(st.inflight_payload)
            st.inflight_payload.clear()
        if st.queue:
            new_queue.extend(st.queue)
        new_queue.append(text)
        st.queue = new_queue

        logger.info(f"Queued message for {jid}, queue size: {len(st.queue)}")

        if is_audio_msg:
            st.pending_audio_count = max(0, st.pending_audio_count - 1)

        st.debounce_task = asyncio.create_task(process_debounced_messages(state, jid))
        logger.debug(f"Created debounce task for {jid}")

    if existing_processing:
        asyncio.create_task(await_task_completion(existing_processing))
    return {"status": "ok"}
