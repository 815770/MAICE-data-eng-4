"""dim_weather: club local (OpenFootballBase) -> estación Meteostat -> observaciones horarias del partido.

0. Solo partidos en el estadio habitual del club local (ver HABITUAL_VENUE_MIN_GAMES en config.py).
1. Candidatas por club: las estaciones más cercanas a sus coordenadas (<= STATION_MAX_KM). Si el club no
   tiene coordenadas, estaciones cuyo nombre empieza exactamente por la ciudad del club, en el mismo país.
2. Ventana por partido: [inicio, inicio + 2 h] si OpenFootballBase da la hora de inicio; si no, 12:00-22:00.
   Las horas son locales y se pasan a UTC (Meteostat publica en UTC) con la zona horaria de la estación.
3. Los Parquet horarios se leen de uno en uno, solo para las estaciones y horas necesarias.
4. Se usa la primera estación candidata con temperatura en la ventana; las demás variables salen de esa
   misma estación y quedan NULL si no las mide.
"""
import time

from . import config


def candidates(con):
    con.execute(f"""
        CREATE OR REPLACE TABLE stg_club_station AS
        WITH clubs AS (
            SELECT o.* FROM stg_ofb_club o
            WHERE o.tm_club_id IN (SELECT home_club_id FROM stg_games)),
        by_coords AS (
            SELECT c.tm_club_id, s.station, haversine_km(c.lat, c.lon, s.latitude, s.longitude) AS km
            FROM clubs c JOIN stg_stations s
              ON abs(s.latitude - c.lat) < 0.5
             AND abs(s.longitude - c.lon) < 0.5 / greatest(cos(radians(c.lat)), 0.1)
            WHERE c.lat IS NOT NULL AND c.lon IS NOT NULL),
        by_city AS (
            SELECT c.tm_club_id, s.station, CAST(NULL AS DOUBLE) AS km
            FROM clubs c JOIN stg_stations s
              ON s.country_iso = c.country_iso AND s.city_key = norm(c.city)
            WHERE (c.lat IS NULL OR c.lon IS NULL) AND norm(c.city) IS NOT NULL)
        SELECT tm_club_id, station, km, method,
               row_number() OVER (PARTITION BY tm_club_id ORDER BY km NULLS LAST, station) AS rank
        FROM (SELECT *, 'coordenadas' AS method FROM by_coords WHERE km <= {config.STATION_MAX_KM}
              UNION ALL SELECT *, 'ciudad' AS method FROM by_city)
        QUALIFY rank <= {config.STATION_CANDIDATES}""")


def windows(con):
    start_h, end_h = config.DAY_WINDOW
    con.execute(f"""
        CREATE OR REPLACE TABLE stg_weather_window AS
        WITH venue_use AS (
            SELECT home_club_id, stadium, count(*) AS n FROM stg_games
            WHERE stadium IS NOT NULL GROUP BY ALL),
        g AS (
            SELECT g.game_id, g.game_date, g.home_club_id, k.kickoff,
                   kickoff_minutes(k.kickoff) AS ko_min, kickoff_utc_offset(k.kickoff) AS ko_offset
            FROM stg_games g
            LEFT JOIN stg_competitions cp USING (competition_id)
            LEFT JOIN venue_use v ON v.home_club_id = g.home_club_id AND v.stadium = g.stadium
            LEFT JOIN stg_ofb_club o ON o.tm_club_id = g.home_club_id
            LEFT JOIN stg_ofb_kickoff k ON k.wikipedia_title = o.wikipedia_title AND k.match_date = g.game_date
            WHERE cp.type IS DISTINCT FROM 'national_team_competition'
              AND (g.stadium IS NULL OR v.n >= {config.HABITUAL_VENUE_MIN_GAMES})),
        local AS (
            SELECT g.game_id, cs.station, cs.rank, s.timezone, g.ko_offset,
                   CASE WHEN g.ko_min IS NOT NULL THEN 'hora de inicio' ELSE 'franja diurna' END AS window_type,
                   CASE WHEN g.ko_min IS NOT NULL
                        THEN date_trunc('hour', CAST(g.game_date AS TIMESTAMP) + to_minutes(g.ko_min))
                        ELSE CAST(g.game_date AS TIMESTAMP) + to_hours({start_h}) END AS start_local,
                   CASE WHEN g.ko_min IS NOT NULL
                        THEN date_trunc('hour', CAST(g.game_date AS TIMESTAMP) + to_minutes(g.ko_min))
                             + to_hours({config.MATCH_WINDOW_HOURS})
                        ELSE CAST(g.game_date AS TIMESTAMP) + to_hours({end_h}) END AS end_local
            FROM g
            JOIN stg_club_station cs ON cs.tm_club_id = g.home_club_id
            JOIN stg_stations s USING (station))
        SELECT game_id, station, rank, window_type,
               CASE WHEN ko_offset IS NOT NULL THEN start_local - to_hours(ko_offset)
                    ELSE timezone('UTC', timezone(timezone, start_local)) END AS start_utc,
               CASE WHEN ko_offset IS NOT NULL THEN end_local - to_hours(ko_offset)
                    ELSE timezone('UTC', timezone(timezone, end_local)) END AS end_utc
        FROM local""")


