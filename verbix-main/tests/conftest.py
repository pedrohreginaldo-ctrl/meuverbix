"""Shared pytest fixtures and configuration for Verbix tests."""

import os
from unittest.mock import MagicMock, patch

import pytest

# Set environment variables BEFORE importing any project modules
# This is necessary because config.py reads env vars at module import time
os.environ.setdefault("OPENAI_API_KEY", "test-openai-api-key-12345")
os.environ.setdefault("EVOLUTION_API_URL", "https://test-evolution.example.com/")
os.environ.setdefault("EVOLUTION_API_KEY", "test-evolution-api-key")
os.environ.setdefault("INSTANCE_ID", "test-instance-id")


# Sample iPhone prices data for testing
SAMPLE_IPHONE_PRICES = [
    {
        "model": "14 Pro",
        "condition": "novo",
        "storage": 128,
        "battery": 100,
        "price": 5999.0,
    },
    {
        "model": "14 Pro",
        "condition": "seminovo",
        "storage": 128,
        "battery": 95,
        "price": 4999.0,
    },
    {
        "model": "14 Pro",
        "condition": "novo",
        "storage": 256,
        "battery": 100,
        "price": 6499.0,
    },
    {
        "model": "14",
        "condition": "novo",
        "storage": 128,
        "battery": 100,
        "price": 4999.0,
    },
    {
        "model": "14",
        "condition": "seminovo",
        "storage": 128,
        "battery": 88,
        "price": 3999.0,
    },
    {
        "model": "13",
        "condition": "novo",
        "storage": 128,
        "battery": 100,
        "price": 3999.0,
    },
    {
        "model": "13",
        "condition": "seminovo",
        "storage": 256,
        "battery": 92,
        "price": 3499.0,
    },
    {
        "model": "15 Pro Max",
        "condition": "novo",
        "storage": 1024,
        "battery": 100,
        "price": 12999.0,
    },
]


# Sample trade-in data for testing
SAMPLE_TRADEIN_DATA = {
    "iPhone 11": {
        "64GB": {
            "trade_in_price": 1000,
            "deductions": {
                "low_wear_signs": 100,
                "mild_wear_signs": 250,
                "battery_under_85": 100,
                "screen": 200,
                "back": 150,
                "face_id": 200,
                "charge_dock": 150,
                "camera": 300,
            },
        },
        "128GB": {
            "trade_in_price": 1200,
            "deductions": {
                "low_wear_signs": 100,
                "mild_wear_signs": 250,
                "battery_under_85": 100,
                "screen": 200,
                "back": 150,
                "face_id": 200,
                "charge_dock": 150,
                "camera": 300,
            },
        },
    },
    "iPhone 12": {
        "64GB": {
            "trade_in_price": 1500,
            "deductions": {
                "low_wear_signs": 100,
                "mild_wear_signs": 250,
                "battery_under_85": 100,
                "screen": 200,
                "back": 150,
                "face_id": 200,
                "charge_dock": 150,
                "camera": 300,
            },
        },
    },
}


@pytest.fixture
def sample_iphone_prices():
    """Return sample iPhone prices data for testing."""
    return SAMPLE_IPHONE_PRICES.copy()


@pytest.fixture
def sample_tradein_data():
    """Return sample trade-in data for testing."""
    return SAMPLE_TRADEIN_DATA.copy()


@pytest.fixture
def sample_machine_rates():
    """Return sample machine rates for price table testing."""
    return {
        1: "4,5",
        2: "5",
        3: "5,5",
        6: "8",
        12: "12",
    }


# Webhook payload fixtures
@pytest.fixture
def sample_text_message_webhook():
    """Return a sample text message webhook payload."""
    return {
        "data": {
            "key": {
                "remoteJid": "5567999991234@s.whatsapp.net",
                "fromMe": False,
                "id": "ABC123",
            },
            "pushName": "Test User",
            "message": {
                "conversation": "Oi, quero saber o preco do iPhone 14",
            },
        }
    }


@pytest.fixture
def sample_audio_message_webhook():
    """Return a sample audio message webhook payload."""
    return {
        "data": {
            "key": {
                "remoteJid": "5567999991234@s.whatsapp.net",
                "fromMe": False,
                "id": "ABC456",
            },
            "pushName": "Test User",
            "message": {
                "audioMessage": {
                    "url": "https://whatsapp-media.example.com/audio/abc123",
                    "mediaKey": {"0": 1, "1": 2, "2": 3},  # Simplified for testing
                    "mimetype": "audio/ogg",
                },
            },
        }
    }


@pytest.fixture
def sample_image_message_webhook():
    """Return a sample image message webhook payload."""
    return {
        "data": {
            "key": {
                "remoteJid": "5567999991234@s.whatsapp.net",
                "fromMe": False,
                "id": "ABC789",
            },
            "pushName": "Test User",
            "message": {
                "imageMessage": {
                    "url": "https://whatsapp-media.example.com/image/xyz789",
                    "mediaKey": {"0": 10, "1": 20, "2": 30},
                    "mimetype": "image/jpeg",
                    "width": 1920,
                    "height": 1080,
                },
            },
            "base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
        }
    }


@pytest.fixture
def sample_from_me_webhook():
    """Return a webhook payload with fromMe=True (should be ignored)."""
    return {
        "data": {
            "key": {
                "remoteJid": "5567999991234@s.whatsapp.net",
                "fromMe": True,
                "id": "ABC000",
            },
            "pushName": "Test User",
            "message": {
                "conversation": "This is from me",
            },
        }
    }


@pytest.fixture
def sample_reset_command_webhook():
    """Return a webhook payload with /reset command."""
    return {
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


# Mock fixtures for external services
@pytest.fixture
def mock_openai_client():
    """Return a mocked OpenAI client."""
    with patch("openai.OpenAI") as mock_client:
        instance = MagicMock()
        mock_client.return_value = instance
        yield instance


@pytest.fixture
def mock_async_openai_client():
    """Return a mocked AsyncOpenAI client."""
    with patch("openai.AsyncOpenAI") as mock_client:
        instance = MagicMock()
        mock_client.return_value = instance
        yield instance


@pytest.fixture
def mock_httpx_client():
    """Return a mocked httpx AsyncClient."""
    with patch("httpx.AsyncClient") as mock_client:
        instance = MagicMock()
        mock_client.return_value = instance
        yield instance


@pytest.fixture
def mock_langgraph_client():
    """Return a mocked LangGraph client."""
    with patch("langgraph_sdk.get_client") as mock_get_client:
        instance = MagicMock()
        mock_get_client.return_value = instance
        yield instance
