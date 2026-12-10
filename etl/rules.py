"""Reglas de limpieza y derivación reutilizables, definidas como macros de DuckDB.

Se registran en cada conexión con `register(con)` y se prueban en tests/test_rules.py.
"""

MACROS = r"""
-- Texto comparable: minúsculas, sin acentos ni signos, espacios simples
CREATE OR REPLACE MACRO norm(s) AS
    nullif(trim(regexp_replace(regexp_replace(lower(strip_accents(s)), '[^a-z0-9 ]', ' ', 'g'), ' +', ' ', 'g')), '');

-- Texto de origen: recorta espacios y convierte '' en NULL
CREATE OR REPLACE MACRO clean_text(s) AS nullif(trim(s), '');

-- Nombre de estadio sin palabras genéricas (para comparar "Spotify Camp Nou" con "Camp Nou")
CREATE OR REPLACE MACRO stadium_core(s) AS nullif(array_to_string(list_filter(string_split(norm(s), ' '),
    lambda w: w <> '' AND NOT regexp_full_match(w,
    'stadion|stadium|stadio|stade|estadio|estadi|estadio|stadyumu|stadyum|stadionul|arena|park|parc|ground|field|'
    || 'de|del|la|le|el|di|the|im|am|municipal|comunale|nuevo|novo|new|sports|sport|spor|olimpico|olympic|campo|camp')), ' '), '');

-- Slug de Transfermarkt legible: "uefa-champions-league" -> "Uefa Champions League"
CREATE OR REPLACE MACRO pretty_slug(s) AS
    array_to_string(list_transform(string_split(s, '-'), lambda w: upper(w[1]) || w[2:]), ' ');

-- Distancia en km entre dos puntos (fórmula de haversine)
CREATE OR REPLACE MACRO haversine_km(lat1, lon1, lat2, lon2) AS
    2 * 6371 * asin(sqrt(pow(sin(radians(lat2 - lat1) / 2), 2)
        + cos(radians(lat1)) * cos(radians(lat2)) * pow(sin(radians(lon2 - lon1) / 2), 2)));

-- Hora de inicio "15:00", "19.45" o "13:00 UTC-3" -> minutos desde medianoche y desfase UTC (horas)
CREATE OR REPLACE MACRO kickoff_minutes(k) AS CASE
    WHEN regexp_matches(k, '^\s*([01]?\d|2[0-3])[:.h]([0-5]\d)')
    THEN 60 * CAST(regexp_extract(k, '^\s*(\d{1,2})', 1) AS INTEGER)
         + CAST(regexp_extract(k, '^\s*\d{1,2}[:.h](\d{2})', 1) AS INTEGER) END;
CREATE OR REPLACE MACRO kickoff_utc_offset(k) AS
    CAST(nullif(regexp_extract(k, 'UTC\s*([+-]\d{1,2})', 1), '') AS INTEGER);

-- Temporada futbolística europea: julio-junio
CREATE OR REPLACE MACRO season_label(d) AS CASE WHEN month(d) >= 7
    THEN CAST(year(d) AS VARCHAR) || '/' || lpad(CAST((year(d) + 1) % 100 AS VARCHAR), 2, '0')
    ELSE CAST(year(d) - 1 AS VARCHAR) || '/' || lpad(CAST(year(d) % 100 AS VARCHAR), 2, '0') END;

-- Bandas meteorológicas
CREATE OR REPLACE MACRO temp_band(t) AS CASE
    WHEN t IS NULL THEN NULL
    WHEN t < 5 THEN 'Muy frío (<5 °C)'
    WHEN t < 12 THEN 'Frío (5-11 °C)'
    WHEN t < 20 THEN 'Templado (12-19 °C)'
    WHEN t < 28 THEN 'Cálido (20-27 °C)'
    ELSE 'Caluroso (>=28 °C)' END;

-- Intensidad media en mm/h (umbrales de intensidad de la OMM)
CREATE OR REPLACE MACRO rain_band(mm_per_hour) AS CASE
    WHEN mm_per_hour IS NULL THEN NULL
    WHEN mm_per_hour = 0 THEN 'Sin lluvia'
    WHEN mm_per_hour < 2.5 THEN 'Lluvia débil (<2,5 mm/h)'
    WHEN mm_per_hour < 7.6 THEN 'Lluvia moderada (2,5-7,6 mm/h)'
    ELSE 'Lluvia fuerte (>=7,6 mm/h)' END;

-- Escala de Beaufort agrupada (km/h)
CREATE OR REPLACE MACRO wind_band(kmh) AS CASE
    WHEN kmh IS NULL THEN NULL
    WHEN kmh < 12 THEN 'Calma o flojo (<12 km/h)'
    WHEN kmh < 29 THEN 'Moderado (12-28 km/h)'
    WHEN kmh < 50 THEN 'Fuerte (29-49 km/h)'
    ELSE 'Muy fuerte (>=50 km/h)' END;
"""


def register(con):
    con.execute(MACROS)
