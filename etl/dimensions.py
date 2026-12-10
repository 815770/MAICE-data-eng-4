"""Dimensiones (salvo dim_weather, en weather.py). Claves sustitutas deterministas (orden por clave natural)."""
from . import config

U = config.UNKNOWN_LABEL


def dim_date(con):
    con.execute("""
        CREATE OR REPLACE TABLE dim_date AS
        SELECT CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key,
               CAST(d AS DATE) AS full_date,
               year(d) AS year, quarter(d) AS quarter, month(d) AS month,
               strftime(d, '%B') AS month_name, strftime(d, '%A') AS day_of_week,
               isodow(d) IN (6, 7) AS is_weekend,
               season_label(d) AS season
        FROM (SELECT unnest(generate_series(min(game_date), max(game_date), INTERVAL 1 DAY)) AS d
              FROM stg_games)""")


def dim_competition(con):
    # Las competiciones que aparecen en partidos pero no en competitions.csv son miembros desconocidos
    con.execute(f"""
        CREATE OR REPLACE TABLE dim_competition AS
        SELECT row_number() OVER (ORDER BY id) AS competition_key, id AS tm_competition_id,
               coalesce(pretty_slug(c.name), '{U}') AS name, c.type
        FROM (SELECT competition_id AS id FROM stg_competitions
              UNION SELECT competition_id FROM stg_games) ids
        LEFT JOIN stg_competitions c ON c.competition_id = ids.id""")


