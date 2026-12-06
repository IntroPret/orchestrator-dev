import os
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, urlunparse
import requests
import psycopg
from dotenv import load_dotenv

load_dotenv()

BASE_URL = "https://pokeapi.co/api/v2"
READONLY_USER = "pokedex_readonly"
READONLY_PASS = "readonly_practice_pass"

ALL_TYPES = [
    "normal", "fire", "water", "electric", "grass", "ice",
    "fighting", "poison", "ground", "flying", "psychic", "bug",
    "rock", "ghost", "dragon", "dark", "steel", "fairy",
]

SCHEMA_SQL = f"""
CREATE TABLE IF NOT EXISTS pokemon (
  id INT PRIMARY KEY,
  name TEXT UNIQUE NOT NULL,
  type_1 TEXT NOT NULL,
  type_2 TEXT,
  hp INT NOT NULL,
  attack INT NOT NULL,
  defense INT NOT NULL,
  sp_atk INT NOT NULL,
  sp_def INT NOT NULL,
  speed INT NOT NULL,
  sprite_url TEXT
);

CREATE TABLE IF NOT EXISTS abilities (
  id SERIAL PRIMARY KEY,
  name TEXT UNIQUE NOT NULL,
  short_effect TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pokemon_abilities (
  pokemon_id INT REFERENCES pokemon(id) ON DELETE CASCADE,
  ability_id INT REFERENCES abilities(id) ON DELETE CASCADE,
  is_hidden BOOLEAN NOT NULL DEFAULT FALSE,
  PRIMARY KEY (pokemon_id, ability_id)
);

CREATE TABLE IF NOT EXISTS type_efficacy (
  attacking_type TEXT NOT NULL,
  defending_type TEXT NOT NULL,
  multiplier NUMERIC(3, 2) NOT NULL,
  PRIMARY KEY (attacking_type, defending_type)
);

CREATE OR REPLACE VIEW vw_pokemon_weaknesses AS
SELECT
  p.id AS pokemon_id,
  p.name AS pokemon_name,
  p.type_1,
  p.type_2,
  t1.attacking_type,
  (t1.multiplier * COALESCE(t2.multiplier, 1.0))::NUMERIC(4, 2) AS damage_multiplier
FROM pokemon p
JOIN type_efficacy t1 ON t1.defending_type = p.type_1
LEFT JOIN type_efficacy t2 ON t2.defending_type = p.type_2
  AND t2.attacking_type = t1.attacking_type;

DO $$
BEGIN
  CREATE ROLE {READONLY_USER} WITH LOGIN PASSWORD '{READONLY_PASS}';
EXCEPTION WHEN duplicate_object THEN
  ALTER ROLE {READONLY_USER} WITH PASSWORD '{READONLY_PASS}';
END
$$;

DO $$
BEGIN
  EXECUTE format('GRANT CONNECT ON DATABASE %I TO {READONLY_USER}', current_database());
END
$$;

GRANT USAGE ON SCHEMA public TO {READONLY_USER};
GRANT SELECT ON ALL TABLES IN SCHEMA public TO {READONLY_USER};
"""

session = requests.Session()
ability_id_cache: dict[str, int] = {}


def fetch_json(url: str) -> dict:
    res = session.get(url, timeout=15)
    res.raise_for_status()
    return res.json()


