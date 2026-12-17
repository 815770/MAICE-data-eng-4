# MAICE-data-eng — Football Data Mart

Data Mart de fútbol (constelación de hechos `fact_game` + `fact_appearance`) en PostgreSQL, poblado con
tres fuentes públicas:

| Fuente | Qué aporta | Descarga |
|---|---|---|
| [Transfermarkt (Kaggle)](https://www.kaggle.com/datasets/davidcariboo/player-scores) | Partidos, apariciones, jugadores, clubes, competiciones, árbitros | Kaggle (requiere cuenta) |
| [OpenFootballBase](https://github.com/florentfougeres/OpenFootballBase-Data) release `data-1.45.3` | Coordenadas y ciudad de cada club (enlazado por id de Transfermarkt) y hora de inicio de los partidos | GitHub, checksum fijado |
| [Meteostat bulk](https://meteostat.net/docs/data/bulk) | Catálogo de estaciones y observaciones horarias | data.meteostat.net |

Los datos (~10 GB) **no** están en el repositorio: se descargan con `scripts/download_data.py`.

## Requisitos

- Docker y Docker Compose, **o** Python 3.12+ con `pip install -r requirements.txt`.
- ~12 GB libres de disco y ~2 GB de RAM (el ETL lee Meteostat año a año; pico medido: 0,9 GB).
- Credenciales de Kaggle para descargar Transfermarkt: <https://www.kaggle.com/settings> → *API*.

## Puesta en marcha

```bash
cp .env.example .env              # y rellenar KAGGLE_USERNAME / KAGGLE_KEY
```

### Con Docker

```bash
docker compose up -d postgres                                          # BD con el esquema init/01_schema.sql
docker compose run --rm etl python scripts/download_data.py            # descarga y verificación (~10 GB)
docker compose run --rm etl                                            # ETL + carga en PostgreSQL
docker compose run --rm etl python -m pytest -q                        # tests
docker compose run --rm etl python -m analytics.run                    # consultas analíticas + benchmark
```

### Sin Docker (Python local)

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python scripts/download_data.py    # descarga y verificación de checksums
python -m etl.run                  # genera data/processed/*.csv y data/processed/REPORT.md
python -m etl.load                 # carga los CSV en PostgreSQL (PGHOST, PGPORT, POSTGRES_* o .env)
python -m pytest -q
python -m analytics.run            # consultas analíticas sobre PostgreSQL + benchmark
```

`python -m etl.run --load` hace los dos últimos pasos seguidos. La carga es una recarga completa
(TRUNCATE + COPY): se puede repetir sin duplicar datos.

### Compartir el resultado sin repetir la descarga

Los CSV de `data/processed/` (~115 MB) son la salida completa del ETL. Quien los reciba (por Drive, no por
git) solo necesita copiarlos en `data/processed/` y ejecutar `python -m etl.load` (o
`docker compose run --rm etl python -m etl.load`).

## Estructura

```
init/01_schema.sql        esquema del Data Mart (sin modificar)
scripts/download_data.py  descarga idempotente de las tres fuentes + verificación (scripts/checksums.sha256)
etl/config.py             rutas y parámetros (umbrales, ventanas horarias…)
etl/rules.py              reglas de limpieza como macros DuckDB (normalización, bandas, temporada, hora de inicio)
etl/staging.py            extracción: solo las columnas necesarias, con tipos y texto limpio
etl/dimensions.py         dim_date, dim_competition, dim_club, dim_player, dim_referee, dim_stadium
etl/weather.py            dim_weather: club -> estación Meteostat -> observaciones del partido
etl/facts.py              fact_game, fact_appearance
etl/checks.py             integridad (filas vs. fuente, unicidad, huérfanos, NOT NULL, rangos) y cobertura
etl/run.py                orquestación, exportación a CSV e informe con tiempos
etl/load.py               carga en PostgreSQL con COPY
analytics/00_views.sql    vistas analíticas (esquema "analytics"): meteorología clasificada, club-partido
analytics/q*.sql          una consulta por pregunta de negocio (Parte 4)
analytics/run.py          ejecuta las consultas, mide tiempos y escribe analytics/results/
tests/                    tests de reglas, de coherencia con el esquema y de las consultas analíticas
```

El ETL usa DuckDB como motor de staging (`work/football.duckdb`) y PostgreSQL como destino.
El resultado es determinista: dos ejecuciones con los mismos datos producen CSV idénticos byte a byte.

## Decisiones de integración

**Esquema intacto.** No se ha modificado ninguna tabla, columna ni restricción. Los identificadores
auxiliares (`game_id`, `appearance_id`, estación usada, distancia…) se quedan en staging.

**NULL cuando no hay dato.** No se inventan valores ni se sustituyen por ceros:

- `fact_appearance.shots` / `target_shots`: ninguna fuente los tiene → siempre NULL.
- `dim_weather.wmo_code`: Meteostat no publica códigos WMO, sino su propio código de condición (`coco`),
  que se traduce a texto en `condition` (`etl/reference/meteostat_coco.csv`, de la documentación de Meteostat).
- Alturas fuera de 140–220 cm y la posición `Missing` de Transfermarkt se consideran desconocidas.

**Miembros desconocidos** (solo para columnas `NOT NULL`): las competiciones de `games.csv` que no
están en `competitions.csv` (5) y los clubes sin nombre en ninguna fuente (104) se cargan con su id real de
Transfermarkt y `name = 'Desconocido'`, para no mezclar entidades distintas en un único miembro.

**Clubes.** Nombre: `clubs.csv` → nombre en `games.csv` → nombre en OpenFootballBase. País: liga de
`clubs.csv` → última liga nacional jugada → copa nacional jugada (si siempre del mismo país) → país de
OpenFootballBase traducido a la nomenclatura de Transfermarkt cuando la correspondencia es inequívoca (≥95 %).

**Estadios.** Ciudad y país solo si el estadio del partido coincide con el estadio del club local en
OpenFootballBase (nombre similar) y todos los clubes que juegan allí coinciden en la ciudad.

**Meteorología** (`etl/weather.py`):

1. Club local → OpenFootballBase por `transfermarkt_id` (se descartan 25 ids repetidos).
2. Estaciones candidatas: las 5 más cercanas a las coordenadas del club a ≤ 50 km; si el club no tiene
   coordenadas, estaciones cuyo nombre coincide exactamente con su ciudad en el mismo país.
3. Ventana: [hora de inicio, +2 h] si OpenFootballBase da la hora; si no, 12:00–22:00. Hora local
   convertida a UTC con la zona horaria de la estación.
4. Primera estación candidata con temperatura en la ventana. Media de temperatura, humedad y viento;
   media circular de la dirección; suma de precipitación; condición más frecuente.
5. Las coordenadas son las del club, no las del estadio: para no asignar el tiempo de otra ciudad se
   excluyen las competiciones de selecciones y los estadios en los que el club local solo jugó una vez
   (finales, sedes neutrales).
6. Bandas: temperatura en 5 tramos, lluvia por intensidad media (umbrales OMM en mm/h), viento por Beaufort.

## Resultado (datos de referencia)

| Tabla | Filas |
|---|---|
| dim_date | 7.333 |
| dim_player | 50.150 |
| dim_stadium | 2.968 |
| dim_club | 3.277 |
| dim_competition | 70 |
| dim_weather | 74.117 |
| dim_referee | 3.135 |
| fact_game | 88.958 |
| fact_appearance | 1.894.350 |

Partidos con meteorología: 76.819 (86,4 %), la mitad con la hora real de inicio. Cobertura completa por
columna, comprobaciones y tiempos en `data/processed/REPORT.md` tras cada ejecución.

## Consultas analíticas (Parte 4)

`python -m analytics.run` crea las vistas del esquema `analytics` y ejecuta cada `analytics/q*.sql`
(una de calentamiento + 5 medidas con `EXPLAIN (ANALYZE)`). Guarda el resultado de cada consulta en
`analytics/results/<consulta>.csv` y la tabla de tiempos con los resultados en `analytics/results/BENCHMARK.md`.

| Consulta | Pregunta de negocio | Técnicas SQL |
|---|---|---|
| `q1_weather_goals_minutes` | ¿Cómo varían goles y minutos jugados con temperatura, lluvia o viento? | CTEs, GROUPING SETS, ventana sobre el agregado |
| `q2_away_goals_per90` | ¿Qué jugadores tienen la mejor ratio de goles/90 min como visitantes? | CTEs, DENSE_RANK, RANK por posición, PERCENT_RANK |
| `q3_adverse_scoring_clubs_leagues` | ¿Qué clubes o ligas marcan más en condiciones adversas? | ROLLUP (liga → club), GROUPING(), RANK por nivel |
| `q4_weather_cards` | ¿Afecta el tiempo al número de tarjetas? | AVG() OVER (por árbitro) para controlar su severidad, GROUPING SETS |
| `q5a_attendance_adverse_weather` | ¿Cómo varía la asistencia con tiempo adverso? | LAG, media móvil de 5 partidos, percentile_cont, GROUPING SETS |
| `q5b_attendance_performance_home_away` | ¿Influye el nivel de asistencia en G+A/90 de locales y visitantes? | NTILE(4) por club local, CUBE, ventana sobre el agregado |

**Condición adversa** (`analytics.v_weather`): lluvia media ≥ 2,5 mm/h o condición Meteostat de lluvia
(`Rain` o más intensa; no cuentan `Light Rain` ni `Rain Shower`), nieve, aguanieve, granizo o tormenta; viento ≥ 29 km/h; o temperatura < 5 °C o ≥ 28 °C. Un componente
sin medir no cuenta ni a favor ni en contra. Las bandas con menos de 300 partidos se marcan con `small_sample`.

**Ligas homónimas** (`q3`): se agrupa por la clave de la competición, no por el nombre, porque Premier Liga,
Superliga y Bundesliga existen en dos países cada una.

**Nivel de asistencia** (`q5b`): cuartiles respecto a los partidos en casa de cada club (mínimo 20), para no
confundir el nivel de público con el tamaño del club.
