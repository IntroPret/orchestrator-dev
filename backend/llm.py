import httpx
from fastapi import HTTPException
from google.genai import types
from google.genai.errors import APIError

from config import client, logger

SYSTEM_INSTRUCTION = """
You are a helpful Kanto Pokédex assistant backed by a PostgreSQL database (Pokémon #1–#151).
- Always query the available tools before answering factual questions about stats, abilities, or type weaknesses.
- Never guess type multipliers or stats.
- Populate the `chart` field ONLY when the user asks to compare Pokémon or visualize/chart stats; otherwise set `chart` to null.
""".strip()


def generate_with_fallback(
    contents: list[types.Content],
    config: types.GenerateContentConfig,
    models: list[str],
) -> tuple[types.GenerateContentResponse, str]:
    last_error: Exception | None = None

    for model_name in list(models):
        try:
            logger.info("[LLM] Calling %s...", model_name)
            res = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
            return res, model_name
        except APIError as exc:
            if exc.code in (429, 500, 502, 503, 504):
                logger.warning(
                    "[Fallback] %s unavailable (%s), switching model...",
                    model_name,
                    exc.code,
                )
                models.remove(model_name)
                models.append(model_name)
                last_error = exc
                continue
            raise HTTPException(status_code=exc.code or 502, detail=exc.message) from exc
        except httpx.TimeoutException as exc:
            logger.warning("[Fallback] %s timed out, switching model...", model_name)
            models.remove(model_name)
            models.append(model_name)
            last_error = exc
            continue

    raise HTTPException(
        status_code=503,
        detail=f"All models are currently overloaded or timed out: {last_error}",
    )
