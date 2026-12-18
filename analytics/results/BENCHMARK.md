# Consultas analíticas: benchmark y resultados (2026-12-17 21:19 UTC)

Servidor: PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1). Tiempos de `EXPLAIN (ANALYZE)` en el servidor: mediana de 5 ejecuciones tras una de calentamiento.

| Consulta | Técnicas | Filas | Ejecución mediana (ms) | Mín (ms) | Máx (ms) | Planificación (ms) | Ida y vuelta cliente (ms) |
|---|---|---|---|---|---|---|---|
| q1_weather_goals_minutes | CTEs (agregación previa por weather_key en cada hecho) + GROUPING SETS (una pasada | 14 | 502.9 | 458.9 | 542.3 | 0.4 | 430.7 |
| q2_away_goals_per90 | CTEs + funciones de ventana (DENSE_RANK global, RANK por posición, PERCENT_RANK). | 35 | 1,622.5 | 1,542.9 | 1,657.6 | 0.3 | 1,610.0 |
| q3_adverse_scoring_clubs_leagues | CTEs, ROLLUP (liga -> liga+club -> total), GROUPING() para identificar el nivel y RANK() por nivel. | 47 | 200.0 | 195.3 | 240.5 | 0.9 | 175.9 |
| q4_weather_cards | CTEs, ventana AVG() OVER (PARTITION BY árbitro) para controlar la severidad de cada | 19 | 721.2 | 662.8 | 790.2 | 0.6 | 660.6 |
| q5a_attendance_adverse_weather | CTEs, ventanas LAG() y media móvil (ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING), GROUPING SETS. | 19 | 541.6 | 529.3 | 556.3 | 0.5 | 512.8 |
| q5b_attendance_performance_home_away | CTEs, NTILE(4) por club local, CUBE(cuartil, local/visitante) y ventana sobre el agregado. | 15 | 696.1 | 663.5 | 720.3 | 0.4 | 581.1 |

## q1_weather_goals_minutes

**Q1. ¿Cómo varían los goles y los minutos jugados con la temperatura, la lluvia o el viento?**

| dimension | band | matches | small_sample | goals_per_match | diff_vs_total | appearances | avg_minutes | pct_full_90 | goals_per_90 |
|---|---|---|---|---|---|---|---|---|---|
| Temperatura | Muy frío (<5 °C) | 8390 | False | 2.840 | -0.031 | 195758 | 69.2 | 54.6 | 0.1234 |
| Temperatura | Frío (5-11 °C) | 22972 | False | 2.863 | -0.008 | 556398 | 68.9 | 53.9 | 0.1240 |
| Temperatura | Templado (12-19 °C) | 26720 | False | 2.869 | -0.002 | 643931 | 68.2 | 52.2 | 0.1254 |
| Temperatura | Cálido (20-27 °C) | 14424 | False | 2.889 | 0.018 | 288651 | 67.6 | 50.7 | 0.1252 |
| Temperatura | Caluroso (>=28 °C) | 4313 | False | 2.931 | 0.060 | 55154 | 67.5 | 50.2 | 0.1265 |
| Lluvia | Sin lluvia | 29847 | False | 2.895 | 0.024 | 662118 | 66.3 | 48.1 | 0.1257 |
| Lluvia | Lluvia débil (<2,5 mm/h) | 8782 | False | 3.022 | 0.151 | 181566 | 66.7 | 48.9 | 0.1298 |
| Lluvia | Lluvia moderada (2,5-7,6 mm/h) | 170 | True | 2.953 | 0.082 | 3618 | 66.7 | 48.9 | 0.1373 |
| Lluvia | Lluvia fuerte (>=7,6 mm/h) | 10 | True | 2.000 | -0.871 | 137 | 67.2 | 49.6 | 0.1467 |
| Viento | Calma o flojo (<12 km/h) | 35883 | False | 2.858 | -0.013 | 795128 | 68.1 | 51.9 | 0.1241 |
| Viento | Moderado (12-28 km/h) | 35422 | False | 2.882 | 0.011 | 809244 | 68.5 | 53.0 | 0.1252 |
| Viento | Fuerte (29-49 km/h) | 3642 | False | 2.809 | -0.062 | 88785 | 69.0 | 54.0 | 0.1222 |
| Viento | Muy fuerte (>=50 km/h) | 99 | True | 2.768 | -0.103 | 2405 | 69.4 | 54.3 | 0.1073 |
| Total | (todas) | 76819 | False | 2.871 | 0.000 | 1739892 | 68.4 | 52.7 | 0.1247 |

## q2_away_goals_per90

**Q2. ¿Qué jugadores tienen la mejor ratio de goles por 90 minutos jugando como visitantes?**

| rank_overall | name | position | rank_in_position | main_club | away_apps | away_minutes | away_goals | away_assists | away_goals_per_90 | home_goals_per_90 | away_minus_home | percentile |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Kylian Mbappé | Attack | 1 | Paris Saint-Germain | 212 | 16186 | 160 | 56 | 0.890 | 0.910 | -0.020 | 100.00 |
| 2 | Cristiano Ronaldo | Attack | 2 | Real Madrid | 232 | 19447 | 189 | 47 | 0.875 | 1.004 | -0.129 | 99.99 |
| 3 | Erling Haaland | Attack | 3 | Manchester City | 144 | 11853 | 113 | 21 | 0.858 | 1.115 | -0.257 | 99.97 |
| 4 | Robert Lewandowski | Attack | 4 | Bayern Munich | 345 | 27569 | 245 | 53 | 0.800 | 0.956 | -0.156 | 99.96 |
| 5 | Zlatan Ibrahimović | Attack | 5 | Paris Saint-Germain | 135 | 10640 | 94 | 36 | 0.795 | 0.829 | -0.034 | 99.95 |
| 6 | Deniz Undav | Attack | 6 | VfB Stuttgart | 91 | 6050 | 53 | 27 | 0.788 | 0.584 | 0.204 | 99.94 |
| 7 | Harry Kane | Attack | 7 | Tottenham Hotspur | 283 | 22626 | 197 | 46 | 0.784 | 0.873 | -0.090 | 99.92 |
| 8 | Mbaye Diagne | Attack | 8 | Galatasaray | 80 | 5549 | 47 | 6 | 0.762 | 0.737 | 0.025 | 99.91 |
| 9 | Sergio Agüero | Attack | 9 | Manchester City | 158 | 11429 | 96 | 26 | 0.756 | 0.968 | -0.212 | 99.90 |
| 10 | Santiago Gimenez | Attack | 10 | Feyenoord Rotterdam | 67 | 4177 | 35 | 7 | 0.754 | 0.689 | 0.065 | 99.89 |
| 11 | Lionel Messi | Attack | 11 | FC Barcelona | 254 | 21571 | 180 | 108 | 0.751 | 1.071 | -0.320 | 99.87 |
| 12 | Viktor Gyökeres | Attack | 12 | Sporting CP | 76 | 5558 | 45 | 7 | 0.729 | 0.996 | -0.267 | 99.86 |
| 13 | Claudio Pizarro | Attack | 13 | SV Werder Bremen | 95 | 3235 | 26 | 8 | 0.723 | 0.684 | 0.040 | 99.85 |
| 14 | Bas Dost | Attack | 14 | VfL Wolfsburg | 180 | 12189 | 96 | 21 | 0.709 | 0.657 | 0.052 | 99.84 |
| 15 | Ricardo Pepi | Attack | 15 | PSV Eindhoven | 72 | 3060 | 24 | 5 | 0.706 | 0.810 | -0.104 | 99.82 |
| 16 | Seydou Doumbia | Attack | 16 | PFK CSKA Moskva | 73 | 3711 | 29 | 11 | 0.703 | 0.616 | 0.088 | 99.81 |
| 17 | Leigh Griffiths |  | 1 | Celtic FC | 136 | 8686 | 67 | 25 | 0.694 | 0.796 | -0.102 | 99.80 |
| 18 | Lukasz Teodorczyk | Attack | 17 | RSC Anderlecht | 77 | 3885 | 29 | 4 | 0.672 | 0.536 | 0.136 | 99.79 |
| 19 | Darwin Núñez | Attack | 18 | Liverpool FC | 101 | 5669 | 42 | 18 | 0.667 | 0.567 | 0.100 | 99.77 |
| 20 | Aleksandar Prijovic | Attack | 19 | Panthessalonikios Athlitikos Omilos Konstantinoupoliton | 43 | 2975 | 22 | 5 | 0.666 | 1.022 | -0.357 | 99.76 |
| 21 | Eduardo | Attack | 20 | FC Shakhtar Donetsk | 63 | 2721 | 20 | 8 | 0.662 | 0.725 | -0.063 | 99.75 |
| 22 | Edinson Cavani | Attack | 21 | Paris Saint-Germain | 179 | 13209 | 97 | 16 | 0.661 | 0.824 | -0.163 | 99.74 |
| 23 | Vágner Love | Attack | 22 | Alanyaspor | 53 | 3836 | 28 | 6 | 0.657 | 0.701 | -0.044 | 99.72 |
| 24 | Paul Onuachu | Attack | 23 | FC Midtjylland | 184 | 11526 | 84 | 15 | 0.656 | 0.742 | -0.086 | 99.71 |
| 25 | Gianluca Scamacca | Attack | 24 | Atalanta BC | 93 | 4803 | 35 | 4 | 0.656 | 0.570 | 0.086 | 99.70 |
| 35 | Cleiton Xavier | Midfield | 1 | Metalist Kharkiv (- 2016) | 37 | 3085 | 21 | 7 | 0.613 | 0.470 | 0.142 | 99.57 |
| 38 | Talisca | Midfield | 2 | SL Benfica | 101 | 6344 | 43 | 11 | 0.610 | 0.583 | 0.028 | 99.54 |
| 73 | Neymar | Midfield | 3 | FC Barcelona | 166 | 13508 | 84 | 58 | 0.560 | 0.775 | -0.215 | 99.10 |
| 82 | Alex Teixeira | Midfield | 4 | FC Shakhtar Donetsk | 94 | 7174 | 44 | 15 | 0.552 | 0.477 | 0.075 | 98.99 |
| 86 | Sem Steijn | Midfield | 5 | FC Twente Enschede | 71 | 4602 | 28 | 9 | 0.548 | 0.584 | -0.037 | 98.94 |
| 1125 | Markus Henriksen | Defender | 1 | AZ Alkmaar | 84 | 6307 | 18 | 13 | 0.257 | 0.229 | 0.028 | 85.64 |
| 1131 | Aytac Sulu | Defender | 2 | SV Darmstadt 98 | 32 | 2821 | 8 | 1 | 0.255 | 0.061 | 0.195 | 85.57 |
| 1271 | James Tavernier | Defender | 3 | Rangers FC | 234 | 20163 | 52 | 50 | 0.232 | 0.278 | -0.045 | 83.74 |
| 1448 | Rodrigo Erramuspe | Defender | 4 | PAS Giannina | 52 | 4239 | 10 | 1 | 0.212 | 0.214 | -0.002 | 81.44 |
| 1498 | Marc Dal Hende | Defender | 5 | Sönderjyske Fodbold | 118 | 9092 | 21 | 5 | 0.208 | 0.228 | -0.020 | 80.79 |

## q3_adverse_scoring_clubs_leagues

**Q3. ¿Qué clubes o ligas marcan más en condiciones adversas?**

| level | rank_adverse_gpm | rank_delta | league | league_country | club | adverse_matches | adverse_goals | adverse_goals_per_match | normal_matches | normal_goals_per_match | delta |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Total | 1 | 1 |  |  |  | 26716 | 36645 | 1.372 | 90612 | 1.378 | -0.007 |
| Liga | 1 | 4 | Major League Soccer | United States |  | 388 | 624 | 1.608 | 1056 | 1.519 | 0.089 |
| Liga | 2 | 5 | Saudi Pro League | Saudi Arabia |  | 506 | 789 | 1.559 | 544 | 1.474 | 0.085 |
| Liga | 3 | 15 | Eredivisie | Netherlands |  | 2160 | 3302 | 1.529 | 6258 | 1.553 | -0.025 |
| Liga | 4 | 18 | Bundesliga | Germany |  | 2378 | 3540 | 1.489 | 6114 | 1.538 | -0.050 |
| Liga | 5 | 23 | Super League | Switzerland |  | 240 | 356 | 1.483 | 620 | 1.585 | -0.102 |
| Liga | 6 | 6 | Super Liga Srbije | Serbia |  | 226 | 327 | 1.447 | 520 | 1.377 | 0.070 |
| Liga | 7 | 9 | Super Lig | Türkiye |  | 1588 | 2282 | 1.437 | 6356 | 1.409 | 0.028 |
| Liga | 8 | 19 | Jupiler Pro League | Belgium |  | 1670 | 2321 | 1.390 | 4726 | 1.441 | -0.051 |
| Liga | 9 | 17 | Premier League | England |  | 2590 | 3554 | 1.372 | 8026 | 1.408 | -0.036 |
| Liga | 10 | 10 | Scottish Premiership | Scotland |  | 1952 | 2663 | 1.364 | 3854 | 1.339 | 0.025 |
| Liga | 11 | 14 | Pko Bp Ekstraklasa | Poland |  | 396 | 537 | 1.356 | 828 | 1.380 | -0.024 |
| Liga | 12 | 2 | Campeonato Brasileiro Serie A | Brazil |  | 274 | 371 | 1.354 | 704 | 1.237 | 0.117 |
| Liga | 13 | 13 | Serie A | Italy |  | 1590 | 2145 | 1.349 | 8824 | 1.363 | -0.014 |
| Liga | 14 | 21 | Superliga | Denmark |  | 1104 | 1487 | 1.347 | 3372 | 1.402 | -0.055 |
| Liga | 15 | 7 | Chance Liga | Czech Republic |  | 342 | 458 | 1.339 | 618 | 1.282 | 0.058 |
| Liga | 16 | 11 | Liga Portugal | Portugal |  | 828 | 1091 | 1.318 | 6442 | 1.296 | 0.021 |
| Liga | 17 | 16 | Ligue 1 | France |  | 1998 | 2603 | 1.303 | 7980 | 1.337 | -0.034 |
| Liga | 18 | 8 | Premier Liga | Ukraine |  | 638 | 826 | 1.295 | 1806 | 1.256 | 0.039 |
| Liga | 19 | 20 | Laliga | Spain |  | 1588 | 2040 | 1.285 | 8870 | 1.337 | -0.053 |
| Liga | 20 | 1 | J1 League | Japan |  | 204 | 256 | 1.255 | 378 | 1.122 | 0.133 |
| Liga | 21 | 22 | Premier Liga | Russia |  | 2002 | 2415 | 1.206 | 3824 | 1.306 | -0.100 |
| Liga | 22 | 12 | Super League 1 | Greece |  | 646 | 778 | 1.204 | 4708 | 1.198 | 0.007 |
| Liga | 23 | 24 | Superliga | Romania |  | 366 | 416 | 1.137 | 412 | 1.308 | -0.172 |
| Liga | 24 | 3 | Torneo Apertura | Argentina |  | 224 | 246 | 1.098 | 422 | 0.993 | 0.105 |
| Club | 1 | 5 | Saudi Pro League | Saudi Arabia | Al-Nassr Football Club | 26 | 73 | 2.808 | 37 | 2.243 | 0.564 |
| Club | 2 | 9 | Major League Soccer | United States | Club Internacional de Fútbol Miami | 20 | 55 | 2.750 | 26 | 2.308 | 0.442 |
| Club | 3 | 33 | Eredivisie | Netherlands | Ajax Amsterdam | 126 | 334 | 2.651 | 341 | 2.381 | 0.270 |
| Club | 4 | 321 | Bundesliga | Germany | Bayern Munich | 152 | 399 | 2.625 | 323 | 2.854 | -0.229 |
| Club | 5 | 250 | Saudi Pro League | Saudi Arabia | Al-Hilal Saudi Football Club | 27 | 70 | 2.593 | 35 | 2.686 | -0.093 |
| Club | 6 | 130 | Laliga | Spain | FC Barcelona | 60 | 153 | 2.550 | 467 | 2.495 | 0.055 |
| Club | 7 | 308 | Eredivisie | Netherlands | PSV Eindhoven | 123 | 302 | 2.455 | 345 | 2.643 | -0.188 |
| Club | 8 | 34 | Super League 1 | Greece | Olympiakos Syndesmos Filathlon Peiraios | 42 | 101 | 2.405 | 331 | 2.139 | 0.266 |
| Club | 9 | 252 | Scottish Premiership | Scotland | Celtic FC | 169 | 403 | 2.385 | 315 | 2.479 | -0.095 |
| Club | 10 | 137 | Premier Liga | Ukraine | FC Shakhtar Donetsk | 49 | 116 | 2.367 | 128 | 2.320 | 0.047 |
| Club | 11 | 2 | Chance Liga | Czech Republic | FC Viktoria Plzen | 20 | 45 | 2.250 | 40 | 1.600 | 0.650 |
| Club | 12 | 57 | Liga Portugal | Portugal | Sporting CP | 40 | 89 | 2.225 | 398 | 2.030 | 0.195 |
| Club | 13 | 260 | Premier League | England | Manchester City | 130 | 289 | 2.223 | 397 | 2.325 | -0.102 |
| Club | 14 | 55 | Super Lig | Türkiye | Galatasaray | 86 | 191 | 2.221 | 369 | 2.022 | 0.199 |
| Club | 15 | 78 | Premier Liga | Ukraine | Dynamo Kyiv | 67 | 148 | 2.209 | 189 | 2.074 | 0.135 |

_(primeras 40 de 47 filas; completo en `q3_adverse_scoring_clubs_leagues.csv`)_

## q4_weather_cards

**Q4. ¿Afectan las condiciones meteorológicas al número de tarjetas mostradas?**

| dimension | band | matches | small_sample | yellows_per_match | reds_per_match | pct_matches_with_red | yellows_vs_referee_avg |
|---|---|---|---|---|---|---|---|
| Adversidad | Normal | 49189 | False | 3.946 | 0.0952 | 8.74 | 0.049 |
| Adversidad | Precipitación | 1884 | False | 3.837 | 0.0855 | 7.96 | 0.016 |
| Adversidad | Temperatura extrema | 8933 | False | 3.414 | 0.0846 | 7.88 | -0.288 |
| Adversidad | Varias | 1029 | False | 3.627 | 0.0894 | 7.97 | -0.124 |
| Adversidad | Viento fuerte | 2788 | False | 3.769 | 0.0922 | 8.39 | 0.092 |
| Temperatura | Muy frío (<5 °C) | 7269 | False | 3.479 | 0.0828 | 7.77 | -0.145 |
| Temperatura | Frío (5-11 °C) | 20366 | False | 3.748 | 0.0889 | 8.25 | 0.031 |
| Temperatura | Templado (12-19 °C) | 23069 | False | 4.071 | 0.1010 | 9.26 | 0.123 |
| Temperatura | Cálido (20-27 °C) | 10690 | False | 3.979 | 0.0923 | 8.35 | -0.074 |
| Temperatura | Caluroso (>=28 °C) | 2429 | False | 3.290 | 0.0906 | 8.07 | -0.671 |
| Lluvia | Sin lluvia | 23069 | False | 3.766 | 0.0900 | 8.27 | 0.013 |
| Lluvia | Lluvia débil (<2,5 mm/h) | 6470 | False | 3.680 | 0.0853 | 7.90 | -0.013 |
| Lluvia | Lluvia moderada (2,5-7,6 mm/h) | 125 | True | 4.040 | 0.1440 | 12.00 | 0.222 |
| Lluvia | Lluvia fuerte (>=7,6 mm/h) | 6 | True | 2.333 | 0.0000 | 0.00 | -0.720 |
| Viento | Calma o flojo (<12 km/h) | 29116 | False | 3.960 | 0.0941 | 8.71 | -0.008 |
| Viento | Moderado (12-28 km/h) | 29679 | False | 3.794 | 0.0935 | 8.51 | 0.008 |
| Viento | Fuerte (29-49 km/h) | 3256 | False | 3.724 | 0.0928 | 8.48 | 0.043 |
| Viento | Muy fuerte (>=50 km/h) | 86 | True | 3.930 | 0.0465 | 4.65 | 0.390 |
| Total | (todas) | 63823 | False | 3.856 | 0.0932 | 8.57 | 0.000 |

## q5a_attendance_adverse_weather

**Q5a. ¿Cómo varía la asistencia a los partidos en condiciones meteorológicas adversas?**

| dimension | band | matches | small_sample | avg_attendance | index_vs_last5 | median_index_vs_last5 | index_vs_previous | pct_drop_over_10 |
|---|---|---|---|---|---|---|---|---|
| Adversidad | Normal | 47164 | False | 20601 | 106.8 | 100.0 | 126.5 | 29.9 |
| Adversidad | Precipitación | 1924 | False | 21328 | 102.1 | 99.7 | 119.5 | 32.8 |
| Adversidad | Temperatura extrema | 8906 | False | 18616 | 102.3 | 98.6 | 127.5 | 36.0 |
| Adversidad | Varias | 1015 | False | 18155 | 99.1 | 97.3 | 113.1 | 40.9 |
| Adversidad | Viento fuerte | 2664 | False | 20142 | 103.8 | 99.9 | 115.8 | 28.7 |
| Temperatura | Muy frío (<5 °C) | 7022 | False | 19671 | 99.7 | 98.4 | 114.4 | 35.8 |
| Temperatura | Frío (5-11 °C) | 19372 | False | 21384 | 104.2 | 100.0 | 123.7 | 28.8 |
| Temperatura | Templado (12-19 °C) | 21940 | False | 20745 | 107.0 | 100.0 | 124.0 | 29.6 |
| Temperatura | Cálido (20-27 °C) | 10689 | False | 18937 | 109.4 | 100.0 | 132.8 | 33.1 |
| Temperatura | Caluroso (>=28 °C) | 2650 | False | 15308 | 107.6 | 98.9 | 157.6 | 38.8 |
| Lluvia | Sin lluvia | 25058 | False | 21494 | 107.3 | 100.0 | 125.9 | 27.7 |
| Lluvia | Lluvia débil (<2,5 mm/h) | 7183 | False | 19085 | 103.4 | 99.8 | 137.0 | 31.9 |
| Lluvia | Lluvia moderada (2,5-7,6 mm/h) | 143 | True | 22012 | 94.5 | 97.6 | 98.8 | 43.4 |
| Lluvia | Lluvia fuerte (>=7,6 mm/h) | 8 | True | 33997 | 104.4 | 97.5 | 141.5 | 25.0 |
| Viento | Calma o flojo (<12 km/h) | 28520 | False | 19872 | 105.8 | 99.7 | 134.9 | 32.8 |
| Viento | Moderado (12-28 km/h) | 28483 | False | 20245 | 106.2 | 100.0 | 118.7 | 29.9 |
| Viento | Fuerte (29-49 km/h) | 3108 | False | 19971 | 103.7 | 99.9 | 116.5 | 30.3 |
| Viento | Muy fuerte (>=50 km/h) | 87 | True | 22983 | 98.3 | 100.0 | 103.2 | 19.5 |
| Total | (todas) | 61673 | False | 20277 | 105.7 | 99.9 | 125.8 | 31.0 |

## q5b_attendance_performance_home_away

**Q5b. ¿Influye el nivel de asistencia del estadio en el rendimiento de los jugadores**

| attendance_level | side | appearances | minutes | goals_per_90 | assists_per_90 | g_a_per_90 | home_advantage_g_a_90 |
|---|---|---|---|---|---|---|---|
| Q1 (menor) | Local | 198837 | 13768961 | 0.1479 | 0.1168 | 0.2647 | 0.0852 |
| Q1 (menor) | Visitante | 187436 | 12954974 | 0.1005 | 0.0790 | 0.1795 |  |
| Q1 (menor) | Ambos | 386273 | 26723935 | 0.1249 | 0.0985 | 0.2234 |  |
| Q2 | Local | 208748 | 14444399 | 0.1444 | 0.1144 | 0.2588 | 0.0837 |
| Q2 | Visitante | 206554 | 14282403 | 0.0977 | 0.0774 | 0.1751 |  |
| Q2 | Ambos | 415302 | 28726802 | 0.1212 | 0.0960 | 0.2172 |  |
| Q3 | Local | 211452 | 14495135 | 0.1407 | 0.1113 | 0.2519 | 0.0637 |
| Q3 | Visitante | 210900 | 14450400 | 0.1052 | 0.0830 | 0.1882 |  |
| Q3 | Ambos | 422352 | 28945535 | 0.1230 | 0.0972 | 0.2201 |  |
| Q4 (mayor) | Local | 211959 | 14397305 | 0.1257 | 0.0992 | 0.2249 | -0.0006 |
| Q4 (mayor) | Visitante | 216265 | 14708541 | 0.1249 | 0.1007 | 0.2255 |  |
| Q4 (mayor) | Ambos | 428224 | 29105846 | 0.1253 | 0.1000 | 0.2252 |  |
| Todos | Local | 830996 | 57105800 | 0.1396 | 0.1103 | 0.2499 | 0.0573 |
| Todos | Visitante | 821155 | 56396318 | 0.1073 | 0.0853 | 0.1926 |  |
| Todos | Ambos | 1652151 | 113502118 | 0.1236 | 0.0979 | 0.2215 |  |
