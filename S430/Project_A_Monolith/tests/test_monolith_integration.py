import os
import threading
import time
import requests

from src.tasks_service import app, DB_PATH


def setup_module(module):
    # ensure DB is fresh
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)


def _run_server():
    app.run(port=5005, debug=False, use_reloader=False)


def test_http_create_and_get():
    server = threading.Thread(target=_run_server, daemon=True)
    server.start()
    time.sleep(1)
    r = requests.post('http://127.0.0.1:5005/tasks', json={'title': 'HTTP-Task'})
    assert r.status_code == 201
    tid = r.json()['task_id']
    g = requests.get(f'http://127.0.0.1:5005/tasks/{tid}')
    assert g.status_code == 200
    # shutdown is automatic when process ends
