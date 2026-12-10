"""Rutas y parámetros del ETL. Todo se puede sobrescribir con variables de entorno."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASETS = Path(os.environ.get('DATASETS_DIR', ROOT / 'datasets'))
TRANSFERMARKT = DATASETS / 'transfer'
OPENFOOTBALLBASE = DATASETS / 'openfootballbase'
METEOSTAT = DATASETS / 'meteostat'

WORK_DB = Path(os.environ.get('WORK_DB', ROOT / 'work' / 'football.duckdb'))
OUTPUT = Path(os.environ.get('OUTPUT_DIR', ROOT / 'data' / 'processed'))
REFERENCE = Path(__file__).resolve().parent / 'reference'

DUCKDB_MEMORY_LIMIT = os.environ.get('DUCKDB_MEMORY_LIMIT', '4GB')

# Emparejamiento club -> estación meteorológica
STATION_MAX_KM = 50
STATION_CANDIDATES = 5
# Las coordenadas son las del club local, no las del estadio. Para no asignar el tiempo de otra ciudad
# se excluyen las sedes neutrales: competiciones de selecciones y estadios donde el club local
# ha jugado como local menos de HABITUAL_VENUE_MIN_GAMES veces (finales, sedes prestadas).
HABITUAL_VENUE_MIN_GAMES = 2

# Ventanas meteorológicas (hora local)
MATCH_WINDOW_HOURS = 2           # con hora de inicio: [inicio, inicio + 2 h]
DAY_WINDOW = (12, 22)            # sin hora de inicio: [12:00, 22:00]

# Valores fuera de rango se consideran erróneos y pasan a NULL
HEIGHT_RANGE_CM = (140, 220)

UNKNOWN_LABEL = 'Desconocido'

# Orden de columnas idéntico a init/01_schema.sql
TABLES = {
    'dim_date': ['date_key', 'full_date', 'year', 'quarter', 'month', 'month_name',
                 'day_of_week', 'is_weekend', 'season'],
    'dim_player': ['player_key', 'tm_player_id', 'name', 'birth_date', 'nationality',
                   'position', 'sub_position', 'foot', 'height_cm'],
    'dim_stadium': ['stadium_key', 'stadium_name', 'city', 'country'],
    'dim_club': ['club_key', 'tm_club_id', 'name', 'country', 'domestic_league'],
    'dim_competition': ['competition_key', 'tm_competition_id', 'name', 'type'],
    'dim_weather': ['weather_key', 'wmo_code', 'condition', 'temperature_c', 'humidity_pct',
                    'wind_speed_kmh', 'wind_direction_deg', 'precipitation_mm',
                    'temp_band', 'rain_band', 'wind_band'],
    'dim_referee': ['referee_key', 'name'],
    'fact_game': ['game_key', 'date_key', 'home_club_key', 'away_club_key', 'weather_key',
                  'stadium_key', 'competition_key', 'referee_key', 'tm_game_id', 'round',
                  'home_club_goals', 'away_club_goals', 'attendance'],
    'fact_appearance': ['date_key', 'club_key', 'opponent_club_key', 'home_club_key',
                        'competition_key', 'player_key', 'stadium_key', 'weather_key',
                        'minutes_played', 'goals', 'assists', 'red_cards', 'yellow_cards',
                        'shots', 'target_shots'],
}

# Clave sustituta de cada tabla (identity en PostgreSQL)
SURROGATE_KEYS = {
    'dim_player': 'player_key', 'dim_stadium': 'stadium_key', 'dim_club': 'club_key',
    'dim_competition': 'competition_key', 'dim_weather': 'weather_key',
    'dim_referee': 'referee_key', 'fact_game': 'game_key',
}
