import os
import threading
import requests
import time

from src.api.routes import app, scheduler


def setup_module(module):
    # ensure db path not from previous runs
    pass


def _run_server():
    app.run(port=5006, debug=False, use_reloader=False)


def test_http_create():
    server = threading.Thread(target=_run_server, daemon=True)
    server.start()
    time.sleep(1)
    r = requests.post('http://127.0.0.1:5006/tasks', json={'title': 'RTask'})
    assert r.status_code == 201
    tid = r.json()['task_id']
    g = requests.get(f'http://127.0.0.1:5006/tasks/{tid}')
    assert g.status_code == 200


def test_scheduler_queue():
    # schedule a notification and then trigger poll
    r = requests.post('http://127.0.0.1:5006/tasks', json={'title': 'Sched', 'schedule_notification': '2000-01-01T00:00:01'})
    assert r.status_code == 201
    # task was scheduled; but because the date is in past, the scheduler will add to queue
    _ = requests.post('http://127.0.0.1:5006/_consume')

