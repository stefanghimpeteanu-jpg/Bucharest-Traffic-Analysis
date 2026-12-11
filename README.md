# Analiza Traficului Rutier în București (Grafuri și Vizualizare Web)

Sistem de extragere, procesare și analiză a datelor de trafic rutier din București în Python, utilizând SQLite, grafuri orientate NetworkX și vizualizare interactivă pe hartă.

## Structura proiectului

- extract_traffic.py, generate_data.py, path_analysis.py, query.py, routes.py, utils.py, __init__.py — Module Python pentru extragerea datelor, construirea grafurilor rutiere (NetworkX), interogarea bazei de date și analiza vitezelor pe segmente.
- traffic.db, route_graphs.pkl, traffic_extracted.csv, traffic_data.json — Datele procesate gata de utilizare pentru cele 3 artere principale (ruta_1, ruta_2, ruta_3).
- traffic_visualization.html — Aplicație web interactivă bazată pe Leaflet / OpenStreetMap pentru vizualizarea pe hartă a vitezelor și gradului de congestie pe intervale orare.

## Tehnologii utilizate

- Python (NetworkX, Pandas, SQLite3)
- HTML5 / CSS3 / JavaScript (Leaflet.js / OpenStreetMap)

## Rulare rapidă

1. Analiză backend (Python):
   ```bash
   python path_analysis.py
   ```
2. Vizualizare hartă interactivă:
   ```bash
   python -m http.server 8080
   ```
