"""Reverse ETL: calcula insights analíticos en el Data Mart y los escribe
en el esquema operacional `ops` (misma BD o una distinta).

Uso:  python part5/reverse_etl.py
Variables de entorno:
  MART_URL  conexión al Data Mart   (por defecto postgresql://postgres:postgres@localhost:5432/football)
  OPS_URL   conexión a la BD operacional (por defecto, igual que MART_URL)
Es idempotente: TRUNCATE + COPY dentro de una transacción por tabla.
"""
import os
import time

import psycopg

MART_URL = os.getenv("MART_URL", "postgresql://postgres:postgres@localhost:5432/football")
OPS_URL = os.getenv("OPS_URL", MART_URL)
MIN_AWAY_MINUTES = 900   # mínimo de minutos como visitante para entrar en el ranking
MIN_MATCHES_BUCKET = 15  # mínimo de partidos con/sin clima adverso por club

# Clima adverso: viento >= 29 km/h, lluvia >= 2.5 mm, o temperatura < 5 / >= 28 °C.
ADVERSE_SQL = """COALESCE(
    w.wind_speed_kmh >= 29 OR w.precipitation_mm >= 2.5
    OR w.temperature_c < 5 OR w.temperature_c >= 28, FALSE)"""

DDL = """
CREATE SCHEMA IF NOT EXISTS ops;

CREATE TABLE IF NOT EXISTS ops.player_away_per90 (
    player_key     int PRIMARY KEY,
    tm_player_id   int,
    player_name    varchar,
    position       varchar,
    away_apps      int,
    away_minutes   int,
    away_goals     int,
    away_assists   int,
    goals_per_90   numeric(7,4),
    assists_per_90 numeric(7,4),
    rank_away      int,
    refreshed_at   timestamptz DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ops.club_adverse_weather (
    club_key          int PRIMARY KEY,
    tm_club_id        int,
    club_name         varchar,
    domestic_league   varchar,
    adverse_matches   int,
    goals_pg_adverse  numeric(6,3),
    normal_matches    int,
    goals_pg_normal   numeric(6,3),
    delta_goals_pg    numeric(6,3),
    refreshed_at      timestamptz DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ops.reverse_etl_log (
    run_at       timestamptz DEFAULT now(),
    table_name   varchar,
    rows_written int,
    seconds      numeric(8,2)
);
"""

PLAYER_AWAY = {
    "table": "player_away_per90",
    "cols": ["player_key", "tm_player_id", "player_name", "position", "away_apps",
             "away_minutes", "away_goals", "away_assists", "goals_per_90",
             "assists_per_90", "rank_away"],
    "sql": """
        SELECT p.player_key, p.tm_player_id, p.name, p."position",
               COUNT(*), SUM(a.minutes_played), SUM(a.goals), SUM(a.assists),
               ROUND(90.0 * SUM(a.goals)   / SUM(a.minutes_played), 4),
               ROUND(90.0 * SUM(a.assists) / SUM(a.minutes_played), 4),
               RANK() OVER (ORDER BY 90.0 * SUM(a.goals) / SUM(a.minutes_played) DESC)
        FROM fact_appearance a
        JOIN dim_player p ON p.player_key = a.player_key
        WHERE a.club_key <> a.home_club_key AND a.minutes_played > 0
        GROUP BY p.player_key, p.tm_player_id, p.name, p."position"
        HAVING SUM(a.minutes_played) >= %(min_minutes)s
    """,
}

CLUB_ADVERSE = {
    "table": "club_adverse_weather",
    "cols": ["club_key", "tm_club_id", "club_name", "domestic_league",
             "adverse_matches", "goals_pg_adverse", "normal_matches",
             "goals_pg_normal", "delta_goals_pg"],
    "sql": f"""
        WITH tg AS (
            SELECT home_club_key AS club_key, home_club_goals AS goals, weather_key FROM fact_game
            UNION ALL
            SELECT away_club_key, away_club_goals, weather_key FROM fact_game
        ),
        tw AS (
            SELECT tg.club_key, tg.goals, {ADVERSE_SQL} AS adverse
            FROM tg JOIN dim_weather w ON w.weather_key = tg.weather_key
        ),
        agg AS (
            SELECT club_key,
                   COUNT(*) FILTER (WHERE adverse)       AS n_adv,
                   AVG(goals) FILTER (WHERE adverse)     AS g_adv,
                   COUNT(*) FILTER (WHERE NOT adverse)   AS n_norm,
                   AVG(goals) FILTER (WHERE NOT adverse) AS g_norm
            FROM tw GROUP BY club_key
        )
        SELECT c.club_key, c.tm_club_id, c.name, c.domestic_league,
               n_adv, ROUND(g_adv, 3), n_norm, ROUND(g_norm, 3), ROUND(g_adv - g_norm, 3)
        FROM agg JOIN dim_club c ON c.club_key = agg.club_key
        WHERE c.name <> 'Unknown'
          AND n_adv >= %(min_matches)s AND n_norm >= %(min_matches)s
    """,
}


def run():
    params = {"min_minutes": MIN_AWAY_MINUTES, "min_matches": MIN_MATCHES_BUCKET}
    with psycopg.connect(MART_URL) as mart, psycopg.connect(OPS_URL) as ops:
        with ops.cursor() as cur:
            cur.execute(DDL)
        ops.commit()

        for job in (PLAYER_AWAY, CLUB_ADVERSE):
            t0 = time.perf_counter()
            with mart.cursor() as cur:
                cur.execute(job["sql"], params)
                rows = cur.fetchall()
            with ops.cursor() as cur:
                cur.execute(f"TRUNCATE ops.{job['table']}")
                cols = ", ".join(job["cols"])
                with cur.copy(f"COPY ops.{job['table']} ({cols}) FROM STDIN") as cp:
                    for row in rows:
                        cp.write_row(row)
                secs = round(time.perf_counter() - t0, 2)
                cur.execute(
                    "INSERT INTO ops.reverse_etl_log (table_name, rows_written, seconds) "
                    "VALUES (%s, %s, %s)",
                    (job["table"], len(rows), secs),
                )
            ops.commit()
            print(f"ops.{job['table']}: {len(rows)} filas en {secs} s")


if __name__ == "__main__":
    run()