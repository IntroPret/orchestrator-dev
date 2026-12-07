import json

from anthropic.types import MessageParam
from fastapi import HTTPException

from config import MAX_TOOL_ROUNDS, logger
from llm import generate_response
from pokemon_tools import TOOL_REGISTRY, TOOL_SCHEMAS
from schemas import ChatApiResponse

def run_chat(prompt: str) -> ChatApiResponse:
    messages: list[MessageParam] = [
        {"role": "user", "content": prompt}
    ]
    steps: list[str] = []
    total_input_tokens = 0
    total_output_tokens = 0

    for round_idx in range(MAX_TOOL_ROUNDS + 1):
        tools = TOOL_SCHEMAS if round_idx < MAX_TOOL_ROUNDS else []
        response = generate_response(messages, tools)

        total_input_tokens += response.usage.input_tokens
        total_output_tokens += response.usage.output_tokens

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

            steps.append(f"Round {round_idx + 1}: Claude generated final answer")
            return response.parsed_output.model_copy(update={
                "steps": steps,
                "total_input_tokens": total_input_tokens,
                "total_output_tokens": total_output_tokens,
            })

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
            arguments = ", ".join(
                f"{name}={value!r}" for name, value in call.input.items()
            )
            steps.append(
                f"Round {round_idx + 1}: Claude called {call.name}({arguments})"
            )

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