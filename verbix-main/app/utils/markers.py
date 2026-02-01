"""IMAGE_JSON and PDF_JSON marker parsing utilities."""

import json
import re
from pathlib import Path

from app.config import settings
from app.services.price_table import generate_price_table_image


def parse_image_markers(block: str) -> list[str]:
    """Parse IMAGE_JSON markers from text block."""
    return re.findall(
        r"<IMAGE_JSON>.*?</IMAGE_JSON>", block, flags=re.DOTALL | re.IGNORECASE
    )


def parse_pdf_markers(block: str) -> list[str]:
    """Parse PDF_JSON markers from text block."""
    return re.findall(
        r"<PDF_JSON>.*?</PDF_JSON>", block, flags=re.DOTALL | re.IGNORECASE
    )


def extract_image_payload(marker: str) -> dict | None:
    """Extract JSON payload from IMAGE_JSON marker."""
    try:
        start_tag, end_tag = "<IMAGE_JSON>", "</IMAGE_JSON>"
        content = marker[len(start_tag) : -len(end_tag)].strip()
        if content.startswith("{{") and content.endswith("}}"):
            content = content[1:-1]
        return json.loads(content)
    except Exception:
        return None


def extract_pdf_payload(marker: str) -> dict | None:
    """Extract JSON payload from PDF_JSON marker."""
    try:
        start_tag, end_tag = "<PDF_JSON>", "</PDF_JSON>"
        content = marker[len(start_tag) : -len(end_tag)].strip()
        if content.startswith("{{") and content.endswith("}}"):
            content = content[1:-1]
        return json.loads(content)
    except Exception:
        return None


def resolve_image_path_for_payload(payload: dict) -> tuple[Path | None, bool]:
    """Resolve payload to an image path.

    Returns:
        Tuple of (path, is_temp) where is_temp indicates if the file
        should be deleted after use.
    """
    category = str(payload.get("CAT", "")).strip().upper()
    option_raw = payload.get("OPT", "")
    base_dir = settings.base_dir

    if category == "IPHONE":
        option = str(option_raw).strip()
        if not option:
            return None, False
        base_img_dir = base_dir / "assets" / "images" / "iphones"
        opt_key = option.lower().replace(" ", "")
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            candidate = base_img_dir / f"{opt_key}{ext}"
            if candidate.is_file():
                return candidate, False  # iPhone images are permanent
        return None, False

    if category == "PRICE TABLE":
        # generate_price_table_image now returns a temp file Path
        temp_path = generate_price_table_image(option_raw)
        return (temp_path, True) if temp_path.is_file() else (None, False)

    return None, False
