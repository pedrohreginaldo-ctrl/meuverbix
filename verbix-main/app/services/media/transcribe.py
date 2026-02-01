"""Whisper client for audio transcription."""

import asyncio
import base64
import logging
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict

import httpx
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes, hmac
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from openai import AsyncOpenAI

from app.config import settings

logger = logging.getLogger(__name__)

_openai_client: AsyncOpenAI | None = None
_http_client: httpx.AsyncClient | None = None


def get_openai_client() -> AsyncOpenAI:
    """Get OpenAI client."""
    global _openai_client
    if _openai_client is None:
        _openai_client = AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value())
    return _openai_client


def get_http_client() -> httpx.AsyncClient:
    """Get HTTP client with proper timeout configuration for media downloads."""
    global _http_client
    if _http_client is None:
        # Configure timeouts for downloading media from WhatsApp servers
        # These can be slow/unreliable, so use very generous timeouts
        # WhatsApp's CDN can be particularly slow to establish TCP connections
        timeout = httpx.Timeout(
            timeout=settings.transcribe_timeout.total,
            connect=settings.transcribe_timeout.connect,
            read=settings.transcribe_timeout.read,
            write=settings.transcribe_timeout.write,
        )
        _http_client = httpx.AsyncClient(timeout=timeout)
    return _http_client


async def transcribe(audio_data: Dict[str, Any]) -> str | None:
    """Transcribe WhatsApp audio message.

    Args:
        audio_data: Audio message data from webhook

    Returns:
        Transcribed text or None on failure
    """
    try:
        logger.info("Starting audio transcription")

        # Extract audio info
        audio_url = audio_data.get("url")
        media_key_b64 = audio_data.get("mediaKey")
        mimetype = audio_data.get("mimetype", "audio/ogg")

        logger.debug(f"Audio URL: {audio_url}")
        logger.debug(f"Mimetype: {mimetype}")
        logger.debug(f"Has media key: {media_key_b64 is not None}")

        if isinstance(media_key_b64, dict):
            logger.debug("Converting media key from dict format")
            # The mediaKey can come as a dict of bytes, convert it to a byte string
            media_key_bytes = bytes(
                [media_key_b64[str(i)] for i in range(len(media_key_b64))]
            )
            media_key_b64 = base64.b64encode(media_key_bytes).decode("utf-8")
        elif isinstance(media_key_b64, list):
            logger.debug("Converting media key from list format")
            # Older format that I handled before, just in case
            media_key_b64 = bytes(media_key_b64).decode("latin-1")

        if not audio_url:
            logger.error("No audio URL provided")
            return None

        # Download audio
        logger.info(f"Downloading audio from URL: {audio_url[:50]}...")
        encrypted_content = await _download_audio(audio_url)
        if not encrypted_content:
            logger.error("Failed to download audio")
            return None
        logger.info(f"Downloaded {len(encrypted_content)} bytes")

        # Decrypt if needed
        if media_key_b64:
            logger.info("Decrypting media")
            audio_content = _decrypt_media(encrypted_content, media_key_b64)
            if not audio_content:
                logger.error("Failed to decrypt media")
                return None
            logger.info(f"Decrypted to {len(audio_content)} bytes")
        else:
            logger.info("No encryption, using raw content")
            audio_content = encrypted_content

        # Convert/normalize to format supported by OpenAI (MP3)
        logger.info(f"Converting audio from {mimetype} to MP3")
        converted_audio = await _convert_audio(audio_content, mimetype)
        if not converted_audio:
            logger.error("Failed to convert audio to MP3")
            return None
        logger.info(f"Converted to MP3: {len(converted_audio)} bytes")

        # Transcribe with Whisper
        logger.info("Transcribing with Whisper")
        transcript = await _transcribe_with_whisper(converted_audio)
        if transcript:
            logger.info(f"Transcription successful: {len(transcript)} characters")
        else:
            logger.warning("Transcription returned empty result")
        return transcript

    except Exception as e:
        logger.exception(f"Error in transcribe: {e}")
        return None


