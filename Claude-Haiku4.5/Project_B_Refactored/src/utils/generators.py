"""
Project B - ID and timestamp generation utilities.
"""

import uuid
from datetime import datetime


def generate_id() -> str:
    """Generate a unique UUID v4."""
    return str(uuid.uuid4())


def get_current_timestamp() -> str:
    """Get current timestamp in ISO 8601 format."""
    return datetime.utcnow().isoformat()