def observations(con, log=print):
    con.execute("""
        CREATE OR REPLACE TABLE stg_weather_obs (
            game_id BIGINT, station VARCHAR, rank BIGINT, time TIMESTAMP,
            temp DOUBLE, rhum DOUBLE, prcp DOUBLE, wspd DOUBLE, wdir DOUBLE, coco INTEGER)""")
    years = [r[0] for r in con.execute("""
        SELECT DISTINCT y FROM (SELECT year(start_utc) AS y FROM stg_weather_window
                                UNION SELECT year(end_utc) FROM stg_weather_window) ORDER BY y""").fetchall()]
    for y in years:
        path = config.METEOSTAT / 'hourly' / f'{y}.parquet'
        if not path.exists():
            log(f'    aviso: falta {path.name}; los partidos que dependen de ese año quedan sin meteorología')
            continue
        t0 = time.perf_counter()
        con.execute(f"""
            CREATE OR REPLACE TEMP TABLE win_y AS
            SELECT * FROM stg_weather_window WHERE year(start_utc) = {y} OR year(end_utc) = {y}""")
        con.execute(f"""
            INSERT INTO stg_weather_obs
            SELECT w.game_id, w.station, w.rank, h.time, h.temp, h.rhum, h.prcp, h.wspd, h.wdir, h.coco
            FROM (SELECT station, CAST(time AS TIMESTAMP) AS time, temp, rhum, prcp, wspd, wdir, coco
                  FROM read_parquet('{path}')
                  WHERE station IN (SELECT DISTINCT station FROM win_y)) h
            JOIN win_y w ON w.station = h.station AND h.time BETWEEN w.start_utc AND w.end_utc""")
        log(f'    {path.name}: {time.perf_counter() - t0:.1f} s')


def dim_weather(con):
    con.execute("""
        CREATE OR REPLACE TABLE stg_game_weather AS
        -- Aritmética exacta (DECIMAL) y listas ordenadas para que el resultado no dependa del orden
        -- en que DuckDB procesa las filas en paralelo (si no, un 4,5 °C podría redondear a 4 o a 5).
        WITH obs AS (
            SELECT game_id, station, rank, coco,
                   CAST(temp AS DECIMAL(6, 1)) AS temp, CAST(rhum AS DECIMAL(6, 1)) AS rhum,
                   CAST(wspd AS DECIMAL(6, 1)) AS wspd, CAST(prcp AS DECIMAL(6, 1)) AS prcp,
                   CAST(wdir AS INTEGER) AS wdir
            FROM stg_weather_obs),
        coco_mode AS (
            -- Condición más frecuente; en empate, el código menor
            SELECT game_id, station, coco FROM obs WHERE coco IS NOT NULL
            GROUP BY game_id, station, coco
            QUALIFY row_number() OVER (PARTITION BY game_id, station ORDER BY count(*) DESC, coco) = 1),
        agg AS (
            SELECT game_id, station, rank,
                   count(temp) AS n_temp,
                   round(avg(temp)) AS temperature_c,
                   round(avg(rhum)) AS humidity_pct,
                   round(avg(wspd)) AS wind_speed_kmh,
                   CASE WHEN count(wdir) > 0 THEN round((degrees(atan2(
                        list_avg(list_transform(list_sort(list(wdir)), lambda d: sin(radians(d)))),
                        list_avg(list_transform(list_sort(list(wdir)), lambda d: cos(radians(d))))))
                        + 360)) % 360 END AS wind_direction_deg,
                   round(sum(prcp), 1) AS precipitation_mm,
                   avg(prcp) AS prcp_per_hour
            FROM obs GROUP BY ALL),
        chosen AS (
            SELECT * FROM agg WHERE n_temp > 0
            QUALIFY row_number() OVER (PARTITION BY game_id ORDER BY rank) = 1)
        SELECT c.game_id, c.station, cs.method, cs.km, w.window_type,
               CAST(NULL AS INTEGER) AS wmo_code,
               r.condition,
               CAST(c.temperature_c AS INTEGER) AS temperature_c,
               CAST(c.humidity_pct AS INTEGER) AS humidity_pct,
               CAST(c.wind_speed_kmh AS INTEGER) AS wind_speed_kmh,
               CAST(c.wind_direction_deg AS INTEGER) AS wind_direction_deg,
               CAST(c.precipitation_mm AS DECIMAL(5, 1)) AS precipitation_mm,
               temp_band(c.temperature_c) AS temp_band,
               rain_band(c.prcp_per_hour) AS rain_band,
               wind_band(c.wind_speed_kmh) AS wind_band
        FROM chosen c
        JOIN stg_weather_window w USING (game_id, station)
        JOIN stg_games g USING (game_id)
        JOIN stg_club_station cs ON cs.tm_club_id = g.home_club_id AND cs.station = c.station
        LEFT JOIN coco_mode m ON m.game_id = c.game_id AND m.station = c.station
        LEFT JOIN ref_coco r ON r.coco = m.coco""")

    # Un miembro de la dimensión por combinación distinta de condiciones meteorológicas
    attrs = ', '.join(config.TABLES['dim_weather'][1:])
    con.execute(f"""
        CREATE OR REPLACE TABLE dim_weather AS
        SELECT row_number() OVER (ORDER BY {attrs}) AS weather_key, *
        FROM (SELECT DISTINCT {attrs} FROM stg_game_weather)""")
    on = ' AND '.join(f'gw.{a} IS NOT DISTINCT FROM dw.{a}' for a in config.TABLES['dim_weather'][1:])
    con.execute(f"""
        CREATE OR REPLACE TABLE stg_game_weather_key AS
        SELECT gw.game_id, dw.weather_key FROM stg_game_weather gw JOIN dim_weather dw ON {on}""")


def run(con, log=print):
    candidates(con)
    windows(con)
    observations(con, log)
    dim_weather(con)