def save_readonly_url_to_env(db_url: str) -> None:
    parsed = urlparse(db_url)
    host_part = parsed.netloc.split("@")[-1]
    readonly_url = urlunparse(
        parsed._replace(netloc=f"{READONLY_USER}:{READONLY_PASS}@{host_part}")
    )

    env_path = ".env"
    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = [
                line for line in f.read().splitlines()
                if not line.startswith("READONLY_DATABASE_URL=")
            ]
    lines.append(f'READONLY_DATABASE_URL="{readonly_url}"')
    with open(env_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def seed_type_chart(cur: psycopg.Cursor) -> None:
    print("Seeding 18x18 type chart...")
    for defending_type in ALL_TYPES:
        data = fetch_json(f"{BASE_URL}/type/{defending_type}")
        multipliers = {t: 1.0 for t in ALL_TYPES}

        relations = data["damage_relations"]
        for t in relations["double_damage_from"]:
            multipliers[t["name"]] = 2.0
        for t in relations["half_damage_from"]:
            multipliers[t["name"]] = 0.5
        for t in relations["no_damage_from"]:
            multipliers[t["name"]] = 0.0

        for attacking_type, mult in multipliers.items():
            cur.execute(
                """
                INSERT INTO type_efficacy (attacking_type, defending_type, multiplier)
                VALUES (%s, %s, %s)
                ON CONFLICT (attacking_type, defending_type)
                DO UPDATE SET multiplier = EXCLUDED.multiplier
                """,
                (attacking_type, defending_type, mult),
            )


def get_or_create_ability(cur: psycopg.Cursor, name: str, url: str) -> int:
    if name in ability_id_cache:
        return ability_id_cache[name]

    data = fetch_json(url)
    en_entry = next(
        (e for e in data["effect_entries"] if e["language"]["name"] == "en"),
        None,
    )
    short_effect = en_entry["short_effect"] if en_entry else "No description available."

    cur.execute(
        """
        INSERT INTO abilities (name, short_effect)
        VALUES (%s, %s)
        ON CONFLICT (name) DO UPDATE SET short_effect = EXCLUDED.short_effect
        RETURNING id
        """,
        (name, short_effect),
    )
    ability_id = cur.fetchone()[0]
    ability_id_cache[name] = ability_id
    return ability_id


def main() -> None:
    db_url = os.environ["DATABASE_URL"]

    with psycopg.connect(db_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            print("Creating tables, view, and read-only role...")
            cur.execute(SCHEMA_SQL)
            save_readonly_url_to_env(db_url)

            seed_type_chart(cur)

            print("Fetching first 151 Pokémon from PokéAPI...")
            with ThreadPoolExecutor(max_workers=10) as executor:
                pokemon_list = list(
                    executor.map(
                        lambda pid: fetch_json(f"{BASE_URL}/pokemon/{pid}"),
                        range(1, 152),
                    )
                )

            print("Inserting Pokémon and abilities into PostgreSQL...")
            for p in pokemon_list:
                stats = {s["stat"]["name"]: s["base_stat"] for s in p["stats"]}
                types = sorted(p["types"], key=lambda t: t["slot"])
                type_1 = types[0]["type"]["name"]
                type_2 = types[1]["type"]["name"] if len(types) > 1 else None

                cur.execute(
                    """
                    INSERT INTO pokemon (
                        id, name, type_1, type_2,
                        hp, attack, defense, sp_atk, sp_def, speed, sprite_url
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        type_1 = EXCLUDED.type_1,
                        type_2 = EXCLUDED.type_2,
                        hp = EXCLUDED.hp,
                        attack = EXCLUDED.attack,
                        defense = EXCLUDED.defense,
                        sp_atk = EXCLUDED.sp_atk,
                        sp_def = EXCLUDED.sp_def,
                        speed = EXCLUDED.speed,
                        sprite_url = EXCLUDED.sprite_url
                    """,
                    (
                        p["id"], p["name"], type_1, type_2,
                        stats["hp"], stats["attack"], stats["defense"],
                        stats["special-attack"], stats["special-defense"],
                        stats["speed"], p["sprites"]["front_default"],
                    ),
                )

                for ab in p["abilities"]:
                    ability_id = get_or_create_ability(
                        cur, ab["ability"]["name"], ab["ability"]["url"]
                    )
                    cur.execute(
                        """
                        INSERT INTO pokemon_abilities (pokemon_id, ability_id, is_hidden)
                        VALUES (%s, %s, %s)
                        ON CONFLICT (pokemon_id, ability_id)
                        DO UPDATE SET is_hidden = EXCLUDED.is_hidden
                        """,
                        (p["id"], ability_id, ab["is_hidden"]),
                    )

    print("Done! All 151 Pokémon are seeded and READONLY_DATABASE_URL is saved in .env.")


if __name__ == "__main__":
    main()