-- ============================================================
-- Capa analítica (Parte 4): vistas reutilizables sobre el Data Mart.
-- Se crean en el esquema "analytics" para no tocar el esquema del DW.
-- ============================================================

CREATE SCHEMA IF NOT EXISTS analytics;

-- Meteorología clasificada: orden de las bandas y definición de "condición adversa".
-- Un partido es adverso si se cumple al menos uno de:
--   * precipitación: lluvia media >= 2,5 mm/h, o condición Meteostat de lluvia (Rain o más intensa),
--     nieve, aguanieve, granizo o tormenta; no cuentan Light Rain ni Rain Shower;
--   * viento: >= 29 km/h (Beaufort 5 o más);
--   * temperatura extrema: < 5 °C o >= 28 °C.
-- Si falta un componente (p. ej. precipitación NULL) no se presupone ni bueno ni malo: solo cuenta
-- lo que se ha medido.
CREATE OR REPLACE VIEW analytics.v_weather AS
WITH w AS (
    SELECT d.*,
           (d.rain_band LIKE 'Lluvia moderada%' OR d.rain_band LIKE 'Lluvia fuerte%'
            OR d.condition IN ('Rain', 'Heavy Rain', 'Heavy Rain Shower', 'Freezing Rain',
                               'Sleet', 'Heavy Sleet', 'Sleet Shower', 'Hail',
                               'Light Snowfall', 'Snowfall', 'Heavy Snowfall', 'Snow Shower',
                               'Thunderstorm', 'Heavy Thunderstorm', 'Storm'))  AS adverse_precip,
           (d.wind_band LIKE 'Fuerte%' OR d.wind_band LIKE 'Muy fuerte%')        AS adverse_wind,
           (d.temp_band LIKE 'Muy frío%' OR d.temp_band LIKE 'Caluroso%')         AS adverse_temp
    FROM dim_weather d
)
SELECT w.weather_key, w.condition, w.temperature_c, w.humidity_pct, w.wind_speed_kmh,
       w.precipitation_mm, w.temp_band, w.rain_band, w.wind_band,
       CASE WHEN w.temp_band LIKE 'Muy frío%' THEN 1 WHEN w.temp_band LIKE 'Frío%' THEN 2
            WHEN w.temp_band LIKE 'Templado%' THEN 3 WHEN w.temp_band LIKE 'Cálido%' THEN 4
            WHEN w.temp_band LIKE 'Caluroso%' THEN 5 END                          AS temp_order,
       CASE WHEN w.rain_band = 'Sin lluvia' THEN 1 WHEN w.rain_band LIKE 'Lluvia débil%' THEN 2
            WHEN w.rain_band LIKE 'Lluvia moderada%' THEN 3
            WHEN w.rain_band LIKE 'Lluvia fuerte%' THEN 4 END                     AS rain_order,
       CASE WHEN w.wind_band LIKE 'Calma%' THEN 1 WHEN w.wind_band LIKE 'Moderado%' THEN 2
            WHEN w.wind_band LIKE 'Fuerte%' THEN 3 WHEN w.wind_band LIKE 'Muy fuerte%' THEN 4 END
                                                                                  AS wind_order,
       coalesce(w.adverse_precip, false) AS adverse_precip,
       coalesce(w.adverse_wind, false)   AS adverse_wind,
       coalesce(w.adverse_temp, false)   AS adverse_temp,
       coalesce(w.adverse_precip OR w.adverse_wind OR w.adverse_temp, false) AS is_adverse,
       CASE WHEN (coalesce(w.adverse_precip, false)::int + coalesce(w.adverse_wind, false)::int
                  + coalesce(w.adverse_temp, false)::int) > 1 THEN 'Varias'
            WHEN w.adverse_precip THEN 'Precipitación'
            WHEN w.adverse_wind   THEN 'Viento fuerte'
            WHEN w.adverse_temp   THEN 'Temperatura extrema'
            ELSE 'Normal' END                                                     AS adverse_type
FROM w;

-- Un partido visto desde cada club (dos filas por partido): goles a favor y en contra, local/visitante.
CREATE OR REPLACE VIEW analytics.v_club_match AS
SELECT g.game_key, g.date_key, g.competition_key, g.weather_key, g.stadium_key, g.attendance,
       g.home_club_key AS club_key, g.away_club_key AS opponent_club_key, true AS is_home,
       g.home_club_goals AS goals_for, g.away_club_goals AS goals_against
FROM fact_game g
UNION ALL
SELECT g.game_key, g.date_key, g.competition_key, g.weather_key, g.stadium_key, g.attendance,
       g.away_club_key, g.home_club_key, false,
       g.away_club_goals, g.home_club_goals
FROM fact_game g;
