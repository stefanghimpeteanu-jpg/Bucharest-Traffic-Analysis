#!/usr/bin/env python3
"""
Unified Data Generation Script

Generates all required files from routes and raw data:
  1. traffic.db (SQLite database with segments and traffic data)
  2. route_graphs.pkl (NetworkX graphs for each route)
  3. traffic_data.json (JSON for visualization)

Usage:
    source venv/bin/activate
    python3 generate_data.py [--input btfd.csv] [--routes routes.py]

The script performs:
  1. Route-based traffic extraction from raw CSV
  2. Database schema creation and population
  3. Graph construction from database
  4. JSON generation for visualization
"""

import os
import sys
import sqlite3
import pickle
import math
import json
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from datetime import datetime

import pandas as pd
import networkx as nx

def haversine(lat1, lng1, lat2, lng2):
    R = 6371000
    lat1, lng1, lat2, lng2 = map(math.radians, [lat1, lng1, lat2, lng2])
    dlat, dlng = lat2 - lat1, lng2 - lng1
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng/2)**2
    return R * 2 * math.asin(math.sqrt(a))


def extract_traffic_from_raw(
    raw_csv_path: str,
    routes_module_name: str = 'routes'
) -> pd.DataFrame:
    """
    Extract traffic data matching defined routes from raw CSV.

    Args:
        raw_csv_path: Path to raw traffic CSV (e.g., btfd.csv)
        routes_module_name: Module containing route definitions

    Returns:
        DataFrame with matched segments organized by route
    """
    print(f"\n📍 STEP 1: Extracting traffic data from {raw_csv_path}")
    print("=" * 60)

    # Load routes
    routes_module = __import__(routes_module_name)
    routes = {
        'ruta_1': routes_module.ruta_1,
        'ruta_2': routes_module.ruta_2,
        'ruta_3': routes_module.ruta_3,
    }

    # Load raw data
    print(f"  Loading raw data...")
    df = pd.read_csv(raw_csv_path)
    print(f"  Loaded {len(df):,} rows")

    # Extract segments matching routes (from existing traffic_extracted.csv if available)
    extracted_path = 'traffic_extracted.csv'
    if os.path.exists(extracted_path):
        print(f"  Using existing {extracted_path}")
        extracted_df = pd.read_csv(extracted_path)
    else:
        print(f"  ⚠️  {extracted_path} not found")
        print(f"  Run extract_traffic.py first to match segments to routes")
        sys.exit(1)

    print(f"  ✅ Extracted {len(extracted_df):,} route-matched segments")
    return extracted_df


def create_database(db_path: str = 'traffic.db') -> sqlite3.Connection:
    """Create SQLite database schema."""
    print(f"\n📦 STEP 2: Creating database {db_path}")
    print("=" * 60)

    # Remove existing
    if os.path.exists(db_path):
        os.remove(db_path)
        print(f"  Removed existing {db_path}")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Create tables
    cursor.execute('''
        CREATE TABLE segments (
            segment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            route TEXT NOT NULL,
            segment_index INTEGER NOT NULL,
            description TEXT NOT NULL,
            start_lat REAL NOT NULL,
            start_lng REAL NOT NULL,
            end_lat REAL NOT NULL,
            end_lng REAL NOT NULL,
            length_m REAL NOT NULL,
            UNIQUE(route, segment_index, start_lat, start_lng, end_lat, end_lng)
        )
    ''')

    cursor.execute('''
        CREATE TABLE traffic_data (
            traffic_id INTEGER PRIMARY KEY AUTOINCREMENT,
            segment_id INTEGER NOT NULL,
            source_updated TEXT NOT NULL,
            free_flow REAL NOT NULL,
            speed REAL NOT NULL,
            jam_factor REAL NOT NULL,
            confidence REAL NOT NULL,
            FOREIGN KEY (segment_id) REFERENCES segments(segment_id),
            UNIQUE(segment_id, source_updated)
        )
    ''')

    # Create indexes
    cursor.execute('CREATE INDEX idx_segments_route ON segments(route)')
    cursor.execute('CREATE INDEX idx_segments_route_idx ON segments(route, segment_index)')
    cursor.execute('CREATE INDEX idx_traffic_segment ON traffic_data(segment_id)')
    cursor.execute('CREATE INDEX idx_traffic_timestamp ON traffic_data(source_updated)')

    conn.commit()
    print(f"  ✅ Schema created")
    return conn


