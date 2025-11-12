import os
import json
import threading
import time
import sqlite3
import tempfile

from src import tasks_service as ts

DATA = json.load(open(os.path.join(os.path.dirname(__file__), '..', 'data', 'test_data.json')))


def setup_module(module):
    # ensure fresh DB
    db = ts.DB_PATH
    if os.path.exists(db):
        os.remove(db)


def db_count():
    rows = ts._run_db("SELECT COUNT(1) FROM tasks", fetch=True) or []
    return rows[0][0] if rows else 0


def test_basic_create():
    td = DATA[0]
    r = ts.create_task(td['input'])
    assert r['status'] == 201
    assert db_count() == 1


def test_duplicate_preserve_meta():
    td = DATA[1]
    r = ts.create_task(td['input'])
    assert r['status'] == 201
    task_id = r['task_id']
    # duplicate
    dr = ts.duplicate_task(task_id)
    assert dr['status'] == 201
    assert db_count() >= 2
    # scheduled notification for original means one for duplicated
    scheduled_for_new = [j for j in ts.SCHEDULED_JOBS if j['task_id'] == dr['task_id']]
    assert scheduled_for_new


def test_missing_optional():
    td = DATA[2]
    r = ts.create_task(td['input'])
    assert r['status'] == 201


def test_long_text_edge():
    td = DATA[3]
    # expand the repeated string expressions to actual long strings
    td_input = {"title": "T" * 5000, "description": "D" * 20000}
    r = ts.create_task(td_input)
    assert r['status'] == 201


def test_concurrent_creates():
    td = DATA[4]
    created = []

    def create_item(payload):
        r = ts.create_task(payload)
        created.append(r)

    threads = []
    for p in td['input']:
        t = threading.Thread(target=create_item, args=(p,))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    assert len(created) == 3
    assert db_count() >= 3