def dim_club(con):
    con.execute("""
        CREATE OR REPLACE TEMP TABLE club_ids AS
        SELECT club_id AS id FROM stg_clubs
        UNION SELECT home_club_id FROM stg_games
        UNION SELECT away_club_id FROM stg_games
        UNION SELECT player_club_id FROM stg_appearances""")

    # Nombre más frecuente en games.csv para clubes que no están en clubs.csv
    con.execute("""
        CREATE OR REPLACE TEMP TABLE club_game_name AS
        SELECT id, mode(name) AS name FROM (
            SELECT home_club_id AS id, home_club_name AS name FROM stg_games
            UNION ALL SELECT away_club_id, away_club_name FROM stg_games)
        WHERE name IS NOT NULL GROUP BY id""")

    # Última liga nacional en la que jugó el club (para clubes fuera de clubs.csv)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE club_last_league AS
        SELECT id, arg_max(competition_id, game_date) AS competition_id FROM (
            SELECT g.home_club_id AS id, g.competition_id, g.game_date FROM stg_games g
            UNION ALL SELECT g.away_club_id, g.competition_id, g.game_date FROM stg_games g)
        JOIN stg_competitions c USING (competition_id)
        WHERE c.type = 'domestic_league'
        GROUP BY id""")

    # País de la copa nacional más reciente que jugó el club (solo si siempre fue del mismo país)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE club_cup_country AS
        SELECT id, any_value(c.country_name) AS country FROM (
            SELECT g.home_club_id AS id, g.competition_id FROM stg_games g
            UNION ALL SELECT g.away_club_id, g.competition_id FROM stg_games g)
        JOIN stg_competitions c USING (competition_id)
        WHERE c.type = 'domestic_cup' AND c.country_name IS NOT NULL
        GROUP BY id HAVING count(DISTINCT c.country_name) = 1""")

    # País de OpenFootballBase traducido a la nomenclatura de Transfermarkt, deducido de los clubes
    # presentes en ambas fuentes; solo si al menos el 95 % coincide (p. ej. "United Kingdom" no se traduce)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE country_map AS
        WITH pairs AS (
            SELECT o.country AS ofb_country, tc.country_name AS tm_country, count(*) AS n
            FROM stg_clubs c
            JOIN stg_competitions tc ON tc.competition_id = c.domestic_competition_id
            JOIN stg_ofb_club o ON o.tm_club_id = c.club_id
            WHERE o.country IS NOT NULL AND tc.country_name IS NOT NULL
            GROUP BY ALL)
        SELECT ofb_country, arg_max(tm_country, n) AS tm_country
        FROM pairs GROUP BY ofb_country
        HAVING max(n) >= 0.95 * sum(n)""")

    con.execute(f"""
        CREATE OR REPLACE TABLE dim_club AS
        SELECT row_number() OVER (ORDER BY i.id) AS club_key, i.id AS tm_club_id,
               coalesce(c.name, gn.name, o.name_en, '{U}') AS name,
               coalesce(dc.country_name, lc.country_name, cc.country, cm.tm_country) AS country,
               pretty_slug(coalesce(dc.name, lc.name)) AS domestic_league
        FROM club_ids i
        LEFT JOIN stg_clubs c ON c.club_id = i.id
        LEFT JOIN stg_competitions dc ON dc.competition_id = c.domestic_competition_id
        LEFT JOIN club_last_league ll ON ll.id = i.id
        LEFT JOIN stg_competitions lc ON lc.competition_id = ll.competition_id AND dc.competition_id IS NULL
        LEFT JOIN club_cup_country cc ON cc.id = i.id
        LEFT JOIN club_game_name gn ON gn.id = i.id
        LEFT JOIN stg_ofb_club o ON o.tm_club_id = i.id
        LEFT JOIN country_map cm ON cm.ofb_country = o.country""")


def dim_player(con):
    # Jugadores de appearances.csv que no están en players.csv: nombre de la propia aparición
    con.execute(f"""
        CREATE OR REPLACE TABLE dim_player AS
        SELECT row_number() OVER (ORDER BY id) AS player_key, id AS tm_player_id,
               coalesce(p.name, a.name, '{U}') AS name,
               p.birth_date, p.nationality, p.position, p.sub_position, p.foot, p.height_cm
        FROM (SELECT player_id AS id FROM stg_players UNION SELECT player_id FROM stg_appearances) ids
        LEFT JOIN stg_players p ON p.player_id = ids.id
        LEFT JOIN (SELECT player_id, mode(player_name) AS name FROM stg_appearances GROUP BY 1) a
               ON a.player_id = ids.id""")


def dim_referee(con):
    con.execute("""
        CREATE OR REPLACE TABLE dim_referee AS
        SELECT row_number() OVER (ORDER BY referee) AS referee_key, referee AS name
        FROM (SELECT DISTINCT referee FROM stg_games WHERE referee IS NOT NULL)""")


def dim_stadium(con):
    # Ciudad y país solo si el estadio del partido es el estadio del club local según OpenFootballBase
    # y todos los clubes locales confirmados coinciden en la ciudad.
    con.execute("""
        CREATE OR REPLACE TEMP TABLE stadium_confirmed AS
        SELECT DISTINCT g.stadium, o.city, dc.country
        FROM stg_games g
        JOIN stg_ofb_club o ON o.tm_club_id = g.home_club_id
        JOIN dim_club dc ON dc.tm_club_id = g.home_club_id
        WHERE g.stadium IS NOT NULL AND o.stadium IS NOT NULL AND (
              jaro_winkler_similarity(norm(g.stadium), norm(o.stadium)) >= 0.9
              OR stadium_core(g.stadium) = stadium_core(o.stadium)
              OR (length(stadium_core(o.stadium)) >= 4
                  AND ' ' || stadium_core(g.stadium) || ' ' LIKE '% ' || stadium_core(o.stadium) || ' %'))""")
    con.execute("""
        CREATE OR REPLACE TABLE dim_stadium AS
        SELECT row_number() OVER (ORDER BY s.stadium) AS stadium_key, s.stadium AS stadium_name,
               CASE WHEN count(DISTINCT norm(c.city)) = 1 THEN any_value(c.city) END AS city,
               CASE WHEN count(DISTINCT c.country) = 1 THEN any_value(c.country) END AS country
        FROM (SELECT DISTINCT stadium FROM stg_games WHERE stadium IS NOT NULL) s
        LEFT JOIN stadium_confirmed c ON c.stadium = s.stadium
        GROUP BY s.stadium""")


def run(con):
    dim_date(con)
    dim_competition(con)
    dim_club(con)
    dim_player(con)
    dim_referee(con)
    dim_stadium(con)
