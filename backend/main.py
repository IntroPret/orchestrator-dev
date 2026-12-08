from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from guardrails import GuardrailBlockedError, InvalidInputError
from database import lifespan, pool
from orchestrator import run_chat
from schemas import ChatApiResponse, ChatRequest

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
    try:
        return run_chat(req.prompt)
    except InvalidInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except GuardrailBlockedError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc