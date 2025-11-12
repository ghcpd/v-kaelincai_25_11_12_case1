import json
import os
import time
import requests
from datetime import datetime, timedelta
from datetime import datetime, timedelta

BASE_URL = os.environ.get('MONOLITH_URL', 'http://127.0.0.1:5001')

with open(os.path.join(os.path.dirname(__file__), '..', '..', 'test_data.json')) as f:
    TEST_DATA = json.load(f)


def test_create_basic():
    case = next(c for c in TEST_DATA if c['id']=='create_basic')
    payload = case['input']
    r = requests.post(f"{BASE_URL}/tasks", json=payload)
    assert r.status_code == case['expected']['status']
    data = r.json()
    assert 'id' in data


def test_duplicate_preserve():
    case = next(c for c in TEST_DATA if c['id']=='duplicate_task')
    payload = case['input']
    r = requests.post(f"{BASE_URL}/tasks", json=payload)
    assert r.status_code == 201
    orig = r.json()
    dup_resp = requests.post(f"{BASE_URL}/tasks/{orig['id']}/duplicate")
    assert dup_resp.status_code == case['expected']['duplicate_status']
    dup = dup_resp.json()
    for k in case['expected']['preserve_fields']:
        assert dup[k] == orig[k]


def test_missing_optional():
    case = next(c for c in TEST_DATA if c['id']=='missing_optional')
    payload = case['input']
    r = requests.post(f"{BASE_URL}/tasks", json=payload)
    assert r.status_code == case['expected']['status']
    data = r.json()
    assert data.get('assignees', []) == []


def test_concurrent_creates():
    case = next(c for c in TEST_DATA if c['id']=='concurrency')
    payload = case['input']
    # create 5 tasks concurrently
    from concurrent.futures import ThreadPoolExecutor
    def create_once():
        return requests.post(f"{BASE_URL}/tasks", json=payload)
    with ThreadPoolExecutor(max_workers=5) as ex:
        futures = [ex.submit(create_once) for _ in range(5)]
        results = [f.result() for f in futures]
    assert len(results) == case['expected']['count']
    for r in results:
        assert r.status_code == 201


def test_long_text_title():
    case = next(c for c in TEST_DATA if c['id']=='long_text')
    # generate long string
    payload = {'title': 'L'*2000, 'due': case['input']['due'], 'assignees': case['input'].get('assignees', [])}
    r = requests.post(f"{BASE_URL}/tasks", json=payload)
    assert r.status_code == case['expected']['status']
    res = r.json()
    assert len(res['title']) == case['expected']['title_length']


def test_notifications_scheduled():
    # create task with notify True and due in 2 seconds
    payload = {'title': 'NotifyTask', 'due': (datetime.utcnow()+timedelta(seconds=2)).isoformat(), 'assignees': ['x'], 'notify': True}
    r = requests.post(f"{BASE_URL}/tasks", json=payload)
    assert r.status_code == 201
    tid = r.json()['id']
    # wait enough time for scheduler to trigger
    time.sleep(3)
    resp = requests.get(f"{BASE_URL}/debug/notifications")
    js = resp.json()
    assert any(n['task_id'] == tid for n in js['notifications'])

