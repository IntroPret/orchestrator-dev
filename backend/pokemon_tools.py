from database import pool


# CLAUDE TOOLS
GET_POKEMON_DETAILS_TOOLS = {
    "name": "get_pokemon_details",
    "description": (
        "Fetch details for one Kanto Pokémon (#1–#151) by name. "
        "Call this when the user asks about a specific Pokémon's types, "
        "base stats, abilities, or ability effect descriptions. "
        "The name is trimmed and converted to lowercase before lookup. "
        "Returns JSON with the Pokémon database row and its abilities "
        "(name, short effect, and whether each ability is hidden). "
        "Returns an error if the Pokémon is not found. "
        "This tool does not calculate type weaknesses or compare multiple "
        "Pokémon; use the relevant dedicated tool for those questions."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "pokemon_name": {
                "type": "string",
                "description": "The Pokémon's name, such as pikachu.",
            },
        },
        "required": ["pokemon_name"],
        "additionalProperties": False,
    },
    "strict": True
}

GET_POKEMON_WEAKNESSES_TOOLS = {
    "name": "get_pokemon_weaknesses",
    "description": (
        "Fetch one Kanto Pokémon's non-neutral type matchups. "
        "Call this when the user asks which types are super effective "
        "against, resisted by, or ineffective against a Pokémon. "
        "Returns JSON with the Pokémon name and matchup entries containing "
        "the attacking type and damage multiplier. Neutral 1× matchups are "
        "excluded. The name is trimmed and converted to lowercase before "
        "lookup. Returns an error if no matchup rows are found. "
        "This tool does not return base stats or abilities; use "
        "get_pokemon_details for those."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "pokemon_name": {
                "type": "string",
                "description": "The Pokémon's name, such as charizard.",
            },
        },
        "required": ["pokemon_name"],
        "additionalProperties": False,
    },
    "strict": True
}

COMPARE_POKEMON_STATS_TOOLS = {
    "name": "compare_pokemon_stats",
    "description": (
        "Fetch base stats for one to five Kanto Pokémon (#1–#151). "
        "Call this when the user asks to compare Pokémon or visualize "
        "their base stats. Names are trimmed, converted to lowercase, "
        "and duplicates are removed; at most five names are looked up. "
        "Returns JSON with a stats list containing each found Pokémon's "
        "name, HP, Attack, Defense, Special Attack, Special Defense, and "
        "Speed, plus a not_found list for names absent from the database. "
        "Results are ordered by Pokédex ID, not by the input order. "
        "This tool does not return abilities or type matchups; use the "
        "corresponding dedicated tool for those questions."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "pokemon_names": {
                "type": "array",
                "items": {"type": "string"},
                "description": "One to five Pokémon names.",
            },
        },
        "required": ["pokemon_names"],
        "additionalProperties": False,
    },
    "strict": True
}

TOOL_SCHEMAS = [
    GET_POKEMON_DETAILS_TOOLS,
    GET_POKEMON_WEAKNESSES_TOOLS,
    COMPARE_POKEMON_STATS_TOOLS,
]


def get_pokemon_details(pokemon_name: str) -> dict:
    """Fetches a Pokémon's types, base stats, and abilities with effect descriptions."""
    name = pokemon_name.strip().lower()
    with pool.connection() as conn:
        pokemon = conn.execute(
            "SELECT * FROM pokemon WHERE name = %s",
            (name,),
        ).fetchone()

        if not pokemon:
            return {"error": f"Pokémon '{name}' not found in the Kanto (1-151) Pokédex."}

        abilities = conn.execute(
            """
            SELECT a.name, a.short_effect, pa.is_hidden
            FROM pokemon_abilities pa
            JOIN abilities a ON a.id = pa.ability_id
            WHERE pa.pokemon_id = %s
            ORDER BY pa.is_hidden ASC, a.name ASC
            """,
            (pokemon["id"],),
        ).fetchall()

    return {"pokemon": pokemon, "abilities": abilities}


def get_pokemon_weaknesses(pokemon_name: str) -> dict:
    """Fetches all type weaknesses (2x, 4x), resistances (0.5x, 0.25x), and immunities (0x) for a Pokémon."""
    name = pokemon_name.strip().lower()
    with pool.connection() as conn:
        rows = conn.execute(
            """
            SELECT attacking_type, damage_multiplier::float
            FROM vw_pokemon_weaknesses
            WHERE pokemon_name = %s AND damage_multiplier != 1.00
            ORDER BY damage_multiplier DESC, attacking_type ASC
            """,
            (name,),
        ).fetchall()

    if not rows:
        return {"error": f"No matchup data found for '{name}'."}

    return {"pokemon": name, "matchups": rows}


def compare_pokemon_stats(pokemon_names: list[str]) -> dict:
    """Fetches base stats for one or more Pokémon so they can be compared or charted."""
    cleaned = list(dict.fromkeys(n.strip().lower() for n in pokemon_names if n.strip()))[:5]
    if not cleaned:
        return {"stats": [], "not_found": []}

    with pool.connection() as conn:
        rows = conn.execute(
            """
            SELECT name AS pokemon, hp, attack, defense, sp_atk, sp_def, speed
            FROM pokemon
            WHERE name = ANY(%s)
            ORDER BY id ASC
            """,
            (cleaned,),
        ).fetchall()

    found_names = {row["pokemon"] for row in rows}
    missing = [name for name in cleaned if name not in found_names]
    return {"stats": rows, "not_found": missing}

TOOL_REGISTRY = {
    "get_pokemon_details": get_pokemon_details,
    "get_pokemon_weaknesses": get_pokemon_weaknesses,
    "compare_pokemon_stats": compare_pokemon_stats,
}
