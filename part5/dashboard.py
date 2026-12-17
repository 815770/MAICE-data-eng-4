"""Football Data Mart Streamlit Dashboard.

Run:  streamlit run part5/dashboard.py
Requires running part5/reverse_etl.py beforehand (insights tabs).
"""
import os

import altair as alt
import pandas as pd
import psycopg
import streamlit as st

MART_URL = os.getenv("MART_URL", "postgresql://postgres:postgres@localhost:5432/football")
OPS_URL = os.getenv("OPS_URL", MART_URL)
BANDS = {"Temperature": ("temp_band", "temperature_c"),
         "Rain": ("rain_band", "precipitation_mm"),
         "Wind": ("wind_band", "wind_speed_kmh")}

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
        SELECT COALESCE(w.{band}, 'No data') AS band, COUNT(*)::int AS matches,
               ROUND(AVG(g.attendance))::float8 AS avg_attendance,
               ROUND(AVG(g.att_ratio)::numeric, 3)::float8 AS relative_attendance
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
    SELECT gq.q AS attendance_quartile,
           CASE WHEN app.club_key = app.home_club_key THEN 'home' ELSE 'away' END AS venue,
           (90.0 * SUM(app.goals) / SUM(app.minutes_played))::float8   AS goals_per_90,
           (90.0 * SUM(app.assists) / SUM(app.minutes_played))::float8 AS assists_per_90
    FROM app JOIN gq ON gq.date_key = app.date_key
                    AND gq.home_club_key = app.home_club_key
                    AND gq.away_club_key = app.away_club_key
    GROUP BY gq.q, venue ORDER BY gq.q, venue"""
    return query(MART_URL, sql)


st.title("⚽ Football Data Mart")
st.caption("Sources: Transfermarkt, OpenFootballBase, and Meteostat (2006-2026)")

tab_kpi, tab_att, tab_perf, tab_away, tab_club = st.tabs(
    ["Overview", "Weather & Attendance", "Performance vs Attendance",
     "Top Away Players", "Clubs & Adverse Weather"])

with tab_kpi:
    k = query(MART_URL, """
        SELECT (SELECT COUNT(*) FROM fact_game)::int AS matches,
               (SELECT COUNT(*) FROM fact_appearance)::int AS appearances,
               (SELECT 100.0 * COUNT(weather_key) / COUNT(*) FROM fact_game)::float8 AS pct_weather,
               (SELECT 100.0 * COUNT(attendance) / COUNT(*) FROM fact_game)::float8 AS pct_attendance""").iloc[0]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Matches", f"{int(k.matches):,}")
    c2.metric("Appearances", f"{int(k.appearances):,}")
    c3.metric("Matches with weather", f"{k.pct_weather:.1f} %")
    c4.metric("Matches with attendance", f"{k.pct_attendance:.1f} %")

with tab_att:
    st.subheader("Attendance relative to home club average (1.00 = normal)")
    cols = st.columns(3)
    for col, (label, (band, numeric)) in zip(cols, BANDS.items()):
        df = attendance_by_band(band, numeric)
        chart = alt.Chart(df).mark_bar().encode(
            x=alt.X("band:N", sort=list(df["band"]), title=label),
            y=alt.Y("relative_attendance:Q", scale=alt.Scale(zero=False), title="Relative attendance"),
            tooltip=["band", "matches", "avg_attendance", "relative_attendance"])
        col.altair_chart(chart, use_container_width=True)
        col.dataframe(df, hide_index=True, use_container_width=True)

with tab_perf:
    st.subheader("Goals and assists per 90' by attendance quartile")
    st.caption("Quartile 1 = sparsely filled stadium for that club; 4 = very full.")
    perf = performance_by_quartile()
    left, right = st.columns(2)
    left.markdown("**Goals per 90'**")
    left.bar_chart(perf.pivot(index="attendance_quartile", columns="venue", values="goals_per_90"))
    right.markdown("**Assists per 90'**")
    right.bar_chart(perf.pivot(index="attendance_quartile", columns="venue", values="assists_per_90"))
    st.dataframe(perf, hide_index=True)

with tab_away:
    st.subheader("Best goals per 90' away from home")
    min_min = st.slider("Minimum away minutes", 900, 6000, 1800, step=100)
    away = query(OPS_URL, """
        SELECT rank_away AS rank, player_name AS player, position AS position, away_apps AS matches,
               away_minutes AS minutes, away_goals AS goals,
               goals_per_90::float8 AS goals_90, assists_per_90::float8 AS assists_90
        FROM ops.player_away_per90 WHERE away_minutes >= %s
        ORDER BY goals_per_90 DESC, away_minutes DESC LIMIT 25""", (min_min,))
    st.dataframe(away, hide_index=True, use_container_width=True)

with tab_club:
    st.subheader("Goals per match in adverse vs normal weather")
    st.caption("Adverse: wind ≥ 29 km/h, rain ≥ 2.5 mm, or temperature < 5 / ≥ 28 °C.")
    clubs = query(OPS_URL, """
        SELECT club_name AS club, domestic_league AS league, adverse_matches AS adverse_matches,
               goals_pg_adverse::float8 AS adverse_goals, normal_matches AS normal_matches,
               goals_pg_normal::float8 AS normal_goals, delta_goals_pg::float8 AS difference
        FROM ops.club_adverse_weather ORDER BY delta_goals_pg DESC""")
    leagues = ["All"] + sorted(clubs["league"].dropna().unique())
    sel = st.selectbox("League", leagues)
    if sel != "All":
        clubs = clubs[clubs["league"] == sel]
    st.dataframe(clubs, hide_index=True, use_container_width=True)