import json

from anthropic.types import MessageParam
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from config import MAX_TOOL_ROUNDS, logger
from database import lifespan, pool
from llm import generate_response
from pokemon_tools import TOOL_REGISTRY, TOOL_SCHEMAS
from schemas import ChatApiResponse, ChatRequest

app = FastAPI(title="Pokédex Orchestrator", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/chat", response_model=ChatApiResponse)
def chat(req: ChatRequest) -> ChatApiResponse:
    messages: list[MessageParam] = [
        { "role": "user", "content": req.prompt }
    ]

    for round_idx in range(MAX_TOOL_ROUNDS + 1):
        tools = TOOL_SCHEMAS if round_idx < MAX_TOOL_ROUNDS else []
        response = generate_response(messages, tools)

        tool_calls = [
            block for block in response.content
            if block.type == "tool_use"
        ]

        if not tool_calls:
            if response.parsed_output is None:
                raise HTTPException(
                    status_code=502,
                    detail="Claude returned no valid structured response.",
                )
            return response.parsed_output

        if round_idx >= MAX_TOOL_ROUNDS:
            raise HTTPException(
                status_code=502,
                detail="Claude exceeded the tool-use limit.",
            )

        messages.append({
            "role": "assistant",
            "content": response.content,
        })

        tool_results = []
        for call in tool_calls:
            logger.info("Running Pokémon tool: %s(%s)", call.name, call.input)
            fn = TOOL_REGISTRY.get(call.name)

            if fn is None:
                result = {"error": f"Blocked unauthorized tool: {call.name}"}
            else:
                try:
                    result = fn(**call.input)
                except Exception as exc:
                    logger.exception("Tool execution failed: %s", call.name)
                    result = {"error": str(exc)}

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": call.id,
                "content": json.dumps(result, default=str),
            })

        messages.append({
            "role": "user",
            "content": tool_results,
        })

    raise HTTPException(
        status_code=500,
        detail="Tool-use loop ended unexpectedly.",
    )