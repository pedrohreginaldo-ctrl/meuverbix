"""Tests for app.py webhook endpoints and integration tests."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def test_client():
    """Create a test client with mocked dependencies."""
    # We need to mock the lifespan dependencies
    with patch("app.main.init_langgraph_client") as mock_init:
        mock_init.return_value = (MagicMock(), "test-assistant-id")

        with patch("app.main.create_http_client") as mock_http:
            # Create a mock client with async aclose method
            mock_http_client = MagicMock()
            mock_http_client.aclose = AsyncMock()
            mock_http.return_value = mock_http_client

            with patch("sqlite3.connect"):
                from app import app

                with TestClient(app) as client:
                    yield client


class TestHealthEndpoint:
    """Tests for /health endpoint."""

    def test_health_returns_ok(self, test_client):
        """Health endpoint should return ok status."""
        response = test_client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert data["ok"] is True

    def test_health_contains_version(self, test_client):
        """Health endpoint should contain version info."""
        response = test_client.get("/health")
        data = response.json()

        assert "version" in data
        assert isinstance(data["version"], str)

    def test_health_contains_db_path(self, test_client):
        """Health endpoint should contain db path."""
        response = test_client.get("/health")
        data = response.json()

        assert "db" in data
        assert isinstance(data["db"], str)


class TestWebhookEndpoint:
    """Tests for /webhook endpoint."""

    def test_from_me_ignored(self, test_client):
        """Messages with fromMe=True should be ignored."""
        payload = {
            "data": {
                "key": {
                    "remoteJid": "5567999991234@s.whatsapp.net",
                    "fromMe": True,
                    "id": "ABC123",
                },
                "pushName": "Test User",
                "message": {
                    "conversation": "This is from me",
                },
            }
        }

        response = test_client.post("/webhook", json=payload)
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    @patch("app.api.routes.webhook.process_debounced_messages")
    @patch("app.api.routes.webhook.ensure_jid_state")
    def test_text_message_queued(self, mock_ensure_state, mock_process, test_client):
        """Text messages should be queued for processing."""
        mock_state = MagicMock()
        mock_state.queue = []
        mock_state.inflight_payload = []
        mock_state.processing_task = None
        mock_state.debounce_task = None
        mock_state.pending_audio_count = 0
        mock_state.pending_image_count = 0
        mock_state.push_name = None
        mock_ensure_state.return_value = mock_state

        payload = {
            "data": {
                "key": {
                    "remoteJid": "5567999991234@s.whatsapp.net",
                    "fromMe": False,
                    "id": "ABC123",
                },
                "pushName": "Test User",
                "message": {
                    "conversation": "Oi, quero saber o preco do iPhone",
                },
            }
        }

        response = test_client.post("/webhook", json=payload)
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    @patch("app.api.routes.webhook.send_text")
    @patch("app.api.routes.webhook.reset_thread")
    @patch("app.api.routes.webhook.ensure_jid_state")
    def test_reset_command_clears_state(
        self, mock_ensure_state, mock_reset_thread, mock_send_text, test_client
    ):
        """Reset command should clear conversation state."""
        mock_state = MagicMock()
        mock_state.queue = ["some message"]
        mock_state.inflight_payload = []
        mock_state.processing_task = None
        mock_state.debounce_task = None
        mock_state.pending_audio_count = 0
        mock_state.pending_image_count = 0
        mock_state.push_name = None
        mock_state.image_processing_tasks = []
        mock_ensure_state.return_value = mock_state

        mock_send_text.return_value = None

        payload = {
            "data": {
                "key": {
                    "remoteJid": "5567999991234@s.whatsapp.net",
                    "fromMe": False,
                    "id": "RESET123",
                },
                "pushName": "Test User",
                "message": {
                    "conversation": "/reset",
                },
            }
        }

        response = test_client.post("/webhook", json=payload)
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

        # Verify reset was called
        mock_reset_thread.assert_called_once()

    def test_empty_message_returns_ok(self, test_client):
        """Empty message should return ok without processing."""
        payload = {
            "data": {
                "key": {
                    "remoteJid": "5567999991234@s.whatsapp.net",
                    "fromMe": False,
                    "id": "EMPTY123",
                },
                "pushName": "Test User",
                "message": {},
            }
        }

        response = test_client.post("/webhook", json=payload)
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    @patch("app.api.routes.webhook.transcribe")
    @patch("app.api.routes.webhook.ensure_jid_state")
    def test_audio_message_transcription_failure(
        self, mock_ensure_state, mock_transcribe, test_client
    ):
        """Failed audio transcription should return failure status."""
        mock_state = MagicMock()
        mock_state.queue = []
        mock_state.inflight_payload = []
        mock_state.processing_task = None
        mock_state.debounce_task = None
        mock_state.pending_audio_count = 0
        mock_state.pending_image_count = 0
        mock_state.push_name = None
        mock_ensure_state.return_value = mock_state

        mock_transcribe.return_value = None  # Transcription failed

        payload = {
            "data": {
                "key": {
                    "remoteJid": "5567999991234@s.whatsapp.net",
                    "fromMe": False,
                    "id": "AUDIO123",
                },
                "pushName": "Test User",
                "message": {
                    "audioMessage": {
                        "url": "https://example.com/audio",
                        "mediaKey": {"0": 1},
                        "mimetype": "audio/ogg",
                    },
                },
            }
        }

        with patch("app.api.routes.webhook.send_text"):
            response = test_client.post("/webhook", json=payload)

        assert response.status_code == 200
        assert response.json()["status"] == "failed"
        assert response.json()["reason"] == "transcription_failed"

    @patch("app.api.routes.webhook.process_image_message")
    @patch("app.api.routes.webhook.ensure_jid_state")
    def test_image_message_starts_processing(
        self, mock_ensure_state, mock_process_image, test_client
    ):
        """Image messages should start async processing."""
        mock_state = MagicMock()
        mock_state.queue = []
        mock_state.inflight_payload = []
        mock_state.processing_task = None
        mock_state.debounce_task = None
        mock_state.pending_audio_count = 0
        mock_state.pending_image_count = 0
        mock_state.push_name = None
        mock_state.image_processing_tasks = []
        mock_ensure_state.return_value = mock_state

        payload = {
            "data": {
                "key": {
                    "remoteJid": "5567999991234@s.whatsapp.net",
                    "fromMe": False,
                    "id": "IMAGE123",
                },
                "pushName": "Test User",
                "message": {
                    "imageMessage": {
                        "url": "https://example.com/image",
                        "mediaKey": {"0": 1},
                        "mimetype": "image/jpeg",
                        "width": 1920,
                        "height": 1080,
                    },
                },
                "base64": "iVBORw0KGgo=",
            }
        }

        response = test_client.post("/webhook", json=payload)
        assert response.status_code == 200
        assert response.json()["status"] == "ok"
        assert response.json()["note"] == "image_processing"


class TestWebhookPayloadValidation:
    """Tests for webhook payload validation."""

    def test_missing_data_returns_error(self, test_client):
        """Missing data field should return validation error."""
        payload = {}

        response = test_client.post("/webhook", json=payload)
        assert response.status_code == 422  # Validation error

    def test_missing_key_returns_error(self, test_client):
        """Missing key field should return validation error."""
        payload = {
            "data": {
                "pushName": "Test",
                "message": {"conversation": "test"},
            }
        }

        response = test_client.post("/webhook", json=payload)
        assert response.status_code == 422

    def test_missing_message_returns_error(self, test_client):
        """Missing message field should return validation error."""
        payload = {
            "data": {
                "key": {
                    "remoteJid": "test@s.whatsapp.net",
                    "fromMe": False,
                    "id": "123",
                },
                "pushName": "Test",
            }
        }

        response = test_client.post("/webhook", json=payload)
        assert response.status_code == 422
