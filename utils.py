"""
Utilities module for traffic analysis system.

Centralized configuration, logging, and helper functions.
"""

import logging
import sys
from pathlib import Path

# ============================================================================
# Project Paths
# ============================================================================

PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_RAW = DATA_DIR / "raw"
DATA_PROCESSED = DATA_DIR / "processed"
DOCS_DIR = PROJECT_ROOT / "docs"
WEB_DIR = PROJECT_ROOT / "web"

# Data files
RAW_CSV = DATA_RAW / "btfd.csv"
EXTRACTED_CSV = DATA_PROCESSED / "traffic_extracted.csv"
DATABASE = DATA_PROCESSED / "traffic.db"
GRAPHS_PKL = DATA_PROCESSED / "route_graphs.pkl"
TRAFFIC_JSON = DATA_PROCESSED / "traffic_data.json"

# ============================================================================
# Traffic Extraction Constants
# ============================================================================

# Spatial matching: maximum distance from route segment (meters)
DISTANCE_THRESHOLD = 20

# Bearing tolerance: allowed deviation from route direction (degrees)
BEARING_TOLERANCE = 10

# Initial geographic filter for performance (meters)
SPATIAL_FILTER_THRESHOLD = 500

# ============================================================================
# Graph Construction Constants
# ============================================================================

# Segment connectivity tolerance (meters)
SEGMENT_TOLERANCE = 20

# Minimum route coverage threshold (percentage)
MIN_ROUTE_COVERAGE = 0.90

# ============================================================================
# Coordinate Normalization
# ============================================================================

# Decimal places for coordinate rounding
COORD_DECIMALS = 5

# ============================================================================
# Database Constants
# ============================================================================

# Database timeout (seconds)
DB_TIMEOUT = 30

# Row factory for database queries
DB_ROW_FACTORY = "sqlite3.Row"

# ============================================================================
# Calculation Defaults
# ============================================================================

# Default speed threshold for congestion detection (km/h)
CONGESTION_THRESHOLD = 10

# Time window for moving average calculations (minutes)
TIME_WINDOW_MINUTES = 60

# ============================================================================
# Logging Configuration
# ============================================================================

# Log level: DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_LEVEL = "INFO"

# Log format
LOG_FORMAT = "[%(asctime)s] %(levelname)s - %(name)s: %(message)s"

# ============================================================================
# Output Formatting
# ============================================================================

# Number of decimal places for speed values in output
SPEED_DECIMALS = 2

# Number of decimal places for distance values in output
DISTANCE_DECIMALS = 2

# Number of decimal places for coordinates in output
OUTPUT_COORD_DECIMALS = 5

# ============================================================================
# Logging Functions
# ============================================================================


def get_logger(name: str) -> logging.Logger:
    """Get or create a logger with standard configuration."""
    logger = logging.getLogger(name)
    
    # Only configure once
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(LOG_FORMAT)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(getattr(logging, LOG_LEVEL))
    
    return logger
