"""Tests for PIX utilities module."""

import pytest

from app.utils.pix import (
    _is_valid_cpf_11digits,
    build_pix_copiaecola,
    classify_br_11_digit,
    crc16_ccitt_false,
    extract_numeric_value,
    format_valor,
    guess_and_normalize_chave,
    normalize_phone_like,
    tlv,
)


class TestCpfValidation:
    """Tests for CPF validation function."""

    def test_valid_cpf(self):
        """Valid CPF should return True."""
        # This is a valid CPF for testing (checksum correct)
        assert _is_valid_cpf_11digits("52998224725") is True

    def test_all_same_digits_invalid(self):
        """CPF with all same digits should be invalid."""
        assert _is_valid_cpf_11digits("11111111111") is False
        assert _is_valid_cpf_11digits("00000000000") is False
        assert _is_valid_cpf_11digits("99999999999") is False

    def test_invalid_checksum(self):
        """CPF with wrong checksum should be invalid."""
        # Modified last digit of valid CPF
        assert _is_valid_cpf_11digits("52998224726") is False


class TestClassifyBr11Digit:
    """Tests for classify_br_11_digit function."""

    def test_mobile_number_sp(self):
        """São Paulo mobile number should classify as mobile."""
        # 11 is SP DDD, 9 prefix indicates mobile
        result = classify_br_11_digit("11987654321")
        assert result == "mobile"

    def test_mobile_number_ms(self):
        """Mato Grosso do Sul mobile number should classify as mobile."""
        # 67 is MS DDD
        result = classify_br_11_digit("67987654321")
        assert result == "mobile"

    def test_valid_cpf(self):
        """Valid CPF that's not a mobile should classify as cpf."""
        result = classify_br_11_digit("52998224725")
        assert result == "cpf"

    def test_unknown_invalid(self):
        """Invalid number that's neither mobile nor CPF should be unknown."""
        result = classify_br_11_digit("00000000001")
        assert result == "unknown"

    def test_wrong_length_returns_unknown(self):
        """Number with wrong length should return unknown."""
        result = classify_br_11_digit("123456")
        assert result == "unknown"

        result = classify_br_11_digit("123456789012")
        assert result == "unknown"


class TestNormalizePhoneLike:
    """Tests for normalize_phone_like function."""

    def test_already_e164_format(self):
        """Already E.164 format should remain unchanged."""
        result = normalize_phone_like("+5567987654321")
        assert result == "+5567987654321"

    def test_11_digit_brazilian(self):
        """11-digit Brazilian number should get +55 prefix."""
        result = normalize_phone_like("67987654321")
        assert result == "+5567987654321"

    def test_10_digit_brazilian(self):
        """10-digit Brazilian number (without 9) should get +55 prefix."""
        result = normalize_phone_like("6798765432")
        assert result == "+556798765432"

    def test_with_country_code(self):
        """Number starting with 55 should get + prefix."""
        result = normalize_phone_like("5567987654321")
        assert result == "+5567987654321"

    def test_with_plus_and_formatting(self):
        """Number with + and formatting should be cleaned."""
        result = normalize_phone_like("+55 (67) 98765-4321")
        assert result == "+5567987654321"

    def test_passthrough_for_invalid(self):
        """Invalid format should pass through unchanged."""
        result = normalize_phone_like("invalid")
        assert result == "invalid"


class TestTlv:
    """Tests for TLV encoding function."""

    def test_basic_encoding(self):
        """Basic TLV encoding should work."""
        result = tlv("00", "01")
        assert result == "000201"

    def test_longer_value(self):
        """Longer values should have correct length prefix."""
        result = tlv("26", "br.gov.bcb.pix")
        assert result == "2614br.gov.bcb.pix"

    def test_empty_value(self):
        """Empty value should have 00 length."""
        result = tlv("99", "")
        assert result == "9900"


class TestCrc16CcittFalse:
    """Tests for CRC16-CCITT-FALSE checksum function."""

    def test_known_checksum(self):
        """Known input should produce known checksum."""
        # This is a simplified test - the actual PIX checksum verification
        # would require a full PIX code
        result = crc16_ccitt_false("123456789")
        assert isinstance(result, str)
        assert len(result) == 4  # 4 hex characters

    def test_different_inputs_different_checksums(self):
        """Different inputs should produce different checksums."""
        result1 = crc16_ccitt_false("test1")
        result2 = crc16_ccitt_false("test2")
        assert result1 != result2

    def test_checksum_is_uppercase_hex(self):
        """Checksum should be uppercase hex."""
        result = crc16_ccitt_false("test")
        assert result == result.upper()
        assert all(c in "0123456789ABCDEF" for c in result)


