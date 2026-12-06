from database import pool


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
    cleaned = list(dict.fromkeys(n.strip().lower() for n in pokemon_names if n.strip()))[:6]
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
