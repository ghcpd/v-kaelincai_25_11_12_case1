import sqlite3
from typing import Any, Dict, List, Optional
import json
from datetime import datetime

DB_FILE = 'db_post.sqlite3'


def get_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    description TEXT,
                    due TEXT,
                    assignees TEXT,
                    attachments TEXT,
                    metadata TEXT,
                    notify INTEGER,
                    created_at TEXT,
                    updated_at TEXT
                )''')
    conn.commit()
    conn.close()


def insert_task(task: Dict[str, Any]):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''INSERT INTO tasks (id,title,description,due,assignees,attachments,metadata,notify,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)''', (
        task['id'],
        task['title'],
        task.get('description',''),
        task['due'],
        json.dumps(task.get('assignees',[])),
        json.dumps(task.get('attachments',[])),
        json.dumps(task.get('metadata',{})),
        1 if task.get('notify', True) else 0,
        task.get('created_at', datetime.utcnow().isoformat()),
        task.get('updated_at', datetime.utcnow().isoformat())
    ))
    conn.commit()
    conn.close()


def get_task_by_id(task_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM tasks WHERE id = ?', (task_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        return None
    return _row_to_dict(row)


def update_task(task_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    task = get_task_by_id(task_id)
    if not task:
        return None
    # update fields
    task.update(updates)
    task['updated_at'] = datetime.utcnow().isoformat()
    conn = get_connection()
    c = conn.cursor()
    c.execute('''UPDATE tasks SET title=?, description=?, due=?, assignees=?, attachments=?, metadata=?, notify=?, updated_at=? WHERE id=?''', (
        task['title'],
        task.get('description',''),
        task['due'],
        json.dumps(task.get('assignees',[])),
        json.dumps(task.get('attachments',[])),
        json.dumps(task.get('metadata',{})),
        1 if task.get('notify', True) else 0,
        task['updated_at'],
        task_id
    ))
    conn.commit()
    conn.close()
    return get_task_by_id(task_id)


def delete_task(task_id: str) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute('DELETE FROM tasks WHERE id=?', (task_id,))
    changed = c.rowcount
    conn.commit()
    conn.close()
    return changed > 0


def list_tasks() -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM tasks')
    rows = c.fetchall()
    conn.close()
    return [_row_to_dict(r) for r in rows]


def _row_to_dict(row: sqlite3.Row):
    return {
        'id': row['id'],
        'title': row['title'],
        'description': row['description'],
        'due': row['due'],
        'assignees': json.loads(row['assignees']) if row['assignees'] else [],
        'attachments': json.loads(row['attachments']) if row['attachments'] else [],
        'metadata': json.loads(row['metadata']) if row['metadata'] else {},
        'notify': bool(row['notify']),
        'created_at': row['created_at'],
        'updated_at': row['updated_at']
    }

