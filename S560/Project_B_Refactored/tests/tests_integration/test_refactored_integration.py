import os
import pytest
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'src')))
from api import routes as rt

@pytest.fixture(autouse=True)
def setup_db(tmp_path):
    dbfile = tmp_path / 'tasks_b.db'
    os.environ['PROJECT_B_DB'] = str(dbfile)
    rt.repo.db_path = str(dbfile)
    rt.repo.init_db()
    yield
    try:
        dbfile.unlink()
    except Exception:
        pass


def test_scheduler_sends_notifications():
    client = rt.app.test_client()
    r = client.post('/tasks', json={'title':'Notify me','assignees':['x'],'schedule':{'notify_at':'2000-01-01T00:00:00'}})
    assert r.status_code == 201
    r = client.post('/run_scheduler')
    assert r.status_code == 200
    assert r.get_json()['processed'] >= 1


def test_duplicate_and_scheduler_interaction():
    client = rt.app.test_client()
    r = client.post('/tasks', json={'title':'Plan','assignees':['a'],'schedule':{'notify_at':'2000-01-02T00:00:00'},'attachments':[{'name':'A','content':'C'}]})
    assert r.status_code == 201
    orig_id = r.get_json()['id']
    r = client.post(f'/tasks/{orig_id}/duplicate', json={})
    assert r.status_code == 201
    dup_id = r.get_json()['id']
    r = client.get(f'/tasks/{dup_id}')
    body = r.get_json()
    assert len(body['attachments']) == 1
    assert len(body['scheduled_jobs']) == 1

