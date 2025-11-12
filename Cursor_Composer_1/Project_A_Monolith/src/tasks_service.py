"""
Monolithic Tasks Service - Pre-Refactor Implementation
This module contains all API handling, business logic, database access,
scheduling, and notification logic in a single file.
"""

import json
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from collections import defaultdict
import hashlib
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global state - database connection pool
_db_connections = {}
_db_lock = threading.Lock()
_db_path = "tasks.db"

# Global scheduler state
_scheduler_queue = []
_scheduler_lock = threading.Lock()
_scheduler_running = False
_scheduled_jobs = {}

# Global notification state
_notification_queue = []
_notification_lock = threading.Lock()
_notifications_sent = []


def get_db_connection():
    """Get or create a database connection for the current thread."""
    thread_id = threading.current_thread().ident
    if thread_id not in _db_connections:
        conn = sqlite3.connect(_db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        _db_connections[thread_id] = conn
    return _db_connections[thread_id]


def init_database():
    """Initialize the database schema."""
    conn = get_db_connection()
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
    logger.info("Database initialized")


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
        valid_statuses = ['pending', 'in_progress', 'completed', 'cancelled']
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
    
    return True, None


def create_task(data: Dict[str, Any]) -> Dict[str, Any]:
    """Create a new task."""
    # Validate input
    is_valid, error_msg = validate_task_data(data)
    if not is_valid:
        return {"error": error_msg, "status_code": 400}
    
    # Generate task ID
    task_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    
    # Prepare task data
    title = data['title']
    description = data.get('description', '')
    due_date = data.get('due_date')
    status = data.get('status', 'pending')
    priority = data.get('priority', 'medium')
    assignees = json.dumps(data.get('assignees', []))
    tags = json.dumps(data.get('tags', []))
    metadata = json.dumps(data.get('metadata', {}))
    
    # Database insert
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO tasks (id, title, description, due_date, status, priority,
                             created_at, updated_at, assignees, tags, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task_id, title, description, due_date, status, priority,
              now, now, assignees, tags, metadata))
        conn.commit()
        
        # Schedule notifications if due date is set
        if due_date:
            schedule_task_notifications(task_id, due_date)
        
        # Return created task
        return {
            "task_id": task_id,
            "title": title,
            "description": description,
            "due_date": due_date,
            "status": status,
            "priority": priority,
            "created_at": now,
            "status_code": 201
        }
    except sqlite3.IntegrityError as e:
        return {"error": f"Database error: {str(e)}", "status_code": 409}
    except Exception as e:
        logger.error(f"Error creating task: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def get_task(task_id: str) -> Dict[str, Any]:
    """Get a task by ID."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        row = cursor.fetchone()
        
        if not row:
            return {"error": "Task not found", "status_code": 404}
        
        # Convert row to dict
        task = {
            "task_id": row['id'],
            "title": row['title'],
            "description": row['description'] or '',
            "due_date": row['due_date'],
            "status": row['status'],
            "priority": row['priority'],
            "created_at": row['created_at'],
            "updated_at": row['updated_at'],
            "assignees": json.loads(row['assignees'] or '[]'),
            "tags": json.loads(row['tags'] or '[]'),
            "metadata": json.loads(row['metadata'] or '{}'),
            "attachment_count": row['attachment_count'],
            "status_code": 200
        }
        
        return task
    except Exception as e:
        logger.error(f"Error getting task: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def update_task(task_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Update an existing task."""
    # Check if task exists
    existing_task = get_task(task_id)
    if 'error' in existing_task:
        return existing_task
    
    # Validate update data
    is_valid, error_msg = validate_task_data(data)
    if not is_valid:
        return {"error": error_msg, "status_code": 400}
    
    # Build update query dynamically
    update_fields = []
    update_values = []
    
    if 'title' in data:
        update_fields.append("title = ?")
        update_values.append(data['title'])
    
    if 'description' in data:
        update_fields.append("description = ?")
        update_values.append(data['description'])
    
    if 'due_date' in data:
        update_fields.append("due_date = ?")
        update_values.append(data['due_date'])
        # Reschedule notifications if due date changed
        if data['due_date']:
            schedule_task_notifications(task_id, data['due_date'])
    
    if 'status' in data:
        update_fields.append("status = ?")
        update_values.append(data['status'])
    
    if 'priority' in data:
        update_fields.append("priority = ?")
        update_values.append(data['priority'])
    
    if 'assignees' in data:
        update_fields.append("assignees = ?")
        update_values.append(json.dumps(data['assignees']))
    
    if 'tags' in data:
        update_fields.append("tags = ?")
        update_values.append(json.dumps(data['tags']))
    
    if 'metadata' in data:
        update_fields.append("metadata = ?")
        update_values.append(json.dumps(data['metadata']))
    
    if not update_fields:
        return {"error": "No fields to update", "status_code": 400}
    
    update_fields.append("updated_at = ?")
    update_values.append(datetime.utcnow().isoformat())
    update_values.append(task_id)
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        query = f"UPDATE tasks SET {', '.join(update_fields)} WHERE id = ?"
        cursor.execute(query, update_values)
        conn.commit()
        
        # Return updated task
        return get_task(task_id)
    except Exception as e:
        logger.error(f"Error updating task: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def delete_task(task_id: str) -> Dict[str, Any]:
    """Delete a task."""
    # Check if task exists
    existing_task = get_task(task_id)
    if 'error' in existing_task:
        return existing_task
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Delete related records first
        cursor.execute("DELETE FROM task_attachments WHERE task_id = ?", (task_id,))
        cursor.execute("DELETE FROM task_notifications WHERE task_id = ?", (task_id,))
        cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
        
        # Cancel scheduled notifications
        cancel_task_notifications(task_id)
        
        return {"message": "Task deleted successfully", "status_code": 200}
    except Exception as e:
        logger.error(f"Error deleting task: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def list_tasks(filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """List tasks with optional filters."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        query = "SELECT * FROM tasks WHERE 1=1"
        params = []
        
        if filters:
            if 'status' in filters:
                query += " AND status = ?"
                params.append(filters['status'])
            
            if 'priority' in filters:
                query += " AND priority = ?"
                params.append(filters['priority'])
            
            if 'assignee' in filters:
                query += " AND assignees LIKE ?"
                params.append(f'%"{filters["assignee"]}"%')
            
            if 'tag' in filters:
                query += " AND tags LIKE ?"
                params.append(f'%"{filters["tag"]}"%')
        
        query += " ORDER BY created_at DESC"
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        tasks = []
        for row in rows:
            task = {
                "task_id": row['id'],
                "title": row['title'],
                "description": row['description'] or '',
                "due_date": row['due_date'],
                "status": row['status'],
                "priority": row['priority'],
                "created_at": row['created_at'],
                "updated_at": row['updated_at'],
                "assignees": json.loads(row['assignees'] or '[]'),
                "tags": json.loads(row['tags'] or '[]'),
                "attachment_count": row['attachment_count']
            }
            tasks.append(task)
        
        return {"tasks": tasks, "count": len(tasks), "status_code": 200}
    except Exception as e:
        logger.error(f"Error listing tasks: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def duplicate_task(task_id: str, new_title: Optional[str] = None) -> Dict[str, Any]:
    """Duplicate an existing task with all attachments and metadata."""
    # Get original task
    original_task = get_task(task_id)
    if 'error' in original_task:
        return original_task
    
    # Prepare new task data
    new_task_data = {
        "title": new_title or f"{original_task['title']} (Copy)",
        "description": original_task.get('description', ''),
        "due_date": original_task.get('due_date'),
        "status": "pending",
        "priority": original_task.get('priority', 'medium'),
        "assignees": original_task.get('assignees', []),
        "tags": original_task.get('tags', []),
        "metadata": original_task.get('metadata', {})
    }
    
    # Create new task
    result = create_task(new_task_data)
    if 'error' in result:
        return result
    
    new_task_id = result['task_id']
    
    # Copy attachments
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get original attachments
        cursor.execute("SELECT * FROM task_attachments WHERE task_id = ?", (task_id,))
        attachments = cursor.fetchall()
        
        # Copy each attachment
        for attachment in attachments:
            new_attachment_id = str(uuid.uuid4())
            cursor.execute("""
                INSERT INTO task_attachments (id, task_id, filename, file_size, uploaded_at)
                VALUES (?, ?, ?, ?, ?)
            """, (new_attachment_id, new_task_id, attachment['filename'],
                  attachment['file_size'], attachment['uploaded_at']))
        
        # Update attachment count
        cursor.execute("""
            UPDATE tasks SET attachment_count = ? WHERE id = ?
        """, (len(attachments), new_task_id))
        
        conn.commit()
        
        # Copy scheduled notifications
        cursor.execute("SELECT * FROM task_notifications WHERE task_id = ?", (task_id,))
        notifications = cursor.fetchall()
        
        for notification in notifications:
            new_notification_id = str(uuid.uuid4())
            cursor.execute("""
                INSERT INTO task_notifications (id, task_id, notification_type, scheduled_time, sent, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (new_notification_id, new_task_id, notification['notification_type'],
                  notification['scheduled_time'], 0, datetime.utcnow().isoformat()))
            
            # Schedule the notification
            schedule_notification_job(new_notification_id, new_task_id,
                                     notification['notification_type'],
                                     notification['scheduled_time'])
        
        conn.commit()
        
        # Return duplicated task
        return get_task(new_task_id)
    except Exception as e:
        logger.error(f"Error duplicating task: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def add_attachment(task_id: str, filename: str, file_size: int) -> Dict[str, Any]:
    """Add an attachment to a task."""
    # Check if task exists
    existing_task = get_task(task_id)
    if 'error' in existing_task:
        return existing_task
    
    if not filename or not isinstance(filename, str):
        return {"error": "Filename is required and must be a string", "status_code": 400}
    
    if not isinstance(file_size, int) or file_size < 0:
        return {"error": "File size must be a non-negative integer", "status_code": 400}
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        attachment_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        
        cursor.execute("""
            INSERT INTO task_attachments (id, task_id, filename, file_size, uploaded_at)
            VALUES (?, ?, ?, ?, ?)
        """, (attachment_id, task_id, filename, file_size, now))
        
        # Update attachment count
        cursor.execute("""
            UPDATE tasks SET attachment_count = attachment_count + 1 WHERE id = ?
        """, (task_id,))
        
        conn.commit()
        
        return {
            "attachment_id": attachment_id,
            "task_id": task_id,
            "filename": filename,
            "file_size": file_size,
            "uploaded_at": now,
            "status_code": 201
        }
    except Exception as e:
        logger.error(f"Error adding attachment: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def schedule_task_notifications(task_id: str, due_date: str):
    """Schedule notifications for a task based on due date."""
    try:
        due_dt = datetime.strptime(due_date, '%Y-%m-%d')
        
        # Schedule reminder 1 day before
        reminder_time = (due_dt - timedelta(days=1)).isoformat()
        schedule_notification(task_id, "reminder", reminder_time)
        
        # Schedule due date notification
        due_time = due_dt.isoformat()
        schedule_notification(task_id, "due_date", due_time)
        
        # Update task notification flag
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE tasks SET notification_scheduled = 1 WHERE id = ?
        """, (task_id,))
        conn.commit()
    except Exception as e:
        logger.error(f"Error scheduling notifications: {e}")


def schedule_notification(task_id: str, notification_type: str, scheduled_time: str):
    """Schedule a notification for a task."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        notification_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        
        cursor.execute("""
            INSERT INTO task_notifications (id, task_id, notification_type, scheduled_time, sent, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (notification_id, task_id, notification_type, scheduled_time, 0, now))
        conn.commit()
        
        # Add to scheduler queue
        schedule_notification_job(notification_id, task_id, notification_type, scheduled_time)
    except Exception as e:
        logger.error(f"Error scheduling notification: {e}")


def schedule_notification_job(notification_id: str, task_id: str, notification_type: str, scheduled_time: str):
    """Add a notification job to the scheduler queue."""
    with _scheduler_lock:
        job = {
            "notification_id": notification_id,
            "task_id": task_id,
            "notification_type": notification_type,
            "scheduled_time": scheduled_time,
            "created_at": datetime.utcnow().isoformat()
        }
        _scheduler_queue.append(job)
        _scheduled_jobs[notification_id] = job


def cancel_task_notifications(task_id: str):
    """Cancel all scheduled notifications for a task."""
    try:
        with _scheduler_lock:
            # Remove from queue
            _scheduler_queue[:] = [job for job in _scheduler_queue if job['task_id'] != task_id]
            
            # Remove from scheduled jobs
            to_remove = [nid for nid, job in _scheduled_jobs.items() if job['task_id'] == task_id]
            for nid in to_remove:
                del _scheduled_jobs[nid]
    except Exception as e:
        logger.error(f"Error canceling notifications: {e}")


def start_scheduler():
    """Start the background scheduler worker."""
    global _scheduler_running
    _scheduler_running = True
    
    def worker():
        while _scheduler_running:
            try:
                now = datetime.utcnow()
                jobs_to_process = []
                
                with _scheduler_lock:
                    remaining_jobs = []
                    for job in _scheduler_queue:
                        scheduled_time = datetime.fromisoformat(job['scheduled_time'])
                        if scheduled_time <= now:
                            jobs_to_process.append(job)
                        else:
                            remaining_jobs.append(job)
                    _scheduler_queue[:] = remaining_jobs
                
                # Process jobs
                for job in jobs_to_process:
                    process_notification_job(job)
                
                time.sleep(1)  # Check every second
            except Exception as e:
                logger.error(f"Scheduler error: {e}")
                time.sleep(1)
    
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    logger.info("Scheduler started")


def stop_scheduler():
    """Stop the background scheduler worker."""
    global _scheduler_running
    _scheduler_running = False
    logger.info("Scheduler stopped")


def process_notification_job(job: Dict[str, Any]):
    """Process a notification job."""
    try:
        notification_id = job['notification_id']
        task_id = job['task_id']
        notification_type = job['notification_type']
        
        # Mark as sent in database
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE task_notifications SET sent = 1 WHERE id = ?
        """, (notification_id,))
        conn.commit()
        
        # Emit notification
        emit_notification(task_id, notification_type)
        
        # Remove from scheduled jobs
        with _scheduler_lock:
            if notification_id in _scheduled_jobs:
                del _scheduled_jobs[notification_id]
    except Exception as e:
        logger.error(f"Error processing notification job: {e}")


def emit_notification(task_id: str, notification_type: str):
    """Emit a notification (mock implementation)."""
    notification = {
        "task_id": task_id,
        "notification_type": notification_type,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    with _notification_lock:
        _notification_queue.append(notification)
        _notifications_sent.append(notification)
    
    logger.info(f"Notification emitted: {notification_type} for task {task_id}")


def get_notifications(task_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Get notifications, optionally filtered by task_id."""
    with _notification_lock:
        if task_id:
            return [n for n in _notifications_sent if n['task_id'] == task_id]
        return _notifications_sent.copy()


def clear_notifications():
    """Clear all notifications (for testing)."""
    with _notification_lock:
        _notification_queue.clear()
        _notifications_sent.clear()


# API Handler Functions

def handle_create_task(request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks request."""
    result = create_task(request_data)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_task(task_id: str) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/{task_id} request."""
    result = get_task(task_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_update_task(task_id: str, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle PUT /tasks/{task_id} request."""
    result = update_task(task_id, request_data)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_delete_task(task_id: str) -> Tuple[Dict[str, Any], int]:
    """Handle DELETE /tasks/{task_id} request."""
    result = delete_task(task_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_list_tasks(query_params: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks request."""
    result = list_tasks(query_params)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_duplicate_task(task_id: str, request_data: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks/{task_id}/duplicate request."""
    new_title = None
    if request_data and 'title' in request_data:
        new_title = request_data['title']
    result = duplicate_task(task_id, new_title)
    status_code = result.pop('status_code', 500)
    return result, status_code


def get_task_attachments(task_id: str) -> Dict[str, Any]:
    """Get all attachments for a task."""
    # Check if task exists
    existing_task = get_task(task_id)
    if 'error' in existing_task:
        return existing_task
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM task_attachments WHERE task_id = ? ORDER BY uploaded_at DESC", (task_id,))
        rows = cursor.fetchall()
        
        attachments = []
        for row in rows:
            attachment = {
                "attachment_id": row['id'],
                "task_id": row['task_id'],
                "filename": row['filename'],
                "file_size": row['file_size'],
                "uploaded_at": row['uploaded_at']
            }
            attachments.append(attachment)
        
        return {"attachments": attachments, "count": len(attachments), "status_code": 200}
    except Exception as e:
        logger.error(f"Error getting attachments: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def delete_attachment(task_id: str, attachment_id: str) -> Dict[str, Any]:
    """Delete an attachment from a task."""
    # Check if task exists
    existing_task = get_task(task_id)
    if 'error' in existing_task:
        return existing_task
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if attachment exists
        cursor.execute("SELECT * FROM task_attachments WHERE id = ? AND task_id = ?", (attachment_id, task_id))
        attachment = cursor.fetchone()
        
        if not attachment:
            return {"error": "Attachment not found", "status_code": 404}
        
        # Delete attachment
        cursor.execute("DELETE FROM task_attachments WHERE id = ?", (attachment_id,))
        
        # Update attachment count
        cursor.execute("""
            UPDATE tasks SET attachment_count = attachment_count - 1 WHERE id = ?
        """, (task_id,))
        
        conn.commit()
        
        return {"message": "Attachment deleted successfully", "status_code": 200}
    except Exception as e:
        logger.error(f"Error deleting attachment: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def search_tasks(query: str, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Search tasks by title or description."""
    if not query or not isinstance(query, str):
        return {"error": "Query string is required", "status_code": 400}
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        search_query = "SELECT * FROM tasks WHERE (title LIKE ? OR description LIKE ?)"
        search_params = [f'%{query}%', f'%{query}%']
        
        if filters:
            if 'status' in filters:
                search_query += " AND status = ?"
                search_params.append(filters['status'])
            
            if 'priority' in filters:
                search_query += " AND priority = ?"
                search_params.append(filters['priority'])
        
        search_query += " ORDER BY created_at DESC"
        
        cursor.execute(search_query, search_params)
        rows = cursor.fetchall()
        
        tasks = []
        for row in rows:
            task = {
                "task_id": row['id'],
                "title": row['title'],
                "description": row['description'] or '',
                "due_date": row['due_date'],
                "status": row['status'],
                "priority": row['priority'],
                "created_at": row['created_at'],
                "updated_at": row['updated_at'],
                "assignees": json.loads(row['assignees'] or '[]'),
                "tags": json.loads(row['tags'] or '[]')
            }
            tasks.append(task)
        
        return {"tasks": tasks, "count": len(tasks), "query": query, "status_code": 200}
    except Exception as e:
        logger.error(f"Error searching tasks: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def bulk_create_tasks(tasks_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Create multiple tasks in a single operation."""
    if not isinstance(tasks_data, list):
        return {"error": "Tasks data must be a list", "status_code": 400}
    
    if len(tasks_data) == 0:
        return {"error": "At least one task is required", "status_code": 400}
    
    if len(tasks_data) > 100:
        return {"error": "Maximum 100 tasks can be created at once", "status_code": 400}
    
    created_tasks = []
    errors = []
    
    for idx, task_data in enumerate(tasks_data):
        result = create_task(task_data)
        if 'error' in result:
            errors.append({"index": idx, "error": result['error']})
        else:
            created_tasks.append(result)
    
    return {
        "created": created_tasks,
        "errors": errors,
        "success_count": len(created_tasks),
        "error_count": len(errors),
        "status_code": 201 if created_tasks else 400
    }


def bulk_update_tasks(updates: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Update multiple tasks in a single operation."""
    if not isinstance(updates, list):
        return {"error": "Updates must be a list", "status_code": 400}
    
    if len(updates) == 0:
        return {"error": "At least one update is required", "status_code": 400}
    
    updated_tasks = []
    errors = []
    
    for idx, update_data in enumerate(updates):
        if 'task_id' not in update_data:
            errors.append({"index": idx, "error": "task_id is required"})
            continue
        
        task_id = update_data.pop('task_id')
        result = update_task(task_id, update_data)
        if 'error' in result:
            errors.append({"index": idx, "task_id": task_id, "error": result['error']})
        else:
            updated_tasks.append(result)
    
    return {
        "updated": updated_tasks,
        "errors": errors,
        "success_count": len(updated_tasks),
        "error_count": len(errors),
        "status_code": 200 if updated_tasks else 400
    }


def get_task_statistics(filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Get statistics about tasks."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        base_query = "SELECT * FROM tasks WHERE 1=1"
        params = []
        
        if filters:
            if 'status' in filters:
                base_query += " AND status = ?"
                params.append(filters['status'])
            
            if 'priority' in filters:
                base_query += " AND priority = ?"
                params.append(filters['priority'])
        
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
        
        return {
            "total": total,
            "by_status": status_counts,
            "by_priority": priority_counts,
            "with_due_date": with_due_date,
            "with_attachments": with_attachments,
            "overdue": overdue,
            "status_code": 200
        }
    except Exception as e:
        logger.error(f"Error getting statistics: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def archive_completed_tasks(older_than_days: int = 30) -> Dict[str, Any]:
    """Archive completed tasks older than specified days."""
    if not isinstance(older_than_days, int) or older_than_days < 0:
        return {"error": "older_than_days must be a non-negative integer", "status_code": 400}
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cutoff_date = (datetime.utcnow() - timedelta(days=older_than_days)).isoformat()
        
        # Get tasks to archive
        cursor.execute("""
            SELECT id FROM tasks 
            WHERE status = 'completed' AND updated_at < ?
        """, (cutoff_date,))
        tasks_to_archive = cursor.fetchall()
        
        archived_count = 0
        for row in tasks_to_archive:
            task_id = row['id']
            # Update status to archived (or delete, depending on requirements)
            # For now, we'll just mark them
            cursor.execute("UPDATE tasks SET status = 'archived' WHERE id = ?", (task_id,))
            archived_count += 1
        
        conn.commit()
        
        return {
            "archived_count": archived_count,
            "message": f"Archived {archived_count} completed tasks",
            "status_code": 200
        }
    except Exception as e:
        logger.error(f"Error archiving tasks: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def get_task_history(task_id: str) -> Dict[str, Any]:
    """Get history/audit log for a task (simplified version)."""
    # Check if task exists
    existing_task = get_task(task_id)
    if 'error' in existing_task:
        return existing_task
    
    # In a real system, this would query an audit log table
    # For now, we'll return basic information
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get task with timestamps
        cursor.execute("SELECT created_at, updated_at FROM tasks WHERE id = ?", (task_id,))
        task = cursor.fetchone()
        
        # Get notifications sent
        cursor.execute("SELECT * FROM task_notifications WHERE task_id = ? AND sent = 1 ORDER BY scheduled_time", (task_id,))
        notifications = cursor.fetchall()
        
        history = {
            "task_id": task_id,
            "created_at": task['created_at'],
            "last_updated": task['updated_at'],
            "notifications_sent": [
                {
                    "type": n['notification_type'],
                    "scheduled_time": n['scheduled_time'],
                    "sent_at": n['scheduled_time']  # Simplified
                }
                for n in notifications
            ]
        }
        
        return {"history": history, "status_code": 200}
    except Exception as e:
        logger.error(f"Error getting task history: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def assign_task(task_id: str, assignees: List[str]) -> Dict[str, Any]:
    """Assign a task to one or more users."""
    # Check if task exists
    existing_task = get_task(task_id)
    if 'error' in existing_task:
        return existing_task
    
    if not isinstance(assignees, list):
        return {"error": "Assignees must be a list", "status_code": 400}
    
    for assignee in assignees:
        if not isinstance(assignee, str):
            return {"error": "All assignees must be strings", "status_code": 400}
    
    return update_task(task_id, {"assignees": assignees})


def add_tags(task_id: str, tags: List[str]) -> Dict[str, Any]:
    """Add tags to a task."""
    # Check if task exists
    existing_task = get_task(task_id)
    if 'error' in existing_task:
        return existing_task
    
    if not isinstance(tags, list):
        return {"error": "Tags must be a list", "status_code": 400}
    
    for tag in tags:
        if not isinstance(tag, str):
            return {"error": "All tags must be strings", "status_code": 400}
    
    # Merge with existing tags
    existing_tags = existing_task.get('tags', [])
    merged_tags = list(set(existing_tags + tags))
    
    return update_task(task_id, {"tags": merged_tags})


def remove_tags(task_id: str, tags: List[str]) -> Dict[str, Any]:
    """Remove tags from a task."""
    # Check if task exists
    existing_task = get_task(task_id)
    if 'error' in existing_task:
        return existing_task
    
    if not isinstance(tags, list):
        return {"error": "Tags must be a list", "status_code": 400}
    
    # Remove tags
    existing_tags = existing_task.get('tags', [])
    updated_tags = [tag for tag in existing_tags if tag not in tags]
    
    return update_task(task_id, {"tags": updated_tags})


def change_task_status(task_id: str, new_status: str) -> Dict[str, Any]:
    """Change the status of a task."""
    valid_statuses = ['pending', 'in_progress', 'completed', 'cancelled']
    if new_status not in valid_statuses:
        return {"error": f"Status must be one of: {', '.join(valid_statuses)}", "status_code": 400}
    
    return update_task(task_id, {"status": new_status})


def change_task_priority(task_id: str, new_priority: str) -> Dict[str, Any]:
    """Change the priority of a task."""
    valid_priorities = ['low', 'medium', 'high', 'urgent']
    if new_priority not in valid_priorities:
        return {"error": f"Priority must be one of: {', '.join(valid_priorities)}", "status_code": 400}
    
    return update_task(task_id, {"priority": new_priority})


def get_tasks_by_assignee(assignee: str) -> Dict[str, Any]:
    """Get all tasks assigned to a specific user."""
    if not assignee or not isinstance(assignee, str):
        return {"error": "Assignee must be a non-empty string", "status_code": 400}
    
    return list_tasks({"assignee": assignee})


def get_tasks_by_tag(tag: str) -> Dict[str, Any]:
    """Get all tasks with a specific tag."""
    if not tag or not isinstance(tag, str):
        return {"error": "Tag must be a non-empty string", "status_code": 400}
    
    return list_tasks({"tag": tag})


def get_overdue_tasks() -> Dict[str, Any]:
    """Get all overdue tasks."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        now = datetime.utcnow().date().isoformat()
        cursor.execute("""
            SELECT * FROM tasks 
            WHERE due_date < ? AND status != 'completed' AND status != 'cancelled'
            ORDER BY due_date ASC
        """, (now,))
        rows = cursor.fetchall()
        
        tasks = []
        for row in rows:
            task = {
                "task_id": row['id'],
                "title": row['title'],
                "description": row['description'] or '',
                "due_date": row['due_date'],
                "status": row['status'],
                "priority": row['priority'],
                "created_at": row['created_at'],
                "updated_at": row['updated_at'],
                "assignees": json.loads(row['assignees'] or '[]'),
                "tags": json.loads(row['tags'] or '[]')
            }
            tasks.append(task)
        
        return {"tasks": tasks, "count": len(tasks), "status_code": 200}
    except Exception as e:
        logger.error(f"Error getting overdue tasks: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def get_upcoming_tasks(days_ahead: int = 7) -> Dict[str, Any]:
    """Get tasks due within the next N days."""
    if not isinstance(days_ahead, int) or days_ahead < 1:
        return {"error": "days_ahead must be a positive integer", "status_code": 400}
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        today = datetime.utcnow().date()
        future_date = (today + timedelta(days=days_ahead)).isoformat()
        today_str = today.isoformat()
        
        cursor.execute("""
            SELECT * FROM tasks 
            WHERE due_date >= ? AND due_date <= ? AND status != 'completed' AND status != 'cancelled'
            ORDER BY due_date ASC
        """, (today_str, future_date))
        rows = cursor.fetchall()
        
        tasks = []
        for row in rows:
            task = {
                "task_id": row['id'],
                "title": row['title'],
                "description": row['description'] or '',
                "due_date": row['due_date'],
                "status": row['status'],
                "priority": row['priority'],
                "created_at": row['created_at'],
                "updated_at": row['updated_at'],
                "assignees": json.loads(row['assignees'] or '[]'),
                "tags": json.loads(row['tags'] or '[]')
            }
            tasks.append(task)
        
        return {"tasks": tasks, "count": len(tasks), "days_ahead": days_ahead, "status_code": 200}
    except Exception as e:
        logger.error(f"Error getting upcoming tasks: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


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


def calculate_task_hash(task_data: Dict[str, Any]) -> str:
    """Calculate a hash for task data (useful for deduplication)."""
    # Create a stable representation
    stable_data = {
        "title": task_data.get('title', ''),
        "description": task_data.get('description', ''),
        "due_date": task_data.get('due_date'),
        "priority": task_data.get('priority', 'medium'),
        "assignees": sorted(task_data.get('assignees', [])),
        "tags": sorted(task_data.get('tags', []))
    }
    
    data_str = json.dumps(stable_data, sort_keys=True)
    return hashlib.md5(data_str.encode()).hexdigest()


def find_duplicate_tasks(task_data: Dict[str, Any]) -> Dict[str, Any]:
    """Find tasks that are similar/duplicate to the given task data."""
    task_hash = calculate_task_hash(task_data)
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get all tasks and check for similarity
        cursor.execute("SELECT * FROM tasks")
        all_tasks = cursor.fetchall()
        
        duplicates = []
        for row in all_tasks:
            existing_task = {
                "title": row['title'],
                "description": row['description'] or '',
                "due_date": row['due_date'],
                "priority": row['priority'],
                "assignees": json.loads(row['assignees'] or '[]'),
                "tags": json.loads(row['tags'] or '[]')
            }
            
            existing_hash = calculate_task_hash(existing_task)
            if existing_hash == task_hash:
                duplicates.append({
                    "task_id": row['id'],
                    "title": row['title'],
                    "created_at": row['created_at']
                })
        
        return {"duplicates": duplicates, "count": len(duplicates), "status_code": 200}
    except Exception as e:
        logger.error(f"Error finding duplicates: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def merge_tasks(source_task_id: str, target_task_id: str) -> Dict[str, Any]:
    """Merge two tasks, combining their data."""
    # Get both tasks
    source_task = get_task(source_task_id)
    if 'error' in source_task:
        return source_task
    
    target_task = get_task(target_task_id)
    if 'error' in target_task:
        return target_task
    
    # Merge data (target takes precedence for conflicts)
    merged_data = {
        "title": target_task.get('title') or source_task.get('title'),
        "description": target_task.get('description') or source_task.get('description'),
        "due_date": target_task.get('due_date') or source_task.get('due_date'),
        "priority": target_task.get('priority') or source_task.get('priority'),
        "assignees": list(set((target_task.get('assignees', []) + source_task.get('assignees', [])))),
        "tags": list(set((target_task.get('tags', []) + source_task.get('tags', []))))
    }
    
    # Update target task
    result = update_task(target_task_id, merged_data)
    if 'error' in result:
        return result
    
    # Copy attachments from source to target
    source_attachments = get_task_attachments(source_task_id)
    if 'attachments' in source_attachments:
        for attachment in source_attachments['attachments']:
            add_attachment(target_task_id, attachment['filename'], attachment['file_size'])
    
    # Delete source task
    delete_result = delete_task(source_task_id)
    if 'error' in delete_result:
        logger.warning(f"Could not delete source task after merge: {delete_result['error']}")
    
    return {
        "merged_task": result,
        "source_task_id": source_task_id,
        "target_task_id": target_task_id,
        "message": "Tasks merged successfully",
        "status_code": 200
    }


def export_tasks(format: str = 'json', filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Export tasks in the specified format."""
    if format not in ['json', 'csv']:
        return {"error": "Format must be 'json' or 'csv'", "status_code": 400}
    
    result = list_tasks(filters)
    if 'error' in result:
        return result
    
    tasks = result['tasks']
    
    if format == 'json':
        return {
            "format": "json",
            "tasks": tasks,
            "count": len(tasks),
            "exported_at": datetime.utcnow().isoformat(),
            "status_code": 200
        }
    else:  # csv
        # Convert to CSV format (simplified)
        csv_lines = ["task_id,title,status,priority,due_date,created_at"]
        for task in tasks:
            csv_lines.append(f"{task['task_id']},{task['title']},{task['status']},{task['priority']},{task.get('due_date', '')},{task['created_at']}")
        
        return {
            "format": "csv",
            "data": "\n".join(csv_lines),
            "count": len(tasks),
            "exported_at": datetime.utcnow().isoformat(),
            "status_code": 200
        }


def handle_add_attachment(task_id: str, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks/{task_id}/attachments request."""
    filename = request_data.get('filename')
    file_size = request_data.get('file_size', 0)
    
    if not filename:
        return {"error": "Filename is required", "status_code": 400}, 400
    
    result = add_attachment(task_id, filename, file_size)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_attachments(task_id: str) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/{task_id}/attachments request."""
    result = get_task_attachments(task_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_delete_attachment(task_id: str, attachment_id: str) -> Tuple[Dict[str, Any], int]:
    """Handle DELETE /tasks/{task_id}/attachments/{attachment_id} request."""
    result = delete_attachment(task_id, attachment_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_search_tasks(query: str, query_params: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/search?q=... request."""
    result = search_tasks(query, query_params)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_bulk_create_tasks(request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks/bulk request."""
    tasks_data = request_data.get('tasks', [])
    result = bulk_create_tasks(tasks_data)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_bulk_update_tasks(request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle PUT /tasks/bulk request."""
    updates = request_data.get('updates', [])
    result = bulk_update_tasks(updates)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_statistics(query_params: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/statistics request."""
    result = get_task_statistics(query_params)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_archive_completed_tasks(request_data: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks/archive request."""
    older_than_days = request_data.get('older_than_days', 30) if request_data else 30
    result = archive_completed_tasks(older_than_days)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_task_history(task_id: str) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/{task_id}/history request."""
    result = get_task_history(task_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_assign_task(task_id: str, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks/{task_id}/assign request."""
    assignees = request_data.get('assignees', [])
    result = assign_task(task_id, assignees)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_add_tags(task_id: str, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks/{task_id}/tags request."""
    tags = request_data.get('tags', [])
    result = add_tags(task_id, tags)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_remove_tags(task_id: str, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle DELETE /tasks/{task_id}/tags request."""
    tags = request_data.get('tags', [])
    result = remove_tags(task_id, tags)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_change_status(task_id: str, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle PATCH /tasks/{task_id}/status request."""
    new_status = request_data.get('status')
    result = change_task_status(task_id, new_status)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_change_priority(task_id: str, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle PATCH /tasks/{task_id}/priority request."""
    new_priority = request_data.get('priority')
    result = change_task_priority(task_id, new_priority)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_tasks_by_assignee(assignee: str) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/by-assignee/{assignee} request."""
    result = get_tasks_by_assignee(assignee)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_tasks_by_tag(tag: str) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/by-tag/{tag} request."""
    result = get_tasks_by_tag(tag)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_overdue_tasks() -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/overdue request."""
    result = get_overdue_tasks()
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_upcoming_tasks(query_params: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/upcoming request."""
    days_ahead = query_params.get('days_ahead', 7) if query_params else 7
    result = get_upcoming_tasks(days_ahead)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_find_duplicates(request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks/find-duplicates request."""
    result = find_duplicate_tasks(request_data)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_merge_tasks(request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks/merge request."""
    source_task_id = request_data.get('source_task_id')
    target_task_id = request_data.get('target_task_id')
    
    if not source_task_id or not target_task_id:
        return {"error": "Both source_task_id and target_task_id are required", "status_code": 400}, 400
    
    result = merge_tasks(source_task_id, target_task_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_export_tasks(format: str, query_params: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/export?format=... request."""
    result = export_tasks(format, query_params)
    status_code = result.pop('status_code', 500)
    return result, status_code


def reset_database():
    """Reset the database (for testing purposes)."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM task_attachments")
        cursor.execute("DELETE FROM task_notifications")
        cursor.execute("DELETE FROM tasks")
        conn.commit()
        
        # Clear scheduler and notifications
        with _scheduler_lock:
            _scheduler_queue.clear()
            _scheduled_jobs.clear()
        
        clear_notifications()
        
        logger.info("Database reset")
        return {"message": "Database reset successfully", "status_code": 200}
    except Exception as e:
        logger.error(f"Error resetting database: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def get_database_stats() -> Dict[str, Any]:
    """Get statistics about the database."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Task counts
        cursor.execute("SELECT COUNT(*) as count FROM tasks")
        task_count = cursor.fetchone()['count']
        
        # Attachment counts
        cursor.execute("SELECT COUNT(*) as count FROM task_attachments")
        attachment_count = cursor.fetchone()['count']
        
        # Notification counts
        cursor.execute("SELECT COUNT(*) as count FROM task_notifications")
        notification_count = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(*) as count FROM task_notifications WHERE sent = 1")
        sent_notification_count = cursor.fetchone()['count']
        
        # Scheduler stats
        with _scheduler_lock:
            queue_size = len(_scheduler_queue)
            scheduled_jobs_count = len(_scheduled_jobs)
        
        return {
            "tasks": task_count,
            "attachments": attachment_count,
            "notifications": notification_count,
            "notifications_sent": sent_notification_count,
            "scheduler_queue_size": queue_size,
            "scheduled_jobs": scheduled_jobs_count,
            "status_code": 200
        }
    except Exception as e:
        logger.error(f"Error getting database stats: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def validate_task_id(task_id: str) -> Tuple[bool, Optional[str]]:
    """Validate a task ID format."""
    if not task_id or not isinstance(task_id, str):
        return False, "Task ID must be a non-empty string"
    
    # Check if it's a valid UUID format (simplified check)
    if len(task_id) != 36:
        return False, "Task ID must be a valid UUID format"
    
    return True, None


def check_task_exists(task_id: str) -> bool:
    """Check if a task exists."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM tasks WHERE id = ?", (task_id,))
        count = cursor.fetchone()['count']
        return count > 0
    except Exception:
        return False


def get_task_summary(task_id: str) -> Dict[str, Any]:
    """Get a summary of a task (lightweight version)."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, title, status, priority, due_date, attachment_count 
            FROM tasks WHERE id = ?
        """, (task_id,))
        row = cursor.fetchone()
        
        if not row:
            return {"error": "Task not found", "status_code": 404}
        
        return {
            "task_id": row['id'],
            "title": row['title'],
            "status": row['status'],
            "priority": row['priority'],
            "due_date": row['due_date'],
            "attachment_count": row['attachment_count'],
            "status_code": 200
        }
    except Exception as e:
        logger.error(f"Error getting task summary: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def batch_get_tasks(task_ids: List[str]) -> Dict[str, Any]:
    """Get multiple tasks by their IDs."""
    if not isinstance(task_ids, list):
        return {"error": "Task IDs must be a list", "status_code": 400}
    
    if len(task_ids) == 0:
        return {"error": "At least one task ID is required", "status_code": 400}
    
    if len(task_ids) > 100:
        return {"error": "Maximum 100 task IDs can be requested at once", "status_code": 400}
    
    tasks = []
    errors = []
    
    for task_id in task_ids:
        result = get_task(task_id)
        if 'error' in result:
            errors.append({"task_id": task_id, "error": result['error']})
        else:
            tasks.append(result)
    
    return {
        "tasks": tasks,
        "errors": errors,
        "success_count": len(tasks),
        "error_count": len(errors),
        "status_code": 200
    }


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


def get_tasks_by_date_range(start_date: str, end_date: str, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Get tasks within a date range (by due_date or created_at)."""
    is_valid, error_msg = validate_date_range(start_date, end_date)
    if not is_valid:
        return {"error": error_msg, "status_code": 400}
    
    date_field = filters.get('date_field', 'due_date') if filters else 'due_date'
    if date_field not in ['due_date', 'created_at', 'updated_at']:
        return {"error": "date_field must be one of: due_date, created_at, updated_at", "status_code": 400}
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        query = f"SELECT * FROM tasks WHERE {date_field} >= ? AND {date_field} <= ?"
        params = [start_date, end_date]
        
        if filters:
            if 'status' in filters:
                query += " AND status = ?"
                params.append(filters['status'])
            
            if 'priority' in filters:
                query += " AND priority = ?"
                params.append(filters['priority'])
        
        query += f" ORDER BY {date_field} ASC"
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        tasks = []
        for row in rows:
            task = {
                "task_id": row['id'],
                "title": row['title'],
                "description": row['description'] or '',
                "due_date": row['due_date'],
                "status": row['status'],
                "priority": row['priority'],
                "created_at": row['created_at'],
                "updated_at": row['updated_at'],
                "assignees": json.loads(row['assignees'] or '[]'),
                "tags": json.loads(row['tags'] or '[]')
            }
            tasks.append(task)
        
        return {"tasks": tasks, "count": len(tasks), "start_date": start_date, "end_date": end_date, "status_code": 200}
    except Exception as e:
        logger.error(f"Error getting tasks by date range: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def reindex_task(task_id: str) -> Dict[str, Any]:
    """Reindex a task (update computed fields, etc.)."""
    task = get_task(task_id)
    if 'error' in task:
        return task
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Recalculate attachment count
        cursor.execute("SELECT COUNT(*) as count FROM task_attachments WHERE task_id = ?", (task_id,))
        attachment_count = cursor.fetchone()['count']
        
        # Update task
        cursor.execute("UPDATE tasks SET attachment_count = ? WHERE id = ?", (attachment_count, task_id))
        conn.commit()
        
        return {"message": "Task reindexed successfully", "task_id": task_id, "status_code": 200}
    except Exception as e:
        logger.error(f"Error reindexing task: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def reindex_all_tasks() -> Dict[str, Any]:
    """Reindex all tasks."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get all task IDs
        cursor.execute("SELECT id FROM tasks")
        task_ids = [row['id'] for row in cursor.fetchall()]
        
        reindexed_count = 0
        errors = []
        
        for task_id in task_ids:
            result = reindex_task(task_id)
            if 'error' in result:
                errors.append({"task_id": task_id, "error": result['error']})
            else:
                reindexed_count += 1
        
        return {
            "reindexed_count": reindexed_count,
            "error_count": len(errors),
            "errors": errors,
            "status_code": 200
        }
    except Exception as e:
        logger.error(f"Error reindexing all tasks: {e}")
        return {"error": f"Internal server error: {str(e)}", "status_code": 500}


def get_task_dependencies(task_id: str) -> Dict[str, Any]:
    """Get task dependencies (simplified - using metadata)."""
    task = get_task(task_id)
    if 'error' in task:
        return task
    
    metadata = task.get('metadata', {})
    dependencies = metadata.get('dependencies', [])
    
    # Validate dependencies exist
    valid_dependencies = []
    invalid_dependencies = []
    
    for dep_id in dependencies:
        if check_task_exists(dep_id):
            valid_dependencies.append(dep_id)
        else:
            invalid_dependencies.append(dep_id)
    
    return {
        "task_id": task_id,
        "dependencies": valid_dependencies,
        "invalid_dependencies": invalid_dependencies,
        "status_code": 200
    }


def add_task_dependency(task_id: str, dependency_id: str) -> Dict[str, Any]:
    """Add a dependency to a task."""
    # Check both tasks exist
    task = get_task(task_id)
    if 'error' in task:
        return task
    
    dep_task = get_task(dependency_id)
    if 'error' in dep_task:
        return {"error": f"Dependency task not found: {dependency_id}", "status_code": 404}
    
    # Prevent circular dependencies (simplified check)
    dep_deps = get_task_dependencies(dependency_id)
    if task_id in dep_deps.get('dependencies', []):
        return {"error": "Circular dependency detected", "status_code": 400}
    
    # Add dependency to metadata
    metadata = task.get('metadata', {})
    dependencies = metadata.get('dependencies', [])
    
    if dependency_id not in dependencies:
        dependencies.append(dependency_id)
        metadata['dependencies'] = dependencies
        return update_task(task_id, {"metadata": metadata})
    
    return {"message": "Dependency already exists", "status_code": 200}


def remove_task_dependency(task_id: str, dependency_id: str) -> Dict[str, Any]:
    """Remove a dependency from a task."""
    task = get_task(task_id)
    if 'error' in task:
        return task
    
    metadata = task.get('metadata', {})
    dependencies = metadata.get('dependencies', [])
    
    if dependency_id in dependencies:
        dependencies.remove(dependency_id)
        metadata['dependencies'] = dependencies
        return update_task(task_id, {"metadata": metadata})
    
    return {"message": "Dependency not found", "status_code": 404}


def get_task_timeline(task_id: str) -> Dict[str, Any]:
    """Get a timeline of events for a task."""
    task = get_task(task_id)
    if 'error' in task:
        return task
    
    timeline = []
    
    # Task creation
    timeline.append({
        "event": "created",
        "timestamp": task['created_at'],
        "data": {"status": task['status'], "priority": task['priority']}
    })
    
    # Last update
    if task['updated_at'] != task['created_at']:
        timeline.append({
            "event": "updated",
            "timestamp": task['updated_at'],
            "data": {}
        })
    
    # Notifications
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT notification_type, scheduled_time, sent, created_at 
            FROM task_notifications 
            WHERE task_id = ? 
            ORDER BY scheduled_time
        """, (task_id,))
        notifications = cursor.fetchall()
        
        for notif in notifications:
            timeline.append({
                "event": f"notification_{notif['notification_type']}",
                "timestamp": notif['scheduled_time'],
                "data": {"sent": bool(notif['sent'])}
            })
    except Exception as e:
        logger.error(f"Error getting timeline notifications: {e}")
    
    # Sort by timestamp
    timeline.sort(key=lambda x: x['timestamp'])
    
    return {
        "task_id": task_id,
        "timeline": timeline,
        "event_count": len(timeline),
        "status_code": 200
    }


def handle_reset_database() -> Tuple[Dict[str, Any], int]:
    """Handle POST /admin/reset request."""
    result = reset_database()
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_database_stats() -> Tuple[Dict[str, Any], int]:
    """Handle GET /admin/stats request."""
    result = get_database_stats()
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_task_summary(task_id: str) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/{task_id}/summary request."""
    result = get_task_summary(task_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_batch_get_tasks(request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks/batch request."""
    task_ids = request_data.get('task_ids', [])
    result = batch_get_tasks(task_ids)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_tasks_by_date_range(query_params: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/by-date-range request."""
    start_date = query_params.get('start_date')
    end_date = query_params.get('end_date')
    
    if not start_date or not end_date:
        return {"error": "Both start_date and end_date are required", "status_code": 400}, 400
    
    filters = {k: v for k, v in query_params.items() if k not in ['start_date', 'end_date']}
    result = get_tasks_by_date_range(start_date, end_date, filters)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_reindex_task(task_id: str) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks/{task_id}/reindex request."""
    result = reindex_task(task_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_reindex_all_tasks() -> Tuple[Dict[str, Any], int]:
    """Handle POST /admin/reindex-all request."""
    result = reindex_all_tasks()
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_task_dependencies(task_id: str) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/{task_id}/dependencies request."""
    result = get_task_dependencies(task_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_add_task_dependency(task_id: str, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """Handle POST /tasks/{task_id}/dependencies request."""
    dependency_id = request_data.get('dependency_id')
    if not dependency_id:
        return {"error": "dependency_id is required", "status_code": 400}, 400
    
    result = add_task_dependency(task_id, dependency_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_remove_task_dependency(task_id: str, dependency_id: str) -> Tuple[Dict[str, Any], int]:
    """Handle DELETE /tasks/{task_id}/dependencies/{dependency_id} request."""
    result = remove_task_dependency(task_id, dependency_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


def handle_get_task_timeline(task_id: str) -> Tuple[Dict[str, Any], int]:
    """Handle GET /tasks/{task_id}/timeline request."""
    result = get_task_timeline(task_id)
    status_code = result.pop('status_code', 500)
    return result, status_code


# Initialize database on import
init_database()

