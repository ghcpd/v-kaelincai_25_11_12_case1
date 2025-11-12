"""
Repository layer for task data access.
Handles all database operations for tasks.
"""

import json
import sqlite3
import threading
from typing import Dict, List, Optional, Any
from datetime import datetime

from ..utils.types import Task, Attachment, Notification, TaskFilters, TaskStatistics


class TaskRepository:
    """Repository for task data access."""
    
    def __init__(self, db_path: str = "tasks.db"):
        """Initialize repository with database path."""
        self.db_path = db_path
        self._connections = {}
        self._lock = threading.Lock()
        self._init_database()
    
    def _get_connection(self):
        """Get or create a database connection for the current thread."""
        thread_id = threading.current_thread().ident
        if thread_id not in self._connections:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._connections[thread_id] = conn
        return self._connections[thread_id]
    
    def _init_database(self):
        """Initialize the database schema."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT,
                due_date TEXT,
                status TEXT DEFAULT 'pending',
                priority TEXT DEFAULT 'medium',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                assignees TEXT,
                tags TEXT,
                metadata TEXT,
                attachment_count INTEGER DEFAULT 0,
                notification_scheduled INTEGER DEFAULT 0
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS task_attachments (
                id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                file_size INTEGER,
                uploaded_at TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES tasks(id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS task_notifications (
                id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                notification_type TEXT NOT NULL,
                scheduled_time TEXT NOT NULL,
                sent INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES tasks(id)
            )
        """)
        conn.commit()
    
    def create_task(self, task: Task) -> Task:
        """Create a new task."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO tasks (id, title, description, due_date, status, priority,
                             created_at, updated_at, assignees, tags, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            task.task_id, task.title, task.description, task.due_date,
            task.status, task.priority, task.created_at, task.updated_at,
            json.dumps(task.assignees), json.dumps(task.tags), json.dumps(task.metadata)
        ))
        conn.commit()
        return task
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        row = cursor.fetchone()
        
        if not row:
            return None
        
        return self._row_to_task(row)
    
    def update_task(self, task_id: str, updates: Dict[str, Any]) -> Optional[Task]:
        """Update a task."""
        if not updates:
            return self.get_task(task_id)
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        update_fields = []
        update_values = []
        
        for key, value in updates.items():
            if key == 'assignees' or key == 'tags' or key == 'metadata':
                update_fields.append(f"{key} = ?")
                update_values.append(json.dumps(value))
            elif key == 'updated_at':
                update_fields.append("updated_at = ?")
                update_values.append(value)
            elif key in ['title', 'description', 'due_date', 'status', 'priority']:
                update_fields.append(f"{key} = ?")
                update_values.append(value)
        
        if not update_fields:
            return self.get_task(task_id)
        
        update_fields.append("updated_at = ?")
        update_values.append(datetime.utcnow().isoformat())
        update_values.append(task_id)
        
        query = f"UPDATE tasks SET {', '.join(update_fields)} WHERE id = ?"
        cursor.execute(query, update_values)
        conn.commit()
        
        return self.get_task(task_id)
    
    def delete_task(self, task_id: str) -> bool:
        """Delete a task."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Delete related records
        cursor.execute("DELETE FROM task_attachments WHERE task_id = ?", (task_id,))
        cursor.execute("DELETE FROM task_notifications WHERE task_id = ?", (task_id,))
        cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
        
        return cursor.rowcount > 0
    
    def list_tasks(self, filters: Optional[TaskFilters] = None) -> List[Task]:
        """List tasks with optional filters."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        query = "SELECT * FROM tasks WHERE 1=1"
        params = []
        
        if filters:
            if filters.status:
                query += " AND status = ?"
                params.append(filters.status)
            
            if filters.priority:
                query += " AND priority = ?"
                params.append(filters.priority)
            
            if filters.assignee:
                query += " AND assignees LIKE ?"
                params.append(f'%"{filters.assignee}"%')
            
            if filters.tag:
                query += " AND tags LIKE ?"
                params.append(f'%"{filters.tag}"%')
            
            if filters.start_date and filters.end_date:
                query += f" AND {filters.date_field} >= ? AND {filters.date_field} <= ?"
                params.extend([filters.start_date, filters.end_date])
        
        query += " ORDER BY created_at DESC"
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        return [self._row_to_task(row) for row in rows]
    
    def search_tasks(self, query: str, filters: Optional[TaskFilters] = None) -> List[Task]:
        """Search tasks by title or description."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        search_query = "SELECT * FROM tasks WHERE (title LIKE ? OR description LIKE ?)"
        search_params = [f'%{query}%', f'%{query}%']
        
        if filters:
            if filters.status:
                search_query += " AND status = ?"
                search_params.append(filters.status)
            
            if filters.priority:
                search_query += " AND priority = ?"
                search_params.append(filters.priority)
        
        search_query += " ORDER BY created_at DESC"
        
        cursor.execute(search_query, search_params)
        rows = cursor.fetchall()
        
        return [self._row_to_task(row) for row in rows]
    
    def get_task_statistics(self, filters: Optional[TaskFilters] = None) -> TaskStatistics:
        """Get statistics about tasks."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        base_query = "SELECT * FROM tasks WHERE 1=1"
        params = []
        
        if filters:
            if filters.status:
                base_query += " AND status = ?"
                params.append(filters.status)
            
            if filters.priority:
                base_query += " AND priority = ?"
                params.append(filters.priority)
        
        # Total count
        cursor.execute(f"SELECT COUNT(*) as total FROM ({base_query})", params)
        total = cursor.fetchone()['total']
        
        # Count by status
        cursor.execute(f"SELECT status, COUNT(*) as count FROM ({base_query}) GROUP BY status", params)
        status_counts = {row['status']: row['count'] for row in cursor.fetchall()}
        
        # Count by priority
        cursor.execute(f"SELECT priority, COUNT(*) as count FROM ({base_query}) GROUP BY priority", params)
        priority_counts = {row['priority']: row['count'] for row in cursor.fetchall()}
        
        # Tasks with due dates
        cursor.execute(f"SELECT COUNT(*) as count FROM ({base_query}) WHERE due_date IS NOT NULL", params)
        with_due_date = cursor.fetchone()['count']
        
        # Tasks with attachments
        cursor.execute(f"SELECT COUNT(*) as count FROM ({base_query}) WHERE attachment_count > 0", params)
        with_attachments = cursor.fetchone()['count']
        
        # Overdue tasks
        now = datetime.utcnow().date().isoformat()
        cursor.execute(f"SELECT COUNT(*) as count FROM ({base_query}) WHERE due_date < ? AND status != 'completed'", params + [now])
        overdue = cursor.fetchone()['count']
        
        return TaskStatistics(
            total=total,
            by_status=status_counts,
            by_priority=priority_counts,
            with_due_date=with_due_date,
            with_attachments=with_attachments,
            overdue=overdue
        )
    
    def task_exists(self, task_id: str) -> bool:
        """Check if a task exists."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM tasks WHERE id = ?", (task_id,))
        count = cursor.fetchone()['count']
        return count > 0
    
    def reset_database(self):
        """Reset the database (for testing)."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM task_attachments")
        cursor.execute("DELETE FROM task_notifications")
        cursor.execute("DELETE FROM tasks")
        conn.commit()
    
    def _row_to_task(self, row) -> Task:
        """Convert database row to Task object."""
        return Task(
            task_id=row['id'],
            title=row['title'],
            description=row['description'] or '',
            due_date=row['due_date'],
            status=row['status'],
            priority=row['priority'],
            created_at=row['created_at'],
            updated_at=row['updated_at'],
            assignees=json.loads(row['assignees'] or '[]'),
            tags=json.loads(row['tags'] or '[]'),
            metadata=json.loads(row['metadata'] or '{}'),
            attachment_count=row['attachment_count'],
            notification_scheduled=bool(row['notification_scheduled'])
        )


class AttachmentRepository:
    """Repository for attachment data access."""
    
    def __init__(self, db_path: str = "tasks.db"):
        """Initialize repository with database path."""
        self.db_path = db_path
        self._connections = {}
        self._lock = threading.Lock()
    
    def _get_connection(self):
        """Get or create a database connection for the current thread."""
        thread_id = threading.current_thread().ident
        if thread_id not in self._connections:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._connections[thread_id] = conn
        return self._connections[thread_id]
    
    def create_attachment(self, attachment: Attachment) -> Attachment:
        """Create a new attachment."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO task_attachments (id, task_id, filename, file_size, uploaded_at)
            VALUES (?, ?, ?, ?, ?)
        """, (attachment.attachment_id, attachment.task_id, attachment.filename,
              attachment.file_size, attachment.uploaded_at))
        conn.commit()
        return attachment
    
    def get_attachments(self, task_id: str) -> List[Attachment]:
        """Get all attachments for a task."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM task_attachments WHERE task_id = ? ORDER BY uploaded_at DESC", (task_id,))
        rows = cursor.fetchall()
        
        return [self._row_to_attachment(row) for row in rows]
    
    def delete_attachment(self, attachment_id: str) -> bool:
        """Delete an attachment."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM task_attachments WHERE id = ?", (attachment_id,))
        conn.commit()
        return cursor.rowcount > 0
    
    def _row_to_attachment(self, row) -> Attachment:
        """Convert database row to Attachment object."""
        return Attachment(
            attachment_id=row['id'],
            task_id=row['task_id'],
            filename=row['filename'],
            file_size=row['file_size'],
            uploaded_at=row['uploaded_at']
        )


class NotificationRepository:
    """Repository for notification data access."""
    
    def __init__(self, db_path: str = "tasks.db"):
        """Initialize repository with database path."""
        self.db_path = db_path
        self._connections = {}
        self._lock = threading.Lock()
    
    def _get_connection(self):
        """Get or create a database connection for the current thread."""
        thread_id = threading.current_thread().ident
        if thread_id not in self._connections:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._connections[thread_id] = conn
        return self._connections[thread_id]
    
    def create_notification(self, notification: Notification) -> Notification:
        """Create a new notification."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO task_notifications (id, task_id, notification_type, scheduled_time, sent, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (notification.notification_id, notification.task_id, notification.notification_type,
              notification.scheduled_time, 1 if notification.sent else 0, notification.created_at))
        conn.commit()
        return notification
    
    def get_notifications(self, task_id: Optional[str] = None) -> List[Notification]:
        """Get notifications, optionally filtered by task_id."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if task_id:
            cursor.execute("SELECT * FROM task_notifications WHERE task_id = ? ORDER BY scheduled_time", (task_id,))
        else:
            cursor.execute("SELECT * FROM task_notifications ORDER BY scheduled_time")
        
        rows = cursor.fetchall()
        return [self._row_to_notification(row) for row in rows]
    
    def mark_notification_sent(self, notification_id: str):
        """Mark a notification as sent."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE task_notifications SET sent = 1 WHERE id = ?", (notification_id,))
        conn.commit()
    
    def _row_to_notification(self, row) -> Notification:
        """Convert database row to Notification object."""
        return Notification(
            notification_id=row['id'],
            task_id=row['task_id'],
            notification_type=row['notification_type'],
            scheduled_time=row['scheduled_time'],
            sent=bool(row['sent']),
            created_at=row['created_at']
        )

