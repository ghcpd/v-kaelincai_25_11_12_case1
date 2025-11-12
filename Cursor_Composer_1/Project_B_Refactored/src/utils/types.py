"""
Type definitions and data models for the tasks service.
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Task:
    """Task data model."""
    task_id: str
    title: str
    description: str = ""
    due_date: Optional[str] = None
    status: str = "pending"
    priority: str = "medium"
    created_at: str = ""
    updated_at: str = ""
    assignees: List[str] = None
    tags: List[str] = None
    metadata: Dict[str, Any] = None
    attachment_count: int = 0
    notification_scheduled: bool = False
    
    def __post_init__(self):
        if self.assignees is None:
            self.assignees = []
        if self.tags is None:
            self.tags = []
        if self.metadata is None:
            self.metadata = {}
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat()
        if not self.updated_at:
            self.updated_at = self.created_at
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert task to dictionary."""
        return {
            "task_id": self.task_id,
            "title": self.title,
            "description": self.description,
            "due_date": self.due_date,
            "status": self.status,
            "priority": self.priority,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "assignees": self.assignees,
            "tags": self.tags,
            "metadata": self.metadata,
            "attachment_count": self.attachment_count
        }


@dataclass
class Attachment:
    """Attachment data model."""
    attachment_id: str
    task_id: str
    filename: str
    file_size: int
    uploaded_at: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert attachment to dictionary."""
        return {
            "attachment_id": self.attachment_id,
            "task_id": self.task_id,
            "filename": self.filename,
            "file_size": self.file_size,
            "uploaded_at": self.uploaded_at
        }


@dataclass
class Notification:
    """Notification data model."""
    notification_id: str
    task_id: str
    notification_type: str
    scheduled_time: str
    sent: bool = False
    created_at: str = ""
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert notification to dictionary."""
        return {
            "notification_id": self.notification_id,
            "task_id": self.task_id,
            "notification_type": self.notification_type,
            "scheduled_time": self.scheduled_time,
            "sent": self.sent,
            "created_at": self.created_at
        }


@dataclass
class TaskFilters:
    """Task filtering criteria."""
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee: Optional[str] = None
    tag: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    date_field: str = "due_date"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert filters to dictionary."""
        result = {}
        if self.status:
            result["status"] = self.status
        if self.priority:
            result["priority"] = self.priority
        if self.assignee:
            result["assignee"] = self.assignee
        if self.tag:
            result["tag"] = self.tag
        if self.start_date:
            result["start_date"] = self.start_date
        if self.end_date:
            result["end_date"] = self.end_date
        if self.date_field:
            result["date_field"] = self.date_field
        return result


@dataclass
class TaskStatistics:
    """Task statistics data model."""
    total: int
    by_status: Dict[str, int]
    by_priority: Dict[str, int]
    with_due_date: int
    with_attachments: int
    overdue: int
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert statistics to dictionary."""
        return {
            "total": self.total,
            "by_status": self.by_status,
            "by_priority": self.by_priority,
            "with_due_date": self.with_due_date,
            "with_attachments": self.with_attachments,
            "overdue": self.overdue
        }