def populate_database(conn: sqlite3.Connection, extracted_df: pd.DataFrame):
    """Populate database from extracted data."""
    print(f"\n📊 STEP 3: Populating database")
    print("=" * 60)

    cursor = conn.cursor()

    # Normalize coordinates to consistent precision
    print(f"  Normalizing coordinates...")
    extracted_df['segment_length_m'] = pd.to_numeric(extracted_df['segment_length_m'], errors='coerce')
    extracted_df['segment_start_lat'] = extracted_df['segment_start_lat'].round(5)
    extracted_df['segment_start_lng'] = extracted_df['segment_start_lng'].round(5)
    extracted_df['segment_end_lat'] = extracted_df['segment_end_lat'].round(5)
    extracted_df['segment_end_lng'] = extracted_df['segment_end_lng'].round(5)

    # Extract unique segments
    print(f"  Extracting unique segments...")
    unique_segments = extracted_df.groupby(
        ['route', 'segment_index', 'segment_start_lat', 'segment_start_lng',
         'segment_end_lat', 'segment_end_lng']
    ).first().reset_index()

    print(f"  Found {len(unique_segments)} unique segments")

    # Insert segments
    print(f"  Inserting segments...")
    for idx, row in unique_segments.iterrows():
        try:
            cursor.execute('''
                INSERT INTO segments
                (route, segment_index, description, start_lat, start_lng,
                 end_lat, end_lng, length_m)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                row['route'],
                row['segment_index'],
                row['description'],
                row['segment_start_lat'],
                row['segment_start_lng'],
                row['segment_end_lat'],
                row['segment_end_lng'],
                row['segment_length_m']
            ))
        except sqlite3.IntegrityError:
            pass

    conn.commit()
    print(f"  ✅ {len(unique_segments)} segments inserted")

    # Build fuzzy matching for traffic data
    print(f"  Building coordinate index for traffic data...")

    cursor.execute('SELECT segment_id, route, segment_index, start_lat, start_lng FROM segments')
    segments_data = cursor.fetchall()

    # Insert traffic data
    print(f"  Inserting traffic data...")
    traffic_count = 0
    for idx, row in extracted_df.iterrows():
        if idx % 10000 == 0:
            print(f"    Processing {idx}/{len(extracted_df)}...")

        # Find closest segment
        closest_seg_id = None
        min_dist = float('inf')

        for seg_id, route, seg_idx, lat, lng in segments_data:
            if route != row['route'] or seg_idx != row['segment_index']:
                continue
            dist = haversine(row['segment_start_lat'], row['segment_start_lng'], lat, lng)
            if dist < min_dist:
                min_dist = dist
                closest_seg_id = seg_id

        if closest_seg_id is None:
            continue

        try:
            cursor.execute('''
                INSERT INTO traffic_data
                (segment_id, source_updated, free_flow, speed, jam_factor, confidence)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                closest_seg_id,
                row['sourceUpdated'],
                row['freeFlow'],
                row['speed'],
                row['jamFactor'],
                row['confidence']
            ))
            traffic_count += 1
        except sqlite3.IntegrityError:
            pass

    conn.commit()
    print(f"  ✅ {traffic_count} traffic records inserted")

    # Print stats
    cursor.execute('SELECT COUNT(*) FROM segments')
    seg_count = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(DISTINCT source_updated) FROM traffic_data')
    timestamp_count = cursor.fetchone()[0]

    print(f"\n  📈 Database Stats:")
    print(f"     Unique segments: {seg_count}")
    print(f"     Traffic records: {traffic_count}")
    print(f"     Unique timestamps: {timestamp_count}")


