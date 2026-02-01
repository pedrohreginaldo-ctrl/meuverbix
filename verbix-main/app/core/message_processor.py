"""Core message processing and debouncing logic."""

from __future__ import annotations

import asyncio
import base64
import logging
import re
from contextlib import suppress
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Dict

import httpx

from app.api.schemas.webhook import WebhookMessage
from app.config import settings
from app.core.session import get_thread_id, reset_thread, save_thread_id
from app.core.state import AppState, DebounceState
from app.services.evolution.messaging import (
    download_image_via_evolution,
    keep_typing_indicator,
    send_media_image,
    send_media_pdf,
    send_text,
)
from app.services.media.decrypt import download_and_decrypt_whatsapp_image
from app.services.media.describe import describe_image_from_base64
from app.services.pdf_generator import generate_reserva_pdf
from app.utils.datetime import get_current_date_and_time, get_current_sale
from app.utils.markers import (
    extract_image_payload,
    extract_pdf_payload,
    parse_image_markers,
    parse_pdf_markers,
    resolve_image_path_for_payload,
)
from app.core.state import Context

logger = logging.getLogger(__name__)


def message_has_audio(msg: WebhookMessage) -> bool:
    """Check if message contains audio."""
    return bool(getattr(msg, "audioMessage", None))


def message_has_image(msg: WebhookMessage) -> bool:
    """Check if message contains image."""
    return bool(getattr(msg, "imageMessage", None))


def message_text(msg: WebhookMessage) -> str:
    """Extract text from message."""
    text = getattr(msg, "conversation", None)
    return text or ""


async def ensure_jid_state(state: AppState, jid: str) -> DebounceState:
    """Get or create debounce state for a JID."""
    async with state.lock:
        return state.jid_state.setdefault(jid, DebounceState())


async def describe_image(state: AppState, image_data: Dict[str, Any]) -> str | None:
    """Describe an image from WhatsApp message.

    This function now downloads and decrypts the FULL QUALITY image from WhatsApp
    servers instead of using the low-quality thumbnail.

    Args:
        state: Application state with HTTP client
        image_data: Image message data from webhook, must contain:
                   - url: WhatsApp media URL
                   - mediaKey: Encryption key (as dict)
                   - Optional: base64 (fallback thumbnail)

    Returns:
        Description text or None on failure
    """
    try:
        logger.info("Starting image description")

        # Extract image info
        url = image_data.get("url")
        media_key_dict = image_data.get("mediaKey")
        message_key = image_data.get("message_key")
        mimetype = image_data.get("mimetype", "image/jpeg")
        width = image_data.get("width")
        height = image_data.get("height")

        logger.debug(f"Image mimetype: {mimetype}")
        logger.debug(f"Image dimensions: {width}x{height}")
        logger.debug(f"Has URL: {url is not None}")
        logger.debug(f"Has mediaKey: {media_key_dict is not None}")
        logger.debug(f"Has message_key: {message_key is not None}")

        # Try to download and decrypt full-quality image first
        base64_str = None

        if url and media_key_dict:
            logger.info("Attempting to download and decrypt full-quality image")

            # Download and decrypt
            decrypted_image = await download_and_decrypt_whatsapp_image(
                url=url, media_key_dict=media_key_dict, http_client=state.http_client
            )

            if decrypted_image:
                # Convert to base64
                base64_str = base64.b64encode(decrypted_image).decode("utf-8")
                logger.info(
                    f"Using full-quality image: {len(decrypted_image)} bytes -> {len(base64_str)} chars base64"
                )
            else:
                logger.warning(
                    "Failed to decrypt full-quality image, falling back to thumbnail"
                )
        else:
            logger.warning(
                "Missing URL or mediaKey, will try Evolution API or thumbnail fallback"
            )

        if not base64_str and message_key:
            logger.info("Attempting Evolution API base64 fallback")
            evo_base64 = await download_image_via_evolution(state, message_key)
            if evo_base64:
                base64_str = evo_base64
                logger.info(
                    "Using Evolution API fallback base64 (%s chars)", len(base64_str)
                )
            else:
                logger.warning("Evolution API fallback did not return base64 data")

        # Fallback to thumbnail if decryption failed
        if not base64_str:
            base64_data = image_data.get("base64")

            if not base64_data:
                logger.error("No base64 data provided and decryption failed")
                return None

            # If base64_data is a dict (byte array), convert it
            if isinstance(base64_data, dict):
                logger.debug("Converting thumbnail base64 from dict format")
                base64_bytes = bytes(
                    [base64_data[str(i)] for i in range(len(base64_data))]
                )
                base64_str = base64_bytes.decode("utf-8")
            elif isinstance(base64_data, str):
                base64_str = base64_data
            else:
                logger.error(f"Unexpected base64 data type: {type(base64_data)}")
                return None

            logger.warning(
                f"Using LOW-QUALITY thumbnail for description ({len(base64_str)} chars)"
            )

        logger.info(f"Describing image with GPT-5 ({len(base64_str)} chars of base64)")

        # Call the describe_image function from utilities
        description = await asyncio.to_thread(
            describe_image_from_base64,
            base64_str,
            mimetype,
            "Descreva esta imagem em detalhes. Se houver um iPhone na imagem, identifique o modelo e forneça informações sobre ele.",
        )

        if description:
            logger.info(f"Image description successful: {len(description)} characters")
            logger.debug(f"Description preview: {description[:200]}...")
        else:
            logger.warning("Image description returned empty result")

        return description

    except Exception as e:
        logger.exception(f"Error in describe_image: {e}")
        return None


