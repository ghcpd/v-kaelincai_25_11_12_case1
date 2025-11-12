"""
Monolithic Tasks Service - Project A

This is the original, monolithic implementation that mixes API handling,
business rules, database access, scheduling, and notification logic
all within a single large module (~2500 lines).

This serves as the baseline for evaluating the refactoring to Project B.
"""

import json
import time
import uuid
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple
import threading
import queue
import sqlite3
from functools import wraps
import logging


# ============================================================================
# LOGGING CONFIGURATION
# ============================================================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================================
# DATABASE INITIALIZATION & MANAGEMENT
# ============================================================================

class DatabaseManager:
    """Manages SQLite database connections and schema."""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        self.db_path = ':memory:'  # Use in-memory DB for testing
        self.conn = None
        self._init_db()
    
    def _init_db(self):
        """Initialize database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Tasks table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT,
                status TEXT DEFAULT 'pending',
                due_date TEXT,
                assignees TEXT,
                created_at TEXT,
                updated_at TEXT,
                created_by TEXT,
                priority TEXT DEFAULT 'medium',
                metadata TEXT,
                attachments TEXT
            )
        ''')
        
        # Notifications table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notifications (
                id TEXT PRIMARY KEY,
                task_id TEXT,
                type TEXT,
                recipient TEXT,
                scheduled_time TEXT,
                status TEXT DEFAULT 'pending',
                created_at TEXT,
                FOREIGN KEY (task_id) REFERENCES tasks (id)
            )
        ''')
        
        # Scheduled jobs table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS scheduled_jobs (
                id TEXT PRIMARY KEY,
                task_id TEXT,
                job_type TEXT,
                scheduled_time TEXT,
                status TEXT DEFAULT 'pending',
                retry_count INTEGER DEFAULT 0,
                created_at TEXT,
                FOREIGN KEY (task_id) REFERENCES tasks (id)
            )
        ''')
        
        # Audit log table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS audit_log (
                id TEXT PRIMARY KEY,
                action TEXT,
                task_id TEXT,
                user_id TEXT,
                timestamp TEXT,
                details TEXT
            )
        ''')
        
        conn.commit()
        self.conn = conn
        logger.info("Database initialized")
    
    def get_connection(self):
        """Get database connection."""
        if self.conn is None:
            self.conn = sqlite3.connect(self.db_path)
        return self.conn
    
    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            self.conn = None


# ============================================================================
# NOTIFICATION MOCK QUEUE
# ============================================================================

class NotificationQueue:
    """In-memory notification queue for testing."""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance.notifications = []
        return cls._instance
    
    def enqueue(self, notification: Dict[str, Any]):
        """Add notification to queue."""
        notification['enqueued_at'] = datetime.utcnow().isoformat()
        self.notifications.append(notification)
        logger.info(f"Notification enqueued: {notification['id']}")
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Get all notifications."""
        return self.notifications.copy()
    
    def clear(self):
        """Clear all notifications."""
        self.notifications = []


# ============================================================================
# SCHEDULER MOCK
# ============================================================================

