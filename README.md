# MAICE-data-eng — Football Data Mart

A football Data Mart (a constellation of facts: `fact_game` + `fact_appearance`) in PostgreSQL, populated from
three public sources and exploited with analytical queries, a Reverse ETL, a REST API and a dashboard:

| Source | What it provides | Download |
|---|---|---|
| [Transfermarkt (Kaggle)](https://www.kaggle.com/datasets/davidcariboo/player-scores) | Games, appearances, players, clubs, competitions, referees | Kaggle (account required) |
| [OpenFootballBase](https://github.com/florentfougeres/OpenFootballBase-Data) release `data-1.45.3` | Coordinates and city of each club (linked by Transfermarkt id) and match start time | GitHub, pinned checksum |
| [Meteostat bulk](https://meteostat.net/docs/data/bulk) | Station catalog and hourly observations | data.meteostat.net |

The data (~10 GB) is **not** in the repository: it is downloaded with `scripts/download_data.py`.

## Flow overview

```
Sources ──► ETL (DuckDB) ──► CSV ──► PostgreSQL (Data Mart)
                                          │
                                          ▼
                                   Reverse ETL (part5/reverse_etl.py)
                                          │
                                          ▼
                                   ops.* schema (operational DB)
                                     │              │
                                     ▼              ▼
                                REST API        Dashboard
                              (port 8000)      (port 8501)
```

Everything runs from a single Docker image (`football-app`) that contains the ETL and Part 5.

## Requirements

- Docker and Docker Compose, **or** Python 3.12+ with `pip install -r requirements.txt`.
- ~12 GB of free disk space and ~2 GB of RAM (the ETL reads Meteostat year by year; measured peak: 0.9 GB).
- Kaggle credentials to download Transfermarkt: <https://www.kaggle.com/settings> → *API*.
  They are not needed if you start from the already processed CSVs (see below).

## Getting started

```bash
cp .env.example .env              # and fill in KAGGLE_USERNAME / KAGGLE_KEY
```

### Step 1. Build the image and load the Data Mart

**Option A: from the original sources** (downloads ~10 GB):

```bash
docker compose up -d postgres                                          # DB with the init/01_schema.sql schema
docker compose run --rm etl python scripts/download_data.py            # download and verification (~10 GB)
docker compose run --rm etl                                            # ETL + load into PostgreSQL
docker compose run --rm etl python -m pytest -q                        # tests
```

**Option B: from the already processed CSVs** (nothing to download):

```bash
mkdir -p data/processed            # copy the 9 CSVs here (dim_*.csv and fact_*.csv, ~115 MB)
docker compose up -d postgres
docker compose run --rm etl python -m etl.load
```

The load is a full reload (`TRUNCATE` + `COPY`): it can be repeated without duplicating data.
Quick check:

```bash
docker compose exec postgres psql -U football -d football_dw -c \
  "SELECT COUNT(*) FROM fact_game; SELECT COUNT(*) FROM fact_appearance;"
# expected: 88,958 and 1,894,350
```

### Step 2. Part 4: analytical queries

Requires the Data Mart to be loaded (step 1).

```bash
docker compose run --rm etl python -m analytics.run                    # analytical queries + benchmark
```

### Step 3. Part 5: Reverse ETL, API and dashboard

Requires the Data Mart to be loaded (step 1).

```bash
docker compose build etl                      # only the first time or if requirements.txt changes
docker compose run --rm reverse_etl           # writes the ops.* tables (~2 s)
docker compose up -d api dashboard            # starts the API and the dashboard
```

| Service | URL | What it is |
|---|---|---|
| Dashboard | <http://localhost:8501> | Streamlit with 5 tabs |
| REST API | <http://localhost:8000> | Read-only FastAPI on top of `ops` |
| API documentation | <http://localhost:8000/docs> | Interactive Swagger |

To stop: `docker compose down` (does not delete the data; `down -v` does delete the PostgreSQL volume).

**When to repeat the Reverse ETL:** every time the Data Mart is reloaded or the definitions in
`part5/reverse_etl.py` change. It is idempotent (`TRUNCATE` + `COPY` per table).

### Without Docker (local Python)

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python scripts/download_data.py    # download and checksum verification
python -m etl.run                  # generates data/processed/*.csv and data/processed/REPORT.md
python -m etl.load                 # loads the CSVs into PostgreSQL (PGHOST, PGPORT, POSTGRES_* or .env)
python -m pytest -q
python -m analytics.run            # analytical queries on PostgreSQL + benchmark

# Part 5
export MART_URL=postgresql://football:football_pass@localhost:5432/football_dw
python part5/reverse_etl.py
uvicorn part5.api:app --port 8000
streamlit run part5/dashboard.py
```

`python -m etl.run --load` performs the last two steps in a row. The load is a full reload
(TRUNCATE + COPY): it can be repeated without duplicating data.

### Sharing the result without repeating the download

The CSVs in `data/processed/` (~115 MB) are the complete output of the ETL. Whoever receives them (via Drive, not via
git) only needs to copy them into `data/processed/` and run `python -m etl.load` (or
`docker compose run --rm etl python -m etl.load`).

## Part 5: Data exploitation

### Reverse ETL (`part5/reverse_etl.py`)

Computes insights in the Data Mart and writes them to the operational schema `ops`:

| Table | Contents | Business question |
|---|---|---|
| `ops.player_away_per90` | Goals and assists per 90' as the away player, with ranking (minimum 900 minutes) | Q2 |
| `ops.club_adverse_weather` | Goals per match for each club in adverse and normal weather, and their difference | Q3 |
| `ops.reverse_etl_log` | Rows written and seconds per table and run | — |

Parameters (constants at the top of the script):

- `MIN_AWAY_MINUTES = 900`: minimum minutes played away to enter the ranking.
- `MIN_MATCHES_BUCKET = 15`: minimum matches per club with and without adverse weather.
- `ADVERSE_SQL`: definition of **adverse weather**: wind ≥ 29 km/h, precipitation ≥ 2.5 mm,
  or temperature < 5 °C / ≥ 28 °C. A null value counts as "not adverse".

Environment variables: `MART_URL` (Data Mart) and `OPS_URL` (operational DB; by default, the same one). In Docker
they are built automatically from the `POSTGRES_*` variables in `.env`. With a different `OPS_URL` you can
write to another database, which must already exist.

### REST API (`part5/api.py`)

| Endpoint | Description |
|---|---|
| `GET /health` | Status and latest Reverse ETL runs |
| `GET /players/away-top?limit=20&min_minutes=900` | Best away goals/90' |
| `GET /clubs/weather-impact?league=&limit=20` | Clubs sorted by goal difference in adverse weather |
| `GET /clubs/{club_key}/weather-impact` | Detail for one club (404 if it lacks enough data) |

```bash
curl -s localhost:8000/health
curl -s "localhost:8000/players/away-top?limit=3"
```

### Dashboard (`part5/dashboard.py`)

| Tab | Source | Contents |
|---|---|---|
| Summary | Data Mart | Matches, appearances, and weather and attendance coverage |
| Weather and attendance | Data Mart | Attendance relative to the club's average by temperature, rain and wind band |
| Performance vs attendance | Data Mart | Goals and assists per 90' by attendance quartile, home vs away (Q5) |
| Top away players | `ops` | Ranking of away goals/90', with a minutes filter |
| Clubs and adverse weather | `ops` | Goals per match in adverse and normal weather, with a league filter |

Queries are cached for 10 minutes. The files in `part5/` are mounted as a volume: if they are edited,
Streamlit and uvicorn reload on their own, with no need to rebuild the image.

### Q5 queries

`sql/q5_attendance_weather_performance.sql` contains the queries for question 5 (attendance, weather and
performance) and the preliminary checks of the link between `fact_game` and `fact_appearance`
(`date_key`, `home_club_key`, `away_club_key`). They are run with:

```bash
docker compose exec -T postgres psql -U football -d football_dw < sql/q5_attendance_weather_performance.sql
```

## Structure

```
init/01_schema.sql        Data Mart schema (unmodified)
scripts/download_data.py  idempotent download of the three sources + verification (scripts/checksums.sha256)
etl/config.py             paths and parameters (thresholds, time windows…)
etl/rules.py              cleaning rules as DuckDB macros (normalization, bands, season, start time)
etl/staging.py            extraction: only the necessary columns, with types and clean text
etl/dimensions.py         dim_date, dim_competition, dim_club, dim_player, dim_referee, dim_stadium
etl/weather.py            dim_weather: club -> Meteostat station -> match observations
etl/facts.py              fact_game, fact_appearance
etl/checks.py             integrity (rows vs. source, uniqueness, orphans, NOT NULL, ranges) and coverage
etl/run.py                orchestration, CSV export and report with timings
etl/load.py               loading into PostgreSQL with COPY
analytics/00_views.sql    analytical views ("analytics" schema): classified weather, club-match
analytics/q*.sql          one query per business question (Part 4)
analytics/run.py          runs the queries, measures timings and writes analytics/results/
part5/reverse_etl.py      Reverse ETL: Data Mart -> ops schema
part5/api.py              REST API (FastAPI) on top of ops
part5/dashboard.py        dashboard (Streamlit)
sql/                      analytical queries (Q5)
tests/                    tests for the rules, schema consistency and the analytical queries
```

The ETL uses DuckDB as the staging engine (`work/football.duckdb`) and PostgreSQL as the destination.
The result is deterministic: two runs with the same data produce byte-for-byte identical CSVs.

## Troubleshooting

| Symptom | Cause and solution |
|---|---|
| `No files found ... /app/datasets/transfer/games.csv` | The full ETL was run without downloading the data. Use option B of step 1 or run `scripts/download_data.py` |
| `relation "fact_game" does not exist` | The PostgreSQL volume was created without the schema. `docker compose down -v` and `docker compose up -d postgres` (deletes the data) |
| `relation "ops...." does not exist` in the dashboard or API | `docker compose run --rm reverse_etl` has not been run |
| A container shows as `Exited` | `docker compose logs api` or `docker compose logs dashboard` |
| Port 8000 or 8501 in use | Change the first number in `ports` in `docker-compose.yml` (for example `"8080:8000"`) |
| Permission errors in `data/` or `work/` | `sudo chown -R $USER data work` |
| Changes in `part5/` are not reflected | `docker compose restart api dashboard` |

## Integration decisions

**Intact schema.** No table, column or constraint has been modified. Auxiliary identifiers
(`game_id`, `appearance_id`, station used, distance…) stay in staging. The `ops` (Part 5) and `analytics`
(Part 4) schemas are independent and do not touch the Data Mart tables.

**NULL when there is no data.** Values are not invented or replaced with zeros:

- `fact_appearance.shots` / `target_shots`: no source has them → always NULL.
- `dim_weather.wmo_code`: Meteostat does not publish WMO codes, but its own condition code (`coco`),
  which is translated to text in `condition` (`etl/reference/meteostat_coco.csv`, from the Meteostat documentation).
- Heights outside 140–220 cm and the Transfermarkt position `Missing` are considered unknown.

**Unknown members** (only for `NOT NULL` columns): competitions in `games.csv` that are not in
`competitions.csv` (5) and clubs with no name in any source (104) are loaded with their real Transfermarkt id and
`name = 'Desconocido'`, so as not to mix distinct entities into a single member.

**Clubs.** Name: `clubs.csv` → name in `games.csv` → name in OpenFootballBase. Country: league in
`clubs.csv` → last domestic league played → domestic cup played (if always from the same country) → OpenFootballBase
country translated to Transfermarkt nomenclature when the mapping is unambiguous (≥95%).

**Stadiums.** City and country only if the match stadium matches the home club's stadium in
OpenFootballBase (similar name) and all clubs that play there agree on the city.

**Weather** (`etl/weather.py`):

1. Home club → OpenFootballBase by `transfermarkt_id` (25 repeated ids are discarded).
2. Candidate stations: the 5 closest to the club's coordinates within ≤ 50 km; if the club has no
   coordinates, stations whose name exactly matches its city in the same country.
3. Window: [start time, +2 h] if OpenFootballBase provides the time; otherwise 12:00–22:00. Local time
   converted to UTC using the station's time zone.
4. First candidate station with temperature in the window. Mean temperature, humidity and wind;
   circular mean of the direction; sum of precipitation; most frequent condition.
5. The coordinates are those of the club, not the stadium: to avoid assigning another city's weather,
   national-team competitions and stadiums where the home club played only once (finals, neutral
   venues) are excluded.
6. Bands: temperature in 5 ranges, rain by mean intensity (WMO thresholds in mm/h), wind by Beaufort scale.

## Known limitations

- Precipitation is only measured in ~51% of matches: the rain bands and the definition of
  adverse weather underestimate rain. The dashboard shows matches without a measurement as "No data".
- 36.9% of matches with weather use the 12:00–22:00 window instead of the actual start time.
- The weather station is at a median of 8–10 km from the club, not at the pitch.
- "Away" is defined as `club_key <> home_club_key`; in national-team competitions or neutral venues
  this is debatable.
- `shots` and `target_shots` are always NULL (no source has them).

## Results (reference data)

| Table | Rows |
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
| ops.player_away_per90 | 14,319 |
| ops.club_adverse_weather | 563 |

Matches with weather data: 76,819 (86.4%), half of them with the actual start time. Full coverage per
column, checks and timings are in `data/processed/REPORT.md` after each run.

## Analytical queries (Part 4)

`python -m analytics.run` creates the views in the `analytics` schema and runs each `analytics/q*.sql`
(one warm-up + 5 measured with `EXPLAIN (ANALYZE)`). It saves each query's result in
`analytics/results/<query>.csv` and the timings table with the results in `analytics/results/BENCHMARK.md`.

| Query | Business question | SQL techniques |
|---|---|---|
| `q1_weather_goals_minutes` | How do goals and minutes played vary with temperature, rain or wind? | CTEs, GROUPING SETS, window over the aggregate |
| `q2_away_goals_per90` | Which players have the best goals/90 min ratio away from home? | CTEs, DENSE_RANK, RANK by position, PERCENT_RANK |
| `q3_adverse_scoring_clubs_leagues` | Which clubs or leagues score the most in adverse conditions? | ROLLUP (league → club), GROUPING(), RANK by level |
| `q4_weather_cards` | Does the weather affect the number of cards? | AVG() OVER (per referee) to control for their strictness, GROUPING SETS |
| `q5a_attendance_adverse_weather` | How does attendance vary with adverse weather? | LAG, 5-match moving average, percentile_cont, GROUPING SETS |
| `q5b_attendance_performance_home_away` | Does the attendance level influence G+A/90 of home and away players? | NTILE(4) per home club, CUBE, window over the aggregate |

**Adverse condition** (`analytics.v_weather`): mean rainfall ≥ 2.5 mm/h or a Meteostat rain condition
(`Rain` or more intense; `Light Rain` and `Rain Shower` do not count), snow, sleet, hail or thunderstorm; wind ≥ 29 km/h; or temperature < 5 °C or ≥ 28 °C. A
component that was not measured counts neither for nor against. Bands with fewer than 300 matches are flagged with `small_sample`.

**Homonymous leagues** (`q3`): grouping is done by competition key, not by name, because Premier Liga,
Superliga and Bundesliga each exist in two countries.

**Attendance level** (`q5b`): quartiles relative to each club's home matches (minimum 20), so as not to
confuse crowd level with club size.