async def send_image_marker(state: AppState, jid: str, marker: str) -> None:
    """Send image based on marker JSON payload."""
    payload = extract_image_payload(marker)
    if not payload:
        raise ValueError("Invalid IMAGE_JSON payload")
    img_path, is_temp = await asyncio.to_thread(resolve_image_path_for_payload, payload)
    if not img_path:
        raise FileNotFoundError(f"Image path resolution failed for payload: {payload}")
    try:
        await send_media_image(state, jid, img_path)
    finally:
        if is_temp:
            with suppress(FileNotFoundError):
                img_path.unlink()


async def send_pdf_marker(state: AppState, jid: str, marker: str) -> None:
    """Generate and send reservation PDF with customer data."""
    payload = extract_pdf_payload(marker)
    if not payload:
        raise ValueError("Invalid PDF_JSON payload")

    # Extract customer data from payload
    customer_name = payload.get("NOME", "").strip()
    customer_birth = payload.get("NASCIMENTO", "").strip()
    customer_phone = payload.get("TELEFONE", "").strip()
    customer_cpf = payload.get("CPF", "").strip()
    customer_address = payload.get("ENDEREÇO", "").strip()
    customer_zip = payload.get("CEP", "").strip()
    customer_city = payload.get("CIDADE", "").strip()
    customer_state = payload.get("ESTADO", "").strip()
    iphone_model = payload.get("IPHONE_MODEL", "iPhone - A definir").strip()

    # Generate unique reservation ID and timestamp
    now = datetime.now()
    reservation_id = f"#R-{now.strftime('%Y%m%d-%H%M%S')}"
    reservation_date = now.strftime("%d/%m/%Y")

    # Build customer data structure
    customer_data = {
        "name": customer_name,
        "birth_date": customer_birth,
        "phone": customer_phone,
        "cpf_cnpj": customer_cpf,
        "address": {
            "street": customer_address,
            "zip_code": customer_zip,
            "city": customer_city,
            "state": customer_state,
        },
    }

    # Build document data
    document_data = {"id_reserva": reservation_id, "date": reservation_date}

    # Build product data with iPhone model
    reservation_cfg = settings.agent_reservation
    product_data = reservation_cfg.product.model_dump()
    product_data["description"] = iphone_model

    # Merge with agent config
    pdf_data = {
        "company": reservation_cfg.company.model_dump(),
        "document": document_data,
        "customer": customer_data,
        "product": product_data,
        "payment": reservation_cfg.payment.model_dump(),
        "terms": reservation_cfg.terms,
    }

    # Create temp file for PDF (persists until explicitly deleted)
    tmp_pdf = NamedTemporaryFile(
        mode="wb", suffix=".pdf", prefix="reserva_", delete=False
    )
    pdf_output_path = Path(tmp_pdf.name)
    tmp_pdf.close()

    # Get template path
    template_path = settings.reserva_template_path

    try:
        # Generate PDF (run in thread to avoid blocking)
        await asyncio.to_thread(
            generate_reserva_pdf,
            data=pdf_data,
            output_path=str(pdf_output_path),
            template_path=str(template_path),
            pix_config=reservation_cfg.pix_config.model_dump(),
        )

        # Send PDF
        if not pdf_output_path.is_file():
            raise FileNotFoundError(f"PDF generation failed: {pdf_output_path}")

        await send_media_pdf(
            state, jid, pdf_output_path, caption=f"Reserva {reservation_id}"
        )
    finally:
        with suppress(FileNotFoundError):
            pdf_output_path.unlink()


