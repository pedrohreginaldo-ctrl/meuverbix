"""FastAPI webhook server for WhatsApp message processing."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from app.api.routes import health, webhook
from app.config import settings
from app.core.session import ensure_jid_session_table
from app.core.state import AppState, create_http_client
from app.services.langgraph.client import init_langgraph_client

# =============================================================================
# Logging Configuration
# =============================================================================

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("transcribe").setLevel(logging.DEBUG)


# =============================================================================
# FastAPI app with lifespan
# =============================================================================


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage FastAPI app lifecycle with startup/shutdown logic."""
    # Startup
    http_client = create_http_client()

    # Initialize LangGraph client and assistant
    langgraph_client, assistant_id = await init_langgraph_client()

    app.state.state = AppState(
        http_client=http_client,
        langgraph_client=langgraph_client,
        langgraph_assistant_id=assistant_id,
    )

    # Ensure persistence table for JID -> session mapping exists
    ensure_jid_session_table(str(settings.db_path))
    try:
        yield
    finally:
        # Shutdown — cancel tasks and close client
        state: AppState | None = getattr(app.state, "state", None)
        if state:
            async with state.lock:
                for st in state.jid_state.values():
                    if st.debounce_task and not st.debounce_task.done():
                        st.debounce_task.cancel()
                    if st.processing_task and not st.processing_task.done():
                        st.processing_task.cancel()
                    for img_task in st.image_processing_tasks:
                        if not img_task.done():
                            img_task.cancel()
                state.jid_state.clear()
            await state.http_client.aclose()


app = FastAPI(title="Customer iPhone Agent API (SQLiteSession)", lifespan=lifespan)

# Include routers
app.include_router(health.router)
app.include_router(webhook.router)

# =============================================================================
# Entrypoint
# =============================================================================

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.server.host,
        port=settings.server.port,
        reload=True,
    )
