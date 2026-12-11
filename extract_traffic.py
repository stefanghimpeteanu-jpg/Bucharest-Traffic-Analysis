#!/usr/bin/env python3
"""
Extract traffic data for routes from btfd.csv

Matches road segments from btfd.csv against defined routes using spatial matching:
- Spatial criteria: All CSV segment coordinates within 20m of route segment
- Bearing criteria: CSV segment direction within ±10° of route segment
- Output: CSV with matched segments including their actual coordinates from CSV

Usage:
    python3 extract_traffic.py

Output:
    traffic_extracted.csv (31,798 rows)
"""

import math
import ast
from pathlib import Path
import pandas as pd
from routes import ruta_1, ruta_2, ruta_3

# Constants
DISTANCE_THRESHOLD = 20  # meters
BEARING_TOLERANCE = 10  # degrees
SPATIAL_FILTER_THRESHOLD = 500  # meters for initial geographic filter

def haversine_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate distance between two lat/lng points in meters."""
    R = 6371000  # Earth's radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lng2 - lng1)
    
    a = math.sin(delta_phi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda/2)**2
    c = 2 * math.asin(math.sqrt(a))
    return R * c

def calculate_bearing(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate bearing (direction) between two points in degrees."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_lambda = math.radians(lng2 - lng1)
    
    y = math.sin(delta_lambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(delta_lambda)
    bearing = math.degrees(math.atan2(y, x))
    return (bearing + 360) % 360

def point_to_line_distance(point_lat: float, point_lng: float, 
                           line_start_lat: float, line_start_lng: float,
                           line_end_lat: float, line_end_lng: float) -> float:
    """Calculate approximate distance from point to line segment."""
    px, py = point_lng, point_lat
    x1, y1 = line_start_lng, line_start_lat
    x2, y2 = line_end_lng, line_end_lat
    
    scale = math.cos(math.radians((point_lat + line_start_lat + line_end_lat) / 3))
    
    dx = (x2 - x1) * scale
    dy = y2 - y1
    
    if dx == 0 and dy == 0:
        return haversine_distance(point_lat, point_lng, line_start_lat, line_start_lng)
    
    t = ((px - x1) * scale * dx + (py - y1) * dy) / (dx * dx + dy * dy)
    t = max(0, min(1, t))
    
    closest_lng = x1 + t * (x2 - x1)
    closest_lat = y1 + t * (y2 - y1)
    
    return haversine_distance(point_lat, point_lng, closest_lat, closest_lng)

def slopes_match(bearing1: float, bearing2: float, tolerance: float = BEARING_TOLERANCE) -> bool:
    """Check if two bearings are within tolerance."""
    diff = abs(bearing1 - bearing2)
    diff = min(diff, 360 - diff)
    return diff <= tolerance

def parse_points(points_str: str) -> list:
    """Parse points string to list of [lat, lng] coordinates."""
    try:
        points_list = ast.literal_eval(points_str)
        return [[p['lat'], p['lng']] for p in points_list]
    except:
        return []

def get_route_segments(route: list) -> list:
    """Generate segments from route coordinates."""
    segments = []
    for i in range(len(route) - 1):
        segments.append((route[i], route[i + 1]))
    return segments

def is_csv_point_near_route_segment(csv_point: list, route_start: list, route_end: list,
                                    threshold: float = SPATIAL_FILTER_THRESHOLD) -> bool:
    """Quick check if CSV point is within threshold distance of route segment."""
    dist_to_start = haversine_distance(csv_point[0], csv_point[1], route_start[0], route_start[1])
    dist_to_end = haversine_distance(csv_point[0], csv_point[1], route_end[0], route_end[1])
    
    min_dist = min(dist_to_start, dist_to_end)
    return min_dist < threshold

def matches_route_segment(csv_points: list, route_start: list, route_end: list) -> bool:
    """Check if CSV segment matches route segment (distance + bearing)."""
    if not csv_points or len(csv_points) < 2:
        return False
    
    # Quick spatial filter
    if not any(is_csv_point_near_route_segment(point, route_start, route_end) for point in csv_points):
        return False
    
    # Calculate route segment bearing
    route_bearing = calculate_bearing(route_start[0], route_start[1], route_end[0], route_end[1])
    
    # Calculate CSV segment bearing
    csv_bearing = calculate_bearing(csv_points[0][0], csv_points[0][1], 
                                     csv_points[-1][0], csv_points[-1][1])
    
    # Check bearing match
    if not slopes_match(route_bearing, csv_bearing):
        return False
    
    # Check if all CSV points are within distance threshold
    for point in csv_points:
        dist = point_to_line_distance(point[0], point[1], 
                                      route_start[0], route_start[1],
                                      route_end[0], route_end[1])
        if dist > DISTANCE_THRESHOLD:
            return False
    
    return True

def extract_traffic(csv_path: str = 'btfd.csv', output_path: str = 'traffic_extracted.csv'):
    """Extract traffic data for all routes."""
    
    # Define routes
    routes = {
        'ruta_1': ruta_1,
        'ruta_2': ruta_2,
        'ruta_3': ruta_3,
    }
    
    # Prepare route segments
    all_route_segments = {}
    for route_name, route_coords in routes.items():
        all_route_segments[route_name] = get_route_segments(route_coords)
    
    print("Starting traffic extraction...")
    print(f"Processing {sum(len(segs) for segs in all_route_segments.values())} total route segments")
    
    processed = 0
    total_matches = 0
    matches_by_route = {r: 0 for r in routes.keys()}
    
    # Open output file for writing
    fieldnames = ['route', 'segment_index', 'sourceUpdated', 'description', 
                  'segment_start_lat', 'segment_start_lng', 'segment_end_lat', 'segment_end_lng', 
                  'segment_length_m', 'freeFlow', 'speed', 'jamFactor', 'confidence']
    
    results = []
    
    # Process CSV with streaming
    print(f"Reading {csv_path}...")
    df = pd.read_csv(csv_path)
    
    print(f"Processing {len(df)} rows...")
    for idx, row in df.iterrows():
        processed += 1
        
        if processed % 500000 == 0:
            print(f"  Processed {processed} rows, found {total_matches} matches so far...")
        
        csv_points = parse_points(row['points'])
        
        if not csv_points or len(csv_points) < 2:
            continue
        
        # Check this CSV row against all route segments
        for route_name, segments in all_route_segments.items():
            for segment_index, (segment_start, segment_end) in enumerate(segments):
                if matches_route_segment(csv_points, segment_start, segment_end):
                    # Calculate segment length from CSV coordinates
                    segment_length = haversine_distance(csv_points[0][0], csv_points[0][1], 
                                                       csv_points[-1][0], csv_points[-1][1])
                    
                    results.append({
                        'route': route_name,
                        'segment_index': segment_index,
                        'sourceUpdated': row['sourceUpdated'],
                        'description': row['description'],
                        'segment_start_lat': csv_points[0][0],
                        'segment_start_lng': csv_points[0][1],
                        'segment_end_lat': csv_points[-1][0],
                        'segment_end_lng': csv_points[-1][1],
                        'segment_length_m': f'{segment_length:.2f}',
                        'freeFlow': row['freeFlow'],
                        'speed': row['speed'],
                        'jamFactor': row['jamFactor'],
                        'confidence': row['confidence'],
                    })
                    
                    total_matches += 1
                    matches_by_route[route_name] += 1
    
    # Create DataFrame and save
    output_df = pd.DataFrame(results)
    output_df = output_df.sort_values(['route', 'segment_index']).reset_index(drop=True)
    output_df.to_csv(output_path, index=False)
    
    print(f"\nProcessed {processed} total rows")
    print(f"Total matches found: {total_matches}")
    print(f"Matches per route:")
    for route_name in routes.keys():
        count = (output_df['route'] == route_name).sum()
        print(f"  {route_name}: {count}")
    
    print(f"\n✓ Results written to {output_path}")
    return output_df

if __name__ == "__main__":
    extract_traffic()
