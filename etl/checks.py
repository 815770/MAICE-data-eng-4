"""Comprobaciones de integridad y cobertura sobre las tablas del Data Mart (en DuckDB, antes de exportar)."""
from . import config

FOREIGN_KEYS = {
    'fact_game': {'date_key': 'dim_date', 'home_club_key': 'dim_club', 'away_club_key': 'dim_club',
                  'weather_key': 'dim_weather', 'stadium_key': 'dim_stadium',
                  'competition_key': 'dim_competition', 'referee_key': 'dim_referee'},
    'fact_appearance': {'date_key': 'dim_date', 'club_key': 'dim_club', 'opponent_club_key': 'dim_club',
                        'home_club_key': 'dim_club', 'competition_key': 'dim_competition',
                        'player_key': 'dim_player', 'stadium_key': 'dim_stadium',
                        'weather_key': 'dim_weather'},
}
PRIMARY_KEYS = {'dim_date': 'date_key', **config.SURROGATE_KEYS}
NOT_NULL = {
    'dim_date': config.TABLES['dim_date'][:-1],
    'dim_player': ['player_key', 'name'], 'dim_stadium': ['stadium_key', 'stadium_name'],
    'dim_club': ['club_key', 'name'], 'dim_competition': ['competition_key', 'name'],
    'dim_weather': ['weather_key'], 'dim_referee': ['referee_key', 'name'],
    'fact_game': ['game_key', 'date_key', 'home_club_key', 'away_club_key', 'competition_key'],
    'fact_appearance': ['date_key', 'club_key', 'opponent_club_key', 'competition_key', 'player_key'],
}
# Rangos plausibles: (tabla, condición que debe cumplirse en toda fila)
DOMAIN = [
    ('fact_game', 'home_club_goals >= 0 AND away_club_goals >= 0'),
    ('fact_game', 'attendance IS NULL OR attendance > 0'),
    ('fact_game', 'home_club_key <> away_club_key'),
    ('fact_appearance', 'minutes_played BETWEEN 0 AND 150'),
    ('fact_appearance', 'goals >= 0 AND assists >= 0 AND yellow_cards BETWEEN 0 AND 2 AND red_cards BETWEEN 0 AND 1'),
    ('fact_appearance', 'club_key <> opponent_club_key'),
    ('dim_player', 'height_cm IS NULL OR height_cm BETWEEN 140 AND 220'),
    ('dim_player', 'birth_date IS NULL OR birth_date < DATE \'2015-01-01\''),
    ('dim_weather', 'temperature_c IS NULL OR temperature_c BETWEEN -50 AND 55'),
    ('dim_weather', 'humidity_pct IS NULL OR humidity_pct BETWEEN 0 AND 100'),
    ('dim_weather', 'wind_direction_deg IS NULL OR wind_direction_deg BETWEEN 0 AND 359'),
    ('dim_weather', 'precipitation_mm IS NULL OR precipitation_mm >= 0'),
    ('dim_date', 'full_date BETWEEN DATE \'2000-01-01\' AND current_date + INTERVAL 1 YEAR'),
]


def run(con):
    """Devuelve (lista de comprobaciones con su resultado, tabla de cobertura)."""
    q = lambda sql: con.execute(sql).fetchone()[0]
    results = []

    def check(name, ok, detail=''):
        results.append((name, ok, detail))

    for fact, src in [('fact_game', 'stg_games'), ('fact_appearance', 'stg_appearances')]:
        n, m = q(f'SELECT count(*) FROM {fact}'), q(f'SELECT count(*) FROM {src}')
        check(f'{fact}: filas = fuente ({src})', n == m, f'{n:,} / {m:,}')

    for table, key in PRIMARY_KEYS.items():
        dup = q(f'SELECT count(*) - count(DISTINCT {key}) FROM {table}')
        check(f'{table}.{key} única', dup == 0, f'{dup} duplicados')

    for table, col in [('dim_player', 'tm_player_id'), ('dim_club', 'tm_club_id'),
                       ('dim_competition', 'tm_competition_id'), ('fact_game', 'tm_game_id'),
                       ('dim_stadium', 'stadium_name'), ('dim_referee', 'name')]:
        dup = q(f'SELECT count(*) - count(DISTINCT {col}) FROM {table}')
        check(f'{table}.{col} única', dup == 0, f'{dup} duplicados')

    for fact, fks in FOREIGN_KEYS.items():
        for col, dim in fks.items():
            key = PRIMARY_KEYS[dim]
            orphans = q(f'SELECT count(*) FROM {fact} f WHERE f.{col} IS NOT NULL '
                        f'AND NOT EXISTS (SELECT 1 FROM {dim} d WHERE d.{key} = f.{col})')
            check(f'{fact}.{col} -> {dim}', orphans == 0, f'{orphans} huérfanos')

    for table, cols in NOT_NULL.items():
        for col in cols:
            nulls = q(f'SELECT count(*) FROM {table} WHERE {col} IS NULL')
            check(f'{table}.{col} NOT NULL', nulls == 0, f'{nulls} nulos')

    for table, cond in DOMAIN:
        bad = q(f'SELECT count(*) FROM {table} WHERE NOT ({cond})')
        check(f'{table}: {cond}', bad == 0, f'{bad} filas fuera de rango')

    coverage = []
    for table, cols in config.TABLES.items():
        n = q(f'SELECT count(*) FROM {table}')
        for col in cols:
            filled = q(f'SELECT count({col}) FROM {table}')
            coverage.append((table, col, n, filled))
    return results, coverage
