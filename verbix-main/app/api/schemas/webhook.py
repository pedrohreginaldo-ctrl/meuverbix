"""Pydantic models for webhook payloads."""

from typing import Any, Dict

from pydantic import BaseModel, Field


class WebhookKey(BaseModel):
    """Webhook message key with sender info."""

    remoteJid: str = Field(..., alias="remoteJid")
    fromMe: bool = Field(..., alias="fromMe")
    id: str
    previousRemoteJid: str | None = Field(None, alias="previousRemoteJid")


class WebhookMessage(BaseModel):
    """Webhook message content."""

    conversation: str | None = None
    audioMessage: Dict[str, Any] | None = Field(None, alias="audioMessage")
    imageMessage: Dict[str, Any] | None = Field(None, alias="imageMessage")
    base64: str | None = Field(None, alias="base64")


class WebhookData(BaseModel):
    """Webhook data payload."""

    key: WebhookKey
    pushName: str | None = Field(None, alias="pushName")
    message: WebhookMessage
    base64: str | None = None  # For images, base64 is at data level


class WebhookEnvelope(BaseModel):
    """Envelope containing webhook data."""

    data: WebhookData
