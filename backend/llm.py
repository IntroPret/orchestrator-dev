from anthropic import APIConnectionError, APIStatusError, APITimeoutError
from anthropic.types import MessageParam, ParsedMessage, ToolParam
from fastapi import HTTPException

from config import CLAUDE_MODEL, client, logger
from schemas import ChatApiResponse


SYSTEM_INSTRUCTION = """
You are a helpful Kanto Pokédex assistant backed by a PostgreSQL database
containing Pokémon #1–#151.
- Use the available tools before answering factual questions about stats,
  abilities, or type matchups.
- Never guess stats or type multipliers.
- Populate the chart field only when the user asks to compare Pokémon or
  visualize their stats; otherwise chart must be null.
""".strip()


def generate_response(
    messages: list[MessageParam],
    tools: list[ToolParam],
) -> ParsedMessage[ChatApiResponse]:
    try:
        return client.messages.parse(
            model=CLAUDE_MODEL,
            max_tokens=1024,
            system=SYSTEM_INSTRUCTION,
            messages=messages,
            tools=tools,
            output_format=ChatApiResponse,
        )
    except APITimeoutError as exc:
        logger.exception("Claude API request timed out")
        raise HTTPException(
            status_code=503,
            detail="Claude API request timed out.",
        ) from exc
    except APIConnectionError as exc:
        logger.exception("Could not connect to Claude API")
        raise HTTPException(
            status_code=503,
            detail="Claude API is unavailable.",
        ) from exc
    except APIStatusError as exc:
        logger.exception(
            "Claude API request failed with status %s",
            exc.status_code,
        )
        status_code = (
            503 if exc.status_code == 429 or exc.status_code >= 500 else 502
        )
        raise HTTPException(
            status_code=status_code,
            detail="Claude API request failed.",
        ) from exc