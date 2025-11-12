"""
Validation utilities for task data.
"""

from typing import Dict, Any, Tuple, Optional
from datetime import datetime


def validate_task_data(data: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Validate task creation/update data."""
    if not isinstance(data, dict):
        return False, "Data must be a dictionary"
    
    if 'title' not in data or not data['title']:
        return False, "Title is required"
    
    if not isinstance(data['title'], str):
        return False, "Title must be a string"
    
    if len(data['title']) > 500:
        return False, "Title must be less than 500 characters"
    
    if 'description' in data and data['description'] is not None:
        if not isinstance(data['description'], str):
            return False, "Description must be a string"
        if len(data['description']) > 10000:
            return False, "Description must be less than 10000 characters"
    
    if 'due_date' in data and data['due_date'] is not None:
        if not isinstance(data['due_date'], str):
            return False, "Due date must be a string"
        try:
            datetime.strptime(data['due_date'], '%Y-%m-%d')
        except ValueError:
            return False, "Due date must be in YYYY-MM-DD format"
    
    if 'status' in data and data['status'] is not None:
        valid_statuses = ['pending', 'in_progress', 'completed', 'cancelled', 'archived']
        if data['status'] not in valid_statuses:
            return False, f"Status must be one of: {', '.join(valid_statuses)}"
    
    if 'priority' in data and data['priority'] is not None:
        valid_priorities = ['low', 'medium', 'high', 'urgent']
        if data['priority'] not in valid_priorities:
            return False, f"Priority must be one of: {', '.join(valid_priorities)}"
    
    if 'assignees' in data and data['assignees'] is not None:
        if not isinstance(data['assignees'], list):
            return False, "Assignees must be a list"
        for assignee in data['assignees']:
            if not isinstance(assignee, str):
                return False, "All assignees must be strings"
    
    if 'tags' in data and data['tags'] is not None:
        if not isinstance(data['tags'], list):
            return False, "Tags must be a list"
        for tag in data['tags']:
            if not isinstance(tag, str):
                return False, "All tags must be strings"
    
    if 'metadata' in data and data['metadata'] is not None:
        is_valid, error = validate_metadata(data['metadata'])
        if not is_valid:
            return False, error
    
    return True, None


def validate_metadata(metadata: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Validate task metadata."""
    if not isinstance(metadata, dict):
        return False, "Metadata must be a dictionary"
    
    # Check for reserved keys
    reserved_keys = ['id', 'task_id', 'created_at', 'updated_at']
    for key in reserved_keys:
        if key in metadata:
            return False, f"Metadata cannot contain reserved key: {key}"
    
    # Validate metadata values
    for key, value in metadata.items():
        if not isinstance(key, str):
            return False, "All metadata keys must be strings"
        
        if not isinstance(value, (str, int, float, bool, type(None))):
            return False, f"Metadata value for '{key}' must be a primitive type"
    
    return True, None


def validate_task_id(task_id: str) -> Tuple[bool, Optional[str]]:
    """Validate a task ID format."""
    if not task_id or not isinstance(task_id, str):
        return False, "Task ID must be a non-empty string"
    
    # Check if it's a valid UUID format (simplified check)
    if len(task_id) != 36:
        return False, "Task ID must be a valid UUID format"
    
    return True, None


def validate_date_range(start_date: Optional[str], end_date: Optional[str]) -> Tuple[bool, Optional[str]]:
    """Validate a date range."""
    if start_date:
        try:
            datetime.strptime(start_date, '%Y-%m-%d')
        except ValueError:
            return False, "Start date must be in YYYY-MM-DD format"
    
    if end_date:
        try:
            datetime.strptime(end_date, '%Y-%m-%d')
        except ValueError:
            return False, "End date must be in YYYY-MM-DD format"
    
    if start_date and end_date:
        start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(end_date, '%Y-%m-%d')
        if start_dt > end_dt:
            return False, "Start date must be before or equal to end date"
    
    return True, None


def sanitize_task_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Sanitize task data before processing."""
    sanitized = {}
    
    for key, value in data.items():
        if key == 'title' and isinstance(value, str):
            sanitized[key] = value.strip()
        elif key == 'description' and isinstance(value, str):
            sanitized[key] = value.strip()
        elif key == 'due_date' and isinstance(value, str):
            sanitized[key] = value.strip()
        elif key == 'assignees' and isinstance(value, list):
            sanitized[key] = [str(a).strip() for a in value if a]
        elif key == 'tags' and isinstance(value, list):
            sanitized[key] = [str(t).strip().lower() for t in value if t]
        elif key == 'metadata' and isinstance(value, dict):
            is_valid, error = validate_metadata(value)
            if is_valid:
                sanitized[key] = value
        else:
            sanitized[key] = value
    
    return sanitized