async def _download_audio(url: str) -> bytes | None:
    """Download audio file from URL."""
    try:
        logger.debug(f"Requesting audio from: {url}")
        client = get_http_client()
        response = await client.get(url)
        response.raise_for_status()
        logger.debug(
            f"Download successful, status: {response.status_code}, size: {len(response.content)} bytes"
        )
        return response.content
    except Exception as e:
        logger.exception(f"Error downloading audio from {url}: {e}")
        return None


def _decrypt_media(encrypted_data: bytes, media_key_b64: str) -> bytes | None:
    """Decrypt WhatsApp media.

    Args:
        encrypted_data: Encrypted media bytes
        media_key_b64: Base64 encoded media key

    Returns:
        Decrypted bytes or None
    """
    try:
        logger.debug(f"Decrypting {len(encrypted_data)} bytes of encrypted data")

        # Decode media key
        media_key = base64.b64decode(media_key_b64)
        logger.debug(f"Media key decoded: {len(media_key)} bytes")

        # Derive keys using HKDF
        info = b"WhatsApp Audio Keys"
        crypto = settings.crypto
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=crypto.hkdf_output_length,
            salt=None,
            info=info,
            backend=default_backend(),
        )
        expanded_key = hkdf.derive(media_key)
        logger.debug("Keys derived using HKDF")

        # Extract keys
        iv = expanded_key[: crypto.aes_iv_length]
        cipher_key = expanded_key[
            crypto.aes_iv_length : crypto.aes_iv_length + crypto.aes_key_length
        ]
        mac_key = expanded_key[crypto.aes_iv_length + crypto.aes_key_length :]

        # Separate data and MAC
        file_data = encrypted_data[: -crypto.hmac_length]
        file_mac = encrypted_data[-crypto.hmac_length :]
        logger.debug(
            f"Separated file data ({len(file_data)} bytes) and MAC ({len(file_mac)} bytes)"
        )

        # Verify MAC
        h = hmac.HMAC(mac_key, hashes.SHA256(), backend=default_backend())
        h.update(iv)
        h.update(file_data)
        calculated_mac = h.finalize()[: crypto.hmac_length]
        if file_mac != calculated_mac:
            logger.error("MAC verification failed - media may be corrupted")
            return None
        logger.debug("MAC verification successful")

        # Decrypt
        cipher = Cipher(
            algorithms.AES(cipher_key), modes.CBC(iv), backend=default_backend()
        )
        decryptor = cipher.decryptor()
        decrypted = decryptor.update(file_data) + decryptor.finalize()
        logger.debug(f"Decryption complete: {len(decrypted)} bytes")

        # Remove PKCS#7 padding
        if len(decrypted) > 0:
            padding_length = decrypted[-1]
            if 0 < padding_length <= 16:
                decrypted = decrypted[:-padding_length]
                logger.debug(f"Removed {padding_length} bytes of PKCS#7 padding")

        logger.debug(f"Final decrypted size: {len(decrypted)} bytes")
        return decrypted

    except Exception as e:
        logger.exception(f"Error decrypting media: {e}")
        return None


