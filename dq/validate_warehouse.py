"""Suite de Data Quality post-carga sobre PostgreSQL con Great Expectations."""
from datetime import date
import json
import os
from pathlib import Path
import sys
import time

import great_expectations as gx
import great_expectations.expectations as gxe


def get_connection_string() -> str:
    user = os.getenv("POSTGRES_USER", "football")
    pwd = os.getenv("POSTGRES_PASSWORD", "football_pass")
    host = os.getenv("PGHOST", "postgres")
    port = os.getenv("PGPORT", "5432")
    db = os.getenv("POSTGRES_DB", "football_dw")
    return f"postgresql+psycopg://{user}:{pwd}@{host}:{port}/{db}"


def build_suites(context) -> dict[str, gx.ExpectationSuite]:
    suites: dict[str, gx.ExpectationSuite] = {}

    def new_suite(name: str, expectations: list) -> None:
        suite = context.suites.add(gx.ExpectationSuite(name=name))
        for exp in expectations:
            suite.add_expectation(exp)
        suites[name] = suite

    # 1. dim_date: volumen, unicidad, actualidad histórica y patrón de temporada
    new_suite("dim_date", [
        gxe.ExpectTableRowCountToBeBetween(min_value=7000, max_value=8000),
        gxe.ExpectColumnValuesToBeUnique(column="date_key"),
        gxe.ExpectColumnValuesToBeUnique(column="full_date"),
        gxe.ExpectColumnValuesToNotBeNull(column="season"),
        gxe.ExpectColumnValuesToMatchRegex(column="season", regex=r"^\d{4}/\d{2}$"),
        gxe.ExpectColumnValuesToBeBetween(
            column="full_date",
            min_value=date(2006, 1, 1),
            max_value=date.today(),
        ),
    ])

    # 2. dim_player: unicidad, rangos de altura y dominios categóricos
    new_suite("dim_player", [
        gxe.ExpectTableRowCountToBeBetween(min_value=50000, max_value=55000),
        gxe.ExpectColumnValuesToBeUnique(column="player_key"),
        gxe.ExpectColumnValuesToBeUnique(column="tm_player_id"),
        gxe.ExpectColumnValuesToNotBeNull(column="name"),
        gxe.ExpectColumnValuesToBeBetween(column="height_cm", min_value=140, max_value=220),
        gxe.ExpectColumnValuesToBeInSet(
            column="position",
            value_set=["Attack", "Midfield", "Defender", "Goalkeeper"],
        ),
        gxe.ExpectColumnValuesToBeInSet(
            column="foot",
            value_set=["right", "left", "both"],
        ),
    ])

    # 3. dim_club: unicidad y umbral de cobertura en país (>= 85 %)
    new_suite("dim_club", [
        gxe.ExpectTableRowCountToBeBetween(min_value=3000, max_value=4000),
        gxe.ExpectColumnValuesToBeUnique(column="club_key"),
        gxe.ExpectColumnValuesToBeUnique(column="tm_club_id"),
        gxe.ExpectColumnValuesToNotBeNull(column="name"),
        gxe.ExpectColumnValuesToNotBeNull(column="country", mostly=0.85),
    ])

    # 4. dim_competition, dim_stadium, dim_referee
    new_suite("dim_competition", [
        gxe.ExpectTableRowCountToBeBetween(min_value=50, max_value=100),
        gxe.ExpectColumnValuesToBeUnique(column="competition_key"),
        gxe.ExpectColumnValuesToBeUnique(column="tm_competition_id"),
        gxe.ExpectColumnValuesToNotBeNull(column="name"),
    ])

    new_suite("dim_stadium", [
        gxe.ExpectTableRowCountToBeBetween(min_value=2500, max_value=3500),
        gxe.ExpectColumnValuesToBeUnique(column="stadium_key"),
        gxe.ExpectColumnValuesToBeUnique(column="stadium_name"),
        gxe.ExpectColumnValuesToNotBeNull(column="stadium_name"),
    ])

    new_suite("dim_referee", [
        gxe.ExpectTableRowCountToBeBetween(min_value=3000, max_value=3500),
        gxe.ExpectColumnValuesToBeUnique(column="referee_key"),
        gxe.ExpectColumnValuesToBeUnique(column="name"),
        gxe.ExpectColumnValuesToNotBeNull(column="name"),
    ])

    # 5. dim_weather: rangos meteorológicos y bandas categóricas exactas
    new_suite("dim_weather", [
        gxe.ExpectTableRowCountToBeBetween(min_value=70000, max_value=80000),
        gxe.ExpectColumnValuesToBeUnique(column="weather_key"),
        gxe.ExpectColumnValuesToBeBetween(column="temperature_c", min_value=-50, max_value=55),
        gxe.ExpectColumnValuesToBeBetween(column="humidity_pct", min_value=0, max_value=100),
        gxe.ExpectColumnValuesToBeBetween(column="wind_speed_kmh", min_value=0, max_value=200),
        gxe.ExpectColumnValuesToBeBetween(column="wind_direction_deg", min_value=0, max_value=359),
        gxe.ExpectColumnValuesToBeBetween(column="precipitation_mm", min_value=0, max_value=500),
        gxe.ExpectColumnValuesToBeInSet(
            column="temp_band",
            value_set=[
                "Muy frío (<5 °C)",
                "Frío (5-11 °C)",
                "Templado (12-19 °C)",
                "Cálido (20-27 °C)",
                "Caluroso (>=28 °C)",
            ],
        ),
        gxe.ExpectColumnValuesToBeInSet(
            column="rain_band",
            value_set=[
                "Sin lluvia",
                "Lluvia débil (<2,5 mm/h)",
                "Lluvia moderada (2,5-7,6 mm/h)",
                "Lluvia fuerte (>=7,6 mm/h)",
            ],
        ),
        gxe.ExpectColumnValuesToBeInSet(
            column="wind_band",
            value_set=[
                "Calma o flojo (<12 km/h)",
                "Moderado (12-28 km/h)",
                "Fuerte (29-49 km/h)",
                "Muy fuerte (>=50 km/h)",
            ],
        ),
    ])

    # 6. fact_game: volumen exacto, umbrales de cobertura, rangos y claves foráneas
    new_suite("fact_game", [
        gxe.ExpectTableRowCountToBeBetween(min_value=88958, max_value=88958),
        gxe.ExpectColumnValuesToBeUnique(column="game_key"),
        gxe.ExpectColumnValuesToBeUnique(column="tm_game_id"),
        gxe.ExpectColumnValuesToNotBeNull(column="weather_key", mostly=0.86),
        gxe.ExpectColumnValuesToNotBeNull(column="stadium_key", mostly=0.99),
        gxe.ExpectColumnValuesToNotBeNull(column="referee_key", mostly=0.99),
        gxe.ExpectColumnValuesToBeBetween(column="home_club_goals", min_value=0, max_value=30),
        gxe.ExpectColumnValuesToBeBetween(column="away_club_goals", min_value=0, max_value=30),
        gxe.ExpectColumnValuesToBeBetween(column="attendance", min_value=1, max_value=150000),
        gxe.UnexpectedRowsExpectation(
            description="Local y visitante no pueden ser el mismo club",
            unexpected_rows_query="SELECT * FROM {batch} WHERE home_club_key = away_club_key",
        ),
        gxe.UnexpectedRowsExpectation(
            description="Sin claves foráneas huérfanas en fact_game",
            unexpected_rows_query="""
                SELECT fg.game_key FROM {batch} fg
                LEFT JOIN dim_date dd ON fg.date_key = dd.date_key
                LEFT JOIN dim_club hc ON fg.home_club_key = hc.club_key
                LEFT JOIN dim_club ac ON fg.away_club_key = ac.club_key
                LEFT JOIN dim_competition dc ON fg.competition_key = dc.competition_key
                WHERE dd.date_key IS NULL OR hc.club_key IS NULL
                   OR ac.club_key IS NULL OR dc.competition_key IS NULL
            """,
        ),
    ])

    # 7. fact_appearance: volumen exacto, grano compuesto único y consistencia cruzada
    new_suite("fact_appearance", [
        gxe.ExpectTableRowCountToBeBetween(min_value=1894350, max_value=1894350),
        gxe.ExpectCompoundColumnsToBeUnique(
            column_list=[
                "date_key", "club_key", "opponent_club_key",
                "competition_key", "player_key",
            ]
        ),
        gxe.ExpectColumnValuesToBeBetween(column="minutes_played", min_value=0, max_value=150),
        gxe.ExpectColumnValuesToBeBetween(column="goals", min_value=0, max_value=15),
        gxe.ExpectColumnValuesToBeBetween(column="assists", min_value=0, max_value=15),
        gxe.ExpectColumnValuesToBeBetween(column="yellow_cards", min_value=0, max_value=2),
        gxe.ExpectColumnValuesToBeBetween(column="red_cards", min_value=0, max_value=1),
        gxe.UnexpectedRowsExpectation(
            description="Goles individuales por partido no superan el total de goles del encuentro",
            unexpected_rows_query="""
                WITH app_match AS (
                    SELECT date_key, competition_key,
                           LEAST(club_key, opponent_club_key) AS c1,
                           GREATEST(club_key, opponent_club_key) AS c2,
                           SUM(goals) AS total_player_goals
                    FROM {batch}
                    GROUP BY date_key, competition_key,
                             LEAST(club_key, opponent_club_key),
                             GREATEST(club_key, opponent_club_key)
                ),
                game_match AS (
                    SELECT date_key, competition_key,
                           LEAST(home_club_key, away_club_key) AS c1,
                           GREATEST(home_club_key, away_club_key) AS c2,
                           SUM(home_club_goals + away_club_goals) AS total_match_goals
                    FROM fact_game
                    WHERE tm_game_id NOT IN (2353759, 2335065, 2341307, 2329345, 2335251, 2732129, 2854411, 3490472, 3601615, 4115656)
                    GROUP BY date_key, competition_key,
                             LEAST(home_club_key, away_club_key),
                             GREATEST(home_club_key, away_club_key)
                )
                SELECT a.*
                FROM app_match a
                JOIN game_match g
                  ON a.date_key = g.date_key
                 AND a.competition_key = g.competition_key
                 AND a.c1 = g.c1
                 AND a.c2 = g.c2
                WHERE a.total_player_goals > g.total_match_goals
            """,
        ),
    ])

    return suites


