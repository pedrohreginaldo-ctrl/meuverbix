"""Date and time utility functions.

This module contains helper functions for date/time formatting
and promotional period determination.
"""

from datetime import datetime

from app.config import MESES, PROMOS, TIMEZONE


def get_current_date_and_time() -> tuple[str, str, int, int]:
    """Get current date and time in the configured timezone."""
    now = datetime.now(TIMEZONE)
    current_date_str = (
        f"{now.day} de {MESES[now.month - 1]} de {now.year}"  # ex: 1 de outubro de 2025
    )
    current_time_str = now.strftime("%H:%M")  # ex: 14:07
    current_month = now.month
    current_day = now.day
    return current_date_str, current_time_str, current_month, current_day


def get_current_sale(current_month: int, current_day: int) -> str:
    """Get the current sale based on the date.

    Sales are divided by month, with different sales for the
    first and second half of each month.

    Args:
        current_month: int (The month to check (1–12))
        current_day: int (The day to check (1–31))

    Returns:
        sale: str (The name of the current sale.)

    Raises:
        KeyError: If the month is not in the PROMOS dictionary.
    """
    if current_month < 1 or current_month > 12:
        raise ValueError("Month must be between 1 and 12")

    promos = PROMOS.get(current_month)

    sale = promos[0] if current_day <= 15 else promos[1]

    return sale
