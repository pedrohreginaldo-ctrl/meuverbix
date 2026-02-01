#!/usr/bin/env python3
"""PIX payment utilities for Brazilian instant payment system.

This module provides functions to:
- Validate and normalize PIX keys (CPF, phone, email, EVP)
- Generate PIX EMV QR codes (copia e cola format)
- Create QR code images for payment
"""

import base64
import re
from decimal import Decimal, InvalidOperation
from io import BytesIO

import qrcode

from app.config import VALID_DDD9

# ============================================================================
# PIX KEY VALIDATION
# ============================================================================

_uuid_re = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.I
)
_email_re = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_digits_re = re.compile(r"\d+")


def _digits11_ascii(s: str) -> str | None:
    """Extract exactly 11 digits from string."""
    out = [ch for ch in s if "0" <= ch <= "9"]
    return "".join(out) if len(out) == 11 else None


def _is_valid_cpf_11digits(d: str) -> bool:
    """Validate CPF checksum (11 digits)."""
    if d == d[0] * 11:
        return False
    nums = [ord(c) - 48 for c in d]
    s = sum(nums[i] * (10 - i) for i in range(9))
    d1 = (s * 10 % 11) % 10
    if d1 != nums[9]:
        return False
    s = sum(nums[i] * (11 - i) for i in range(10))
    d2 = (s * 10 % 11) % 10
    return d2 == nums[10]


def classify_br_11_digit(number: str) -> str:
    """Classify 11-digit number as 'mobile' or 'cpf' or 'unknown'."""
    d = _digits11_ascii(number)
    if d is None:
        return "unknown"
    prefix3 = (ord(d[0]) - 48) * 100 + (ord(d[1]) - 48) * 10 + (ord(d[2]) - 48)
    if prefix3 in VALID_DDD9 and d[3] != "0":
        return "mobile"
    return "cpf" if _is_valid_cpf_11digits(d) else "unknown"


def normalize_phone_like(raw: str) -> str:
    """Normalize phone number to E.164 format."""
    if raw.startswith("+"):
        digits = re.sub(r"\D", "", raw)
        return f"+{digits}"
    digits = re.sub(r"\D", "", raw)
    if len(digits) in (10, 11):
        return f"+55{digits}"
    if digits.startswith("55") and len(digits) in (12, 13):
        return f"+{digits}"
    return raw


def guess_and_normalize_chave(chave: str) -> str:
    """Auto-detect and normalize PIX key type."""
    c = chave.strip()
    if _uuid_re.match(c):
        return c
    if _email_re.match(c):
        return c
    only_digits = _digits_re.fullmatch(c)
    if c.startswith("+") or only_digits:
        if only_digits:
            if len(c) == 10:
                return normalize_phone_like(c)
            elif len(c) == 11:
                classification = classify_br_11_digit(c)
                if classification in ("mobile", "unknown"):
                    return normalize_phone_like(c)
                else:
                    return c
        if c.startswith("+"):
            return normalize_phone_like(c)
        if len(c) == 14:
            return c
    return c


# ============================================================================
# PIX EMV CODE GENERATION
# ============================================================================


def tlv(_id: str, value: str) -> str:
    """TLV encoding for PIX EMV format."""
    return f"{_id}{len(value):02d}{value}"


def crc16_ccitt_false(data: str) -> str:
    """Calculate CRC16-CCITT-FALSE checksum."""
    crc = 0xFFFF
    poly = 0x1021
    for ch in data.encode("ascii"):
        crc ^= ch << 8
        for _ in range(8):
            crc = (
                ((crc << 1) & 0xFFFF) ^ poly
                if (crc & 0x8000)
                else ((crc << 1) & 0xFFFF)
            )
    return f"{crc:04X}"


def format_valor(valor_str: str) -> str:
    """Format and validate monetary value."""
    try:
        v = Decimal(valor_str).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Invalid value format: {valor_str}")
    if v <= 0:
        raise ValueError(f"Value must be > 0, got: {valor_str}")
    return f"{v:.2f}"


def build_pix_copiaecola(
    valor: str, chave: str, nome: str = "MERCHANT", cidade: str = "CIDADE"
) -> str:
    """Build PIX 'copia e cola' (copy-paste) payment code.

    Args:
        valor: Amount in format "123.45"
        chave: PIX key (phone, email, CPF/CNPJ, or EVP)
        nome: Merchant name (max 25 chars)
        cidade: City name (max 15 chars)

    Returns:
        Complete PIX EMV QR code string
    """
    chave_norm = guess_and_normalize_chave(chave)

    mai = tlv("00", "br.gov.bcb.pix") + tlv("01", chave_norm)
    f26 = tlv("26", mai)

    campos = [
        tlv("00", "01"),
        f26,
        tlv("52", "0000"),
        tlv("53", "986"),
        tlv("54", format_valor(valor)),
        tlv("58", "BR"),
        tlv("59", nome[:25] or "X"),
        tlv("60", cidade[:15] or "X"),
        tlv("62", tlv("05", "***")),
    ]
    payload = "".join(campos)
    crc = crc16_ccitt_false(payload + "6304")
    return payload + "6304" + crc


# ============================================================================
# QR CODE GENERATION
# ============================================================================


def generate_qr_code_base64(pix_code: str) -> str:
    """Generate QR code and return as base64-encoded data URI.

    Args:
        pix_code: PIX copia e cola string

    Returns:
        Base64-encoded PNG image as data URI
    """
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(pix_code)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)

    img_base64 = base64.b64encode(buffer.read()).decode("utf-8")
    return f"data:image/png;base64,{img_base64}"


# ============================================================================
# VALUE UTILITIES
# ============================================================================


def extract_numeric_value(valor_str: str) -> str:
    """Extract numeric value from Brazilian currency format.

    Example: 'R$ 2.290,00' -> '2290.00'
    """
    cleaned = valor_str.replace("R$", "").replace(" ", "").replace(".", "")
    cleaned = cleaned.replace(",", ".")
    return cleaned.strip()
