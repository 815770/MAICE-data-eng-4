-- Q5b. ¿Influye el nivel de asistencia del estadio en el rendimiento de los jugadores
--      (goles/asistencias por 90 minutos) de los equipos locales frente a los visitantes?
-- Técnicas: CTEs, NTILE(4) por club local, CUBE(cuartil, local/visitante) y ventana sobre el agregado.
-- El nivel de asistencia es relativo a cada club local: Q1 = sus partidos en casa con menos público y
-- Q4 = los de más público. Con cuartiles por competición, Q4 reunía sobre todo a los clubes grandes
-- jugando en casa y se medía la calidad del equipo en lugar del nivel de asistencia.
-- Solo clubes con al menos 20 partidos en casa con asistencia registrada.
WITH games AS (
    SELECT g.date_key, g.home_club_key,
           -- date_key desempata asistencias iguales para que el resultado sea determinista
           NTILE(4) OVER (PARTITION BY g.home_club_key ORDER BY g.attendance, g.date_key) AS attendance_q,
           count(*) OVER (PARTITION BY g.home_club_key)                                   AS home_games
    FROM fact_game g
    WHERE g.attendance IS NOT NULL
), match_side AS (
    -- Preagregación por partido y lado antes del join: ~170 mil filas en lugar de 1,9 millones
    -- (con el join directo el planificador elegía un nested loop de 78 mil búsquedas por índice).
    SELECT a.date_key, a.home_club_key,
           CASE WHEN a.club_key = a.home_club_key THEN 'Local' ELSE 'Visitante' END AS side,
           count(*) AS appearances, sum(a.minutes_played) AS minutes_played,
           sum(a.goals) AS goals, sum(a.assists) AS assists
    FROM fact_appearance a
    WHERE a.minutes_played > 0
    GROUP BY 1, 2, 3
), apps AS (
    SELECT gm.attendance_q, ms.side, ms.appearances, ms.minutes_played, ms.goals, ms.assists
    FROM match_side ms
    JOIN games gm ON gm.date_key = ms.date_key AND gm.home_club_key = ms.home_club_key
    WHERE gm.home_games >= 20
), cubed AS (
    SELECT CASE WHEN GROUPING(attendance_q) = 1 THEN 'Todos'
                ELSE 'Q' || attendance_q || CASE attendance_q WHEN 1 THEN ' (menor)'
                                                              WHEN 4 THEN ' (mayor)' ELSE '' END
           END                                                             AS attendance_level,
           coalesce(side, 'Ambos')                                         AS side,
           GROUPING(attendance_q)                                          AS g_q,
           sum(appearances)                                                AS appearances,
           sum(minutes_played)                                             AS minutes,
           round(90.0 * sum(goals) / sum(minutes_played), 4)               AS goals_per_90,
           round(90.0 * sum(assists) / sum(minutes_played), 4)             AS assists_per_90,
           round(90.0 * sum(goals + assists) / sum(minutes_played), 4)     AS g_a_per_90
    FROM apps
    GROUP BY CUBE (attendance_q, side)
)
SELECT attendance_level, side, appearances, minutes, goals_per_90, assists_per_90, g_a_per_90,
       -- ventaja local: G+A/90 local - visitante dentro del mismo nivel de asistencia
       CASE WHEN side = 'Local' THEN
            g_a_per_90 - max(g_a_per_90) FILTER (WHERE side = 'Visitante')
                         OVER (PARTITION BY attendance_level) END          AS home_advantage_g_a_90
FROM cubed
ORDER BY g_q, attendance_level, CASE side WHEN 'Local' THEN 1 WHEN 'Visitante' THEN 2 ELSE 3 END;