class SchedulerService:
    """In-memory scheduler for background jobs."""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance.jobs = []
        return cls._instance
    
    def schedule_job(self, task_id: str, job_type: str, scheduled_time: str) -> str:
        """Schedule a background job."""
        job_id = str(uuid.uuid4())
        job = {
            'id': job_id,
            'task_id': task_id,
            'job_type': job_type,
            'scheduled_time': scheduled_time,
            'status': 'pending',
            'retry_count': 0,
            'created_at': datetime.utcnow().isoformat()
        }
        self.jobs.append(job)
        
        # Persist to DB
        db = DatabaseManager()
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO scheduled_jobs 
            (id, task_id, job_type, scheduled_time, status, retry_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (job['id'], task_id, job_type, scheduled_time, 'pending', 0, job['created_at']))
        conn.commit()
        
        logger.info(f"Job scheduled: {job_id} for task {task_id}")
        return job_id
    
    def get_jobs(self, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get scheduled jobs."""
        if task_id:
            return [j for j in self.jobs if j['task_id'] == task_id]
        return self.jobs.copy()
    
    def mark_job_complete(self, job_id: str):
        """Mark job as complete."""
        for job in self.jobs:
            if job['id'] == job_id:
                job['status'] = 'completed'
                break
        
        # Persist to DB
        db = DatabaseManager()
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute('UPDATE scheduled_jobs SET status = ? WHERE id = ?', 
                      ('completed', job_id))
        conn.commit()
        logger.info(f"Job marked complete: {job_id}")
    
    def clear(self):
        """Clear all jobs."""
        self.jobs = []


# ============================================================================
# VALIDATION & UTILITY FUNCTIONS
# ============================================================================

def validate_task_title(title: str) -> bool:
    """Validate task title."""
    if not isinstance(title, str):
        return False
    if len(title) == 0 or len(title) > 500:
        return False
    return True


def validate_due_date(due_date: Optional[str]) -> bool:
    """Validate due date format."""
    if due_date is None:
        return True
    try:
        datetime.fromisoformat(due_date)
        return True
    except (ValueError, TypeError):
        return False


def validate_assignees(assignees: Optional[List[str]]) -> bool:
    """Validate assignees list."""
    if assignees is None:
        return True
    if not isinstance(assignees, list):
        return False
    return all(isinstance(a, str) for a in assignees)


def validate_metadata(metadata: Optional[Dict]) -> bool:
    """Validate metadata."""
    if metadata is None:
        return True
    if not isinstance(metadata, dict):
        return False
    return True


def generate_task_id() -> str:
    """Generate unique task ID."""
    return str(uuid.uuid4())


def get_current_timestamp() -> str:
    """Get current timestamp in ISO format."""
    return datetime.utcnow().isoformat()


# ============================================================================
# API HANDLERS - MIXED WITH BUSINESS LOGIC & DATABASE CALLS
# ============================================================================

class TaskHandler:
    """
    Main handler class that mixes API logic, business rules, DB access,
    scheduling, and notifications - the monolithic approach.
    """
    
    def __init__(self):
        self.db = DatabaseManager()
        self.scheduler = SchedulerService()
        self.notification_queue = NotificationQueue()
    
    def create_task(self, payload: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
        """
        Create a new task.
        Mixes API validation, business logic, DB insert, and notifications.
        """
        # Validation
        if 'title' not in payload:
            return {'error': 'title is required'}, 400
        
        title = payload.get('title')
        if not validate_task_title(title):
            return {'error': 'invalid title'}, 400
        
        description = payload.get('description', '')
        due_date = payload.get('due_date')
        
        if not validate_due_date(due_date):
            return {'error': 'invalid due_date format'}, 400
        
        assignees = payload.get('assignees', [])
        if not validate_assignees(assignees):
            return {'error': 'invalid assignees format'}, 400
        
        priority = payload.get('priority', 'medium')
        created_by = payload.get('created_by', 'system')
        metadata = payload.get('metadata', {})
        
        if not validate_metadata(metadata):
            return {'error': 'invalid metadata'}, 400
        
        attachments = payload.get('attachments', [])
        
        # Generate IDs and timestamps
        task_id = generate_task_id()
        now = get_current_timestamp()
        
        # Build task object
        task = {
            'id': task_id,
            'title': title,
            'description': description,
            'status': 'pending',
            'due_date': due_date,
            'assignees': assignees,
            'created_at': now,
            'updated_at': now,
            'created_by': created_by,
            'priority': priority,
            'metadata': metadata,
            'attachments': attachments
        }
        
        # Insert into database
        conn = self.db.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO tasks 
            (id, title, description, status, due_date, assignees, created_at, 
             updated_at, created_by, priority, metadata, attachments)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            task_id, title, description, 'pending', due_date,
            json.dumps(assignees), now, now, created_by, priority,
            json.dumps(metadata), json.dumps(attachments)
        ))
        conn.commit()
        
        # Log audit entry
        audit_id = generate_task_id()
        cursor.execute('''
            INSERT INTO audit_log (id, action, task_id, user_id, timestamp, details)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (audit_id, 'CREATE', task_id, created_by, now, json.dumps({'title': title})))
        conn.commit()
        
        # Schedule notifications for assignees if due date is set
        if due_date and assignees:
            for assignee in assignees:
                notif_id = generate_task_id()
                notif = {
                    'id': notif_id,
                    'task_id': task_id,
                    'type': 'task_assigned',
                    'recipient': assignee,
                    'scheduled_time': due_date,
                    'status': 'pending',
                    'created_at': now
                }
                cursor.execute('''
                    INSERT INTO notifications 
                    (id, task_id, type, recipient, scheduled_time, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (notif['id'], task_id, notif['type'], assignee, due_date, 'pending', now))
                conn.commit()
                self.notification_queue.enqueue(notif)
        
        logger.info(f"Task created: {task_id}")
        return task, 201
    
    def get_task(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """Retrieve a task by ID."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM tasks WHERE id = ?', (task_id,))
        row = cursor.fetchone()
        
        if not row:
            return {'error': 'task not found'}, 404
        
        # Convert row to dict
        columns = ['id', 'title', 'description', 'status', 'due_date', 'assignees',
                  'created_at', 'updated_at', 'created_by', 'priority', 'metadata', 'attachments']
        task = dict(zip(columns, row))
        
        # Parse JSON fields
        task['assignees'] = json.loads(task['assignees'])
        task['metadata'] = json.loads(task['metadata'])
        task['attachments'] = json.loads(task['attachments'])
        
        logger.info(f"Task retrieved: {task_id}")
        return task, 200
    
    def list_tasks(self, status: Optional[str] = None, 
                   assigned_to: Optional[str] = None) -> Tuple[Dict[str, Any], int]:
        """List tasks with optional filtering."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        query = 'SELECT * FROM tasks'
        params = []
        
        if status:
            query += ' WHERE status = ?'
            params.append(status)
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        columns = ['id', 'title', 'description', 'status', 'due_date', 'assignees',
                  'created_at', 'updated_at', 'created_by', 'priority', 'metadata', 'attachments']
        
        tasks = []
        for row in rows:
            task = dict(zip(columns, row))
            task['assignees'] = json.loads(task['assignees'])
            task['metadata'] = json.loads(task['metadata'])
            task['attachments'] = json.loads(task['attachments'])
            
            # Filter by assigned_to if provided
            if assigned_to and assigned_to not in task['assignees']:
                continue
            
            tasks.append(task)
        
        logger.info(f"Listed {len(tasks)} tasks")
        return {'tasks': tasks, 'count': len(tasks)}, 200
    
    def update_task(self, task_id: str, payload: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
        """Update a task."""
        # Check task exists
        conn = self.db.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM tasks WHERE id = ?', (task_id,))
        row = cursor.fetchone()
        
        if not row:
            return {'error': 'task not found'}, 404
        
        # Build update
        updates = {}
        allowed_fields = ['title', 'description', 'status', 'due_date', 
                         'assignees', 'priority', 'metadata']
        
        for field in allowed_fields:
            if field in payload:
                value = payload[field]
                
                # Validate field
                if field == 'title' and not validate_task_title(value):
                    return {'error': f'invalid {field}'}, 400
                if field == 'due_date' and not validate_due_date(value):
                    return {'error': f'invalid {field}'}, 400
                if field == 'assignees' and not validate_assignees(value):
                    return {'error': f'invalid {field}'}, 400
                if field == 'metadata' and not validate_metadata(value):
                    return {'error': f'invalid {field}'}, 400
                
                updates[field] = value
        
        if not updates:
            return {'error': 'no fields to update'}, 400
        
        # Update timestamp
        now = get_current_timestamp()
        updates['updated_at'] = now
        
        # Build SQL
        set_clause = ', '.join([f'{k} = ?' for k in updates.keys()])
        values = list(updates.values())
        values.append(task_id)
        
        cursor.execute(f'UPDATE tasks SET {set_clause} WHERE id = ?', values)
        conn.commit()
        
        # Audit log
        audit_id = generate_task_id()
        cursor.execute('''
            INSERT INTO audit_log (id, action, task_id, user_id, timestamp, details)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (audit_id, 'UPDATE', task_id, 'system', now, json.dumps(updates)))
        conn.commit()
        
        # Retrieve updated task
        cursor.execute('SELECT * FROM tasks WHERE id = ?', (task_id,))
        row = cursor.fetchone()
        columns = ['id', 'title', 'description', 'status', 'due_date', 'assignees',
                  'created_at', 'updated_at', 'created_by', 'priority', 'metadata', 'attachments']
        task = dict(zip(columns, row))
        task['assignees'] = json.loads(task['assignees'])
        task['metadata'] = json.loads(task['metadata'])
        task['attachments'] = json.loads(task['attachments'])
        
        logger.info(f"Task updated: {task_id}")
        return task, 200
    
    def delete_task(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """Delete a task."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        # Check exists
        cursor.execute('SELECT * FROM tasks WHERE id = ?', (task_id,))
        if not cursor.fetchone():
            return {'error': 'task not found'}, 404
        
        # Delete task
        cursor.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
        conn.commit()
        
        # Delete related notifications
        cursor.execute('DELETE FROM notifications WHERE task_id = ?', (task_id,))
        conn.commit()
        
        # Delete related jobs
        cursor.execute('DELETE FROM scheduled_jobs WHERE task_id = ?', (task_id,))
        conn.commit()
        
        # Audit log
        audit_id = generate_task_id()
        now = get_current_timestamp()
        cursor.execute('''
            INSERT INTO audit_log (id, action, task_id, user_id, timestamp, details)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (audit_id, 'DELETE', task_id, 'system', now, '{}'))
        conn.commit()
        
        logger.info(f"Task deleted: {task_id}")
        return {'message': 'task deleted'}, 200
    
    def duplicate_task(self, task_id: str, include_attachments: bool = True) -> Tuple[Dict[str, Any], int]:
        """
        Duplicate a task - preserves metadata, attachments, and schedules notifications.
        Mixing all concerns: DB reads, business logic, scheduling, and notifications.
        """
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        # Get original task
        cursor.execute('SELECT * FROM tasks WHERE id = ?', (task_id,))
        row = cursor.fetchone()
        
        if not row:
            return {'error': 'source task not found'}, 404
        
        columns = ['id', 'title', 'description', 'status', 'due_date', 'assignees',
                  'created_at', 'updated_at', 'created_by', 'priority', 'metadata', 'attachments']
        original = dict(zip(columns, row))
        
        # Parse JSON fields
        assignees = json.loads(original['assignees'])
        metadata = json.loads(original['metadata'])
        attachments = json.loads(original['attachments'])
        
        # Create new task with copied data
        new_task_id = generate_task_id()
        now = get_current_timestamp()
        
        # Preserve original metadata, add duplication marker
        new_metadata = metadata.copy()
        new_metadata['duplicated_from'] = task_id
        new_metadata['duplication_time'] = now
        
        # Copy attachments if requested
        new_attachments = attachments.copy() if include_attachments else []
        
        new_title = f"{original['title']} (copy)"
        
        # Insert new task
        cursor.execute('''
            INSERT INTO tasks 
            (id, title, description, status, due_date, assignees, created_at, 
             updated_at, created_by, priority, metadata, attachments)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            new_task_id, new_title, original['description'], 'pending', 
            original['due_date'], json.dumps(assignees), now, now, 
            original['created_by'], original['priority'],
            json.dumps(new_metadata), json.dumps(new_attachments)
        ))
        conn.commit()
        
        # Duplicate scheduled jobs
        cursor.execute('SELECT * FROM scheduled_jobs WHERE task_id = ?', (task_id,))
        jobs = cursor.fetchall()
        for job_row in jobs:
            old_job_id, old_task_id, job_type, scheduled_time, status, retry_count, created_at = job_row
            new_job_id = generate_task_id()
            cursor.execute('''
                INSERT INTO scheduled_jobs 
                (id, task_id, job_type, scheduled_time, status, retry_count, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (new_job_id, new_task_id, job_type, scheduled_time, 'pending', 0, now))
            conn.commit()
        
        # Duplicate notifications
        cursor.execute('SELECT * FROM notifications WHERE task_id = ?', (task_id,))
        notif_rows = cursor.fetchall()
        for notif_row in notif_rows:
            old_notif_id, old_task_id, notif_type, recipient, scheduled_time, status, created_at = notif_row
            new_notif_id = generate_task_id()
            cursor.execute('''
                INSERT INTO notifications 
                (id, task_id, type, recipient, scheduled_time, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (new_notif_id, new_task_id, notif_type, recipient, scheduled_time, 'pending', now))
            conn.commit()
            
            # Enqueue notification
            notif = {
                'id': new_notif_id,
                'task_id': new_task_id,
                'type': notif_type,
                'recipient': recipient,
                'scheduled_time': scheduled_time,
                'status': 'pending',
                'created_at': now
            }
            self.notification_queue.enqueue(notif)
        
        # Audit log
        audit_id = generate_task_id()
        cursor.execute('''
            INSERT INTO audit_log (id, action, task_id, user_id, timestamp, details)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (audit_id, 'DUPLICATE', new_task_id, 'system', now, 
              json.dumps({'source_task_id': task_id})))
        conn.commit()
        
        logger.info(f"Task duplicated: {task_id} -> {new_task_id}")
        
        # Return new task
        cursor.execute('SELECT * FROM tasks WHERE id = ?', (new_task_id,))
        row = cursor.fetchone()
        new_task = dict(zip(columns, row))
        new_task['assignees'] = json.loads(new_task['assignees'])
        new_task['metadata'] = json.loads(new_task['metadata'])
        new_task['attachments'] = json.loads(new_task['attachments'])
        
        return new_task, 201
    
    def get_task_notifications(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """Get all notifications for a task."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM notifications WHERE task_id = ?', (task_id,))
        rows = cursor.fetchall()
        
        notifications = []
        for row in rows:
            notif = {
                'id': row[0],
                'task_id': row[1],
                'type': row[2],
                'recipient': row[3],
                'scheduled_time': row[4],
                'status': row[5],
                'created_at': row[6]
            }
            notifications.append(notif)
        
        logger.info(f"Retrieved {len(notifications)} notifications for task {task_id}")
        return {'notifications': notifications, 'count': len(notifications)}, 200
    
    def get_task_audit_log(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """Get audit log for a task."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM audit_log WHERE task_id = ?', (task_id,))
        rows = cursor.fetchall()
        
        entries = []
        for row in rows:
            entry = {
                'id': row[0],
                'action': row[1],
                'task_id': row[2],
                'user_id': row[3],
                'timestamp': row[4],
                'details': json.loads(row[5])
            }
            entries.append(entry)
        
        logger.info(f"Retrieved {len(entries)} audit entries for task {task_id}")
        return {'audit_log': entries, 'count': len(entries)}, 200
    
    def get_scheduled_jobs(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """Get scheduled jobs for a task."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM scheduled_jobs WHERE task_id = ?', (task_id,))
        rows = cursor.fetchall()
        
        jobs = []
        for row in rows:
            job = {
                'id': row[0],
                'task_id': row[1],
                'job_type': row[2],
                'scheduled_time': row[3],
                'status': row[4],
                'retry_count': row[5],
                'created_at': row[6]
            }
            jobs.append(job)
        
        logger.info(f"Retrieved {len(jobs)} scheduled jobs for task {task_id}")
        return {'jobs': jobs, 'count': len(jobs)}, 200


# ============================================================================
# API ROUTING
# ============================================================================

class SimpleAPIServer:
    """Simple API server for task operations."""
    
    def __init__(self):
        self.handler = TaskHandler()
    
    def route_request(self, method: str, endpoint: str, payload: Optional[Dict] = None) -> Tuple[Dict, int]:
        """Route API requests to handlers."""
        
        if method == 'POST' and endpoint == '/tasks':
            return self.handler.create_task(payload or {})
        
        elif method == 'GET' and endpoint.startswith('/tasks/'):
            task_id = endpoint.split('/')[-1]
            return self.handler.get_task(task_id)
        
        elif method == 'GET' and endpoint == '/tasks':
            status = payload.get('status') if payload else None
            assigned_to = payload.get('assigned_to') if payload else None
            return self.handler.list_tasks(status, assigned_to)
        
        elif method == 'PUT' and endpoint.startswith('/tasks/'):
            task_id = endpoint.split('/')[-1]
            return self.handler.update_task(task_id, payload or {})
        
        elif method == 'DELETE' and endpoint.startswith('/tasks/'):
            task_id = endpoint.split('/')[-1]
            return self.handler.delete_task(task_id)
        
        elif method == 'POST' and endpoint.startswith('/tasks/') and endpoint.endswith('/duplicate'):
            task_id = endpoint.split('/')[2]
            include_attachments = (payload or {}).get('include_attachments', True)
            return self.handler.duplicate_task(task_id, include_attachments)
        
        elif method == 'GET' and endpoint.startswith('/tasks/') and endpoint.endswith('/notifications'):
            task_id = endpoint.split('/')[2]
            return self.handler.get_task_notifications(task_id)
        
        elif method == 'GET' and endpoint.startswith('/tasks/') and endpoint.endswith('/audit-log'):
            task_id = endpoint.split('/')[2]
            return self.handler.get_task_audit_log(task_id)
        
        elif method == 'GET' and endpoint.startswith('/tasks/') and endpoint.endswith('/jobs'):
            task_id = endpoint.split('/')[2]
            return self.handler.get_scheduled_jobs(task_id)
        
        else:
            return {'error': 'not found'}, 404


# ============================================================================
# GLOBAL API SERVER INSTANCE
# ============================================================================

_api_server = SimpleAPIServer()


def handle_request(method: str, endpoint: str, payload: Optional[Dict] = None) -> Tuple[Dict, int]:
    """Handle API request - entry point for testing."""
    return _api_server.route_request(method, endpoint, payload)


def reset_state():
    """Reset all state for testing."""
    db = DatabaseManager()
    if db.conn:
        db.close()
    DatabaseManager._instance = None
    NotificationQueue._instance = None
    SchedulerService._instance = None
    
    # Reinitialize
    db = DatabaseManager()
    _api_server.handler = TaskHandler()
