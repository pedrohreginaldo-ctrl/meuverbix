"""Tests for datetime utilities module."""

import pytest
from freezegun import freeze_time

from app.utils.datetime import get_current_date_and_time, get_current_sale


class TestGetCurrentDateAndTime:
    """Tests for get_current_date_and_time function."""

    @freeze_time("2025-01-15 14:30:00", tz_offset=-4)
    def test_format_basic(self):
        """Verify date string format matches expected Portuguese format."""
        date_str, time_str, month, day = get_current_date_and_time()

        # Check date format (day de month de year)
        assert "janeiro" in date_str
        assert "2025" in date_str
        assert day == 15
        assert month == 1

    @freeze_time("2025-10-25 09:07:00", tz_offset=-4)
    def test_october_date(self):
        """Verify October date formatting."""
        date_str, time_str, month, day = get_current_date_and_time()

        assert "outubro" in date_str
        assert "2025" in date_str
        assert month == 10
        assert day == 25

    @freeze_time("2025-12-31 23:59:00", tz_offset=-4)
    def test_december_date(self):
        """Verify December date formatting."""
        date_str, time_str, month, day = get_current_date_and_time()

        assert "dezembro" in date_str
        assert month == 12
        assert day == 31


class TestGetCurrentSale:
    """Tests for get_current_sale function."""

    def test_first_half_january(self):
        """Days 1-15 should return first promo for January."""
        sale = get_current_sale(1, 1)
        assert sale == "Ano novo pede celular novo"

        sale = get_current_sale(1, 15)
        assert sale == "Ano novo pede celular novo"

    def test_second_half_january(self):
        """Days 16-31 should return second promo for January."""
        sale = get_current_sale(1, 16)
        assert sale == "Queima de estoque"

        sale = get_current_sale(1, 31)
        assert sale == "Queima de estoque"

    def test_first_half_february(self):
        """Days 1-15 should return first promo for February."""
        sale = get_current_sale(2, 10)
        assert sale == "AppleFolia"

    def test_second_half_february(self):
        """Days 16-28 should return second promo for February."""
        sale = get_current_sale(2, 20)
        assert sale == "Semana Maluca"

    def test_first_half_november(self):
        """First half of November - Black Friday month."""
        sale = get_current_sale(11, 10)
        assert sale == "Black Friday"

    def test_second_half_november(self):
        """Second half of November - Ressaca Black Friday."""
        sale = get_current_sale(11, 25)
        assert sale == "Ressaca Black Friday"

    def test_first_half_december(self):
        """First half of December - Ultima chamada Black Friday."""
        sale = get_current_sale(12, 5)
        assert sale == "Última chamada Black Friday"

    def test_second_half_december(self):
        """Second half of December - Ofertas de Natal."""
        sale = get_current_sale(12, 25)
        assert sale == "Ofertas de Natal"

    def test_boundary_day_15(self):
        """Day 15 should be first half (inclusive)."""
        sale = get_current_sale(6, 15)
        assert sale == "Oferta dos namorados"

    def test_boundary_day_16(self):
        """Day 16 should be second half."""
        sale = get_current_sale(6, 16)
        assert sale == "Arraiá de ofertas"

    def test_all_months_valid(self):
        """All 12 months should return valid promos."""
        for month in range(1, 13):
            # First half
            sale1 = get_current_sale(month, 1)
            assert isinstance(sale1, str)
            assert len(sale1) > 0

            # Second half
            sale2 = get_current_sale(month, 20)
            assert isinstance(sale2, str)
            assert len(sale2) > 0

    def test_invalid_month_zero(self):
        """Month 0 should raise ValueError."""
        with pytest.raises(ValueError, match="Month must be between 1 and 12"):
            get_current_sale(0, 15)

    def test_invalid_month_negative(self):
        """Negative month should raise ValueError."""
        with pytest.raises(ValueError, match="Month must be between 1 and 12"):
            get_current_sale(-1, 15)

    def test_invalid_month_13(self):
        """Month 13 should raise ValueError."""
        with pytest.raises(ValueError, match="Month must be between 1 and 12"):
            get_current_sale(13, 15)

    def test_invalid_month_100(self):
        """Month 100 should raise ValueError."""
        with pytest.raises(ValueError, match="Month must be between 1 and 12"):
            get_current_sale(100, 15)
