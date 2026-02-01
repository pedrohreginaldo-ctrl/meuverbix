"""Tests for image description module."""

import base64
from unittest.mock import MagicMock, patch

import pytest

from app.services.media.describe import detect_mime_type_from_base64


class TestDetectMimeTypeFromBase64:
    """Tests for detect_mime_type_from_base64 function."""

    def test_detect_png(self):
        """Should detect PNG from magic bytes."""
        # PNG magic bytes: 89 50 4E 47 0D 0A 1A 0A
        png_header = b"\x89PNG\r\n\x1a\n" + b"\x00" * 10
        png_b64 = base64.b64encode(png_header).decode()

        result = detect_mime_type_from_base64(png_b64)
        assert result == "image/png"

    def test_detect_jpeg(self):
        """Should detect JPEG from magic bytes."""
        # JPEG magic bytes: FF D8 FF
        jpeg_header = b"\xff\xd8\xff\xe0" + b"\x00" * 10
        jpeg_b64 = base64.b64encode(jpeg_header).decode()

        result = detect_mime_type_from_base64(jpeg_b64)
        assert result == "image/jpeg"

    def test_detect_webp(self):
        """Should detect WebP from magic bytes."""
        # WebP signature: RIFF....WEBP
        webp_header = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP"
        webp_b64 = base64.b64encode(webp_header).decode()

        result = detect_mime_type_from_base64(webp_b64)
        assert result == "image/webp"

    def test_detect_gif87a(self):
        """Should detect GIF87a from magic bytes."""
        gif_header = b"GIF87a" + b"\x00" * 10
        gif_b64 = base64.b64encode(gif_header).decode()

        result = detect_mime_type_from_base64(gif_b64)
        assert result == "image/gif"

    def test_detect_gif89a(self):
        """Should detect GIF89a from magic bytes."""
        gif_header = b"GIF89a" + b"\x00" * 10
        gif_b64 = base64.b64encode(gif_header).decode()

        result = detect_mime_type_from_base64(gif_b64)
        assert result == "image/gif"

    def test_unknown_defaults_to_jpeg(self):
        """Unknown format should default to image/jpeg."""
        unknown_data = b"\x00\x01\x02\x03" * 5
        unknown_b64 = base64.b64encode(unknown_data).decode()

        result = detect_mime_type_from_base64(unknown_b64)
        assert result == "image/jpeg"

    def test_invalid_base64_defaults_to_jpeg(self):
        """Invalid base64 should default to image/jpeg."""
        result = detect_mime_type_from_base64("not_valid_base64!!!")
        assert result == "image/jpeg"

    def test_empty_string_defaults_to_jpeg(self):
        """Empty string should default to image/jpeg."""
        result = detect_mime_type_from_base64("")
        assert result == "image/jpeg"


class TestDescribeImageFromBase64:
    """Tests for describe_image_from_base64 function."""

    @patch("app.services.media.describe.client")
    def test_successful_description(self, mock_client):
        """Should return description on success."""
        # Create mock response structure
        mock_content_item = MagicMock()
        mock_content_item.text = "This is an image of an iPhone 14 Pro"

        mock_message_item = MagicMock()
        mock_message_item.type = "message"
        mock_message_item.content = [mock_content_item]

        mock_response = MagicMock()
        mock_response.output = [mock_message_item]

        mock_client.responses.create.return_value = mock_response

        from app.services.media.describe import describe_image_from_base64

        # Create a valid base64 image (1x1 PNG)
        png_data = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
            b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
        )
        image_b64 = base64.b64encode(png_data).decode()

        result = describe_image_from_base64(image_b64)

        assert result == "This is an image of an iPhone 14 Pro"
        mock_client.responses.create.assert_called_once()

    @patch("app.services.media.describe.client")
    def test_auto_detect_mime_type(self, mock_client):
        """Should auto-detect mime type when not provided."""
        mock_content_item = MagicMock()
        mock_content_item.text = "Description"

        mock_message_item = MagicMock()
        mock_message_item.type = "message"
        mock_message_item.content = [mock_content_item]

        mock_response = MagicMock()
        mock_response.output = [mock_message_item]

        mock_client.responses.create.return_value = mock_response

        from app.services.media.describe import describe_image_from_base64

        # JPEG header
        jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 100
        image_b64 = base64.b64encode(jpeg_data).decode()

        describe_image_from_base64(image_b64)  # mime_type=None

        # Check that call was made with auto-detected type
        call_args = mock_client.responses.create.call_args
        input_content = call_args.kwargs["input"][0]["content"]
        image_url = input_content[1]["image_url"]
        assert "image/jpeg" in image_url

    @patch("app.services.media.describe.client")
    def test_custom_prompt(self, mock_client):
        """Should use custom prompt when provided."""
        mock_content_item = MagicMock()
        mock_content_item.text = "Custom response"

        mock_message_item = MagicMock()
        mock_message_item.type = "message"
        mock_message_item.content = [mock_content_item]

        mock_response = MagicMock()
        mock_response.output = [mock_message_item]

        mock_client.responses.create.return_value = mock_response

        from app.services.media.describe import describe_image_from_base64

        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        image_b64 = base64.b64encode(png_data).decode()

        describe_image_from_base64(
            image_b64, mime_type="image/png", prompt="What iPhone model is this?"
        )

        call_args = mock_client.responses.create.call_args
        input_content = call_args.kwargs["input"][0]["content"]
        assert input_content[0]["text"] == "What iPhone model is this?"

    @patch("app.services.media.describe.client")
    def test_empty_output_raises(self, mock_client):
        """Should raise ValueError when output is empty."""
        mock_response = MagicMock()
        mock_response.output = []

        mock_client.responses.create.return_value = mock_response

        from app.services.media.describe import describe_image_from_base64

        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        image_b64 = base64.b64encode(png_data).decode()

        with pytest.raises(ValueError, match="empty"):
            describe_image_from_base64(image_b64)

    @patch("app.services.media.describe.client")
    def test_no_text_content_raises(self, mock_client):
        """Should raise ValueError when no text content found."""
        mock_content_item = MagicMock()
        mock_content_item.text = None  # No text

        mock_message_item = MagicMock()
        mock_message_item.type = "message"
        mock_message_item.content = [mock_content_item]

        mock_response = MagicMock()
        mock_response.output = [mock_message_item]

        mock_client.responses.create.return_value = mock_response

        from app.services.media.describe import describe_image_from_base64

        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        image_b64 = base64.b64encode(png_data).decode()

        with pytest.raises(ValueError, match="No text content"):
            describe_image_from_base64(image_b64)

    @patch("app.services.media.describe.client")
    def test_newlines_replaced_in_output(self, mock_client):
        """Should replace newlines with spaces in output."""
        mock_content_item = MagicMock()
        mock_content_item.text = "Line 1\nLine 2\nLine 3"

        mock_message_item = MagicMock()
        mock_message_item.type = "message"
        mock_message_item.content = [mock_content_item]

        mock_response = MagicMock()
        mock_response.output = [mock_message_item]

        mock_client.responses.create.return_value = mock_response

        from app.services.media.describe import describe_image_from_base64

        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        image_b64 = base64.b64encode(png_data).decode()

        result = describe_image_from_base64(image_b64)

        assert "\n" not in result
        assert result == "Line 1 Line 2 Line 3"