async def process_and_respond(
    state: AppState, jid: str, text: str, push_name: str | None = None
):
    """Process incoming message and send agent response."""
    logger.info(f"Processing message for JID: {jid}, text: {text[:100]}...")

    # Get current date/time and sale info
    current_date_str, current_time_str, current_month, current_day = (
        get_current_date_and_time()
    )
    current_sale = get_current_sale(current_month, current_day)

    logger.debug(
        f"Context: date={current_date_str}, time={current_time_str}, sale={current_sale}, user={push_name}"
    )

    # Create context for the agent
    context = Context(
        user_name=push_name,
        date=current_date_str,
        time=current_time_str,
        sale_name=current_sale,
    )

    try:
        # Get or create thread for this conversation
        thread_id = get_thread_id(jid, state)
        logger.debug(f"Got thread_id: {thread_id}")

        if thread_id is None:
            # Create a new thread and save the mapping
            logger.info("Creating new thread for conversation")
            new_thread = await state.langgraph_client.threads.create()
            thread_id = new_thread["thread_id"]
            save_thread_id(jid, thread_id, state)
            logger.info(f"Created new thread: {thread_id}")

        # Convert context dataclass to dict for SDK
        context_dict = asdict(context)

        logger.info(f"Calling LangGraph assistant on thread {thread_id}")

        # Start typing indicator before agent processing
        typing_task = asyncio.create_task(keep_typing_indicator(state, jid))
        logger.debug(f"Started typing indicator task for {jid}")

        # Run the assistant on this thread
        try:
            result = await state.langgraph_client.runs.wait(
                thread_id=thread_id,
                assistant_id=state.langgraph_assistant_id,
                input={"messages": [{"role": "user", "content": text}]},
                context=context_dict,
            )
        except httpx.HTTPStatusError as http_err:
            # Handle 404 errors (thread not found) by creating a new thread
            # This happens when the in-memory LangGraph server restarts
            if http_err.response.status_code == 404:
                logger.warning(
                    f"Thread {thread_id} not found (404), creating new thread"
                )
                reset_thread(jid, state)  # Clear the old thread ID
                new_thread = await state.langgraph_client.threads.create()
                thread_id = new_thread["thread_id"]
                save_thread_id(jid, thread_id, state)
                logger.info(f"Created new thread after 404: {thread_id}")

                # Retry with the new thread (typing indicator still running)
                result = await state.langgraph_client.runs.wait(
                    thread_id=thread_id,
                    assistant_id=state.langgraph_assistant_id,
                    input={"messages": [{"role": "user", "content": text}]},
                    context=context_dict,
                )
            else:
                raise
        finally:
            # Stop typing indicator as soon as agent responds (or fails)
            typing_task.cancel()
            try:
                await typing_task
            except asyncio.CancelledError:
                pass
            logger.debug(f"Stopped typing indicator task for {jid}")

        logger.debug(f"LangGraph result: {result}")

        # Extract the last assistant message from the result
        response_text = ""
        messages = result.get("messages", [])
        logger.debug(f"Got {len(messages)} messages from result")
        for msg in reversed(messages):
            if msg.get("type") in ("ai", "assistant") or msg.get("role") == "assistant":
                content = msg.get("content", "")
                # Handle both string and list content
                if isinstance(content, list):
                    # Extract text from list of content blocks
                    text_parts = []
                    for block in content:
                        if isinstance(block, dict) and block.get("type") == "text":
                            text_parts.append(block.get("text", ""))
                        elif isinstance(block, str):
                            text_parts.append(block)
                    response_text = " ".join(text_parts).strip()
                else:
                    response_text = content.strip()
                logger.info(f"Found assistant response: {response_text[:100]}...")
                break

    except Exception as e:
        logger.exception(f"Error in process_and_respond for JID {jid}: {e}")
        await send_text(
            state,
            jid,
            "Desculpe, tive um problema ao processar sua solicitação. Tente novamente.",
        )
        return

    # Continue with the rest of the function
    if not response_text:
        logger.warning(f"No response text generated for JID {jid}")
        await send_text(
            state,
            jid,
            "Não consegui gerar uma resposta agora. Por favor, tente novamente.",
        )
        return

    logger.info(f"Sending response to JID {jid}: {len(response_text)} characters")
    blocks = [b.strip() for b in response_text.split("\n\n") if b.strip()]
    logger.debug(f"Split response into {len(blocks)} blocks")

    for i, block in enumerate(blocks):
        image_markers = parse_image_markers(block)
        pdf_markers = parse_pdf_markers(block)

        # Handle image markers
        if image_markers:
            logger.debug(f"Block {i} has {len(image_markers)} image markers")
            image_sent_any = False
            for mk in image_markers:
                try:
                    await send_image_marker(state, jid, mk)
                    image_sent_any = True
                    logger.debug(f"Sent image marker: {mk[:100]}")
                except Exception as e:
                    logger.exception(f"Error sending image marker: {e}")

            text_only = re.sub(
                r"<IMAGE_JSON>.*?</IMAGE_JSON>",
                "",
                block,
                flags=re.DOTALL | re.IGNORECASE,
            ).strip()
            if text_only:
                await send_text(state, jid, text_only)
            elif not image_sent_any:
                await send_text(
                    state,
                    jid,
                    "[Não consegui enviar a imagem agora]",
                )

        # Handle PDF markers
        elif pdf_markers:
            logger.debug(f"Block {i} has {len(pdf_markers)} PDF markers")
            pdf_sent_any = False
            for mk in pdf_markers:
                try:
                    await send_pdf_marker(state, jid, mk)
                    pdf_sent_any = True
                    logger.debug(f"Sent PDF marker: {mk[:100]}")
                except Exception as e:
                    logger.exception(f"Error sending PDF marker: {e}")

            text_only = re.sub(
                r"<PDF_JSON>.*?</PDF_JSON>", "", block, flags=re.DOTALL | re.IGNORECASE
            ).strip()
            if text_only:
                await send_text(state, jid, text_only)
            elif not pdf_sent_any:
                await send_text(
                    state,
                    jid,
                    "[Não consegui enviar o PDF agora]",
                )

        # Handle text-only blocks
        else:
            logger.debug(f"Sending text block {i}: {block[:100]}...")
            await send_text(state, jid, block)

        if i < len(blocks) - 1:
            await asyncio.sleep(settings.server.message_block_delay_seconds)


