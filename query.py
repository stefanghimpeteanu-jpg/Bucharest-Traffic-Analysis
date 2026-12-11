"""
Minimal Traffic Database Query Library

Two essential query methods:
1. Get all common timestamps across all segments
2. Get metadata for a segment at a given timestamp
"""

import sqlite3
from typing import Dict, List, Optional

from .utils import DATABASE


class TrafficDataAnalyzer:
    """Database access for traffic segment data."""
    
    def __init__(self, db_path: str = str(DATABASE)):
        """Initialize database connection."""
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()
    
    def close(self):
        """Close database connection."""
        self.conn.close()
    
    # ========================================================================
    # QUERY METHODS
    # ========================================================================
    
    def get_common_timestamps(self) -> List[str]:
        """
        Get all timestamps that have data for ALL segments.
        
        Only returns timestamps where every segment in the database
        has at least one traffic record.
        
        Returns:
            Sorted list of ISO timestamp strings
        """
        self.cursor.execute('''
            SELECT source_updated
            FROM traffic_data
            GROUP BY source_updated
            HAVING COUNT(DISTINCT segment_id) = (
                SELECT COUNT(DISTINCT segment_id) FROM traffic_data
            )
            ORDER BY source_updated
        ''')
        
        return [row['source_updated'] for row in self.cursor.fetchall()]
    
    def get_segment_metadata(
        self,
        segment_id: int,
        timestamp: str
    ) -> Optional[Dict]:
        """
        Get metadata for a segment at a given timestamp.
        
        Args:
            segment_id: ID of the segment
            timestamp: ISO timestamp (e.g., '2025-03-25T05:28:08Z')
        
        Returns:
            Dict with segment metadata and traffic data at that timestamp:
            {
                'segment_id': int,
                'route': str,
                'description': str,
                'start_lat': float,
                'start_lng': float,
                'end_lat': float,
                'end_lng': float,
                'length_m': float,
                'traffic': {
                    'speed': float (km/h),
                    'free_flow': float (km/h),
                    'jam_factor': float,
                    'confidence': float,
                    'timestamp': str
                }
            }
            
            Returns None if segment or timestamp not found.
        """
        # Get segment metadata
        self.cursor.execute('''
            SELECT segment_id, route, description,
                   start_lat, start_lng, end_lat, end_lng, length_m
            FROM segments
            WHERE segment_id = ?
        ''', (segment_id,))
        
        segment = self.cursor.fetchone()
        if not segment:
            return None
        
        # Get traffic data at timestamp
        self.cursor.execute('''
            SELECT speed, free_flow, jam_factor, confidence, source_updated
            FROM traffic_data
            WHERE segment_id = ? AND source_updated = ?
        ''', (segment_id, timestamp))
        
        traffic = self.cursor.fetchone()
        if not traffic:
            return None
        
        return {
            'segment_id': segment['segment_id'],
            'route': segment['route'],
            'description': segment['description'],
            'start_lat': segment['start_lat'],
            'start_lng': segment['start_lng'],
            'end_lat': segment['end_lat'],
            'end_lng': segment['end_lng'],
            'length_m': segment['length_m'],
            'traffic': {
                'speed': traffic['speed'],
                'free_flow': traffic['free_flow'],
                'jam_factor': traffic['jam_factor'],
                'confidence': traffic['confidence'],
                'timestamp': traffic['source_updated']
            }
        }
