import logging
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("pokedex_orchestrator")

MODEL_FALLBACK_CHAIN = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
READONLY_DB_URL = os.environ["READONLY_DATABASE_URL"]
MAX_TOOL_ROUNDS = 3

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(
        retry_options=types.HttpRetryOptions(attempts=1),
        timeout=15_000,
    ),
)
