-- Q3. ¿Qué clubes o ligas marcan más en condiciones adversas?
-- Técnicas: CTEs, ROLLUP (liga -> liga+club -> total), GROUPING() para identificar el nivel y RANK() por nivel.
-- Solo ligas nacionales (dim_competition.type = 'domestic_league'). Se compara con el rendimiento del
-- mismo club/liga en condiciones normales: delta = goles/partido adverso - goles/partido normal.
-- Mínimo de muestra: 20 partidos adversos para un club y 200 para una liga.
-- Se agrupa por la clave de la competición y no por su nombre, porque hay ligas homónimas: Premier Liga
-- (Rusia y Ucrania), Superliga (Dinamarca y Rumanía) y Bundesliga (Alemania y Austria). El país se
-- deduce del país más frecuente entre los clubes locales de la liga.
WITH leagues AS (
    SELECT co.competition_key, co.name AS league,
           mode() WITHIN GROUP (ORDER BY c.country) AS league_country
    FROM fact_game g
    JOIN dim_competition co ON co.competition_key = g.competition_key
    JOIN dim_club c         ON c.club_key = g.home_club_key
    WHERE co.type = 'domestic_league'
    GROUP BY co.competition_key, co.name
), club_games AS (
    SELECT l.competition_key, l.league, l.league_country, c.club_key, c.name AS club,
           m.goals_for, w.is_adverse
    FROM analytics.v_club_match m
    JOIN analytics.v_weather w USING (weather_key)
    JOIN leagues l  ON l.competition_key = m.competition_key
    JOIN dim_club c ON c.club_key = m.club_key
), rolled AS (
    SELECT CASE GROUPING(competition_key, club_key) WHEN 0 THEN 'Club' WHEN 1 THEN 'Liga' ELSE 'Total' END AS level,
           league, league_country, club,
           count(*) FILTER (WHERE is_adverse)                          AS adverse_matches,
           sum(goals_for) FILTER (WHERE is_adverse)                    AS adverse_goals,
           avg(goals_for) FILTER (WHERE is_adverse)                    AS adverse_gpm,
           count(*) FILTER (WHERE NOT is_adverse)                      AS normal_matches,
           avg(goals_for) FILTER (WHERE NOT is_adverse)                AS normal_gpm
    FROM club_games
    GROUP BY ROLLUP ((competition_key, league, league_country), (club_key, club))
), ranked AS (
    SELECT r.*,
           RANK() OVER (PARTITION BY level ORDER BY adverse_gpm DESC)                AS rank_adverse_gpm,
           RANK() OVER (PARTITION BY level ORDER BY adverse_gpm - normal_gpm DESC)   AS rank_delta
    FROM rolled r
    WHERE (level = 'Club' AND adverse_matches >= 20)
       OR (level = 'Liga' AND adverse_matches >= 200)
       OR level = 'Total'
)
SELECT level, rank_adverse_gpm, rank_delta, league, league_country, club,
       adverse_matches, adverse_goals, round(adverse_gpm, 3) AS adverse_goals_per_match,
       normal_matches, round(normal_gpm, 3) AS normal_goals_per_match,
       round(adverse_gpm - normal_gpm, 3) AS delta
FROM ranked
WHERE level <> 'Club' OR rank_adverse_gpm <= 15 OR rank_delta <= 10
ORDER BY CASE level WHEN 'Total' THEN 0 WHEN 'Liga' THEN 1 ELSE 2 END, rank_adverse_gpm, league, club;
