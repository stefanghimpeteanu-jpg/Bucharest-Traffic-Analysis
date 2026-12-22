# Bucharest Road Traffic Analysis (Graphs and Web Visualization)

System for extracting, processing, and analyzing road traffic data in Bucharest in Python, using SQLite, NetworkX directed graphs, and interactive map visualization.

## Project Structure

- extract_traffic.py, generate_data.py, path_analysis.py, query.py, routes.py, utils.py, __init__.py — Python modules for data extraction, building road graphs (NetworkX), querying the database, and analyzing segment speeds.
- traffic.db, route_graphs.pkl, traffic_extracted.csv, traffic_data.json — Processed data ready for use for the 3 main arteries (ruta_1, ruta_2, ruta_3).
- traffic_visualization.html — Interactive web application based on Leaflet / OpenStreetMap for visualizing speeds and congestion levels on the map by time intervals.

## Technologies Used

- Python (NetworkX, Pandas, SQLite3)
- HTML5 / CSS3 / JavaScript (Leaflet.js / OpenStreetMap)

## Quick Start

1. Backend analysis (Python):
   ```bash
   python path_analysis.py
   ```
2. Interactive map visualization:
   ```bash
   python -m http.server 8080
   ```
