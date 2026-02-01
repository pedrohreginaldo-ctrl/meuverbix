"""Tests for price_table module."""

from decimal import Decimal

import pytest

from app.services.price_table import (
    _factor_from_rate,
    _format_brl,
    _parse_money,
    _parse_percent,
    calculate_payments,
    generate_price_table_text,
)


class TestParsePercent:
    """Tests for _parse_percent function."""

    def test_parse_decimal_passthrough(self):
        """Decimal should pass through unchanged."""
        result = _parse_percent(Decimal("4.5"))
        assert result == Decimal("4.5")

    def test_parse_int(self):
        """Integer should convert to Decimal."""
        result = _parse_percent(5)
        assert result == Decimal("5")

    def test_parse_float(self):
        """Float should convert to Decimal."""
        result = _parse_percent(4.5)
        assert result == Decimal("4.5")

    def test_parse_string_with_percent_sign(self):
        """String '4,5%' should parse correctly."""
        result = _parse_percent("4,5%")
        assert result == Decimal("4.5")

    def test_parse_string_without_percent_sign(self):
        """String '4,5' should parse correctly."""
        result = _parse_percent("4,5")
        assert result == Decimal("4.5")

    def test_parse_string_with_dot_decimal(self):
        """String '4.5' should parse correctly."""
        result = _parse_percent("4.5")
        assert result == Decimal("4.5")

    def test_parse_string_with_spaces(self):
        """String with leading/trailing spaces should parse correctly."""
        result = _parse_percent("  5,5%  ")
        assert result == Decimal("5.5")

    def test_parse_zero(self):
        """Zero should parse correctly."""
        result = _parse_percent(0)
        assert result == Decimal("0")

    def test_parse_whole_number_string(self):
        """String '12' should parse correctly."""
        result = _parse_percent("12")
        assert result == Decimal("12")


class TestFactorFromRate:
    """Tests for _factor_from_rate function."""

    def test_factor_zero_rate(self):
        """Zero rate should return factor of 1."""
        factor = _factor_from_rate(Decimal("0"))
        assert factor == Decimal("1")

    def test_factor_4_5_percent(self):
        """4.5% rate should return ~1.0471..."""
        factor = _factor_from_rate(Decimal("4.5"))
        # 1 / (1 - 0.045) = 1 / 0.955 = ~1.047120
        expected = Decimal("1") / Decimal("0.955")
        assert abs(factor - expected) < Decimal("0.0001")

    def test_factor_10_percent(self):
        """10% rate should return ~1.1111..."""
        factor = _factor_from_rate(Decimal("10"))
        # 1 / (1 - 0.10) = 1 / 0.90 = ~1.1111
        expected = Decimal("1") / Decimal("0.90")
        assert abs(factor - expected) < Decimal("0.0001")

    def test_factor_50_percent(self):
        """50% rate should return 2."""
        factor = _factor_from_rate(Decimal("50"))
        # 1 / (1 - 0.50) = 1 / 0.50 = 2
        assert factor == Decimal("2")

    def test_rate_equals_100_raises(self):
        """Rate of 100% should raise ValueError."""
        with pytest.raises(ValueError, match="Rate must be < 100%"):
            _factor_from_rate(Decimal("100"))

    def test_rate_over_100_raises(self):
        """Rate over 100% should raise ValueError."""
        with pytest.raises(ValueError, match="Rate must be < 100%"):
            _factor_from_rate(Decimal("150"))


class TestParseMoney:
    """Tests for _parse_money function."""

    def test_parse_decimal_passthrough(self):
        """Decimal should pass through unchanged."""
        result = _parse_money(Decimal("1234.56"))
        assert result == Decimal("1234.56")

    def test_parse_int(self):
        """Integer should convert to Decimal."""
        result = _parse_money(1000)
        assert result == Decimal("1000")

    def test_parse_float(self):
        """Float should convert to Decimal."""
        result = _parse_money(1234.56)
        assert result == Decimal("1234.56")

    def test_parse_brl_format_with_thousands(self):
        """Brazilian format 'R$ 1.234,56' should parse correctly."""
        result = _parse_money("R$ 1.234,56")
        assert result == Decimal("1234.56")

    def test_parse_brl_format_without_currency(self):
        """Brazilian format '1.234,56' should parse correctly."""
        result = _parse_money("1.234,56")
        assert result == Decimal("1234.56")

    def test_parse_brl_simple_comma(self):
        """Simple comma format '1234,56' should parse correctly."""
        result = _parse_money("1234,56")
        assert result == Decimal("1234.56")

    def test_parse_plain_number(self):
        """Plain number '1234' should parse correctly."""
        result = _parse_money("1234")
        assert result == Decimal("1234")

    def test_parse_with_spaces(self):
        """String with spaces should parse correctly."""
        result = _parse_money("  R$ 2.500,00  ")
        assert result == Decimal("2500.00")

    def test_parse_large_number(self):
        """Large numbers should parse correctly."""
        result = _parse_money("R$ 12.999,00")
        assert result == Decimal("12999.00")


