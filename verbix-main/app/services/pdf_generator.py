#!/usr/bin/env python3
"""PDF generation module with template rendering support.

This module provides functions to generate PDFs from Jinja2 HTML templates
using Playwright for high-quality rendering.
"""

import tempfile
from pathlib import Path
from typing import Any, Dict

from jinja2 import Template
from playwright.sync_api import sync_playwright

from app.utils.pix import (
    build_pix_copiaecola,
    extract_numeric_value,
    generate_qr_code_base64,
)


def generate_pdf_from_template(
    template_path: str,
    output_path: str,
    data: Dict[str, Any],
    cleanup_temp: bool = True,
) -> None:
    """Generate PDF from Jinja2 HTML template.

    Args:
        template_path: Path to HTML template file
        output_path: Path for output PDF
        data: Dictionary of template variables
        cleanup_temp: Whether to delete temporary HTML file
    """
    # Load template
    with open(template_path, encoding="utf-8") as f:
        template_content = f.read()

    # Render template
    template = Template(template_content)
    rendered_html = template.render(**data)

    # Use tempfile for thread-safe temporary HTML file
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".html",
        encoding="utf-8",
        delete=False,
    ) as temp_file:
        temp_file.write(rendered_html)
        temp_html_path = Path(temp_file.name)

    try:
        # Generate PDF with Playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(f"file://{temp_html_path.absolute()}")
            page.pdf(path=str(output_path))
            browser.close()
    finally:
        # Clean up
        if cleanup_temp:
            temp_html_path.unlink(missing_ok=True)


def generate_reserva_pdf(
    data: Dict[str, Any],
    output_path: str = "output_reserva.pdf",
    template_path: str = "assets/templates/template_reserva.html",
    pix_config: Dict[str, str] | None = None,
) -> str:
    """Generate reservation PDF with PIX payment integration.

    Args:
        data: Complete reservation data dictionary
        output_path: Output PDF file path
        template_path: HTML template file path
        pix_config: Optional PIX configuration override
            {chave: str, nome: str, cidade: str}

    Returns:
        Path to generated PDF file
    """
    # Extract product value
    product_total_str = data.get("product", {}).get("total", "R$ 0,00")
    product_value = extract_numeric_value(product_total_str)

    # Get PIX configuration
    if pix_config is None:
        pix_config = {
            "chave": "06032981177",
            "nome": "APPLECELL_DOURADOS",
            "cidade": "DOURADOS",
        }

    # Generate PIX code
    pix_code = build_pix_copiaecola(
        product_value, pix_config["chave"], pix_config["nome"], pix_config["cidade"]
    )

    # Generate QR code
    qr_code_base64 = generate_qr_code_base64(pix_code)

    # Inject PIX data into template data
    if "payment" not in data:
        data["payment"] = {}
    data["payment"]["pix_key"] = pix_code
    data["payment"]["pix_qr_code_base64"] = qr_code_base64

    # Generate PDF
    generate_pdf_from_template(template_path, output_path, data)

    return output_path
