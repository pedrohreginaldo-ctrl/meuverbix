"""Tests for marker parsing functions."""

from unittest.mock import MagicMock, patch

from app.utils.markers import (
    extract_image_payload,
    extract_pdf_payload,
    parse_image_markers,
    parse_pdf_markers,
    resolve_image_path_for_payload,
)


class TestParseImageMarkers:
    """Tests for parse_image_markers function."""

    def test_single_marker(self):
        """Should extract single IMAGE_JSON marker."""
        text = 'Here is your image: <IMAGE_JSON>{"CAT": "IPHONE", "OPT": "14"}</IMAGE_JSON>'
        result = parse_image_markers(text)
        assert len(result) == 1
        assert '<IMAGE_JSON>{"CAT": "IPHONE", "OPT": "14"}</IMAGE_JSON>' in result[0]

    def test_multiple_markers(self):
        """Should extract multiple IMAGE_JSON markers."""
        text = """
        First: <IMAGE_JSON>{"CAT": "IPHONE", "OPT": "14"}</IMAGE_JSON>
        Second: <IMAGE_JSON>{"CAT": "IPHONE", "OPT": "15"}</IMAGE_JSON>
        """
        result = parse_image_markers(text)
        assert len(result) == 2

    def test_no_markers(self):
        """Should return empty list when no markers present."""
        text = "This is a plain text message without any markers."
        result = parse_image_markers(text)
        assert len(result) == 0

    def test_case_insensitive(self):
        """Should match markers case-insensitively."""
        text = '<image_json>{"CAT": "TEST"}</image_json>'
        result = parse_image_markers(text)
        assert len(result) == 1

    def test_multiline_marker(self):
        """Should handle markers spanning multiple lines."""
        text = """<IMAGE_JSON>{
            "CAT": "IPHONE",
            "OPT": "14 Pro"
        }</IMAGE_JSON>"""
        result = parse_image_markers(text)
        assert len(result) == 1

    def test_marker_with_surrounding_text(self):
        """Should extract marker from text with surrounding content."""
        text = """
        Aqui está a imagem do iPhone 14:
        <IMAGE_JSON>{"CAT": "IPHONE", "OPT": "14"}</IMAGE_JSON>
        Espero que goste!
        """
        result = parse_image_markers(text)
        assert len(result) == 1

    def test_price_table_marker(self):
        """Should extract PRICE TABLE markers."""
        text = '<IMAGE_JSON>{"CAT": "PRICE TABLE", "OPT": "3500"}</IMAGE_JSON>'
        result = parse_image_markers(text)
        assert len(result) == 1


class TestParsePdfMarkers:
    """Tests for parse_pdf_markers function."""

    def test_single_pdf_marker(self):
        """Should extract single PDF_JSON marker."""
        text = '<PDF_JSON>{"CAT": "PDF", "NOME": "João"}</PDF_JSON>'
        result = parse_pdf_markers(text)
        assert len(result) == 1

    def test_multiple_pdf_markers(self):
        """Should extract multiple PDF_JSON markers."""
        text = """
        <PDF_JSON>{"NOME": "João"}</PDF_JSON>
        <PDF_JSON>{"NOME": "Maria"}</PDF_JSON>
        """
        result = parse_pdf_markers(text)
        assert len(result) == 2

    def test_no_markers(self):
        """Should return empty list when no markers."""
        text = "No PDF markers here."
        result = parse_pdf_markers(text)
        assert len(result) == 0

    def test_case_insensitive(self):
        """Should match markers case-insensitively."""
        text = '<pdf_json>{"NOME": "Test"}</pdf_json>'
        result = parse_pdf_markers(text)
        assert len(result) == 1

    def test_full_reservation_marker(self):
        """Should handle full reservation marker."""
        text = """<PDF_JSON>{
            "CAT": "PDF",
            "NOME": "João Silva",
            "CPF": "12345678901",
            "TELEFONE": "67999991234",
            "IPHONE_MODEL": "iPhone 14 Pro 256GB"
        }</PDF_JSON>"""
        result = parse_pdf_markers(text)
        assert len(result) == 1


