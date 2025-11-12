"""
Project B - Repository Layer

Handles all database access and persistence operations.
"""

import json
import sqlite3
import threading
from typing import Optional, List, Dict, Any, Tuple

from ..utils import generate_id, get_current_timestamp, TaskDict


class DatabaseConnection:
    """Manages SQLite database connections."""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        self.db_path = ':memory:'
        self.conn = None
        self._init_db()
    
    def _init_db(self):
        """Initialize database schema."""
        if self.conn is None:
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        
        cursor = self.conn.cursor()
        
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
        
        self.conn.commit()
    
    def get_connection(self):
        """Get database connection."""
        if self.conn is None:
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        return self.conn
    
    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            self.conn = None


class TaskRepository:
    """Repository for task persistence."""
    
    def __init__(self):
        self.db = DatabaseConnection()
    
    def create_task(self, task_id: str, title: str, description: str,
                   due_date: Optional[str], assignees: List[str],
                   created_at: str, created_by: str, priority: str,
                   metadata: Dict[str, Any], attachments: List[str]) -> TaskDict:
        """Create a new task in the database."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO tasks 
            (id, title, description, status, due_date, assignees, created_at, 
             updated_at, created_by, priority, metadata, attachments)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            task_id, title, description, 'pending', due_date,
            json.dumps(assignees), created_at, created_at, created_by, priority,
            json.dumps(metadata), json.dumps(attachments)
        ))
        conn.commit()
        
        return {
            'id': task_id,
            'title': title,
            'description': description,
            'status': 'pending',
            'due_date': due_date,
            'assignees': assignees,
            'created_at': created_at,
            'updated_at': created_at,
            'created_by': created_by,
            'priority': priority,
            'metadata': metadata,
            'attachments': attachments
        }
    
    def get_task(self, task_id: str) -> Optional[TaskDict]:
        """Retrieve a task by ID."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM tasks WHERE id = ?', (task_id,))
        row = cursor.fetchone()
        
        if not row:
            return None
        
        return self._row_to_task(row)
    
    def list_tasks(self, status: Optional[str] = None) -> List[TaskDict]:
        """List all tasks, optionally filtered by status."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        if status:
            cursor.execute('SELECT * FROM tasks WHERE status = ?', (status,))
        else:
            cursor.execute('SELECT * FROM tasks')
        
        rows = cursor.fetchall()
        return [self._row_to_task(row) for row in rows]
    
    def update_task(self, task_id: str, updates: Dict[str, Any]) -> Optional[TaskDict]:
        """Update task fields."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        # Check exists
        cursor.execute('SELECT * FROM tasks WHERE id = ?', (task_id,))
        if not cursor.fetchone():
            return None
        
        # Build update
        updates['updated_at'] = get_current_timestamp()
        
        # Convert lists/dicts to JSON for DB
        db_updates = {}
        for key, value in updates.items():
            if key in ['assignees', 'metadata', 'attachments']:
                db_updates[key] = json.dumps(value)
            else:
                db_updates[key] = value
        
        set_clause = ', '.join([f'{k} = ?' for k in db_updates.keys()])
        values = list(db_updates.values()) + [task_id]
        
        cursor.execute(f'UPDATE tasks SET {set_clause} WHERE id = ?', values)
        conn.commit()
        
        return self.get_task(task_id)
    
    def delete_task(self, task_id: str) -> bool:
        """Delete a task."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM tasks WHERE id = ?', (task_id,))
        if not cursor.fetchone():
            return False
        
        cursor.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
        conn.commit()
        
        return True
    
    def _row_to_task(self, row: Tuple) -> TaskDict:
        """Convert database row to TaskDict."""
        columns = ['id', 'title', 'description', 'status', 'due_date', 'assignees',
                  'created_at', 'updated_at', 'created_by', 'priority', 'metadata', 'attachments']
        task = dict(zip(columns, row))
        task['assignees'] = json.loads(task['assignees'])
        task['metadata'] = json.loads(task['metadata'])
        task['attachments'] = json.loads(task['attachments'])
        return task


class NotificationRepository:
    """Repository for notification persistence."""
    
    def __init__(self):
        self.db = DatabaseConnection()
    
    def create_notification(self, notif_id: str, task_id: str, notif_type: str,
                           recipient: str, scheduled_time: str, created_at: str) -> Dict[str, Any]:
        """Create a notification record."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO notifications 
            (id, task_id, type, recipient, scheduled_time, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (notif_id, task_id, notif_type, recipient, scheduled_time, 'pending', created_at))
        conn.commit()
        
        return {
            'id': notif_id,
            'task_id': task_id,
            'type': notif_type,
            'recipient': recipient,
            'scheduled_time': scheduled_time,
            'status': 'pending',
            'created_at': created_at
        }
    
    def get_notifications(self, task_id: str) -> List[Dict[str, Any]]:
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
        
        return notifications
    
    def delete_notifications_for_task(self, task_id: str):
        """Delete all notifications for a task."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM notifications WHERE task_id = ?', (task_id,))
        conn.commit()


class JobRepository:
    """Repository for scheduled job persistence."""
    
    def __init__(self):
        self.db = DatabaseConnection()
    
    def create_job(self, job_id: str, task_id: str, job_type: str,
                  scheduled_time: str, created_at: str) -> Dict[str, Any]:
        """Create a scheduled job record."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO scheduled_jobs 
            (id, task_id, job_type, scheduled_time, status, retry_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (job_id, task_id, job_type, scheduled_time, 'pending', 0, created_at))
        conn.commit()
        
        return {
            'id': job_id,
            'task_id': task_id,
            'job_type': job_type,
            'scheduled_time': scheduled_time,
            'status': 'pending',
            'retry_count': 0,
            'created_at': created_at
        }
    
    def get_jobs(self, task_id: str) -> List[Dict[str, Any]]:
        """Get all scheduled jobs for a task."""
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
        
        return jobs
    
    def update_job_status(self, job_id: str, status: str):
        """Update a job's status."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        cursor.execute('UPDATE scheduled_jobs SET status = ? WHERE id = ?', 
                      (status, job_id))
        conn.commit()
    
    def delete_jobs_for_task(self, task_id: str):
        """Delete all jobs for a task."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM scheduled_jobs WHERE task_id = ?', (task_id,))
        conn.commit()


class AuditRepository:
    """Repository for audit log persistence."""
    
    def __init__(self):
        self.db = DatabaseConnection()
    
    def create_entry(self, entry_id: str, action: str, task_id: str,
                    user_id: str, timestamp: str, details: Dict[str, Any]):
        """Create an audit log entry."""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO audit_log (id, action, task_id, user_id, timestamp, details)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (entry_id, action, task_id, user_id, timestamp, json.dumps(details)))
        conn.commit()
    
    def get_entries(self, task_id: str) -> List[Dict[str, Any]]:
        """Get all audit entries for a task."""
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
        
        return entries
