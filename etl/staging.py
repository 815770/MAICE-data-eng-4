"""Extracción: copia a DuckDB solo las columnas necesarias de cada fuente, con tipos y texto limpio."""
import json

from . import config


def _csv(name):
    return f"read_csv('{config.TRANSFERMARKT / name}', header=true, sample_size=-1)"


def _ofb_table(name):
    manifest = json.loads((config.OPENFOOTBALLBASE / 'manifest.json').read_text())
    return f"read_parquet('{config.OPENFOOTBALLBASE / manifest['tables'][name]['path']}')"


def run(con):
    con.execute(f"""
        CREATE OR REPLACE TABLE stg_games AS
        SELECT game_id, competition_id, round AS round_name, date AS game_date,
               home_club_id, away_club_id, home_club_goals, away_club_goals, attendance,
               clean_text(stadium) AS stadium, clean_text(referee) AS referee,
               clean_text(home_club_name) AS home_club_name, clean_text(away_club_name) AS away_club_name
        FROM {_csv('games.csv')}""")

    con.execute(f"""
        CREATE OR REPLACE TABLE stg_appearances AS
        SELECT appearance_id, game_id, player_id, player_club_id, clean_text(player_name) AS player_name,
               yellow_cards, red_cards, goals, assists, minutes_played
        FROM {_csv('appearances.csv')}""")

    con.execute(f"""
        CREATE OR REPLACE TABLE stg_players AS
        SELECT player_id, clean_text(name) AS name, CAST(date_of_birth AS DATE) AS birth_date,
               clean_text(country_of_citizenship) AS nationality,
               CASE WHEN position = 'Missing' THEN NULL ELSE clean_text(position) END AS position,
               clean_text(sub_position) AS sub_position, clean_text(foot) AS foot,
               CASE WHEN height_in_cm BETWEEN {config.HEIGHT_RANGE_CM[0]} AND {config.HEIGHT_RANGE_CM[1]}
                    THEN CAST(height_in_cm AS INTEGER) END AS height_cm
        FROM {_csv('players.csv')}""")

    con.execute(f"""
        CREATE OR REPLACE TABLE stg_clubs AS
        SELECT club_id, clean_text(name) AS name, clean_text(domestic_competition_id) AS domestic_competition_id
        FROM {_csv('clubs.csv')}""")

    con.execute(f"""
        CREATE OR REPLACE TABLE stg_competitions AS
        SELECT competition_id, clean_text(name) AS name, clean_text(type) AS type,
               clean_text(country_name) AS country_name
        FROM {_csv('competitions.csv')}""")

    # Clubes de OpenFootballBase con id de Transfermarkt; los ids repetidos se descartan
    con.execute(f"""
        CREATE OR REPLACE TABLE stg_ofb_club AS
        SELECT TRY_CAST(transfermarkt_id AS BIGINT) AS tm_club_id,
               any_value(clean_text(wikipedia_title)) AS wikipedia_title,
               any_value(clean_text(name_en)) AS name_en,
               any_value(clean_text(city)) AS city,
               any_value(clean_text(country)) AS country,
               any_value(upper(clean_text(country_iso))) AS country_iso,
               any_value(clean_text(stadium)) AS stadium,
               any_value(lat) AS lat, any_value(lon) AS lon
        FROM {_ofb_table('club')}
        WHERE TRY_CAST(transfermarkt_id AS BIGINT) IS NOT NULL
        GROUP BY 1
        HAVING count(*) = 1""")

    # Hora de inicio por (club local, fecha); se descartan los casos con horas contradictorias
    con.execute(f"""
        CREATE OR REPLACE TABLE stg_ofb_kickoff AS
        SELECT home_club AS wikipedia_title, match_date, any_value(kickoff) AS kickoff
        FROM (SELECT clean_text(home_club) AS home_club, match_date, clean_text(kickoff) AS kickoff
              FROM {_ofb_table('match')}
              WHERE clean_text(home_club) IS NOT NULL AND kickoff_minutes(clean_text(kickoff)) IS NOT NULL)
        GROUP BY 1, 2
        HAVING count(DISTINCT kickoff) = 1""")

    con.execute(f"""
        CREATE OR REPLACE TABLE stg_stations AS
        SELECT id AS station, name, upper(country) AS country_iso, latitude, longitude, timezone,
               norm(regexp_extract(name, '^[^/,(]+')) AS city_key
        FROM read_parquet('{config.METEOSTAT / 'stations.parquet'}')
        WHERE latitude IS NOT NULL AND longitude IS NOT NULL AND timezone IS NOT NULL""")

    con.execute(f"""
        CREATE OR REPLACE TABLE ref_coco AS
        SELECT * FROM read_csv('{config.REFERENCE / 'meteostat_coco.csv'}', header=true)""")
