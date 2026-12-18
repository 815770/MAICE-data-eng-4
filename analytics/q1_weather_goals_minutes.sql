-- Q1. ¿Cómo varían los goles y los minutos jugados con la temperatura, la lluvia o el viento?
-- Técnicas: CTEs (agregación previa por weather_key en cada hecho) + GROUPING SETS (una pasada
-- para las tres dimensiones meteorológicas y el total).
-- Métricas: goles por partido (fact_game), minutos medios por aparición y goles por 90 min
-- (fact_appearance). Diferencia respecto al total de partidos con meteorología.
WITH games AS (
    SELECT weather_key, count(*) AS matches,
           sum(home_club_goals + away_club_goals) AS goals
    FROM fact_game
    WHERE weather_key IS NOT NULL
    GROUP BY weather_key
), apps AS (
    SELECT weather_key, count(*) AS appearances, sum(minutes_played) AS minutes,
           sum(goals) AS goals, count(*) FILTER (WHERE minutes_played >= 90) AS full_matches
    FROM fact_appearance
    WHERE weather_key IS NOT NULL
    GROUP BY weather_key
), agg AS (
    SELECT CASE WHEN GROUPING(w.temp_band) = 0 THEN 'Temperatura'
                WHEN GROUPING(w.rain_band) = 0 THEN 'Lluvia'
                WHEN GROUPING(w.wind_band) = 0 THEN 'Viento'
                ELSE 'Total' END                                   AS dimension,
           coalesce(w.temp_band, w.rain_band, w.wind_band, '(todas)') AS band,
           CASE WHEN GROUPING(w.temp_band) = 0 THEN min(w.temp_order)
                WHEN GROUPING(w.rain_band) = 0 THEN min(w.rain_order)
                WHEN GROUPING(w.wind_band) = 0 THEN min(w.wind_order) ELSE 0 END AS band_order,
           sum(g.matches)                                          AS matches,
           round(sum(g.goals)::numeric / nullif(sum(g.matches), 0), 3) AS goals_per_match,
           sum(a.appearances)                                      AS appearances,
           round(sum(a.minutes)::numeric / nullif(sum(a.appearances), 0), 1) AS avg_minutes,
           round(100.0 * sum(a.full_matches) / nullif(sum(a.appearances), 0), 1) AS pct_full_90,
           round(90.0 * sum(a.goals) / nullif(sum(a.minutes), 0), 4) AS goals_per_90
    FROM analytics.v_weather w
    LEFT JOIN games g USING (weather_key)
    LEFT JOIN apps  a USING (weather_key)
    WHERE NOT (w.temp_band IS NULL AND w.rain_band IS NULL AND w.wind_band IS NULL)
    GROUP BY GROUPING SETS ((w.temp_band), (w.rain_band), (w.wind_band), ())
)
SELECT dimension, band, matches, matches < 300 AS small_sample, goals_per_match,
       round(goals_per_match - max(goals_per_match) FILTER (WHERE dimension = 'Total') OVER (), 3)
                                                                  AS diff_vs_total,
       appearances, avg_minutes, pct_full_90, goals_per_90
FROM agg
-- Una banda NULL dentro de una dimensión es "sin dato" y se descarta
WHERE band <> '(todas)' OR dimension = 'Total'
ORDER BY CASE dimension WHEN 'Temperatura' THEN 1 WHEN 'Lluvia' THEN 2 WHEN 'Viento' THEN 3 ELSE 4 END,
         band_order;
