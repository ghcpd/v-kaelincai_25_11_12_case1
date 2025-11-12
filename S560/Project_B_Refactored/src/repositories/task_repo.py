import sqlite3
import json
import os
from typing import Any, Dict, List, Optional
from utils.types import TaskDTO, AttachmentDTO, ScheduledJobDTO, NotificationDTO
from datetime import datetime


def to_iso(dt: datetime) -> str:
    return dt.isoformat()


def now_iso() -> str:
    return to_iso(datetime.utcnow())

class TaskRepository:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def conn(self) -> sqlite3.Connection:
        if os.environ.get('SIMULATE_DB_FAILURE','0') == '1':
            raise sqlite3.OperationalError('Simulated DB failure')
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, due TEXT, assignees TEXT, notes TEXT, created_at TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS attachments (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER, name TEXT, content TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS scheduled_jobs (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER, notify_at TEXT, created_at TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER, message TEXT, sent_at TEXT)''')
        conn.commit()
        conn.close()

    def create_task(self, title: str, due: Optional[str], assignees: List[str], notes: Optional[str]) -> int:
        conn = self.conn()
        c = conn.cursor()
        assignee_json = json.dumps(assignees) if assignees else '[]'
        c.execute('INSERT INTO tasks (title, due, assignees, notes, created_at) VALUES (?,?,?,?,?)', (title, due, assignee_json, notes, now_iso()))
        conn.commit()
        tid = int(c.lastrowid or 0)
        conn.close()
        return tid

    def add_attachment(self, task_id: int, name: str, content: str) -> int:
        conn = self.conn()
        c = conn.cursor()
        c.execute('INSERT INTO attachments (task_id, name, content) VALUES (?,?,?)', (task_id, name, content))
        conn.commit()
        aid = int(c.lastrowid or 0)
        conn.close()
        return aid

    def schedule_notification(self, task_id: int, notify_at: str) -> int:
        conn = self.conn()
        c = conn.cursor()
        c.execute('INSERT INTO scheduled_jobs (task_id, notify_at, created_at) VALUES (?,?,?)', (task_id, notify_at, now_iso()))
        conn.commit()
        jid = int(c.lastrowid or 0)
        conn.close()
        return jid

    def get_task(self, task_id: int) -> Optional[Dict[str, Any]]:
        conn = self.conn()
        c = conn.cursor()
        c.execute('SELECT * FROM tasks WHERE id = ?', (task_id,))
        row = c.fetchone()
        if not row:
            conn.close()
            return None
        task = {
            'id': row['id'],
            'title': row['title'],
            'due': row['due'],
            'assignees': json.loads(row['assignees']) if row['assignees'] else [],
            'notes': row['notes'],
            'created_at': row['created_at']
        }
        c.execute('SELECT id, name FROM attachments WHERE task_id = ?', (task_id,))
        atts = [{'id': r['id'], 'name': r['name']} for r in c.fetchall()]
        task['attachments'] = atts
        c.execute('SELECT id, notify_at FROM scheduled_jobs WHERE task_id = ?', (task_id,))
        sj = [{'id': r['id'], 'notify_at': r['notify_at']} for r in c.fetchall()]
        task['scheduled_jobs'] = sj
        conn.close()
        return task

    def duplicate_task(self, original_id: int, duplicate_attachments=True, duplicate_schedule=True) -> int:
        # Load original task
        conn = self.conn()
        c = conn.cursor()
        c.execute('SELECT * FROM tasks WHERE id = ?', (original_id,))
        row = c.fetchone()
        if not row:
            conn.close()
            raise ValueError('not found')
        title = f"DUP-{row['title']}"
        assignees = json.loads(row['assignees']) if row['assignees'] else []
        new_id = self.create_task(title, row['due'], assignees, row['notes'])
        if duplicate_attachments:
            c.execute('SELECT name, content FROM attachments WHERE task_id = ?', (original_id,))
            for a in c.fetchall():
                self.add_attachment(new_id, a['name'], a['content'])
        if duplicate_schedule:
            c.execute('SELECT notify_at FROM scheduled_jobs WHERE task_id = ?', (original_id,))
            for j in c.fetchall():
                self.schedule_notification(new_id, j['notify_at'])
        conn.close()
        return new_id

    def update_task(self, task_id: int, fields: Dict[str, Any]) -> bool:
        conn = self.conn()
        c = conn.cursor()
        c.execute('SELECT * FROM tasks WHERE id = ?', (task_id,))
        if not c.fetchone():
            conn.close()
            return False
        if 'assignees' in fields:
            fields['assignees'] = json.dumps(fields['assignees'])
        set_clause = ', '.join(f"{k} = ?" for k in fields.keys())
        if set_clause:
            params = list(fields.values()) + [task_id]
            c.execute(f'UPDATE tasks SET {set_clause} WHERE id = ?', params)
            conn.commit()
        conn.close()
        return True

    def delete_task(self, task_id: int) -> None:
        conn = self.conn()
        c = conn.cursor()
        c.execute('DELETE FROM attachments WHERE task_id = ?', (task_id,))
        c.execute('DELETE FROM scheduled_jobs WHERE task_id = ?', (task_id,))
        c.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
        conn.commit()
        conn.close()

    def process_scheduled_jobs(self) -> int:
        conn = self.conn()
        c = conn.cursor()
        now = now_iso()
        c.execute('SELECT id, task_id, notify_at FROM scheduled_jobs WHERE notify_at <= ?', (now,))
        rows = c.fetchall()
        if not rows:
            conn.close()
            return 0
        count = 0
        for r in rows:
            # write a notification
            c.execute('INSERT INTO notifications (task_id, message, sent_at) VALUES (?,?,?)', (r['task_id'], f"Reminder for task {r['task_id']} at {r['notify_at']}", now_iso()))
            c.execute('DELETE FROM scheduled_jobs WHERE id = ?', (r['id'],))
            count += 1
        conn.commit()
        conn.close()
        return count


def simulate_locked_repo(repo: TaskRepository):
    """An optional test helper that raises OperationalError on access"""
    # This test helper will be used via monkeypatch in tests if needed
    original_conn = repo.conn
    def broken_conn():
        raise sqlite3.OperationalError('Simulated failure')
    repo.conn = broken_conn
    return original_conn

