"""Coherencia con el esquema SQL y comprobaciones sobre el resultado del ETL (si ya se ha ejecutado)."""
import csv
import re

import duckdb
import pytest

from etl import checks, config


def schema_columns():
    sql = (config.ROOT / 'init' / '01_schema.sql').read_text()
    tables = {}
    for name, body in re.findall(r'CREATE TABLE (\w+) \((.*?)\n\);', sql, re.S):
        cols = [line.split()[0] for line in body.strip().splitlines()
                if line.strip() and not line.strip().startswith('--')]
        tables[name] = cols
    return tables


def test_config_matches_schema():
    assert schema_columns() == config.TABLES


@pytest.mark.skipif(not config.WORK_DB.exists(), reason='ejecuta antes: python -m etl.run')
def test_integrity_checks_pass():
    con = duckdb.connect(str(config.WORK_DB), read_only=True)
    results, _ = checks.run(con)
    failed = [f'{name}: {detail}' for name, ok, detail in results if not ok]
    assert not failed, failed


@pytest.mark.skipif(not (config.OUTPUT / 'fact_game.csv').exists(), reason='ejecuta antes: python -m etl.run')
@pytest.mark.parametrize('table', list(config.TABLES))
def test_csv_header(table):
    with (config.OUTPUT / f'{table}.csv').open() as f:
        assert next(csv.reader(f)) == config.TABLES[table]