def build_graphs(conn: sqlite3.Connection, routes_module_name: str = 'routes') -> Dict[str, nx.DiGraph]:
    """
    Build directed graphs where each node has at most one outgoing edge.
    
    This ensures traversal is deterministic: follow the single outgoing edge
    from each node to reach the next node.
    """
    print(f"\n🗺️  STEP 4: Building route graphs")
    print("=" * 60)

    routes_module = __import__(routes_module_name)
    routes = {
        'ruta_1': routes_module.ruta_1,
        'ruta_2': routes_module.ruta_2,
        'ruta_3': routes_module.ruta_3,
    }

    def round_coord(lat, lng):
        return (round(lat, 5), round(lng, 5))

    route_graphs = {}
    cursor = conn.cursor()

    for route_name, route_coords in routes.items():
        print(f"\n  Building {route_name}...")

        # Get all segments for this route
        cursor.execute('''
            SELECT segment_id, start_lat, start_lng, end_lat, end_lng, length_m, description
            FROM segments
            WHERE route = ?
            ORDER BY segment_index
        ''', (route_name,))

        segments = {}
        for seg_id, s_lat, s_lng, e_lat, e_lng, length, desc in cursor.fetchall():
            segments[seg_id] = {
                'start': round_coord(s_lat, s_lng),
                'end': round_coord(e_lat, e_lng),
                'length_m': length,
                'description': desc
            }

        if not segments:
            print(f"    ⚠️  No segments found")
            route_graphs[route_name] = nx.DiGraph()
            continue

        # Build graph with greedy traversal (single outgoing edge per node)
        G = nx.DiGraph()
        current = round_coord(route_coords[0][0], route_coords[0][1])
        visited = set()
        visited_nodes = set([current])

        # If no segments near start, jump to closest
        closest_seg_id = None
        min_dist = float('inf')
        for seg_id, seg in segments.items():
            dist = min(
                haversine(current[0], current[1], seg['start'][0], seg['start'][1]),
                haversine(current[0], current[1], seg['end'][0], seg['end'][1])
            )
            if dist < min_dist:
                min_dist = dist
                closest_seg_id = seg_id

        if closest_seg_id:
            seg = segments[closest_seg_id]
            current = seg['start'] if haversine(current[0], current[1],
                                               seg['start'][0], seg['start'][1]) < \
                                   haversine(current[0], current[1],
                                            seg['end'][0], seg['end'][1]) else seg['end']

        G.add_node(current)

        # Greedy traversal - ensure single outgoing edge per node
        step = 0
        while step < len(segments) + 10:
            closest_seg_id = None
            closest_endpoint = None
            min_dist = float('inf')

            for seg_id, seg in segments.items():
                if seg_id in visited:
                    continue

                dist_to_start = haversine(current[0], current[1],
                                         seg['start'][0], seg['start'][1])
                dist_to_end = haversine(current[0], current[1],
                                       seg['end'][0], seg['end'][1])

                if dist_to_start <= 20 and dist_to_start < min_dist:
                    min_dist = dist_to_start
                    closest_seg_id = seg_id
                    closest_endpoint = 'start'

                if dist_to_end <= 20 and dist_to_end < min_dist:
                    min_dist = dist_to_end
                    closest_seg_id = seg_id
                    closest_endpoint = 'end'

            if closest_seg_id is None:
                break

            visited.add(closest_seg_id)
            seg = segments[closest_seg_id]

            if closest_endpoint == 'start':
                next_node = seg['end']
            else:
                next_node = seg['start']

            # Skip if we've already visited this node (would create cycle or multiple incoming edges)
            if next_node in visited_nodes:
                # If this is the only candidate, add it anyway (pick first one)
                if G.out_degree(current) == 0:
                    G.add_node(next_node)
                    G.add_edge(current, next_node,
                              segment_id=closest_seg_id,
                              description=seg['description'],
                              length_m=seg['length_m'])
                    current = next_node
                continue

            G.add_node(next_node)
            # Only add edge if this node doesn't already have an outgoing edge
            if G.out_degree(current) == 0:
                G.add_edge(current, next_node,
                          segment_id=closest_seg_id,
                          description=seg['description'],
                          length_m=seg['length_m'])
                visited_nodes.add(next_node)
                current = next_node
            else:
                # Current node already has outgoing edge, stop traversal
                break

            step += 1

        print(f"    Nodes: {G.number_of_nodes()}, Edges: {G.number_of_edges()}")
        print(f"    Coverage: {len(visited)}/{len(segments)} segments")
        route_graphs[route_name] = G

    return route_graphs


