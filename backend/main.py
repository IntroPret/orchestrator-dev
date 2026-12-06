from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from google.genai import types

from config import MAX_TOOL_ROUNDS, MODEL_FALLBACK_CHAIN, logger
from database import lifespan
from llm import SYSTEM_INSTRUCTION, generate_with_fallback
from pokemon_tools import TOOL_REGISTRY
from schemas import ChatApiResponse, ChatRequest
from database import lifespan, pool

app = FastAPI(title="Pokédex Orchestrator", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/pokemon")
def list_pokemon():
    with pool.connection() as conn:
        rows = conn.execute(
            """
            SELECT
                id,
                name,
                ARRAY_REMOVE(ARRAY[type_1, type_2], NULL) AS types,
                sprite_url AS image
            FROM pokemon
            ORDER BY id ASC
            """
        ).fetchall()

    return rows


@app.post("/api/chat", response_model=ChatApiResponse)
def chat(req: ChatRequest) -> ChatApiResponse:
    contents: list[types.Content] = [
        types.Content(role="user", parts=[types.Part.from_text(text=req.prompt)])
    ]
    active_models = list(MODEL_FALLBACK_CHAIN)

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        tools=list(TOOL_REGISTRY.values()),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        response_mime_type="application/json",
        response_schema=ChatApiResponse,
        temperature=0.2,
    )

    for round_idx in range(MAX_TOOL_ROUNDS):
        response, used_model = generate_with_fallback(contents, config, active_models)

        if response.function_calls:
            if response.candidates and response.candidates[0].content:
                contents.append(response.candidates[0].content)

            tool_response_parts: list[types.Part] = []
            for call in response.function_calls:
                logger.info(
                    "[Round %d | %s] Running DB tool: %s(%s)",
                    round_idx + 1,
                    used_model,
                    call.name,
                    call.args,
                )
                fn = TOOL_REGISTRY.get(call.name)

                if not fn:
                    result = {"error": f"Blocked unauthorized tool: {call.name}"}
                else:
                    try:
                        result = fn(**(call.args or {}))
                    except Exception as exc:
                        logger.exception("Tool execution failed: %s", call.name)
                        result = {"error": str(exc)}

                tool_response_parts.append(
                    types.Part.from_function_response(
                        name=call.name,
                        response={"result": result},
                    )
                )

            contents.append(types.Content(role="user", parts=tool_response_parts))
            continue

        if not response.text:
            raise HTTPException(status_code=500, detail="Empty response from Gemini.")

        return ChatApiResponse.model_validate_json(response.text)

    final_config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        response_mime_type="application/json",
        response_schema=ChatApiResponse,
        temperature=0.2,
    )
    final_response, _ = generate_with_fallback(contents, final_config, active_models)

    if not final_response.text:
        raise HTTPException(status_code=500, detail="Empty response from Gemini.")

    return ChatApiResponse.model_validate_json(final_response.text)
