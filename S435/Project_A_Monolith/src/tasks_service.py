"""
Project A: Monolithic tasks_service.py
Large monolithic implementation combining API, storage, scheduling and notifications.

This file is intentionally verbose and includes duplicated helper functions to simulate a legacy monolith of >2000 lines.
"""

import json
import sqlite3
import threading
import time
import uuid
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from flask import Flask, request, jsonify, g

DATABASE = 'db_pre.sqlite3'
NOTIFICATIONS: List[Dict[str, Any]] = []
SCHEDULED_JOBS: List[Dict[str, Any]] = []

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger('monolith')

app = Flask(__name__)

# --- Database helpers ---

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE, check_same_thread=False)
        db.row_factory = sqlite3.Row
    return db


def query_db(query: str, args=(), one: bool=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv


def execute_db(query: str, args=()):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(query, args)
    conn.commit()
    cur.close()


def init_db():
    conn = sqlite3.connect(DATABASE)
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


# --- Notification & Scheduler logic ---

def send_notification(notification: Dict[str, Any]):
    logger.debug('Sending notification: %s', notification)
    NOTIFICATIONS.append(notification)


def schedule_notification(task_id: str, when: datetime):
    SCHEDULED_JOBS.append({
        'id': str(uuid.uuid4()),
        'task_id': task_id,
        'when': when.isoformat(),
    })
    logger.debug('Scheduled job for task %s at %s', task_id, when)


def _scheduler_loop(stop_event: threading.Event):
    logger.debug('Scheduler loop started')
    while not stop_event.is_set():
        now = datetime.utcnow()
        due_jobs = [j for j in SCHEDULED_JOBS if datetime.fromisoformat(j['when']) <= now]
        for job in due_jobs:
            # Retrieve task
            task = query_db('SELECT * FROM tasks WHERE id = ?', (job['task_id'],), one=True)
            if task:
                notification = {
                    'task_id': job['task_id'],
                    'title': task['title'],
                    'time': datetime.utcnow().isoformat()
                }
                send_notification(notification)
            try:
                SCHEDULED_JOBS.remove(job)
            except ValueError:
                pass
        time.sleep(0.5)
    logger.debug('Scheduler loop stopped')

_scheduler_stop_event = threading.Event()
_scheduler_thread: Optional[threading.Thread] = None


def start_scheduler():
    global _scheduler_thread
    if _scheduler_thread is None or not _scheduler_thread.is_alive():
        _scheduler_stop_event.clear()
        _scheduler_thread = threading.Thread(target=_scheduler_loop, args=(_scheduler_stop_event,))
        _scheduler_thread.daemon = True
        _scheduler_thread.start()


def stop_scheduler():
    _scheduler_stop_event.set()
    if _scheduler_thread:
        _scheduler_thread.join(timeout=2)


# --- Utility helpers (duplicated and verbose to simulate legacy code) ---

def _serialize_row(row: sqlite3.Row) -> Dict[str, Any]:
    if row is None:
        return {}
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


def _create_task(title: str, due: str, assignees: List[str], attachments: List[str], metadata: Dict[str, Any], notify: bool, description: str = '') -> Dict[str, Any]:
    task_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    execute_db('''INSERT INTO tasks (id,title,description,due,assignees,attachments,metadata,notify,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)''', (
        task_id,
        title,
        description,
        due,
        json.dumps(assignees or []),
        json.dumps(attachments or []),
        json.dumps(metadata or {}),
        1 if notify else 0,
        now,
        now
    ))
    if notify:
        # schedule at due - 1 minute
        try:
            dt_due = datetime.fromisoformat(due)
        except Exception:
            # If parsing fails, default to now
            dt_due = datetime.utcnow()
        schedule_notification(task_id, dt_due - timedelta(minutes=1))
    return {'id': task_id, 'title': title, 'due': due, 'assignees': assignees, 'attachments': attachments, 'metadata': metadata}


def _get_task(task_id: str) -> Optional[Dict[str, Any]]:
    row = query_db('SELECT * FROM tasks WHERE id = ?', (task_id,), one=True)
    if not row:
        return None
    return _serialize_row(row)


def _update_task(task_id: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    # naive update
    task = _get_task(task_id)
    if not task:
        return None
    title = payload.get('title', task['title'])
    description = payload.get('description', task['description'])
    due = payload.get('due', task['due'])
    assignees = payload.get('assignees', task['assignees'])
    attachments = payload.get('attachments', task['attachments'])
    metadata = payload.get('metadata', task['metadata'])
    notify = payload.get('notify', task['notify'])
    now = datetime.utcnow().isoformat()
    execute_db('''UPDATE tasks SET title=?, description=?, due=?, assignees=?, attachments=?, metadata=?, notify=?, updated_at=? WHERE id=?''', (
        title,
        description,
        due,
        json.dumps(assignees or []),
        json.dumps(attachments or []),
        json.dumps(metadata or {}),
        1 if notify else 0,
        now,
        task_id
    ))
    return _get_task(task_id)


def _delete_task(task_id: str) -> bool:
    task = _get_task(task_id)
    if not task:
        return False
    execute_db('DELETE FROM tasks WHERE id=?', (task_id,))
    # remove scheduled jobs
    global SCHEDULED_JOBS
    SCHEDULED_JOBS = [j for j in SCHEDULED_JOBS if j['task_id'] != task_id]
    return True


def _duplicate_task(task_id: str) -> Optional[Dict[str, Any]]:
    task = _get_task(task_id)
    if not task:
        return None
    title = task['title'] + ' (copy)'
    due = task['due']
    assignees = task['assignees']
    attachments = task['attachments']
    metadata = task['metadata']
    notify = task['notify']
    description = task['description']
    new_task = _create_task(title, due, assignees, attachments, metadata, notify, description)
    return new_task


# --- API endpoints (Flask) ---

@app.route('/tasks', methods=['POST'])
def create_task_route():
    payload = request.json or {}
    title = payload.get('title')
    if not title:
        return jsonify({'error': 'title required'}), 400
    due = payload.get('due', datetime.utcnow().isoformat())
    assignees = payload.get('assignees', [])
    attachments = payload.get('attachments', [])
    metadata = payload.get('metadata', {})
    notify = payload.get('notify', True)
    description = payload.get('description', '')
    # Extra validation and duplicate logic (monolithic)
    if isinstance(assignees, (str,)):
        # legacy bug: convert to list
        assignees = [assignees]

    task = _create_task(title, due, assignees, attachments, metadata, notify, description)
    return jsonify(task), 201


@app.route('/tasks/<task_id>', methods=['GET'])
def get_task_route(task_id):
    task = _get_task(task_id)
    if not task:
        return jsonify({'error': 'not found'}), 404
    return jsonify(task), 200


@app.route('/tasks/<task_id>', methods=['PUT'])
def update_task_route(task_id):
    payload = request.json or {}
    task = _update_task(task_id, payload)
    if not task:
        return jsonify({'error': 'not found'}), 404
    return jsonify(task), 200


@app.route('/tasks/<task_id>', methods=['DELETE'])
def delete_task_route(task_id):
    ok = _delete_task(task_id)
    if not ok:
        return jsonify({'error': 'not found'}), 404
    return jsonify({'deleted': True}), 200


@app.route('/tasks/<task_id>/duplicate', methods=['POST'])
def duplicate_task_route(task_id):
    new_task = _duplicate_task(task_id)
    if not new_task:
        return jsonify({'error': 'not found'}), 404
    return jsonify(new_task), 201


@app.route('/health', methods=['GET'])
def health_route():
    return jsonify({'status': 'ok'}), 200


@app.route('/debug/notifications', methods=['GET'])
def debug_notifications():
    return jsonify({'notifications': NOTIFICATIONS, 'scheduled_jobs': SCHEDULED_JOBS}), 200


# --- CLI and main ---

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()


def run_server(port: int = 5000, debug: bool = True):
    init_db()
    start_scheduler()
    app.run(port=port, debug=debug)


# --- For direct script execution ---

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=5000)
    args = parser.parse_args()
    run_server(port=args.port)


# --- End of file ---

# Append a lot of duplicated helper functions to simulate monolith length.

def _redundant_helper_a(x):
    # deliberately long docstring and repeated patterns
    """This is a helper with longer docstring and repeated behavior.

    It computes something redundant and is used to increase file size.
    """
    try:
        if x is None:
            return None
        return x
    except Exception:
        return None


def _redundant_helper_b(x):
    return _redundant_helper_a(x)


# Repeat many functions and comments to inflate file size

for i in range(200):
    def maker(n):
        def f(x, n=n):
            return _redundant_helper_b(x)
        return f
    globals()[f'_redundant_fn_{i}'] = maker(i)


# Extra verbose logging sections

def DEBUG_LOG_SECTION():
    logger.debug('This is a verbose debug section to increase line count')
    for i in range(50):
        logger.debug('line %s', i)


# Extra utility functions

def list_all_tasks():
    rows = query_db('SELECT * FROM tasks')
    return [_serialize_row(r) for r in rows]


def clear_all_data():
    execute_db('DELETE FROM tasks')
    global NOTIFICATIONS, SCHEDULED_JOBS
    NOTIFICATIONS = []
    SCHEDULED_JOBS = []


# Backward compatibility helpers

def legacy_create(title, due):
    return _create_task(title, due, [], [], {}, True)


def import_legacy_tasks(tasks: List[Dict[str, Any]]):
    for t in tasks:
        _create_task(t.get('title',''), t.get('due', datetime.utcnow().isoformat()), t.get('assignees', []), t.get('attachments', []), t.get('metadata', {}), t.get('notify', True), t.get('description', ''))


# Very long helper: create hundreds more functions to push file size
for i in range(400):
    def maker2(m):
        def g():
            x = m * 2
            return x
        return g
    globals()[f'_huge_fn_{i}'] = maker2(i)


# Another repeated block

class LegacyProcessor:
    def __init__(self):
        self.count = 0

    def process(self, data):
        self.count += 1
        return data


# Simulating many redundant utility functions

def _format_task_for_log(task: Dict[str, Any]):
    return f"Task[{task.get('id')}]: {task.get('title')}"


# more redundancy

for i in range(200):
    def mk(j):
        def do_something(task):
            return _format_task_for_log(task)
        return do_something
    globals()[f'_log_helper_{i}'] = mk(i)


# End of monolith file
