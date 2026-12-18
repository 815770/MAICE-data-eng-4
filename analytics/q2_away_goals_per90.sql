-- Q2. ¿Qué jugadores tienen la mejor ratio de goles por 90 minutos jugando como visitantes?
-- Técnicas: CTEs + funciones de ventana (DENSE_RANK global, RANK por posición, PERCENT_RANK).
-- Visitante = el club del jugador no es el club local del partido. Para evitar ratios infladas por
-- muestras pequeñas se exige un mínimo de 2.700 minutos fuera de casa (30 partidos completos).
WITH player_split AS (
    SELECT a.player_key,
           sum(a.minutes_played) FILTER (WHERE a.club_key <> a.home_club_key) AS away_minutes,
           sum(a.goals)          FILTER (WHERE a.club_key <> a.home_club_key) AS away_goals,
           sum(a.assists)        FILTER (WHERE a.club_key <> a.home_club_key) AS away_assists,
           count(*)              FILTER (WHERE a.club_key <> a.home_club_key) AS away_apps,
           sum(a.minutes_played) FILTER (WHERE a.club_key =  a.home_club_key) AS home_minutes,
           sum(a.goals)          FILTER (WHERE a.club_key =  a.home_club_key) AS home_goals,
           mode() WITHIN GROUP (ORDER BY a.club_key)                          AS main_club_key
    FROM fact_appearance a
    GROUP BY a.player_key
), ratios AS (
    SELECT s.*,
           90.0 * s.away_goals / s.away_minutes                    AS away_g90,
           90.0 * s.home_goals / nullif(s.home_minutes, 0)         AS home_g90
    FROM player_split s
    WHERE s.away_minutes >= 2700
), ranked AS (
    SELECT r.*, p.name, p.position, c.name AS main_club,
           DENSE_RANK()   OVER (ORDER BY r.away_g90 DESC)                         AS rank_overall,
           RANK()         OVER (PARTITION BY p.position ORDER BY r.away_g90 DESC) AS rank_in_position,
           PERCENT_RANK() OVER (ORDER BY r.away_g90)                              AS pct_rank
    FROM ratios r
    JOIN dim_player p USING (player_key)
    JOIN dim_club   c ON c.club_key = r.main_club_key
)
SELECT rank_overall, name, position, rank_in_position, main_club,
       away_apps, away_minutes, away_goals, away_assists,
       round(away_g90, 3)                         AS away_goals_per_90,
       round(home_g90, 3)                         AS home_goals_per_90,
       round(away_g90 - home_g90, 3)              AS away_minus_home,
       round(100 * pct_rank::numeric, 2)          AS percentile
FROM ranked
WHERE rank_overall <= 25 OR (rank_in_position <= 5 AND position IN ('Midfield', 'Defender'))
ORDER BY rank_overall;
