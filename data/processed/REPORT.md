# Informe del ETL (2026-12-09 23:50 UTC)

## Tiempos por paso

| Paso | Segundos |
|---|---|
| staging | 3.4 |
| dimensiones | 1.1 |
| meteorología | 8.5 |
| hechos | 0.3 |
| comprobaciones | 0.1 |
| exportar CSV | 0.3 |

## Filas por tabla

| Tabla | Filas |
|---|---|
| dim_date | 7,333 |
| dim_player | 50,150 |
| dim_stadium | 2,968 |
| dim_club | 3,277 |
| dim_competition | 70 |
| dim_weather | 74,117 |
| dim_referee | 3,135 |
| fact_game | 88,958 |
| fact_appearance | 1,894,350 |

## Meteorología

| Estación por | Ventana | Partidos | % partidos | Distancia mediana (km) |
|---|---|---|---|---|
| coordenadas | hora de inicio | 44,037 | 49.5 % | 8.3 |
| coordenadas | franja diurna | 32,782 | 36.9 % | 9.8 |

## Miembros desconocidos

- Clubes con nombre "Desconocido": 104
- Competiciones con nombre "Desconocido": 5
- Jugadores con nombre "Desconocido": 1

## Comprobaciones: 73/73 correctas

| Comprobación | Resultado | Detalle |
|---|---|---|
| `fact_game: filas = fuente (stg_games)` | OK | 88,958 / 88,958 |
| `fact_appearance: filas = fuente (stg_appearances)` | OK | 1,894,350 / 1,894,350 |
| `dim_date.date_key única` | OK | 0 duplicados |
| `dim_player.player_key única` | OK | 0 duplicados |
| `dim_stadium.stadium_key única` | OK | 0 duplicados |
| `dim_club.club_key única` | OK | 0 duplicados |
| `dim_competition.competition_key única` | OK | 0 duplicados |
| `dim_weather.weather_key única` | OK | 0 duplicados |
| `dim_referee.referee_key única` | OK | 0 duplicados |
| `fact_game.game_key única` | OK | 0 duplicados |
| `dim_player.tm_player_id única` | OK | 0 duplicados |
| `dim_club.tm_club_id única` | OK | 0 duplicados |
| `dim_competition.tm_competition_id única` | OK | 0 duplicados |
| `fact_game.tm_game_id única` | OK | 0 duplicados |
| `dim_stadium.stadium_name única` | OK | 0 duplicados |
| `dim_referee.name única` | OK | 0 duplicados |
| `fact_game.date_key -> dim_date` | OK | 0 huérfanos |
| `fact_game.home_club_key -> dim_club` | OK | 0 huérfanos |
| `fact_game.away_club_key -> dim_club` | OK | 0 huérfanos |
| `fact_game.weather_key -> dim_weather` | OK | 0 huérfanos |
| `fact_game.stadium_key -> dim_stadium` | OK | 0 huérfanos |
| `fact_game.competition_key -> dim_competition` | OK | 0 huérfanos |
| `fact_game.referee_key -> dim_referee` | OK | 0 huérfanos |
| `fact_appearance.date_key -> dim_date` | OK | 0 huérfanos |
| `fact_appearance.club_key -> dim_club` | OK | 0 huérfanos |
| `fact_appearance.opponent_club_key -> dim_club` | OK | 0 huérfanos |
| `fact_appearance.home_club_key -> dim_club` | OK | 0 huérfanos |
| `fact_appearance.competition_key -> dim_competition` | OK | 0 huérfanos |
| `fact_appearance.player_key -> dim_player` | OK | 0 huérfanos |
| `fact_appearance.stadium_key -> dim_stadium` | OK | 0 huérfanos |
| `fact_appearance.weather_key -> dim_weather` | OK | 0 huérfanos |
| `dim_date.date_key NOT NULL` | OK | 0 nulos |
| `dim_date.full_date NOT NULL` | OK | 0 nulos |
| `dim_date.year NOT NULL` | OK | 0 nulos |
| `dim_date.quarter NOT NULL` | OK | 0 nulos |
| `dim_date.month NOT NULL` | OK | 0 nulos |
| `dim_date.month_name NOT NULL` | OK | 0 nulos |
| `dim_date.day_of_week NOT NULL` | OK | 0 nulos |
| `dim_date.is_weekend NOT NULL` | OK | 0 nulos |
| `dim_player.player_key NOT NULL` | OK | 0 nulos |
| `dim_player.name NOT NULL` | OK | 0 nulos |
| `dim_stadium.stadium_key NOT NULL` | OK | 0 nulos |
| `dim_stadium.stadium_name NOT NULL` | OK | 0 nulos |
| `dim_club.club_key NOT NULL` | OK | 0 nulos |
| `dim_club.name NOT NULL` | OK | 0 nulos |
| `dim_competition.competition_key NOT NULL` | OK | 0 nulos |
| `dim_competition.name NOT NULL` | OK | 0 nulos |
| `dim_weather.weather_key NOT NULL` | OK | 0 nulos |
| `dim_referee.referee_key NOT NULL` | OK | 0 nulos |
| `dim_referee.name NOT NULL` | OK | 0 nulos |
| `fact_game.game_key NOT NULL` | OK | 0 nulos |
| `fact_game.date_key NOT NULL` | OK | 0 nulos |
| `fact_game.home_club_key NOT NULL` | OK | 0 nulos |
| `fact_game.away_club_key NOT NULL` | OK | 0 nulos |
| `fact_game.competition_key NOT NULL` | OK | 0 nulos |
| `fact_appearance.date_key NOT NULL` | OK | 0 nulos |
| `fact_appearance.club_key NOT NULL` | OK | 0 nulos |
| `fact_appearance.opponent_club_key NOT NULL` | OK | 0 nulos |
| `fact_appearance.competition_key NOT NULL` | OK | 0 nulos |
| `fact_appearance.player_key NOT NULL` | OK | 0 nulos |
| `fact_game: home_club_goals >= 0 AND away_club_goals >= 0` | OK | 0 filas fuera de rango |
| `fact_game: attendance IS NULL OR attendance > 0` | OK | 0 filas fuera de rango |
| `fact_game: home_club_key <> away_club_key` | OK | 0 filas fuera de rango |
| `fact_appearance: minutes_played BETWEEN 0 AND 150` | OK | 0 filas fuera de rango |
| `fact_appearance: goals >= 0 AND assists >= 0 AND yellow_cards BETWEEN 0 AND 2 AND red_cards BETWEEN 0 AND 1` | OK | 0 filas fuera de rango |
| `fact_appearance: club_key <> opponent_club_key` | OK | 0 filas fuera de rango |
| `dim_player: height_cm IS NULL OR height_cm BETWEEN 140 AND 220` | OK | 0 filas fuera de rango |
| `dim_player: birth_date IS NULL OR birth_date < DATE '2015-01-01'` | OK | 0 filas fuera de rango |
| `dim_weather: temperature_c IS NULL OR temperature_c BETWEEN -50 AND 55` | OK | 0 filas fuera de rango |
| `dim_weather: humidity_pct IS NULL OR humidity_pct BETWEEN 0 AND 100` | OK | 0 filas fuera de rango |
| `dim_weather: wind_direction_deg IS NULL OR wind_direction_deg BETWEEN 0 AND 359` | OK | 0 filas fuera de rango |
| `dim_weather: precipitation_mm IS NULL OR precipitation_mm >= 0` | OK | 0 filas fuera de rango |
| `dim_date: full_date BETWEEN DATE '2000-01-01' AND current_date + INTERVAL 1 YEAR` | OK | 0 filas fuera de rango |