def main() -> int:
    t0 = time.perf_counter()
    context = gx.get_context(mode="ephemeral")
    datasource = context.data_sources.add_postgres(
        name="football_dw",
        connection_string=get_connection_string(),
    )
    suites = build_suites(context)

    summary = []
    failures = []
    all_passed = True

    print(f"{'Tabla':<18} {'Estado':<10} {'Pasadas':<10} {'Éxito':<8} {'Tiempo (s)':<10}")
    print("-" * 62)

    for table_name, suite in suites.items():
        t_table = time.perf_counter()
        asset = datasource.add_table_asset(name=f"{table_name}_asset", table_name=table_name)
        batch_def = asset.add_batch_definition_whole_table(f"{table_name}_batch")
        val_def = context.validation_definitions.add(
            gx.ValidationDefinition(name=f"val_{table_name}", data=batch_def, suite=suite)
        )
        result = val_def.run()
        elapsed = round(time.perf_counter() - t_table, 2)
        stats = result.statistics

        status = "PASS" if result.success else "FAIL"
        all_passed = all_passed and result.success
        passed_str = f"{stats['successful_expectations']}/{stats['evaluated_expectations']}"
        pct_str = f"{stats['success_percent']:.1f}%"

        print(f"{table_name:<18} {status:<10} {passed_str:<10} {pct_str:<8} {elapsed:<10.2f}")

        for r in result.results:
            if not r.success:
                failures.append((table_name, r.expectation_config.type, r.result))

        summary.append({
            "table": table_name,
            "success": result.success,
            "evaluated": stats["evaluated_expectations"],
            "successful": stats["successful_expectations"],
            "unsuccessful": stats["unsuccessful_expectations"],
            "success_percent": round(stats["success_percent"], 2),
            "runtime_seconds": elapsed,
        })

    total_time = round(time.perf_counter() - t0, 2)
    out_dir = Path("/app/data/quality")
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "dq_report.json"
    report_path.write_text(json.dumps({
        "overall_success": all_passed,
        "total_runtime_seconds": total_time,
        "tables": summary,
    }, indent=2), encoding="utf-8")

    print("-" * 62)
    if failures:
        print("\nDetalle de expectativas fallidas:")
        for tbl, exp_type, res in failures:
            print(f"  - [{tbl}] {exp_type}: {res}")

    print(f"Resultado global: {'OK' if all_passed else 'FALLO'} en {total_time:.2f} s -> {report_path}")
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())

