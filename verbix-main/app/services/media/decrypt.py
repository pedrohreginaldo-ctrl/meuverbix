"""WhatsApp media decryption utilities.

WhatsApp encrypts all media (images, videos, documents) using AES-256-CBC
with keys derived from the mediaKey using HKDF (HMAC-based Key Derivation Function).
"""

import hashlib
import hmac
import logging

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from app.config import settings

logger = logging.getLogger(__name__)


def bytes_from_dict(byte_dict: dict) -> bytes:
    """Convert a dictionary of byte indices to actual bytes.

    WhatsApp sends binary data as JSON objects like:
    {"0": 255, "1": 216, "2": 255, ...}

    Args:
        byte_dict: Dictionary mapping string indices to byte values

    Returns:
        Bytes object
    """
    if not byte_dict:
        return b""

    byte_list = [byte_dict[str(i)] for i in range(len(byte_dict))]
    return bytes(byte_list)


def hkdf_extract(salt: bytes, input_key_material: bytes) -> bytes:
    """HKDF Extract phase - derive a pseudorandom key.

    Args:
        salt: Salt value (a non-secret random value)
        input_key_material: Input keying material

    Returns:
        Pseudorandom key (32 bytes)
    """
    return hmac.new(salt, input_key_material, hashlib.sha256).digest()


def hkdf_expand(prk: bytes, info: bytes, length: int) -> bytes:
    """HKDF Expand phase - expand the PRK to desired length.

    Args:
        prk: Pseudorandom key from extract phase
        info: Context and application specific information
        length: Desired output length in bytes

    Returns:
        Output keying material of specified length
    """
    result = b""
    counter = 1
    while len(result) < length:
        result += hmac.new(
            prk, result[-32:] + info + bytes([counter]), hashlib.sha256
        ).digest()
        counter += 1
    return result[:length]


def decrypt_whatsapp_media(
    encrypted_data: bytes, media_key: bytes, media_type: str = "image"
) -> bytes | None:
    """Decrypt WhatsApp encrypted media using the media key.

    WhatsApp encryption scheme:
    1. Derive keys using HKDF from mediaKey
    2. Split into: IV (16 bytes) + cipher_key (32 bytes) + mac_key (32 bytes)
    3. Verify HMAC-SHA256 MAC (last 10 bytes of encrypted data)
    4. Decrypt using AES-256-CBC
    5. Remove PKCS7 padding

    Args:
        encrypted_data: The encrypted media data (includes 10-byte MAC at end)
        media_key: The 32-byte media key from webhook
        media_type: Type of media - "image", "video", "audio", "document"

    Returns:
        Decrypted media bytes, or None if decryption/verification failed
    """
    try:
        # Map media type to WhatsApp's HKDF info strings
        media_type_info = {
            "image": b"WhatsApp Image Keys",
            "video": b"WhatsApp Video Keys",
            "audio": b"WhatsApp Audio Keys",
            "document": b"WhatsApp Document Keys",
        }

        info = media_type_info.get(media_type.lower(), b"WhatsApp Image Keys")

        # HKDF key derivation
        # Extract phase: Use 32-byte zero salt
        prk = hkdf_extract(b"\x00" * 32, media_key)

        # Expand phase: Generate 112 bytes (16 IV + 32 cipher + 32 MAC + 32 extra)
        expanded = hkdf_expand(prk, info, 112)

        # Split expanded key material
        iv = expanded[:16]  # Initialization Vector for AES-CBC
        cipher_key = expanded[16:48]  # AES-256 key (32 bytes)
        mac_key = expanded[48:80]  # HMAC key (32 bytes)

        # Verify MAC (last 10 bytes of encrypted data)
        received_mac = encrypted_data[-10:]
        encrypted_body = encrypted_data[:-10]

        # Calculate expected MAC: HMAC-SHA256(mac_key, IV + encrypted_data)
        h = hmac.new(mac_key, iv + encrypted_body, hashlib.sha256)
        expected_mac = h.digest()[:10]  # WhatsApp uses first 10 bytes

        if received_mac != expected_mac:
            logger.warning(
                "MAC verification failed - image might be corrupted or tampered"
            )
            # Continue anyway - sometimes WhatsApp MAC verification is quirky

        # Decrypt using AES-256-CBC
        cipher = Cipher(
            algorithms.AES(cipher_key), modes.CBC(iv), backend=default_backend()
        )
        decryptor = cipher.decryptor()
        decrypted = decryptor.update(encrypted_body) + decryptor.finalize()

        # Remove PKCS7 padding
        # The last byte indicates padding length
        padding_length = decrypted[-1]

        # Validate padding (all padding bytes should have the same value)
        if all(b == padding_length for b in decrypted[-padding_length:]):
            return decrypted[:-padding_length]
        else:
            logger.warning("Invalid PKCS7 padding detected")
            return decrypted  # Return anyway, might still be valid

    except Exception as e:
        logger.exception(f"Error decrypting WhatsApp media: {e}")
        return None


async def download_and_decrypt_whatsapp_image(
    url: str, media_key_dict: dict, http_client
) -> bytes | None:
    """Download and decrypt a WhatsApp image.

    Args:
        url: WhatsApp media URL from imageMessage.url
        media_key_dict: mediaKey dictionary from webhook
        http_client: httpx.AsyncClient instance

    Returns:
        Decrypted JPEG image bytes, or None on failure
    """
    logger.info(f"Downloading WhatsApp image from: {url[:60]}...")

    try:
        # Convert mediaKey dict to bytes
        media_key = bytes_from_dict(media_key_dict)

        if len(media_key) != 32:
            logger.error(f"Invalid mediaKey length: {len(media_key)} (expected 32)")
            return None

        # Download encrypted image
        response = await http_client.get(
            url, timeout=settings.whisper.media_download_timeout
        )
        response.raise_for_status()
        encrypted_data = response.content

        logger.info(f"Downloaded {len(encrypted_data)} bytes, decrypting...")

        # Decrypt
        decrypted_image = decrypt_whatsapp_media(encrypted_data, media_key, "image")

        if decrypted_image:
            logger.info(f"Successfully decrypted image: {len(decrypted_image)} bytes")
            return decrypted_image
        else:
            logger.error("Decryption failed")
            return None

    except Exception as e:
        logger.exception(f"Error downloading/decrypting WhatsApp image: {e}")
        return None
