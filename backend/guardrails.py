from typing import Annotated, Type

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from schemas import ChatApiResponse, StatPoint


class InvalidInputError(Exception):
    """The user's input cannot be processed."""


class GuardrailBlockedError(Exception):
    """A tool call or model output violated an orchestration rule."""


class _ToolArguments(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


class GetPokemonDetailsArgs(_ToolArguments):
    pokemon_name: str = Field(min_length=1, max_length=50)


class GetPokemonWeaknessesArgs(_ToolArguments):
    pokemon_name: str = Field(min_length=1, max_length=50)


PokemonName = Annotated[str, Field(min_length=1, max_length=50)]


class ComparePokemonStatsArgs(_ToolArguments):
    pokemon_names: list[PokemonName] = Field(min_length=1, max_length=5)

    @field_validator("pokemon_names")
    @classmethod
    def names_must_not_be_blank(cls, names: list[str]) -> list[str]:
        if any(not name for name in names):
            raise ValueError("Pokémon names must not be blank.")
        return names


_TOOL_ARGUMENT_MODELS: dict[str, Type[_ToolArguments]] = {
    "get_pokemon_details": GetPokemonDetailsArgs,
    "get_pokemon_weaknesses": GetPokemonWeaknessesArgs,
    "compare_pokemon_stats": ComparePokemonStatsArgs,
}


def validate_input(prompt: str) -> str:
    """Reject blank or oversized prompts before calling the LLM."""
    if not prompt or not prompt.strip():
        raise InvalidInputError("Prompt must not be blank.")

    prompt = prompt.strip()
    if len(prompt) > 2000:
        raise InvalidInputError("Prompt must be 2000 characters or fewer.")

    return prompt


def validate_tool_call(tool_name: str, arguments: object) -> dict:
    """Validate a tool name and its arguments before invoking the tool."""
    model = _TOOL_ARGUMENT_MODELS.get(tool_name)
    if model is None:
        raise GuardrailBlockedError(f"Tool '{tool_name}' is not allowed.")

    try:
        validated = model.model_validate(arguments)
    except ValidationError as exc:
        raise GuardrailBlockedError(
            f"Invalid arguments for tool '{tool_name}'."
        ) from exc

    return validated.model_dump()


def validate_comparison_result(result: object) -> list[StatPoint]:
    """Validate stats returned by the comparison tool before trusting them."""
    if not isinstance(result, dict):
        raise GuardrailBlockedError("Comparison tool returned an invalid result.")

    rows = result.get("stats")
    if not isinstance(rows, list):
        raise GuardrailBlockedError("Comparison tool returned invalid stats.")

    try:
        return [StatPoint.model_validate(row) for row in rows]
    except ValidationError as exc:
        raise GuardrailBlockedError(
            "Comparison tool returned stats in an invalid format."
        ) from exc


def validate_output(
    response: ChatApiResponse,
    comparison_data: list[StatPoint],
) -> ChatApiResponse:
    """Ensure any chart is supported by stats actually returned by the tool."""
    if response.chart is None:
        return response

    if not response.chart.data or not comparison_data:
        raise GuardrailBlockedError(
            "Claude returned a chart without retrieved comparison data."
        )

    retrieved_by_name = {
        point.pokemon.casefold(): point
        for point in comparison_data
    }

    for chart_point in response.chart.data:
        retrieved_point = retrieved_by_name.get(chart_point.pokemon.casefold())
        if retrieved_point != chart_point:
            raise GuardrailBlockedError(
                "Claude returned chart data that does not match retrieved stats."
            )

    return response