## Cobertura por columna

| Tabla | Columna | Filas | Con valor | % |
|---|---|---|---|---|
| dim_date | date_key | 7,333 | 7,333 | 100.0 % |
| dim_date | full_date | 7,333 | 7,333 | 100.0 % |
| dim_date | year | 7,333 | 7,333 | 100.0 % |
| dim_date | quarter | 7,333 | 7,333 | 100.0 % |
| dim_date | month | 7,333 | 7,333 | 100.0 % |
| dim_date | month_name | 7,333 | 7,333 | 100.0 % |
| dim_date | day_of_week | 7,333 | 7,333 | 100.0 % |
| dim_date | is_weekend | 7,333 | 7,333 | 100.0 % |
| dim_date | season | 7,333 | 7,333 | 100.0 % |
| dim_player | player_key | 50,150 | 50,150 | 100.0 % |
| dim_player | tm_player_id | 50,150 | 50,150 | 100.0 % |
| dim_player | name | 50,150 | 50,150 | 100.0 % |
| dim_player | birth_date | 50,150 | 50,100 | 99.9 % |
| dim_player | nationality | 50,150 | 49,880 | 99.5 % |
| dim_player | position | 50,150 | 49,563 | 98.8 % |
| dim_player | sub_position | 50,150 | 49,563 | 98.8 % |
| dim_player | foot | 50,150 | 44,256 | 88.2 % |
| dim_player | height_cm | 50,150 | 45,771 | 91.3 % |
| dim_stadium | stadium_key | 2,968 | 2,968 | 100.0 % |
| dim_stadium | stadium_name | 2,968 | 2,968 | 100.0 % |
| dim_stadium | city | 2,968 | 956 | 32.2 % |
| dim_stadium | country | 2,968 | 836 | 28.2 % |
| dim_club | club_key | 3,277 | 3,277 | 100.0 % |
| dim_club | tm_club_id | 3,277 | 3,277 | 100.0 % |
| dim_club | name | 3,277 | 3,277 | 100.0 % |
| dim_club | country | 3,277 | 2,826 | 86.2 % |
| dim_club | domestic_league | 3,277 | 776 | 23.7 % |
| dim_competition | competition_key | 70 | 70 | 100.0 % |
| dim_competition | tm_competition_id | 70 | 70 | 100.0 % |
| dim_competition | name | 70 | 70 | 100.0 % |
| dim_competition | type | 70 | 65 | 92.9 % |
| dim_weather | weather_key | 74,117 | 74,117 | 100.0 % |
| dim_weather | wmo_code | 74,117 | 0 | 0.0 % |
| dim_weather | condition | 74,117 | 45,483 | 61.4 % |
| dim_weather | temperature_c | 74,117 | 74,117 | 100.0 % |
| dim_weather | humidity_pct | 74,117 | 74,077 | 99.9 % |
| dim_weather | wind_speed_kmh | 74,117 | 72,635 | 98.0 % |
| dim_weather | wind_direction_deg | 74,117 | 72,697 | 98.1 % |
| dim_weather | precipitation_mm | 74,117 | 37,743 | 50.9 % |
| dim_weather | temp_band | 74,117 | 74,117 | 100.0 % |
| dim_weather | rain_band | 74,117 | 37,743 | 50.9 % |
| dim_weather | wind_band | 74,117 | 72,635 | 98.0 % |
| dim_referee | referee_key | 3,135 | 3,135 | 100.0 % |
| dim_referee | name | 3,135 | 3,135 | 100.0 % |
| fact_game | game_key | 88,958 | 88,958 | 100.0 % |
| fact_game | date_key | 88,958 | 88,958 | 100.0 % |
| fact_game | home_club_key | 88,958 | 88,958 | 100.0 % |
| fact_game | away_club_key | 88,958 | 88,958 | 100.0 % |
| fact_game | weather_key | 88,958 | 76,819 | 86.4 % |
| fact_game | stadium_key | 88,958 | 88,716 | 99.7 % |
| fact_game | competition_key | 88,958 | 88,958 | 100.0 % |
| fact_game | referee_key | 88,958 | 88,280 | 99.2 % |
| fact_game | tm_game_id | 88,958 | 88,958 | 100.0 % |
| fact_game | round | 88,958 | 88,958 | 100.0 % |
| fact_game | home_club_goals | 88,958 | 88,958 | 100.0 % |
| fact_game | away_club_goals | 88,958 | 88,958 | 100.0 % |
| fact_game | attendance | 88,958 | 78,155 | 87.9 % |
| fact_appearance | date_key | 1,894,350 | 1,894,350 | 100.0 % |
| fact_appearance | club_key | 1,894,350 | 1,894,350 | 100.0 % |
| fact_appearance | opponent_club_key | 1,894,350 | 1,894,350 | 100.0 % |
| fact_appearance | home_club_key | 1,894,350 | 1,894,350 | 100.0 % |
| fact_appearance | competition_key | 1,894,350 | 1,894,350 | 100.0 % |
| fact_appearance | player_key | 1,894,350 | 1,894,350 | 100.0 % |
| fact_appearance | stadium_key | 1,894,350 | 1,892,576 | 99.9 % |
| fact_appearance | weather_key | 1,894,350 | 1,739,892 | 91.8 % |
| fact_appearance | minutes_played | 1,894,350 | 1,894,350 | 100.0 % |
| fact_appearance | goals | 1,894,350 | 1,894,350 | 100.0 % |
| fact_appearance | assists | 1,894,350 | 1,894,350 | 100.0 % |
| fact_appearance | red_cards | 1,894,350 | 1,894,350 | 100.0 % |
| fact_appearance | yellow_cards | 1,894,350 | 1,894,350 | 100.0 % |
| fact_appearance | shots | 1,894,350 | 0 | 0.0 % |
| fact_appearance | target_shots | 1,894,350 | 0 | 0.0 % |
