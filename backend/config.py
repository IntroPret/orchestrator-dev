import logging
import os

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("pokedex_orchestrator")

CLAUDE_MODEL = os.environ["CLAUDE_MODEL"]
READONLY_DB_URL = os.environ["READONLY_DATABASE_URL"]
MAX_TOOL_ROUNDS = 3

client = Anthropic(
    api_key=os.environ["ANTHROPIC_API_KEY"],
    timeout=15.0,
)