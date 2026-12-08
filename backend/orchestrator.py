import json

from anthropic.types import MessageParam

from guardrails import (
    GuardrailBlockedError,
    validate_comparison_result,
    validate_input,
    validate_output,
    validate_tool_call,
)

from config import MAX_TOOL_ROUNDS, logger
from llm import generate_response
from pokemon_tools import TOOL_REGISTRY, TOOL_SCHEMAS
from schemas import ChatApiResponse, StatPoint



def run_chat(prompt: str) -> ChatApiResponse:
    prompt = validate_input(prompt)

    messages: list[MessageParam] = [
        {"role": "user", "content": prompt}
    ]
    steps: list[str] = []
    comparison_data: list[StatPoint] = []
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
                raise GuardrailBlockedError(
                    "Claude returned no valid structured response."
                )

            validated_output = validate_output(
                response.parsed_output,
                comparison_data,
            )

            steps.append(f"Round {round_idx + 1}: Claude generated final answer")
            return validated_output.model_copy(update={
                "steps": steps,
                "total_input_tokens": total_input_tokens,
                "total_output_tokens": total_output_tokens,
            })

        if round_idx >= MAX_TOOL_ROUNDS:
            raise GuardrailBlockedError(
                "Claude exceeded the tool-use limit."
            )

        messages.append({
            "role": "assistant",
            "content": response.content,
        })

        tool_results = []
        for call in tool_calls:
            arguments_for_log = call.input
            steps.append(
                f"Round {round_idx + 1}: Claude called {call.name}"
            )

            logger.info("Running Pokémon tool: %s", call.name)
            fn = TOOL_REGISTRY.get(call.name)

            try:
                if fn is None:
                    raise GuardrailBlockedError(
                        f"Tool '{call.name}' is not allowed."
                    )

                validated_arguments = validate_tool_call(
                    call.name,
                    call.input,
                )
                result = fn(**validated_arguments)

                if call.name == "compare_pokemon_stats":
                    comparison_data.extend(
                        validate_comparison_result(result)
                    )

            except GuardrailBlockedError as exc:
                logger.warning(
                    "Tool call blocked: %s (%s)",
                    call.name,
                    exc,
                )
                result = {"error": str(exc)}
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

    raise GuardrailBlockedError(
        "Tool-use loop ended unexpectedly."
    )