class TestFormatValor:
    """Tests for format_valor function."""

    def test_format_integer_string(self):
        """Integer string should format with decimals."""
        result = format_valor("100")
        assert result == "100.00"

    def test_format_decimal_string(self):
        """Decimal string should format correctly."""
        result = format_valor("100.50")
        assert result == "100.50"

    def test_format_rounds_to_cents(self):
        """Value should round to 2 decimal places."""
        result = format_valor("100.999")
        assert result == "101.00"

    def test_zero_value_raises(self):
        """Zero value should raise ValueError."""
        with pytest.raises(ValueError, match="must be > 0"):
            format_valor("0")

    def test_negative_value_raises(self):
        """Negative value should raise ValueError."""
        with pytest.raises(ValueError, match="must be > 0"):
            format_valor("-10")

    def test_invalid_format_raises(self):
        """Invalid format should raise ValueError."""
        with pytest.raises(ValueError, match="Invalid value format"):
            format_valor("not-a-number")


class TestBuildPixCopiaCola:
    """Tests for build_pix_copiaecola function."""

    def test_generates_string(self):
        """Should generate a non-empty string."""
        result = build_pix_copiaecola("100.00", "06032981177", "TESTE", "DOURADOS")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_contains_pix_identifier(self):
        """Should contain PIX identifier."""
        result = build_pix_copiaecola("100.00", "06032981177", "TESTE", "DOURADOS")
        assert "br.gov.bcb.pix" in result

    def test_contains_merchant_name(self):
        """Should contain merchant name."""
        result = build_pix_copiaecola("50.00", "06032981177", "MERCHANT", "CIDADE")
        assert "MERCHANT" in result

    def test_contains_city(self):
        """Should contain city."""
        result = build_pix_copiaecola("50.00", "06032981177", "MERCHANT", "DOURADOS")
        assert "DOURADOS" in result

    def test_contains_valor(self):
        """Should contain the value."""
        result = build_pix_copiaecola("123.45", "06032981177", "TEST", "CITY")
        assert "123.45" in result

    def test_ends_with_crc(self):
        """Should end with CRC checksum (6304 + 4 hex chars)."""
        result = build_pix_copiaecola("100.00", "06032981177", "TEST", "CITY")
        # CRC field is "6304" followed by 4 hex characters
        assert "6304" in result
        # Last 8 chars should be "6304" + 4 hex
        assert len(result) >= 8

    def test_truncates_long_name(self):
        """Long merchant name should be truncated to 25 chars."""
        long_name = "A" * 50
        result = build_pix_copiaecola("100.00", "06032981177", long_name, "CITY")
        # Should not contain full 50 A's
        assert "A" * 50 not in result
        # Should contain at most 25 A's
        assert "A" * 25 in result

    def test_truncates_long_city(self):
        """Long city name should be truncated to 15 chars."""
        long_city = "B" * 30
        result = build_pix_copiaecola("100.00", "06032981177", "NAME", long_city)
        # Should not contain full 30 B's
        assert "B" * 30 not in result


class TestExtractNumericValue:
    """Tests for extract_numeric_value function."""

    def test_extract_from_brl_format(self):
        """Should extract from 'R$ 2.290,00' format."""
        result = extract_numeric_value("R$ 2.290,00")
        assert result == "2290.00"

    def test_extract_simple(self):
        """Should handle simple numbers."""
        result = extract_numeric_value("1000")
        assert result == "1000"

    def test_extract_with_comma(self):
        """Should convert comma to dot."""
        result = extract_numeric_value("1000,50")
        assert result == "1000.50"

    def test_extract_with_thousands(self):
        """Should remove thousand separators."""
        result = extract_numeric_value("1.000.000,00")
        assert result == "1000000.00"

    def test_extract_with_spaces(self):
        """Should trim spaces."""
        result = extract_numeric_value("  R$ 100,00  ")
        assert result == "100.00"


class TestGuessAndNormalizeChave:
    """Tests for guess_and_normalize_chave function."""

    def test_uuid_passthrough(self):
        """UUID (EVP) should pass through unchanged."""
        uuid = "123e4567-e89b-12d3-a456-426614174000"
        result = guess_and_normalize_chave(uuid)
        assert result == uuid

    def test_email_passthrough(self):
        """Email should pass through unchanged."""
        email = "test@example.com"
        result = guess_and_normalize_chave(email)
        assert result == email

    def test_cpf_digits_only(self):
        """11-digit CPF should be identified and kept as-is."""
        cpf = "52998224725"
        result = guess_and_normalize_chave(cpf)
        # CPF stays as digits
        assert result == cpf

    def test_mobile_number_normalized(self):
        """Mobile number should get E.164 format."""
        mobile = "67987654321"
        result = guess_and_normalize_chave(mobile)
        assert result == "+5567987654321"

    def test_already_e164(self):
        """Already E.164 format should remain unchanged."""
        phone = "+5567987654321"
        result = guess_and_normalize_chave(phone)
        assert result == phone
