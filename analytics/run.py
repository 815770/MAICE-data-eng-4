"""Ejecuta las consultas analíticas (Parte 4) sobre PostgreSQL y mide su rendimiento.

Uso:
    python -m analytics.run [--repeat N]

1. Crea/actualiza las vistas de analytics/00_views.sql (esquema "analytics").
2. Para cada analytics/q*.sql: una ejecución de calentamiento y N ejecuciones con
   EXPLAIN (ANALYZE, FORMAT JSON) para obtener el tiempo de ejecución en el servidor.
3. Guarda el resultado de cada consulta en analytics/results/<consulta>.csv y escribe
   analytics/results/BENCHMARK.md con la tabla de tiempos y los resultados.
"""
import argparse
import csv
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from etl.load import connect

HERE = Path(__file__).resolve().parent
RESULTS = HERE / 'results'
PREVIEW_ROWS = 40


def queries():
    return sorted(HERE.glob('q*.sql'))


def question(sql):
    """Primera línea de comentario de la consulta: la pregunta de negocio."""
    first = next(line for line in sql.splitlines() if line.startswith('--'))
    return first.lstrip('- ').strip()


def techniques(sql):
    for line in sql.splitlines():
        if line.startswith('-- Técnicas:'):
            return line.split(':', 1)[1].strip()
    return ''


def explain_times(cur, sql, repeat):
    body = sql.strip().rstrip(';')
    cur.execute(body)                      # calentamiento (caché de PostgreSQL)
    cur.fetchall()
    exec_ms, plan_ms = [], []
    for _ in range(repeat):
        cur.execute('EXPLAIN (ANALYZE, FORMAT JSON) ' + body)
        plan = cur.fetchone()[0][0]
        exec_ms.append(plan['Execution Time'])
        plan_ms.append(plan['Planning Time'])
    return exec_ms, plan_ms


def fetch(cur, sql):
    t0 = time.perf_counter()
    cur.execute(sql)
    rows = cur.fetchall()
    client_ms = (time.perf_counter() - t0) * 1000
    cols = [d.name for d in cur.description]
    return cols, rows, client_ms


def markdown_table(cols, rows):
    fmt = lambda v: '' if v is None else str(v)
    lines = ['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
    lines += ['| ' + ' | '.join(fmt(v) for v in row) + ' |' for row in rows]
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--repeat', type=int, default=5, help='ejecuciones medidas por consulta')
    args = parser.parse_args()

    RESULTS.mkdir(exist_ok=True)
    bench, sections = [], []
    with connect() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute((HERE / '00_views.sql').read_text())
            cur.execute('SELECT version()')
            server = cur.fetchone()[0].split(' on ')[0]
            for path in queries():
                sql = path.read_text()
                exec_ms, plan_ms = explain_times(cur, sql, args.repeat)
                cols, rows, client_ms = fetch(cur, sql)
                with (RESULTS / f'{path.stem}.csv').open('w', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow(cols)
                    writer.writerows(rows)
                bench.append((path.stem, techniques(sql), len(rows), statistics.median(exec_ms),
                              min(exec_ms), max(exec_ms), statistics.median(plan_ms), client_ms))
                sections.append(f'## {path.stem}\n\n**{question(sql)}**\n\n'
                                + markdown_table(cols, rows[:PREVIEW_ROWS])
                                + (f'\n\n_(primeras {PREVIEW_ROWS} de {len(rows)} filas; '
                                   f'completo en `{path.stem}.csv`)_' if len(rows) > PREVIEW_ROWS else ''))
                print(f'  {path.stem}: {len(rows)} filas, mediana {statistics.median(exec_ms):,.0f} ms')

    header = ['Consulta', 'Técnicas', 'Filas', 'Ejecución mediana (ms)', 'Mín (ms)', 'Máx (ms)',
              'Planificación (ms)', 'Ida y vuelta cliente (ms)']
    table = [(name, tech, n, f'{med:,.1f}', f'{lo:,.1f}', f'{hi:,.1f}', f'{plan:,.1f}', f'{cli:,.1f}')
             for name, tech, n, med, lo, hi, plan, cli in bench]
    now = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    report = (f'# Consultas analíticas: benchmark y resultados ({now})\n\n'
              f'Servidor: {server}. Tiempos de `EXPLAIN (ANALYZE)` en el servidor: mediana de '
              f'{args.repeat} ejecuciones tras una de calentamiento.\n\n'
              + markdown_table(header, table) + '\n\n' + '\n\n'.join(sections) + '\n')
    (RESULTS / 'BENCHMARK.md').write_text(report)
    print(f'Informe: {RESULTS / "BENCHMARK.md"}')


if __name__ == '__main__':
    main()