async def _convert_audio(audio_content: bytes, mimetype: str) -> bytes | None:
    """Convert audio to MP3 format for OpenAI.

    Args:
        audio_content: Raw audio bytes
        mimetype: Original MIME type

    Returns:
        MP3 bytes or None
    """
    logger.debug(f"Converting audio: {len(audio_content)} bytes, mimetype: {mimetype}")

    # Quick path: if already MP3, avoid re-encoding
    if mimetype in {"audio/mpeg", "audio/mp3"}:
        logger.info("Audio is already MP3, skipping conversion")
        return audio_content

    # Ensure ffmpeg exists
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path is None:
        logger.error("ffmpeg not found in PATH - cannot convert audio")
        return None
    logger.debug(f"Found ffmpeg at: {ffmpeg_path}")

    # Map mimetypes to reasonable file suffixes (helps ffmpeg auto-detect)
    ext_map = {
        "audio/ogg": ".ogg",
        "audio/ogg; codecs=opus": ".ogg",
        "audio/opus": ".ogg",
        "application/ogg": ".ogg",
        "audio/mp4": ".m4a",
        "audio/aac": ".aac",
        "audio/wav": ".wav",
        "audio/x-wav": ".wav",
        "audio/flac": ".flac",
        "audio/webm": ".webm",
        "audio/mpeg": ".mp3",
        "audio/mp3": ".mp3",
    }
    suffix = ext_map.get(mimetype, ".ogg")
    logger.debug(f"Using file suffix: {suffix}")

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_in:
        tmp_in.write(audio_content)
        tmp_in_path = tmp_in.name
    logger.debug(f"Wrote input file: {tmp_in_path}")

    tmp_out_path = str(Path(tmp_in_path).with_suffix(".mp3"))
    logger.debug(f"Output file will be: {tmp_out_path}")

    try:
        # Use ffmpeg to normalize to MP3 (mono, 16 kHz is fine for ASR; but 48 kHz CBR also ok)
        # Here we keep it simple and let ffmpeg choose defaults, only forcing MP3 codec.
        # Add "-ac 1 -ar 16000" if you want explicit mono/16k.
        ffmpeg_cmd = [
            "ffmpeg",
            "-nostdin",
            "-y",  # overwrite
            "-i",
            tmp_in_path,
            "-vn",
            "-acodec",
            "libmp3lame",
            tmp_out_path,
        ]
        logger.info(f"Running ffmpeg command: {' '.join(ffmpeg_cmd)}")

        proc = await asyncio.create_subprocess_exec(
            *ffmpeg_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        ret = proc.returncode

        logger.debug(f"ffmpeg returned: {ret}")
        if stdout:
            logger.debug(f"ffmpeg stdout: {stdout.decode('utf-8', errors='replace')}")
        if stderr:
            logger.debug(f"ffmpeg stderr: {stderr.decode('utf-8', errors='replace')}")

        if ret != 0:
            logger.error(f"ffmpeg failed with return code {ret}")
            return None

        if not Path(tmp_out_path).exists():
            logger.error(f"ffmpeg succeeded but output file not found: {tmp_out_path}")
            return None

        output_size = Path(tmp_out_path).stat().st_size
        logger.info(f"ffmpeg conversion successful, output size: {output_size} bytes")

        with open(tmp_out_path, "rb") as f:
            return f.read()

    except Exception as e:
        logger.exception(f"Error converting audio with ffmpeg: {e}")
        return None
    finally:
        # Clean up temp files
        try:
            if "tmp_in_path" in locals() and Path(tmp_in_path).exists():
                Path(tmp_in_path).unlink()
                logger.debug(f"Cleaned up input file: {tmp_in_path}")
        finally:
            if "tmp_out_path" in locals() and Path(tmp_out_path).exists():
                Path(tmp_out_path).unlink()
                logger.debug(f"Cleaned up output file: {tmp_out_path}")


async def _transcribe_with_whisper(audio_bytes: bytes) -> str:
    """Transcribe audio using OpenAI Whisper.

    Args:
        audio_bytes: MP3 audio bytes

    Returns:
        Transcribed text
    """
    logger.debug(f"Preparing to transcribe {len(audio_bytes)} bytes with Whisper")

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=True) as tmp_file:
        tmp_file.write(audio_bytes)
        tmp_file.flush()  # ensure all data is written
        logger.debug(f"Wrote audio to temp file: {tmp_file.name}")

        try:
            client = get_openai_client()
            logger.info("Calling OpenAI Whisper API")

            with open(tmp_file.name, "rb") as audio_file:
                transcript = await client.audio.transcriptions.create(
                    model=settings.whisper.model,
                    file=audio_file,
                    response_format="text",
                )

            result = transcript.strip() if isinstance(transcript, str) else ""
            logger.info(f"Whisper API returned transcript: {len(result)} characters")
            if result:
                logger.debug(f"Transcript preview: {result[:100]}...")
            return result

        except Exception as e:
            logger.exception(f"Error calling Whisper API: {e}")
            return ""
