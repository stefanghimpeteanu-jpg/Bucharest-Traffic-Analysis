"""
Path Analysis - Traverse route graphs and load traffic data.

ALGORITHM IMPLEMENTATION GUIDE FOR MARKOV CHAIN TRAFFIC ANALYSIS
================================================================

AVAILABLE DATA STRUCTURE:
The analyze_path() function returns a list of segments representing a complete route.
Each segment in the list is a Dict with the following structure:

    {
        'segment_id': int,                    # Unique segment identifier
        'route': str,                         # Route name (e.g., 'ruta_1')
        'description': str,                   # Street name (e.g., 'Strada Londra')
        'start_lat': float,                   # Starting latitude
        'start_lng': float,                   # Starting longitude
        'end_lat': float,                     # Ending latitude
        'end_lng': float,                     # Ending longitude
        'length_m': float,                    # Segment length in meters
        'traffic': {
            'speed': float,                   # Current speed in km/h
            'free_flow': float,               # Free-flow speed in km/h
            'jam_factor': float,              # Congestion factor (>1 = congested)
            'confidence': float,              # Data confidence (0-1)
            'timestamp': str                  # ISO timestamp of traffic reading
        }
    }

STATE VARIABLES FOR MARKOV CHAINS:
1. Current Speed: traffic['speed'] - Use as primary traffic state variable
2. Congestion Indicator: jam_factor = traffic['speed'] / traffic['free_flow']
3. Segment Length: length_m - For computing travel time estimation
4. Confidence: traffic['confidence'] - Weight for uncertainty modeling

TEMPORAL PROPERTIES:
- All segments in a path share the same timestamp (single traffic snapshot)
- For time-series analysis, call analyze_path() with different timestamps
- Common timestamps available via: db.get_common_timestamps()
- Total timestamps available: 369 across all segments

MARKOV CHAIN DESIGN RECOMMENDATIONS:
1. State Space: Discretize speed ranges (e.g., free-flow, normal, slow, jammed)
2. Transition Matrix: Model speed changes from one segment to next
3. Emission Distribution: Map observed speeds to hidden traffic states
4. Hidden States: {free_flow, normal, congested, jammed} with state-dependent speeds
5. Observations: Raw speed values from traffic['speed']

EXAMPLE MARKOV CHAIN CONSTRUCTION:
- State 0 (free-flow): speed > 0.9 * free_flow
- State 1 (normal): 0.5 * free_flow < speed <= 0.9 * free_flow
- State 2 (congested): 0.2 * free_flow < speed <= 0.5 * free_flow
- State 3 (jammed): speed <= 0.2 * free_flow

PRACTICAL CONSIDERATIONS:
- Segment length influences traffic state duration (longer segments = longer state persistence)
- jam_factor directly indicates congestion severity
- confidence field helps weight observations (high confidence = more reliable transitions)
- Routes have 20-53 segments, suitable for HMM or first-order Markov modeling

TODO: Implement Markov chain algorithms using the segment data structure above.
"""

import pickle
from typing import List, Dict
import networkx as nx

from .query import TrafficDataAnalyzer
from .utils import GRAPHS_PKL


def analyze_path(route: str, timestamp: str, db: TrafficDataAnalyzer) -> List[Dict]:
    """
    Traverse a route graph and load traffic data for each segment at a timestamp.

    Args:
        route: Route name (e.g., 'ruta_1')
        timestamp: ISO timestamp (e.g., '2025-03-25T05:28:08Z')
        db: TrafficDataAnalyzer instance

    Returns:
        List of segment metadata with traffic data, in traversal order
    """
    # Load graphs
    with open(GRAPHS_PKL, 'rb') as f:
        graphs = pickle.load(f)

    graph = graphs[route]
    path_data = []

    # Find start node: node with in-degree 0 and at least one outgoing edge
    start_nodes = [n for n in graph.nodes() if graph.in_degree(n) == 0 and graph.out_degree(n) > 0]
    if not start_nodes:
        return path_data

    current = start_nodes[0]

    # Traverse graph following single outgoing edge per node
    while True:
        successors = list(graph.successors(current))
        if not successors:
            break

        next_node = successors[0]
        edge_attrs = graph.get_edge_data(current, next_node)

        # Extract segment_id from edge attributes
        # Edge format: {key: {'segment_id': ..., 'description': ..., 'length_m': ...}}
        segment_data = list(edge_attrs.values())[0]
        segment_id = segment_data.get('segment_id')

        # Load traffic metadata for this segment at the timestamp
        metadata = db.get_segment_metadata(segment_id, timestamp)
        if metadata:
            path_data.append(metadata)

        # TODO: Compute path quality metrics (avg speed, total distance, travel time, etc.)

        current = next_node

    return path_data


if __name__ == '__main__':
    db = TrafficDataAnalyzer()

    try:
        # Get common timestamps
        timestamps = db.get_common_timestamps()
        if not timestamps:
            print("No common timestamps found")
            exit(1)

        timestamp = timestamps[0]
        print(f"Using timestamp: {timestamp}\n")

        # Analyze a couple of routes
        for route in ['ruta_1', 'ruta_2', 'ruta_3']:
            print(f"Analyzing {route}:")
            path_data = analyze_path(route, timestamp, db)

            print(f"  Total segments: {len(path_data)}")

            # Display first 3 segments
            for i, segment in enumerate(path_data[:3]):
                print(f"    [{i+1}] {segment['description']}")
                print(f"        Speed: {segment['traffic']['speed']:.1f} km/h")
                print(f"        Length: {segment['length_m']:.0f}m")

            if len(path_data) > 3:
                print(f"    ... and {len(path_data) - 3} more segments")

            print()

    finally:
        db.close()
