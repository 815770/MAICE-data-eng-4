"""Tablas de hechos. Los identificadores de Transfermarkt se resuelven a claves sustitutas en staging."""


def fact_game(con):
    con.execute("""
        CREATE OR REPLACE TABLE stg_game_keys AS
        SELECT g.game_id,
               CAST(strftime(g.game_date, '%Y%m%d') AS INTEGER) AS date_key,
               hc.club_key AS home_club_key, ac.club_key AS away_club_key,
               gw.weather_key, s.stadium_key, c.competition_key, r.referee_key
        FROM stg_games g
        JOIN dim_club hc ON hc.tm_club_id = g.home_club_id
        JOIN dim_club ac ON ac.tm_club_id = g.away_club_id
        JOIN dim_competition c ON c.tm_competition_id = g.competition_id
        LEFT JOIN stg_game_weather_key gw ON gw.game_id = g.game_id
        LEFT JOIN dim_stadium s ON s.stadium_name = g.stadium
        LEFT JOIN dim_referee r ON r.name = g.referee""")
    con.execute("""
        CREATE OR REPLACE TABLE fact_game AS
        SELECT row_number() OVER (ORDER BY g.game_id) AS game_key,
               k.date_key, k.home_club_key, k.away_club_key, k.weather_key, k.stadium_key,
               k.competition_key, k.referee_key,
               g.game_id AS tm_game_id, g.round_name AS round,
               g.home_club_goals, g.away_club_goals, g.attendance
        FROM stg_games g JOIN stg_game_keys k USING (game_id)""")


def fact_appearance(con):
    # El rival y el club local salen del partido; tiros y tiros a puerta no existen en las fuentes
    con.execute("""
        CREATE OR REPLACE TABLE fact_appearance AS
        SELECT k.date_key,
               pc.club_key,
               CASE WHEN a.player_club_id = g.home_club_id THEN k.away_club_key ELSE k.home_club_key END
                   AS opponent_club_key,
               k.home_club_key, k.competition_key, p.player_key, k.stadium_key, k.weather_key,
               a.minutes_played, a.goals, a.assists, a.red_cards, a.yellow_cards,
               CAST(NULL AS INTEGER) AS shots, CAST(NULL AS INTEGER) AS target_shots
        FROM stg_appearances a
        JOIN stg_games g USING (game_id)
        JOIN stg_game_keys k USING (game_id)
        JOIN dim_club pc ON pc.tm_club_id = a.player_club_id
        JOIN dim_player p ON p.tm_player_id = a.player_id
        ORDER BY a.appearance_id""")


def run(con):
    fact_game(con)
    fact_appearance(con)
