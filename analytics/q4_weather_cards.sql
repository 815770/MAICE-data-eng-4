-- Q4. ¿Afectan las condiciones meteorológicas al número de tarjetas mostradas?
-- Técnicas: CTEs, ventana AVG() OVER (PARTITION BY árbitro) para controlar la severidad de cada
-- árbitro, y GROUPING SETS sobre tipo de adversidad y las tres bandas.
-- Tarjetas por partido = suma de tarjetas de las apariciones registradas del partido (fact_appearance;
-- un partido se identifica por date_key + home_club_key). "Exceso vs. árbitro" = amarillas del partido
-- menos la media de amarillas de ese árbitro en todos sus partidos: si el tiempo influye, debería
-- alejarse de 0 aunque cambie el reparto de árbitros entre condiciones.
WITH match_cards AS (
    SELECT a.date_key, a.home_club_key,
           sum(a.yellow_cards) AS yellows, sum(a.red_cards) AS reds
    FROM fact_appearance a
    GROUP BY a.date_key, a.home_club_key
), games AS (
    SELECT g.game_key, g.referee_key, mc.yellows, mc.reds, w.*,
           mc.yellows - AVG(mc.yellows) OVER (PARTITION BY g.referee_key) AS yellows_vs_referee,
           count(*) OVER (PARTITION BY g.referee_key)                     AS referee_matches
    FROM fact_game g
    JOIN match_cards mc ON mc.date_key = g.date_key AND mc.home_club_key = g.home_club_key
    JOIN analytics.v_weather w ON w.weather_key = g.weather_key
    WHERE g.referee_key IS NOT NULL
), grouped AS (
    SELECT CASE WHEN GROUPING(adverse_type) = 0 THEN 'Adversidad'
                WHEN GROUPING(temp_band) = 0    THEN 'Temperatura'
                WHEN GROUPING(rain_band) = 0    THEN 'Lluvia'
                WHEN GROUPING(wind_band) = 0    THEN 'Viento'
                ELSE 'Total' END                                        AS dimension,
           coalesce(adverse_type, temp_band, rain_band, wind_band, '(todas)') AS band,
           CASE WHEN GROUPING(adverse_type) = 0 THEN (adverse_type <> 'Normal')::int
                WHEN GROUPING(temp_band) = 0    THEN min(temp_order)
                WHEN GROUPING(rain_band) = 0    THEN min(rain_order)
                WHEN GROUPING(wind_band) = 0    THEN min(wind_order) ELSE 0 END AS band_order,
           count(*)                                                      AS matches,
           round(avg(yellows), 3)                                        AS yellows_per_match,
           round(avg(reds), 4)                                           AS reds_per_match,
           round(100.0 * avg((reds > 0)::int), 2)                        AS pct_matches_with_red,
           round(avg(yellows_vs_referee), 3)                             AS yellows_vs_referee_avg
    FROM games
    WHERE referee_matches >= 10        -- árbitros con muestra suficiente para estimar su media
    GROUP BY GROUPING SETS ((adverse_type), (temp_band), (rain_band), (wind_band), ())
)
SELECT dimension, band, matches, matches < 300 AS small_sample, yellows_per_match, reds_per_match,
       pct_matches_with_red, yellows_vs_referee_avg
FROM grouped
WHERE band <> '(todas)' OR dimension = 'Total'      -- banda NULL = sin dato
ORDER BY CASE dimension WHEN 'Adversidad' THEN 1 WHEN 'Temperatura' THEN 2 WHEN 'Lluvia' THEN 3
                        WHEN 'Viento' THEN 4 ELSE 5 END, band_order, band;
