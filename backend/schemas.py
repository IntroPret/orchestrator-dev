from typing import Literal

from pydantic import BaseModel, Field


class StatPoint(BaseModel):
    pokemon: str
    hp: int
    attack: int
    defense: int
    sp_atk: int
    sp_def: int
    speed: int


class ChartData(BaseModel):
    type: Literal["bar"]
    title: str
    data: list[StatPoint]


class ChatApiResponse(BaseModel):
    reply: str
    chart: ChartData | None = None


class ChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
