from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
    return run_chat(req.prompt)