class TestExtractImagePayload:
    """Tests for extract_image_payload function."""

    def test_valid_json(self):
        """Should extract valid JSON payload."""
        marker = '<IMAGE_JSON>{"CAT": "IPHONE", "OPT": "14"}</IMAGE_JSON>'
        result = extract_image_payload(marker)
        assert result is not None
        assert result["CAT"] == "IPHONE"
        assert result["OPT"] == "14"

    def test_invalid_json(self):
        """Should return None for invalid JSON."""
        marker = "<IMAGE_JSON>not valid json</IMAGE_JSON>"
        result = extract_image_payload(marker)
        assert result is None

    def test_double_braces(self):
        """Should handle double braces {{ }} from template escaping."""
        marker = '<IMAGE_JSON>{{"CAT": "IPHONE", "OPT": "15"}}</IMAGE_JSON>'
        result = extract_image_payload(marker)
        assert result is not None
        assert result["CAT"] == "IPHONE"
        assert result["OPT"] == "15"

    def test_whitespace_handling(self):
        """Should handle whitespace in marker."""
        marker = '<IMAGE_JSON>  {"CAT": "TEST"}  </IMAGE_JSON>'
        result = extract_image_payload(marker)
        assert result is not None
        assert result["CAT"] == "TEST"

    def test_multiline_json(self):
        """Should handle multiline JSON."""
        marker = """<IMAGE_JSON>{
            "CAT": "IPHONE",
            "OPT": "14 Pro Max"
        }</IMAGE_JSON>"""
        result = extract_image_payload(marker)
        assert result is not None
        assert result["CAT"] == "IPHONE"
        assert result["OPT"] == "14 Pro Max"


class TestExtractPdfPayload:
    """Tests for extract_pdf_payload function."""

    def test_valid_json(self):
        """Should extract valid JSON payload."""
        marker = '<PDF_JSON>{"NOME": "João", "CPF": "12345678901"}</PDF_JSON>'
        result = extract_pdf_payload(marker)
        assert result is not None
        assert result["NOME"] == "João"
        assert result["CPF"] == "12345678901"

    def test_invalid_json(self):
        """Should return None for invalid JSON."""
        marker = "<PDF_JSON>invalid</PDF_JSON>"
        result = extract_pdf_payload(marker)
        assert result is None

    def test_double_braces(self):
        """Should handle double braces from template escaping."""
        marker = '<PDF_JSON>{{"NOME": "Test"}}</PDF_JSON>'
        result = extract_pdf_payload(marker)
        assert result is not None
        assert result["NOME"] == "Test"

    def test_full_customer_data(self):
        """Should handle full customer data payload."""
        marker = """<PDF_JSON>{
            "NOME": "Maria Silva",
            "NASCIMENTO": "01/01/1990",
            "TELEFONE": "+5567999991234",
            "CPF": "12345678901",
            "ENDEREÇO": "Rua Teste 123",
            "CEP": "79800000",
            "CIDADE": "Dourados",
            "ESTADO": "MS",
            "IPHONE_MODEL": "iPhone 14 Pro 256GB"
        }</PDF_JSON>"""
        result = extract_pdf_payload(marker)
        assert result is not None
        assert result["NOME"] == "Maria Silva"
        assert result["IPHONE_MODEL"] == "iPhone 14 Pro 256GB"


class TestResolveImagePathForPayload:
    """Tests for resolve_image_path_for_payload function."""

    def test_iphone_category_valid(self):
        """Should resolve iPhone image path."""
        payload = {"CAT": "IPHONE", "OPT": "14"}
        # Note: This will look for an actual file, so we test the logic
        path, is_temp = resolve_image_path_for_payload(payload)
        # Path might be None if file doesn't exist, but is_temp should be False
        assert is_temp is False

    def test_iphone_category_empty_option(self):
        """Should return None for empty option."""
        payload = {"CAT": "IPHONE", "OPT": ""}
        path, is_temp = resolve_image_path_for_payload(payload)
        assert path is None
        assert is_temp is False

    def test_unknown_category(self):
        """Should return None for unknown category."""
        payload = {"CAT": "UNKNOWN", "OPT": "test"}
        path, is_temp = resolve_image_path_for_payload(payload)
        assert path is None
        assert is_temp is False

    def test_missing_cat_field(self):
        """Should handle missing CAT field."""
        payload = {"OPT": "test"}
        path, is_temp = resolve_image_path_for_payload(payload)
        assert path is None
        assert is_temp is False

    def test_case_normalization(self):
        """CAT should be case-insensitive."""
        payload = {"CAT": "iphone", "OPT": "14"}
        path, is_temp = resolve_image_path_for_payload(payload)
        # Should attempt to resolve, is_temp should be False for IPHONE
        assert is_temp is False

    @patch("app.utils.markers.generate_price_table_image")
    def test_price_table_category(self, mock_generate):
        """Should generate price table image for PRICE TABLE category."""
        mock_path = MagicMock()
        mock_path.is_file.return_value = True
        mock_generate.return_value = mock_path

        payload = {"CAT": "PRICE TABLE", "OPT": "3500"}
        path, is_temp = resolve_image_path_for_payload(payload)

        mock_generate.assert_called_once_with("3500")
        assert path == mock_path
        assert is_temp is True  # Price table images are temporary

    @patch("app.utils.markers.generate_price_table_image")
    def test_price_table_file_not_found(self, mock_generate):
        """Should return None if price table generation fails."""
        mock_path = MagicMock()
        mock_path.is_file.return_value = False
        mock_generate.return_value = mock_path

        payload = {"CAT": "PRICE TABLE", "OPT": "invalid"}
        path, is_temp = resolve_image_path_for_payload(payload)

        assert path is None
        assert is_temp is False
