"""LangGraph client initialization."""

import logging
from typing import Any, Tuple

from langgraph_sdk import get_client

from app.config import settings


async def init_langgraph_client() -> Tuple[Any, str]:
    """Initialize the LangGraph client and create/get the assistant."""
    logger = logging.getLogger(__name__)
    lg_config = settings.langgraph
    client = get_client(url=lg_config.url)

    # Search for existing assistants by graph_id, then filter by name
    search_results = await client.assistants.search(graph_id=lg_config.graph_id)

    # Filter by name to find matching assistant
    matching_assistant = None
    if search_results:
        for assistant in search_results:
            if assistant.get("name") == lg_config.assistant_name:
                matching_assistant = assistant
                break

    # If assistant exists, return its ID
    if matching_assistant:
        assistant_id = matching_assistant.get("assistant_id")
        if assistant_id:
            logger.info(
                f"Found existing assistant with name: {lg_config.assistant_name} and ID: {assistant_id}"
            )
            return client, assistant_id

    # If not found, create the assistant
    assistant = await client.assistants.create(
        graph_id=lg_config.graph_id,
        name=lg_config.assistant_name,
    )
    logger.info(f"Created new assistant: {assistant}")
    return client, assistant["assistant_id"]
