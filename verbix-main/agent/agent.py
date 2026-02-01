# agent/agent.py
"""LangGraph agent configuration and middleware."""

from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelRequest,
    dynamic_prompt,
)
from langchain.chat_models import init_chat_model

from agent.prompt import SYSTEM_PROMPT
from agent.tools import build_price_table_text, calc_tradein_price, query_iphones
from app.config import settings
from app.core.state import Context

######################## MIDDLEWARE ########################


# Dynamic prompts
@dynamic_prompt
def dynamic_system_prompt(request: ModelRequest) -> str:
    """Generate system prompt with runtime context values."""
    ctx = request.runtime.context
    return SYSTEM_PROMPT.format(
        user_name=ctx.user_name,
        date=ctx.date,
        time=ctx.time,
        sale_name=ctx.sale_name,
    )


######################## AGENT ########################

selected_model = init_chat_model(
    model=settings.agent_model,
    reasoning_effort=settings.agent_reasoning_effort,
    verbosity=settings.agent_verbosity,
    service_tier=settings.model_service_tier,
    use_responses_api=settings.use_responses_api,
    store=settings.store,
)

agent = create_agent(
    model=selected_model,
    tools=[query_iphones, build_price_table_text, calc_tradein_price],
    middleware=[dynamic_system_prompt],
    context_schema=Context,
)
