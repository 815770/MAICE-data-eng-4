"""Reglas de limpieza y derivación (etl/rules.py)."""
import duckdb
import pytest

from etl import rules


@pytest.fixture(scope='module')
def con():
    c = duckdb.connect()
    rules.register(c)
    return c


def val(con, expr):
    return con.execute(f'SELECT {expr}').fetchone()[0]


@pytest.mark.parametrize('kickoff, minutes, offset', [
    ('15:00', 900, None),
    ('19.45', 1185, None),
    ('13:00 UTC-3', 780, -3),
    ('21:00 UTC+3', 1260, 3),
    ('TBD', None, None),
    ('25:00', None, None),
])
def test_kickoff(con, kickoff, minutes, offset):
    assert val(con, f"kickoff_minutes('{kickoff}')") == minutes
    assert val(con, f"kickoff_utc_offset('{kickoff}')") == offset


@pytest.mark.parametrize('date, season', [
    ('2019-08-17', '2019/20'), ('2020-05-30', '2019/20'), ('2000-01-01', '1999/00')])
def test_season(con, date, season):
    assert val(con, f"season_label(DATE '{date}')") == season


def test_bands(con):
    assert val(con, 'temp_band(4)').startswith('Muy frío')
    assert val(con, 'temp_band(12)').startswith('Templado')
    assert val(con, 'temp_band(28)').startswith('Caluroso')
    assert val(con, 'rain_band(0)') == 'Sin lluvia'
    assert val(con, 'rain_band(3.0)').startswith('Lluvia moderada')
    assert val(con, 'wind_band(30)').startswith('Fuerte')
    assert val(con, 'temp_band(NULL)') is None
    assert val(con, 'rain_band(NULL)') is None


def test_haversine(con):
    # Madrid - Barcelona: unos 505 km
    assert val(con, 'haversine_km(40.4168, -3.7038, 41.3874, 2.1686)') == pytest.approx(505, abs=5)
    assert val(con, 'haversine_km(1, 1, 1, 1)') == 0


def test_text(con):
    assert val(con, "norm('  Estádio  D. Afonso-Henriques ')") == 'estadio d afonso henriques'
    assert val(con, "clean_text('   ')") is None
    assert val(con, "stadium_core('Spotify Camp Nou')") == 'spotify nou'
    assert val(con, "stadium_core('Camp Nou')") == 'nou'
    assert val(con, "pretty_slug('uefa-champions-league')") == 'Uefa Champions League'
