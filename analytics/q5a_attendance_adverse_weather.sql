-- Q5a. ¿Cómo varía la asistencia a los partidos en condiciones meteorológicas adversas?
-- Técnicas: CTEs, ventanas LAG() y media móvil (ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING), GROUPING SETS.
-- La asistencia depende sobre todo del club y la competición, así que no se comparan cifras absolutas:
-- cada partido se compara con la media de los 5 partidos anteriores del mismo club local en la misma
-- competición (y con el inmediatamente anterior). Índice 100 = asistencia habitual.
WITH home_games AS (
    SELECT g.game_key, g.weather_key, g.attendance,
           LAG(g.attendance) OVER club_comp                                       AS prev_attendance,
           AVG(g.attendance) OVER (club_comp ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING) AS baseline,
           count(g.attendance) OVER (club_comp ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING) AS baseline_n
    FROM fact_game g
    WHERE g.attendance IS NOT NULL
    WINDOW club_comp AS (PARTITION BY g.home_club_key, g.competition_key ORDER BY g.date_key)
), indexed AS (
    SELECT h.*, w.adverse_type, w.temp_band, w.temp_order, w.rain_band, w.rain_order,
           w.wind_band, w.wind_order,
           100.0 * h.attendance / h.baseline          AS idx_vs_baseline,
           100.0 * h.attendance / h.prev_attendance   AS idx_vs_previous
    FROM home_games h
    JOIN analytics.v_weather w USING (weather_key)
    WHERE h.baseline_n >= 3
), grouped AS (
    SELECT CASE WHEN GROUPING(adverse_type) = 0 THEN 'Adversidad'
                WHEN GROUPING(temp_band) = 0    THEN 'Temperatura'
                WHEN GROUPING(rain_band) = 0    THEN 'Lluvia'
                WHEN GROUPING(wind_band) = 0    THEN 'Viento'
                ELSE 'Total' END                                         AS dimension,
           coalesce(adverse_type, temp_band, rain_band, wind_band, '(todas)') AS band,
           CASE WHEN GROUPING(adverse_type) = 0 THEN (adverse_type <> 'Normal')::int
                WHEN GROUPING(temp_band) = 0    THEN min(temp_order)
                WHEN GROUPING(rain_band) = 0    THEN min(rain_order)
                WHEN GROUPING(wind_band) = 0    THEN min(wind_order) ELSE 0 END AS band_order,
           count(*)                                                       AS matches,
           round(avg(attendance))                                         AS avg_attendance,
           round(avg(idx_vs_baseline), 1)                                 AS index_vs_last5,
           round((percentile_cont(0.5) WITHIN GROUP (ORDER BY idx_vs_baseline))::numeric, 1)
                                                                          AS median_index_vs_last5,
           round(avg(idx_vs_previous), 1)                                 AS index_vs_previous,
           round(100.0 * avg((idx_vs_baseline < 90)::int), 1)             AS pct_drop_over_10
    FROM indexed
    GROUP BY GROUPING SETS ((adverse_type), (temp_band), (rain_band), (wind_band), ())
)
SELECT dimension, band, matches, matches < 300 AS small_sample, avg_attendance,
       index_vs_last5, median_index_vs_last5, index_vs_previous, pct_drop_over_10
FROM grouped
WHERE band <> '(todas)' OR dimension = 'Total'
ORDER BY CASE dimension WHEN 'Adversidad' THEN 1 WHEN 'Temperatura' THEN 2 WHEN 'Lluvia' THEN 3
                        WHEN 'Viento' THEN 4 ELSE 5 END, band_order, band;
