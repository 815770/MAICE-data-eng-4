"""API REST de solo lectura sobre los insights del esquema `ops`.

Arranque:  uvicorn part5.api:app --reload --port 8000
Docs interactivas: http://localhost:8000/docs
"""
import os

import psycopg
from fastapi import FastAPI, HTTPException, Query
from psycopg.rows import dict_row

OPS_URL = os.getenv("OPS_URL", os.getenv("MART_URL", "postgresql://postgres:postgres@localhost:5432/football"))

app = FastAPI(title="Football Data Mart - Insights API", version="1.0")


def fetch(sql, params=()):
    with psycopg.connect(OPS_URL, row_factory=dict_row) as conn:
        return conn.execute(sql, params).fetchall()


@app.get("/health")
def health():
    rows = fetch("SELECT table_name, rows_written, run_at FROM ops.reverse_etl_log "
                 "ORDER BY run_at DESC LIMIT 2")
    return {"status": "ok", "last_runs": rows}


@app.get("/players/away-top")
def away_top(limit: int = Query(20, ge=1, le=200),
             min_minutes: int = Query(900, ge=0)):
    return fetch(
        "SELECT player_key, player_name, position, away_apps, away_minutes, "
        "away_goals, goals_per_90, assists_per_90, rank_away "
        "FROM ops.player_away_per90 WHERE away_minutes >= %s "
        "ORDER BY goals_per_90 DESC, away_minutes DESC LIMIT %s",
        (min_minutes, limit),
    )


@app.get("/clubs/weather-impact")
def weather_impact(league: str | None = None, limit: int = Query(20, ge=1, le=200)):
    return fetch(
        "SELECT club_key, club_name, domestic_league, adverse_matches, goals_pg_adverse, "
        "normal_matches, goals_pg_normal, delta_goals_pg "
        "FROM ops.club_adverse_weather "
        "WHERE (%s::text IS NULL OR domestic_league = %s) "
        "ORDER BY delta_goals_pg DESC LIMIT %s",
        (league, league, limit),
    )


@app.get("/clubs/{club_key}/weather-impact")
def club_weather_impact(club_key: int):
    rows = fetch("SELECT * FROM ops.club_adverse_weather WHERE club_key = %s", (club_key,))
    if not rows:
        raise HTTPException(status_code=404, detail="Club sin datos suficientes")
    return rows[0]
