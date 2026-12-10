"""Construye el Data Mart en DuckDB, lo comprueba y exporta un CSV por tabla.

    python -m etl.run           # staging -> dimensiones -> meteorología -> hechos -> comprobaciones -> CSV
    python -m etl.run --load    # además carga los CSV en PostgreSQL

Salidas: data/processed/<tabla>.csv y data/processed/REPORT.md (cobertura, comprobaciones y tiempos).
"""
import argparse
import sys
import time
from datetime import datetime, timezone

import duckdb

from . import checks, config, dimensions, facts, rules, staging, weather


def export(con):
    config.OUTPUT.mkdir(parents=True, exist_ok=True)
    for table, cols in config.TABLES.items():
        # ORDER BY ALL: mismo contenido y mismo orden de filas en cada ejecución
        con.execute(f"COPY (SELECT {', '.join(cols)} FROM {table} ORDER BY ALL) "
                    f"TO '{config.OUTPUT / f'{table}.csv'}' (HEADER, DELIMITER ',')")


def weather_summary(con):
    return con.execute("""
        SELECT method, window_type, count(*) AS games, round(median(km), 1) AS median_km
        FROM stg_game_weather GROUP BY ALL ORDER BY games DESC""").fetchall()


def write_report(con, timings, results, coverage):
    games = con.execute('SELECT count(*) FROM fact_game').fetchone()[0]
    lines = [f'# Informe del ETL ({datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC)', '',
             '## Tiempos por paso', '', '| Paso | Segundos |', '|---|---|']
    lines += [f'| {step} | {secs:.1f} |' for step, secs in timings]
    lines += ['', '## Filas por tabla', '', '| Tabla | Filas |', '|---|---|']
    lines += [f'| {t} | {con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]:,} |' for t in config.TABLES]
    lines += ['', '## Meteorología', '',
              '| Estación por | Ventana | Partidos | % partidos | Distancia mediana (km) |', '|---|---|---|---|---|']
    lines += [f'| {m} | {w} | {n:,} | {100 * n / games:.1f} % | {km if km is not None else "-"} |'
              for m, w, n, km in weather_summary(con)]
    unknown = con.execute(f"""
        SELECT (SELECT count(*) FROM dim_club WHERE name = '{config.UNKNOWN_LABEL}'),
               (SELECT count(*) FROM dim_competition WHERE name = '{config.UNKNOWN_LABEL}'),
               (SELECT count(*) FROM dim_player WHERE name = '{config.UNKNOWN_LABEL}')""").fetchone()
    lines += ['', '## Miembros desconocidos', '',
              f'- Clubes con nombre "{config.UNKNOWN_LABEL}": {unknown[0]}',
              f'- Competiciones con nombre "{config.UNKNOWN_LABEL}": {unknown[1]}',
              f'- Jugadores con nombre "{config.UNKNOWN_LABEL}": {unknown[2]}']
    failed = [r for r in results if not r[1]]
    lines += ['', f'## Comprobaciones: {len(results) - len(failed)}/{len(results)} correctas', '',
              '| Comprobación | Resultado | Detalle |', '|---|---|---|']
    lines += [f'| `{name}` | {"OK" if ok else "FALLA"} | {detail} |' for name, ok, detail in results]
    lines += ['', '## Cobertura por columna', '', '| Tabla | Columna | Filas | Con valor | % |', '|---|---|---|---|---|']
    lines += [f'| {t} | {c} | {n:,} | {f:,} | {100 * f / n if n else 0:.1f} % |' for t, c, n, f in coverage]
    (config.OUTPUT / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    return failed


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--load', action='store_true', help='cargar después en PostgreSQL')
    args = parser.parse_args()

    config.WORK_DB.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.WORK_DB))
    con.execute(f"SET memory_limit = '{config.DUCKDB_MEMORY_LIMIT}'")
    rules.register(con)

    timings = []

    def step(name, fn, *a):
        print(f'> {name}', flush=True)
        t0 = time.perf_counter()
        out = fn(*a)
        timings.append((name, time.perf_counter() - t0))
        print(f'  {timings[-1][1]:.1f} s', flush=True)
        return out

    step('staging', staging.run, con)
    step('dimensiones', dimensions.run, con)
    step('meteorología', weather.run, con)
    step('hechos', facts.run, con)
    results, coverage = step('comprobaciones', checks.run, con)
    step('exportar CSV', export, con)
    failed = write_report(con, timings, results, coverage)
    con.close()

    print(f'CSV e informe en {config.OUTPUT}')
    for name, _, detail in failed:
        print(f'FALLA: {name} ({detail})')
    if failed:
        sys.exit(1)

    if args.load:
        from . import load
        load.main()


if __name__ == '__main__':
    main()
