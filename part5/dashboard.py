"""Dashboard Streamlit del Football Data Mart.

Arranque:  streamlit run part5/dashboard.py
Requiere haber ejecutado antes part5/reverse_etl.py (pestañas de insights).
"""
import os

import altair as alt
import pandas as pd
import psycopg
import streamlit as st

MART_URL = os.getenv("MART_URL", "postgresql://postgres:postgres@localhost:5432/football")
OPS_URL = os.getenv("OPS_URL", MART_URL)
BANDS = {"Temperatura": ("temp_band", "temperature_c"),
         "Lluvia": ("rain_band", "precipitation_mm"),
         "Viento": ("wind_band", "wind_speed_kmh")}

st.set_page_config(page_title="Football Data Mart", layout="wide")


@st.cache_data(ttl=600)
def query(url, sql, params=None):
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [d.name for d in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)


ATT_CTE = """
WITH g AS (
    SELECT game_key, date_key, home_club_key, away_club_key, weather_key, attendance,
           attendance * 1.0 / AVG(attendance) OVER (PARTITION BY home_club_key) AS att_ratio,
           COUNT(attendance) OVER (PARTITION BY home_club_key) AS n_club
    FROM fact_game WHERE attendance > 0
)
"""


def attendance_by_band(band, numeric):
    sql = ATT_CTE + f"""
        SELECT COALESCE(w.{band}, 'Sin dato') AS banda, COUNT(*)::int AS partidos,
               ROUND(AVG(g.attendance))::float8 AS asistencia_media,
               ROUND(AVG(g.att_ratio)::numeric, 3)::float8 AS asistencia_relativa
        FROM g JOIN dim_weather w ON w.weather_key = g.weather_key
        WHERE g.n_club >= 20
        GROUP BY w.{band} ORDER BY AVG(w.{numeric})"""
    return query(MART_URL, sql)


def performance_by_quartile():
    sql = ATT_CTE + """,
    gq AS (SELECT *, NTILE(4) OVER (ORDER BY att_ratio) AS q FROM g WHERE n_club >= 20),
    app AS (
        SELECT a.*, CASE WHEN a.club_key = a.home_club_key
                         THEN a.opponent_club_key ELSE a.club_key END AS away_club_key
        FROM fact_appearance a WHERE a.minutes_played > 0
    )
    SELECT gq.q AS cuartil_asistencia,
           CASE WHEN app.club_key = app.home_club_key THEN 'local' ELSE 'visitante' END AS condicion,
           (90.0 * SUM(app.goals) / SUM(app.minutes_played))::float8   AS goles_por_90,
           (90.0 * SUM(app.assists) / SUM(app.minutes_played))::float8 AS asistencias_por_90
    FROM app JOIN gq ON gq.date_key = app.date_key
                    AND gq.home_club_key = app.home_club_key
                    AND gq.away_club_key = app.away_club_key
    GROUP BY gq.q, condicion ORDER BY gq.q, condicion"""
    return query(MART_URL, sql)


st.title("⚽ Football Data Mart")
st.caption("Fuentes: Transfermarkt, OpenFootballBase y Meteostat (2006-2026)")

tab_kpi, tab_att, tab_perf, tab_away, tab_club = st.tabs(
    ["Resumen", "Clima y asistencia", "Rendimiento vs asistencia",
     "Top visitantes", "Clubes y clima adverso"])

with tab_kpi:
    k = query(MART_URL, """
        SELECT (SELECT COUNT(*) FROM fact_game)::int AS partidos,
               (SELECT COUNT(*) FROM fact_appearance)::int AS apariciones,
               (SELECT 100.0 * COUNT(weather_key) / COUNT(*) FROM fact_game)::float8 AS pct_clima,
               (SELECT 100.0 * COUNT(attendance) / COUNT(*) FROM fact_game)::float8 AS pct_asistencia""").iloc[0]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Partidos", f"{int(k.partidos):,}")
    c2.metric("Apariciones", f"{int(k.apariciones):,}")
    c3.metric("Partidos con clima", f"{k.pct_clima:.1f} %")
    c4.metric("Partidos con asistencia", f"{k.pct_asistencia:.1f} %")

with tab_att:
    st.subheader("Asistencia relativa al promedio del club local (1.00 = normal)")
    cols = st.columns(3)
    for col, (label, (band, numeric)) in zip(cols, BANDS.items()):
        df = attendance_by_band(band, numeric)
        chart = alt.Chart(df).mark_bar().encode(
            x=alt.X("banda:N", sort=list(df["banda"]), title=label),
            y=alt.Y("asistencia_relativa:Q", scale=alt.Scale(zero=False), title="Asistencia relativa"),
            tooltip=["banda", "partidos", "asistencia_media", "asistencia_relativa"])
        col.altair_chart(chart, use_container_width=True)
        col.dataframe(df, hide_index=True, use_container_width=True)

with tab_perf:
    st.subheader("Goles y asistencias por 90' según cuartil de asistencia")
    st.caption("Cuartil 1 = estadio poco lleno para ese club; 4 = muy lleno.")
    perf = performance_by_quartile()
    left, right = st.columns(2)
    left.markdown("**Goles por 90'**")
    left.bar_chart(perf.pivot(index="cuartil_asistencia", columns="condicion", values="goles_por_90"))
    right.markdown("**Asistencias por 90'**")
    right.bar_chart(perf.pivot(index="cuartil_asistencia", columns="condicion", values="asistencias_por_90"))
    st.dataframe(perf, hide_index=True)

with tab_away:
    st.subheader("Mejores goles por 90' como visitante")
    min_min = st.slider("Minutos mínimos como visitante", 900, 6000, 1800, step=100)
    away = query(OPS_URL, """
        SELECT rank_away AS ranking, player_name AS jugador, position AS posicion, away_apps AS partidos,
               away_minutes AS minutos, away_goals AS goles,
               goals_per_90::float8 AS goles_90, assists_per_90::float8 AS asist_90
        FROM ops.player_away_per90 WHERE away_minutes >= %s
        ORDER BY goals_per_90 DESC, away_minutes DESC LIMIT 25""", (min_min,))
    st.dataframe(away, hide_index=True, use_container_width=True)

with tab_club:
    st.subheader("Goles por partido con clima adverso frente a normal")
    st.caption("Adverso: viento ≥ 29 km/h, lluvia ≥ 2.5 mm, o temperatura < 5 / ≥ 28 °C.")
    clubs = query(OPS_URL, """
        SELECT club_name AS club, domestic_league AS liga, adverse_matches AS partidos_adverso,
               goals_pg_adverse::float8 AS goles_adverso, normal_matches AS partidos_normal,
               goals_pg_normal::float8 AS goles_normal, delta_goals_pg::float8 AS diferencia
        FROM ops.club_adverse_weather ORDER BY delta_goals_pg DESC""")
    leagues = ["Todas"] + sorted(clubs["liga"].dropna().unique())
    sel = st.selectbox("Liga", leagues)
    if sel != "Todas":
        clubs = clubs[clubs["liga"] == sel]
    st.dataframe(clubs, hide_index=True, use_container_width=True)