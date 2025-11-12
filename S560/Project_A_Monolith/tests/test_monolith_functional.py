import os
import tempfile
import json
import threading
import pytest
from flask import Flask

# Adapt path for import
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

import importlib
import tasks_service as ts

@pytest.fixture(autouse=True)
def setup_db(tmp_path):
    # Use a temporary DB per test
    dbfile = tmp_path / 'tasks_a.db'
    os.environ['PROJECT_A_DB'] = str(dbfile)
    if 'SIMULATE_DB_FAILURE' in os.environ:
        del os.environ['SIMULATE_DB_FAILURE']
    # reload module after env var change to ensure default database path uses the new env var
    importlib.reload(ts)
    ts.init_db(str(dbfile))
    yield
    # cleanup
    try:
        dbfile.unlink()
    except Exception:
        pass


def test_create_get_update_delete():
    client = ts.app.test_client()
    # Create
    r = client.post('/tasks', json={'title':'Buy milk','due':'2025-11-15','assignees':['alice'],'notes':'2 liters'})
    assert r.status_code == 201
    task_id = r.get_json()['id']
    # Get
    r = client.get(f'/tasks/{task_id}')
    assert r.status_code == 200
    body = r.get_json()
    assert body['title'].startswith('Buy')
    # Update
    r = client.put(f'/tasks/{task_id}', json={'notes':'3 liters'})
    assert r.status_code == 200
    # Delete
    r = client.delete(f'/tasks/{task_id}')
    assert r.status_code == 200
    # Confirm not found
    r = client.get(f'/tasks/{task_id}')
    assert r.status_code == 404


def test_duplicate_preserves_data():
    client = ts.app.test_client()
    # Create a task with attachment and schedule
    r = client.post('/tasks', json={'title':'Team sync','due':'2025-12-01','assignees':['bob'],'attachments':[{'name':'agenda.txt','content':'a'}],'schedule':{'notify_at':'2025-11-30T09:00:00'}})
    assert r.status_code == 201
    task_id = r.get_json()['id']
    # Duplicate
    r = client.post(f'/tasks/{task_id}/duplicate', json={})
    assert r.status_code == 201
    new_id = r.get_json()['id']
    # Confirm duplicate has attachments and schedule
    r = client.get(f'/tasks/{new_id}')
    body = r.get_json()
    assert len(body['attachments']) == 1
    assert len(body['scheduled_jobs']) == 1


def test_edge_case_missing_optional_fields():
    client = ts.app.test_client()
    r = client.post('/tasks', json={'title':'No due field','assignees':[]})
    assert r.status_code == 201
    task_id = r.get_json()['id']
    r = client.get(f'/tasks/{task_id}')
    assert r.status_code == 200


def test_db_unavailable_returns_503():
    client = ts.app.test_client()
    os.environ['SIMULATE_DB_FAILURE'] = '1'
    r = client.post('/tasks', json={'title':'Write report','due':'2025-11-20'})
    assert r.status_code == 503
    del os.environ['SIMULATE_DB_FAILURE']


def test_concurrent_creates_are_atomic():
    client = ts.app.test_client()
    results = []
    def worker():
        r = client.post('/tasks', json={'title':'Concurrent task','due':'2025-12-31'})
        results.append(r)
    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    ids = [r.get_json().get('id', None) for r in results if r.status_code == 201]
    assert len(ids) == 5
    assert len(set(ids)) == 5

