import sqlite3
import json
from typing import Any, Dict, List, Optional
import os

DB_PATH = os.environ.get('REFAC_DB_PATH', 'refactor_tasks.db')

class TaskRepository:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._ensure_db()

    def _ensure_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            title TEXT,
            description TEXT,
            due TEXT,
            metadata TEXT,
            attachments TEXT
        )
        ''')
        conn.commit()
        conn.close()

    def insert(self, id_: str, title: str, description: str, due: str, metadata: dict, attachments: list):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute(
            "INSERT INTO tasks (id, title, description, due, metadata, attachments) VALUES (?, ?, ?, ?, ?, ?)",
            (id_, title, description, due, json.dumps(metadata), json.dumps(attachments)),
        )
        conn.commit()
        conn.close()

    def get(self, id_: str) -> Optional[Dict[str, Any]]:
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("SELECT id, title, description, due, metadata, attachments FROM tasks WHERE id = ?", (id_,))
        row = c.fetchone()
        conn.close()
        if not row:
            return None
        id_, title, description, due, metadata, attachments = row
        return {
            'id': id_,
            'title': title,
            'description': description,
            'due': due,
            'metadata': json.loads(metadata) if metadata else {},
            'attachments': json.loads(attachments) if attachments else []
        }

    def list(self) -> List[Dict[str, Any]]:
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("SELECT id, title, description, due, metadata, attachments FROM tasks")
        rows = c.fetchall()
        conn.close()
        return [
            {
                'id': r[0], 'title': r[1], 'description': r[2], 'due': r[3],
                'metadata': json.loads(r[4]) if r[4] else {}, 'attachments': json.loads(r[5]) if r[5] else []
            }
            for r in rows
        ]

    def update(self, id_: str, **kwargs):
        # naive replacement
        task = self.get(id_)
        if not task:
            return False
        title = kwargs.get('title', task['title'])
        description = kwargs.get('description', task['description'])
        due = kwargs.get('due', task['due'])
        metadata = kwargs.get('metadata', task['metadata'])
        attachments = kwargs.get('attachments', task['attachments'])
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("UPDATE tasks SET title=?, description=?, due=?, metadata=?, attachments=? WHERE id = ?",
                  (title, description, due, json.dumps(metadata), json.dumps(attachments), id_))
        conn.commit()
        conn.close()
        return True

    def delete(self, id_: str) -> bool:
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("DELETE FROM tasks WHERE id = ?", (id_,))
        conn.commit()
        conn.close()
        return True