class TestFormatBrl:
    """Tests for _format_brl function."""

    def test_format_simple(self):
        """Simple amount should format correctly."""
        result = _format_brl(Decimal("1234.56"))
        assert result == "1.234,56"

    def test_format_round_number(self):
        """Round number should have two decimals."""
        result = _format_brl(Decimal("1000"))
        assert result == "1.000,00"

    def test_format_small_number(self):
        """Small number under 1000 should format correctly."""
        result = _format_brl(Decimal("123.45"))
        assert result == "123,45"

    def test_format_large_number(self):
        """Large number should format with thousand separators."""
        result = _format_brl(Decimal("12999.00"))
        assert result == "12.999,00"

    def test_format_very_large_number(self):
        """Very large number should format correctly."""
        result = _format_brl(Decimal("1234567.89"))
        assert result == "1.234.567,89"

    def test_format_rounding(self):
        """Amounts with more than 2 decimals should round."""
        result = _format_brl(Decimal("100.555"))
        assert result == "100,56"

        result = _format_brl(Decimal("100.554"))
        assert result == "100,55"


class TestCalculatePayments:
    """Tests for calculate_payments function."""

    def test_single_installment(self):
        """Single installment calculation."""
        rates = {1: "4,5"}
        result = calculate_payments(1000, rates)

        assert 1 in result
        assert "parcela" in result[1]
        assert "total" in result[1]
        # With 4.5% rate, total should be ~1047.12
        assert result[1]["total"] > Decimal("1000")
        # For 1 installment, parcela == total
        assert result[1]["parcela"] == result[1]["total"]

    def test_multiple_installments(self):
        """Multiple installment calculation."""
        rates = {1: "4,5", 6: "8", 12: "12"}
        result = calculate_payments(3000, rates)

        assert 1 in result
        assert 6 in result
        assert 12 in result

        # Higher rate installments should have higher total
        assert result[12]["total"] > result[6]["total"] > result[1]["total"]

    def test_installment_division(self):
        """Parcela should equal total / n installments."""
        rates = {6: "8"}
        result = calculate_payments(1000, rates)

        total = result[6]["total"]
        parcela = result[6]["parcela"]
        # parcela * 6 should approximately equal total (within rounding)
        assert abs(parcela * 6 - total) < Decimal("0.10")

    def test_brl_string_input(self):
        """Brazilian currency string input should work."""
        rates = {1: "4,5"}
        result = calculate_payments("R$ 1.000,00", rates)

        assert 1 in result
        assert result[1]["total"] > Decimal("1000")


class TestGeneratePriceTableText:
    """Tests for generate_price_table_text function."""

    def test_returns_string(self):
        """Should return a string."""
        result = generate_price_table_text(1000)
        assert isinstance(result, str)

    def test_contains_title(self):
        """Should contain title with value."""
        result = generate_price_table_text(1000)
        assert "Tabela de Parcelamento" in result
        assert "1.000,00" in result

    def test_contains_header(self):
        """Should contain table header."""
        result = generate_price_table_text(2000)
        assert "Nº de parcelas" in result or "parcelas" in result.lower()
        assert "parcela" in result.lower()

    def test_contains_timestamp(self):
        """Should contain generation timestamp."""
        result = generate_price_table_text(1500)
        assert "Gerado em" in result

    def test_contains_table_rows(self):
        """Should contain table rows with pipe separators."""
        result = generate_price_table_text(3000)
        # Markdown table format uses pipes
        assert "|" in result

    def test_brl_input_format(self):
        """Should accept Brazilian currency format."""
        result = generate_price_table_text("R$ 2.500,00")
        assert "2.500,00" in result
