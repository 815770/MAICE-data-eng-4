"""Carga los CSV de data/processed en PostgreSQL (esquema de init/01_schema.sql).

Recarga completa e idempotente: vacía las tablas y copia de nuevo. Uso:
    python -m etl.load
Conexión: variables PGHOST, PGPORT, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB (o un archivo .env).
"""
import os
import sys
import time

import psycopg

from . import config

LOAD_ORDER = ['dim_date', 'dim_player', 'dim_stadium', 'dim_club', 'dim_competition',
              'dim_weather', 'dim_referee', 'fact_game', 'fact_appearance']


def read_env_file():
    env = config.ROOT / '.env'
    if env.exists():
        for line in env.read_text().splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                key, value = line.split('=', 1)
                os.environ.setdefault(key.strip(), value.strip())


def connect():
    read_env_file()
    return psycopg.connect(
        host=os.environ.get('PGHOST', 'localhost'),
        port=os.environ.get('PGPORT', os.environ.get('POSTGRES_PORT', '5432')),
        user=os.environ.get('POSTGRES_USER', 'football'),
        password=os.environ.get('POSTGRES_PASSWORD', 'football_pass'),
        dbname=os.environ.get('POSTGRES_DB', 'football_dw'))


def load(conn, log=print):
    with conn.cursor() as cur:
        cur.execute('TRUNCATE ' + ', '.join(reversed(LOAD_ORDER)) + ' RESTART IDENTITY')
        for table in LOAD_ORDER:
            t0 = time.perf_counter()
            cols = ', '.join(config.TABLES[table])
            path = config.OUTPUT / f'{table}.csv'
            with path.open('rb') as f, cur.copy(
                    f'COPY {table} ({cols}) FROM STDIN WITH (FORMAT csv, HEADER true)') as copy:
                while chunk := f.read(1 << 20):
                    copy.write(chunk)
            if table in config.SURROGATE_KEYS:
                key = config.SURROGATE_KEYS[table]
                cur.execute(f"SELECT setval(pg_get_serial_sequence('{table}', '{key}'), "
                            f"coalesce((SELECT max({key}) FROM {table}), 0) + 1, false)")
            cur.execute(f'SELECT count(*) FROM {table}')
            log(f'  {table}: {cur.fetchone()[0]:,} filas ({time.perf_counter() - t0:.1f} s)')
    conn.commit()
    with conn.cursor() as cur:
        conn.autocommit = True
        cur.execute('ANALYZE')


def main():
    missing = [t for t in LOAD_ORDER if not (config.OUTPUT / f'{t}.csv').exists()]
    if missing:
        sys.exit(f'Faltan CSV en {config.OUTPUT}: {", ".join(missing)}. Ejecuta antes: python -m etl.run')
    t0 = time.perf_counter()
    with connect() as conn:
        load(conn)
    print(f'Carga completada en {time.perf_counter() - t0:.1f} s')


if __name__ == '__main__':
    main()