def save_graphs(graphs: Dict[str, nx.DiGraph], output_path: str = 'route_graphs.pkl'):
    """Save graphs to pickle."""
    print(f"\n  Saving graphs to {output_path}...")
    with open(output_path, 'wb') as f:
        pickle.dump(graphs, f)
    print(f"  ✅ Graphs saved")


def generate_json(conn: sqlite3.Connection, extracted_df: pd.DataFrame,
                  output_path: str = 'traffic_data.json'):
    """Generate JSON for visualization."""
    print(f"\n📄 STEP 5: Generating JSON for visualization")
    print("=" * 60)

    # Organize by route and timestamp
    data_by_route = {}

    for route in extracted_df['route'].unique():
        route_data = extracted_df[extracted_df['route'] == route]
        data_by_route[route] = {}

        for timestamp in route_data['sourceUpdated'].unique():
            ts_data = route_data[route_data['sourceUpdated'] == timestamp]
            data_by_route[route][timestamp] = [
                {
                    'route': row['route'],
                    'segment_index': int(row['segment_index']),
                    'start_lat': float(row['segment_start_lat']),
                    'start_lng': float(row['segment_start_lng']),
                    'end_lat': float(row['segment_end_lat']),
                    'end_lng': float(row['segment_end_lng']),
                    'speed': float(row['speed']),
                    'free_flow': float(row['freeFlow']),
                    'jam_factor': float(row['jamFactor']),
                    'confidence': float(row['confidence']),
                    'length_m': float(row['segment_length_m']),
                    'description': row['description']
                }
                for _, row in ts_data.iterrows()
            ]

    with open(output_path, 'w') as f:
        json.dump(data_by_route, f)

    print(f"  ✅ JSON generated ({output_path})")


def main():
    """Execute full data generation pipeline."""
    print("\n" + "=" * 60)
    print("UNIFIED DATA GENERATION")
    print("=" * 60)

    # Defaults
    raw_csv = 'btfd.csv'

    # Check inputs
    if not os.path.exists(raw_csv):
        print(f"❌ {raw_csv} not found")
        sys.exit(1)

    if not os.path.exists('traffic_extracted.csv'):
        print(f"❌ traffic_extracted.csv not found")
        print(f"   Run: python3 extract_traffic.py first")
        sys.exit(1)

    # Load extracted data once
    extracted_df = pd.read_csv('traffic_extracted.csv')

    # Generate all outputs
    conn = create_database()
    populate_database(conn, extracted_df)
    graphs = build_graphs(conn)
    save_graphs(graphs)
    generate_json(conn, extracted_df)
    conn.close()

    print("\n" + "=" * 60)
    print("✅ DATA GENERATION COMPLETE")
    print("=" * 60)
    print("\nGenerated files:")
    print("  • traffic.db (SQLite database)")
    print("  • route_graphs.pkl (NetworkX graphs)")
    print("  • traffic_data.json (Visualization data)")
    print("\nNext: Open traffic_visualization.html in browser")
    print("=" * 60 + "\n")


if __name__ == '__main__':
    main()