async def process_image_message(
    state: AppState,
    jid: str,
    image_payload: Dict[str, Any],
    push_name: str | None = None,
):
    """Process an image message asynchronously to avoid blocking webhook response."""
    current_task = asyncio.current_task()

    try:
        # Describe the image (this can take several seconds with GPT-5)
        description = await describe_image(state, image_payload)

        # Check if we were cancelled during the description
        if current_task.cancelled():
            logger.info(f"Image processing was cancelled during description for {jid}")
            return

        if not description:
            logger.error(f"Image description failed for {jid}")
            await send_text(
                state,
                jid,
                "Desculpe, não consegui processar sua imagem. Por favor, tente novamente ou envie uma mensagem de texto.",
            )
            return

        # Format the description
        formatted_description = description.strip()
        text = f"[IMAGEM_DO_USUÁRIO, descrição: {formatted_description}]"
        logger.info(f"Image described successfully: {text[:100]}...")

        # Verify state still exists and hasn't been reset
        async with state.lock:
            st = state.jid_state.get(jid)

            # If state doesn't exist, conversation was reset - don't process
            if not st:
                logger.info(
                    f"State was cleared for {jid}, discarding image description"
                )
                return

            # If our task is not in the list, we were removed (reset happened)
            if current_task not in st.image_processing_tasks:
                logger.info(
                    f"Task was removed from tracking for {jid}, discarding image description"
                )
                return

            # Now safe to proceed with queue manipulation
            # Update push_name if provided
            if push_name:
                st.push_name = push_name

            # Cancel existing tasks if needed
            if st.processing_task and not st.processing_task.done():
                st.processing_task.cancel()
            if st.debounce_task and not st.debounce_task.done():
                st.debounce_task.cancel()

            # Add to queue
            new_queue: list[str] = []
            if st.inflight_payload:
                new_queue.extend(st.inflight_payload)
                st.inflight_payload.clear()
            if st.queue:
                new_queue.extend(st.queue)
            new_queue.append(text)
            st.queue = new_queue

            logger.info(
                f"Queued image description for {jid}, queue size: {len(st.queue)}"
            )

            # Start debounce task
            st.debounce_task = asyncio.create_task(
                process_debounced_messages(state, jid)
            )

    except asyncio.CancelledError:
        logger.info(f"Image processing cancelled for {jid}")
        raise
    except Exception as e:
        logger.exception(f"Error processing image message for {jid}: {e}")
        await send_text(
            state,
            jid,
            "Desculpe, ocorreu um erro ao processar sua imagem.",
        )
    finally:
        # Clean up task reference and decrement counter
        async with state.lock:
            st = state.jid_state.get(jid)
            if st:
                if current_task in st.image_processing_tasks:
                    st.image_processing_tasks.remove(current_task)
                st.pending_image_count = max(0, st.pending_image_count - 1)


