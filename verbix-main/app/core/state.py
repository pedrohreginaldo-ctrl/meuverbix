"""Application state dataclasses and HTTP client factory."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Dict

import httpx

from app.config import settings


@dataclass
class Context:
    """Runtime context for agent conversations."""

    date: str
    time: str
    sale_name: str
    user_name: str | None = None


@dataclass
class DebounceState:
    """Per-user state for message debouncing."""

    queue: list[str] = field(default_factory=list)
    debounce_task: asyncio.Task | None = None
    processing_task: asyncio.Task | None = None
    inflight_payload: list[str] = field(default_factory=list)
    pending_audio_count: int = 0
    pending_image_count: int = 0
    push_name: str | None = None
    image_processing_tasks: list[asyncio.Task] = field(default_factory=list)


@dataclass
class AppState:
    """Global application state."""

    http_client: httpx.AsyncClient
    langgraph_client: Any = None
    langgraph_assistant_id: str | None = None
    jid_to_thread: Dict[str, str] = field(default_factory=dict)
    jid_state: Dict[str, DebounceState] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


def create_http_client() -> httpx.AsyncClient:
    """Create configured HTTP client with timeout settings."""
    timeout = httpx.Timeout(
        timeout=settings.http_timeout.total,
        connect=settings.http_timeout.connect,
        read=settings.http_timeout.read,
        write=settings.http_timeout.write,
        pool=None,
    )
    return httpx.AsyncClient(timeout=timeout)
