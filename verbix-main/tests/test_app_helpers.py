"""Tests for message helper functions."""

from app.api.schemas.webhook import WebhookMessage
from app.core.message_processor import (
    message_has_audio,
    message_has_image,
    message_text,
)


class TestMessageHasAudio:
    """Tests for message_has_audio function."""

    def test_with_audio_message(self):
        """Should return True when audioMessage is present."""
        msg = WebhookMessage(
            audioMessage={
                "url": "https://example.com/audio",
                "mimetype": "audio/ogg",
            }
        )
        assert message_has_audio(msg) is True

    def test_without_audio_message(self):
        """Should return False when audioMessage is None."""
        msg = WebhookMessage(conversation="Hello")
        assert message_has_audio(msg) is False

    def test_with_empty_audio_message(self):
        """Should return False when audioMessage is empty dict."""
        msg = WebhookMessage(audioMessage={})
        # Empty dict is falsy, so should return False
        assert message_has_audio(msg) is False

    def test_with_image_only(self):
        """Should return False when only image is present."""
        msg = WebhookMessage(
            imageMessage={
                "url": "https://example.com/image",
                "mimetype": "image/jpeg",
            }
        )
        assert message_has_audio(msg) is False


class TestMessageHasImage:
    """Tests for message_has_image function."""

    def test_with_image_message(self):
        """Should return True when imageMessage is present."""
        msg = WebhookMessage(
            imageMessage={
                "url": "https://example.com/image",
                "mimetype": "image/jpeg",
                "width": 1920,
                "height": 1080,
            }
        )
        assert message_has_image(msg) is True

    def test_without_image_message(self):
        """Should return False when imageMessage is None."""
        msg = WebhookMessage(conversation="Hello")
        assert message_has_image(msg) is False

    def test_with_empty_image_message(self):
        """Should return False when imageMessage is empty dict."""
        msg = WebhookMessage(imageMessage={})
        # Empty dict is falsy
        assert message_has_image(msg) is False

    def test_with_audio_only(self):
        """Should return False when only audio is present."""
        msg = WebhookMessage(
            audioMessage={
                "url": "https://example.com/audio",
                "mimetype": "audio/ogg",
            }
        )
        assert message_has_image(msg) is False


class TestMessageText:
    """Tests for message_text function."""

    def test_with_conversation(self):
        """Should return conversation text."""
        msg = WebhookMessage(conversation="Oi, quero saber o preco")
        result = message_text(msg)
        assert result == "Oi, quero saber o preco"

    def test_without_conversation(self):
        """Should return empty string when no conversation."""
        msg = WebhookMessage()
        result = message_text(msg)
        assert result == ""

    def test_with_none_conversation(self):
        """Should return empty string when conversation is None."""
        msg = WebhookMessage(conversation=None)
        result = message_text(msg)
        assert result == ""

    def test_with_empty_conversation(self):
        """Should return empty string when conversation is empty."""
        msg = WebhookMessage(conversation="")
        result = message_text(msg)
        assert result == ""

    def test_with_audio_message_no_text(self):
        """Audio message without text should return empty string."""
        msg = WebhookMessage(
            audioMessage={
                "url": "https://example.com/audio",
            }
        )
        result = message_text(msg)
        assert result == ""

    def test_with_image_message_no_text(self):
        """Image message without text should return empty string."""
        msg = WebhookMessage(
            imageMessage={
                "url": "https://example.com/image",
            }
        )
        result = message_text(msg)
        assert result == ""

    def test_preserves_unicode(self):
        """Should preserve unicode characters."""
        msg = WebhookMessage(conversation="Olá, preço do iPhone é R$ 5.000,00")
        result = message_text(msg)
        assert "Olá" in result
        assert "preço" in result
        assert "R$ 5.000,00" in result

    def test_preserves_newlines(self):
        """Should preserve newlines in text."""
        msg = WebhookMessage(conversation="Line 1\nLine 2\nLine 3")
        result = message_text(msg)
        assert result == "Line 1\nLine 2\nLine 3"