async def process_debounced_messages(state: AppState, jid: str):
    """Process messages after debounce delay."""
    logger.debug(
        f"Debouncing messages for {jid}, waiting {settings.debounce_delay_seconds}s"
    )
    await asyncio.sleep(settings.debounce_delay_seconds)

    async with state.lock:
        st = state.jid_state.get(jid)
        if not st:
            logger.debug(f"No state found for {jid}")
            return
        if st.pending_audio_count > 0:
            logger.debug(
                f"Still waiting for {st.pending_audio_count} audio transcriptions for {jid}, re-debouncing"
            )
            st.debounce_task = asyncio.create_task(
                process_debounced_messages(state, jid)
            )
            return
        if st.pending_image_count > 0:
            logger.debug(
                f"Still waiting for {st.pending_image_count} image descriptions for {jid}, re-debouncing"
            )
            st.debounce_task = asyncio.create_task(
                process_debounced_messages(state, jid)
            )
            return
        if not st.queue:
            logger.debug(f"Queue empty for {jid}")
            st.debounce_task = None
            return

        messages = st.queue[:]
        st.queue.clear()
        st.inflight_payload = messages
        st.debounce_task = None
        combined_text = "\n".join(messages).strip()
        push_name = st.push_name
        logger.info(
            f"Processing {len(messages)} debounced messages for {jid}: {combined_text[:100]}..."
        )
        if not combined_text:
            logger.warning(f"Combined text empty for {jid}")
            st.inflight_payload.clear()
            return
        st.processing_task = asyncio.create_task(
            process_and_respond_wrapper(state, jid, combined_text, push_name)
        )


async def process_and_respond_wrapper(
    state: AppState, jid: str, text: str, push_name: str | None = None
):
    """Wrap process_and_respond with cleanup on completion."""
    task = asyncio.current_task()
    try:
        await process_and_respond(state, jid, text, push_name)
    except asyncio.CancelledError:
        pass
    finally:
        async with state.lock:
            st = state.jid_state.get(jid)
            if st:
                st.inflight_payload.clear()
                if st.processing_task is task:
                    st.processing_task = None


async def await_task_completion(task: asyncio.Task | None) -> None:
    """Await task completion, if task exists."""
    if not task:
        return
    await task
