"""Las consultas analíticas se ejecutan sobre PostgreSQL y devuelven resultados coherentes con los hechos."""
from pathlib import Path

import psycopg
import pytest

from etl.load import connect

ANALYTICS = Path(__file__).resolve().parent.parent / 'analytics'
QUERIES = sorted(ANALYTICS.glob('q*.sql'))


@pytest.fixture(scope='module')
def cur():
    try:
        conn = connect()
    except psycopg.OperationalError:
        pytest.skip('PostgreSQL no disponible: docker compose up -d postgres && python -m etl.load')
    conn.autocommit = True
    with conn, conn.cursor() as c:
        c.execute('SELECT count(*) FROM fact_game')
        if c.fetchone()[0] == 0:
            pytest.skip('Data Mart vacío: ejecuta antes python -m etl.load')
        c.execute((ANALYTICS / '00_views.sql').read_text())
        yield c


def rows(cur, name):
    cur.execute((ANALYTICS / f'{name}.sql').read_text())
    cols = [d.name for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


@pytest.mark.parametrize('path', QUERIES, ids=lambda p: p.stem)
def test_query_returns_rows(cur, path):
    cur.execute(path.read_text())
    assert cur.fetchall()


def test_every_weather_row_is_classified(cur):
    cur.execute('SELECT (SELECT count(*) FROM dim_weather), count(*), count(adverse_type) '
                'FROM analytics.v_weather')
    n_dim, n_view, n_class = cur.fetchone()
    assert n_dim == n_view == n_class


def test_q1_total_matches_games_with_weather(cur):
    total = next(r for r in rows(cur, 'q1_weather_goals_minutes') if r['dimension'] == 'Total')
    cur.execute('SELECT count(*) FROM fact_game WHERE weather_key IS NOT NULL')
    assert total['matches'] == cur.fetchone()[0]


def test_q4_referee_residual_is_centered(cur):
    total = next(r for r in rows(cur, 'q4_weather_cards') if r['dimension'] == 'Total')
    assert abs(total['yellows_vs_referee_avg']) < 0.01


def test_q5b_cube_marginals_add_up(cur):
    result = rows(cur, 'q5b_attendance_performance_home_away')
    by_level = sum(r['appearances'] for r in result if r['attendance_level'] != 'Todos' and r['side'] == 'Ambos')
    grand = next(r for r in result if r['attendance_level'] == 'Todos' and r['side'] == 'Ambos')
    assert by_level == grand['appearances']


def test_q3_keeps_homonymous_leagues_apart(cur):
    leagues = [(r['league'], r['league_country']) for r in rows(cur, 'q3_adverse_scoring_clubs_leagues')
               if r['level'] == 'Liga']
    assert len(leagues) == len(set(leagues))
    assert {('Premier Liga', 'Russia'), ('Premier Liga', 'Ukraine')} <= set(leagues)
