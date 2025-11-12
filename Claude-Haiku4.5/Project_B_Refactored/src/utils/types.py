"""
Project B - Utilities and Type Definitions

Shared utilities and type definitions for the refactored application.
"""

from typing import TypedDict, List, Dict, Any, Optional
from datetime import datetime


class TaskDict(TypedDict, total=False):
    """TypedDict for Task representation."""
    id: str
    title: str
    description: str
    status: str
    due_date: Optional[str]
    assignees: List[str]
    created_at: str
    updated_at: str
    created_by: str
    priority: str
    metadata: Dict[str, Any]
    attachments: List[str]


class NotificationDict(TypedDict, total=False):
    """TypedDict for Notification representation."""
    id: str
    task_id: str
    type: str
    recipient: str
    scheduled_time: str
    status: str
    created_at: str
    enqueued_at: Optional[str]


class JobDict(TypedDict, total=False):
    """TypedDict for Scheduled Job representation."""
    id: str
    task_id: str
    job_type: str
    scheduled_time: str
    status: str
    retry_count: int
    created_at: str


class AuditEntryDict(TypedDict, total=False):
    """TypedDict for Audit Log entry."""
    id: str
    action: str
    task_id: str
    user_id: str
    timestamp: str
    details: Dict[str, Any]


def validate_task_title(title: str) -> bool:
    """
    Validate task title.
    
    Args:
        title: The title to validate
        
    Returns:
        True if valid, False otherwise
    """
    if not isinstance(title, str):
        return False
    if len(title) == 0 or len(title) > 500:
        return False
    return True


def validate_due_date(due_date: Optional[str]) -> bool:
    """
    Validate due date format (ISO 8601).
    
    Args:
        due_date: The date string to validate
        
    Returns:
        True if valid or None, False otherwise
    """
    if due_date is None:
        return True
    try:
        datetime.fromisoformat(due_date)
        return True
    except (ValueError, TypeError):
        return False


def validate_assignees(assignees: Optional[List[str]]) -> bool:
    """
    Validate assignees list.
    
    Args:
        assignees: List of assignee strings
        
    Returns:
        True if valid or None, False otherwise
    """
    if assignees is None:
        return True
    if not isinstance(assignees, list):
        return False
    return all(isinstance(a, str) for a in assignees)


def validate_metadata(metadata: Optional[Dict]) -> bool:
    """
    Validate metadata dictionary.
    
    Args:
        metadata: Dictionary to validate
        
    Returns:
        True if valid or None, False otherwise
    """
    if metadata is None:
        return True
    if not isinstance(metadata, dict):
        return False
    return True


# Validation error messages
VALIDATION_ERRORS = {
    'title_required': 'title is required',
    'title_invalid': 'invalid title',
    'due_date_invalid': 'invalid due_date format',
    'assignees_invalid': 'invalid assignees format',
    'metadata_invalid': 'invalid metadata',
    'task_not_found': 'task not found',
    'no_fields_to_update': 'no fields to update',
    'source_task_not_found': 'source task not found'
}
