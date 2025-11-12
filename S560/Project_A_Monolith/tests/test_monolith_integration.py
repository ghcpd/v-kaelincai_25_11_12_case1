import os
import tempfile
import json
import pytest
import time

import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))
import tasks_service as ts

@pytest.fixture(autouse=True)
def setup_db(tmp_path):
    dbfile = tmp_path / 'tasks_a.db'
    os.environ['PROJECT_A_DB'] = str(dbfile)
    if 'SIMULATE_DB_FAILURE' in os.environ:
        del os.environ['SIMULATE_DB_FAILURE']
    ts.init_db(str(dbfile))
    yield
    try:
        dbfile.unlink()
    except Exception:
        pass


def test_scheduler_sends_notifications():
    client = ts.app.test_client()
    # Create a task with schedule in the past so the scheduler will process it immediately
    r = client.post('/tasks', json={'title':'Notify me','assignees':['x'],'schedule':{'notify_at':'2000-01-01T00:00:00'}})
    assert r.status_code == 201
    task_id = r.get_json()['id']
    # Manually call scheduler run
    r = client.post('/run_scheduler')
    assert r.status_code == 200
    assert r.get_json()['processed'] >= 1


def test_duplicate_and_scheduler_interaction():
    client = ts.app.test_client()
    # Create task with schedule in the near future
    r = client.post('/tasks', json={'title':'Plan','assignees':['a'],'schedule':{'notify_at':'2000-01-02T00:00:00'},'attachments':[{'name':'A','content':'C'}]})
    assert r.status_code == 201
    orig_id = r.get_json()['id']
    # Duplicate
    r = client.post(f'/tasks/{orig_id}/duplicate', json={})
    assert r.status_code == 201
    dup_id = r.get_json()['id']
    # Both tasks should appear in DB and scheduled jobs for duplicate exist
    r = client.get(f'/tasks/{dup_id}')
    body = r.get_json()
    assert len(body['attachments']) == 1
    assert len(body['scheduled_jobs']) == 1

