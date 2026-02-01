"""Price table generation with installment calculations."""

from __future__ import annotations

from contextlib import suppress
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, getcontext
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Dict

from playwright.sync_api import sync_playwright

from app.config import settings

# High precision for financial math
getcontext().prec = 60


def _parse_percent(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    if isinstance(x, (int, float)):
        return Decimal(str(x))
    s = str(x).strip().replace("%", "")
    s = s.replace(",", ".")
    return Decimal(s)


def _factor_from_rate(rate_percent: Decimal) -> Decimal:
    r = Decimal(rate_percent) / Decimal(100)
    if r >= 1:
        raise ValueError("Rate must be < 100%.")
    return Decimal(1) / (Decimal(1) - r)


def _factor_financial(rate_percent: Decimal) -> Decimal:
    f = _factor_from_rate(rate_percent)
    q = Decimal("1").scaleb(-settings.price_table.round_dp)
    return f.quantize(q, rounding=ROUND_HALF_UP)


def _parse_money(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    if isinstance(x, (int, float)):
        return Decimal(str(x))
    s = str(x).strip().replace("R$", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    return Decimal(s)


def _format_brl(amount: Decimal) -> str:
    y = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    s = f"{y:,.2f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def _load_template() -> str:
    template_path = settings.price_table_template_path
    if not template_path.exists():
        raise FileNotFoundError(f"Missing price table template: {template_path}")
    return template_path.read_text(encoding="utf-8")


def _build_table_rows(payments: Dict[int, Dict[str, Decimal]]) -> str:
    row_lines = []
    for n in sorted(payments):
        parcela = _format_brl(payments[n]["parcela"])
        total = _format_brl(payments[n]["total"])
        row_lines.append(
            f'          <tr><td>{n}</td><td class="num">R$ {parcela}</td><td class="num">R$ {total}</td></tr>'
        )
    return "\n".join(row_lines)


def _render_table_html(
    payments: Dict[int, Dict[str, Decimal]],
    value: Decimal,
    *,
    channel_badge: str | None = None,
) -> str:
    if channel_badge is None:
        channel_badge = settings.price_table.default_channel_badge
    template = _load_template()
    now = datetime.now()
    replacements = {
        "{{SALE_AMOUNT}}": f"R$ {_format_brl(value)}",
        "{{TIMESTAMP_ISO}}": now.isoformat(),
        "{{TIMESTAMP_LABEL}}": now.strftime("%d/%m/%Y %H:%M"),
        "{{CHANNEL_BADGE}}": channel_badge,
        "{{TABLE_ROWS}}": _build_table_rows(payments),
    }

    for placeholder, content in replacements.items():
        template = template.replace(placeholder, content)

    return template


def _html_to_png(
    html_path: Path,
    output_path: Path,
    *,
    viewport_width: int | None = None,
    device_scale_factor: float | None = None,
) -> None:
    if viewport_width is None:
        viewport_width = settings.price_table.viewport_width
    if device_scale_factor is None:
        device_scale_factor = settings.price_table.device_scale_factor
    file_url = html_path.resolve().as_uri()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": viewport_width, "height": 10},
            device_scale_factor=device_scale_factor,
        )
        page = context.new_page()
        page.goto(file_url, wait_until="load")
        page.wait_for_load_state("networkidle")
        page.screenshot(path=str(output_path), type="png", full_page=True)
        context.close()
        browser.close()


def calculate_payments(valor, rates: Dict[int, str]) -> Dict[int, Dict[str, Decimal]]:
    """Calculate installment payments for each rate tier."""
    base = _parse_money(valor)
    results: Dict[int, Dict[str, Decimal]] = {}
    for n in sorted(rates):
        taxa = _parse_percent(rates[n])
        fator = _factor_financial(taxa)
        total = (base * fator).quantize(Decimal("0.01"), ROUND_HALF_UP)
        parcela = (total / Decimal(n)).quantize(Decimal("0.01"), ROUND_HALF_UP)
        results[n] = {"parcela": parcela, "total": total}
    return results


def generate_price_table_image(value) -> Path:
    """Generate a price table image as a temporary file.

    Returns the full Path to the generated PNG. The caller is responsible
    for deleting the file after use.
    """
    parsed_value = _parse_money(value)
    payments = calculate_payments(parsed_value, settings.price_table.machine_rates)

    # Create temp file that persists until explicitly deleted
    tmp_output = NamedTemporaryFile(
        mode="wb", suffix=".png", prefix="price_table_", delete=False
    )
    output_path = Path(tmp_output.name)
    tmp_output.close()

    html_content = _render_table_html(payments, parsed_value)

    with NamedTemporaryFile("w", encoding="utf-8", suffix=".html", delete=False) as tmp:
        tmp.write(html_content)
        tmp.flush()
        html_path = Path(tmp.name)

    try:
        _html_to_png(html_path, output_path)
    finally:
        with suppress(FileNotFoundError):
            html_path.unlink()

    return output_path


def generate_price_table_text(value) -> str:
    """Return the installment table as Markdown text instead of an image.

    Args:
        value: Monetary amount accepted in the same formats as ``generate_price_table_image``.

    Returns:
        A Markdown formatted string containing the title, generation timestamp and
        a table mirroring the layout produced for the PNG image.
    """
    parsed_value = _parse_money(value)
    payments = calculate_payments(parsed_value, settings.price_table.machine_rates)

    timestamp_display = datetime.now().strftime("%d/%m/%Y %H:%M")
    title = f"**Tabela de Parcelamento – Valor R$ {_format_brl(parsed_value)}**"
    subtitle = f"Gerado em {timestamp_display}"

    header = "| Nº de parcelas | Valor da parcela | Total (cliente paga) |"
    separator = "| --- | --- | --- |"

    rows = []
    for installment in sorted(payments.keys()):
        parcela = payments[installment]["parcela"]
        total = payments[installment]["total"]
        rows.append(
            f"| {installment} | R$ {_format_brl(parcela)} | R$ {_format_brl(total)} |"
        )

    lines = [title, subtitle, "", header, separator, *rows]
    return "\n".join(lines)
