import os
import requests
import time
from datetime import datetime, timedelta

BASE_URL = os.environ.get('REF_URL', 'http://127.0.0.1:6001')


def test_create_and_get():
    payload = {'title':'IntegrationB','due': (datetime.utcnow()+timedelta(seconds=2)).isoformat(), 'assignees':['b']}
    r = requests.post(f"{BASE_URL}/tasks", json=payload)
    assert r.status_code == 201
    id = r.json()['id']
    r2 = requests.get(f"{BASE_URL}/tasks/{id}")
    assert r2.status_code == 200


def test_duplicate_and_notifications():
    payload = {'title':'IntegrationB2','due': (datetime.utcnow()+timedelta(seconds=2)).isoformat(), 'assignees':['b2'], 'notify': True}
    r = requests.post(f"{BASE_URL}/tasks", json=payload)
    id = r.json()['id']
    r2 = requests.post(f"{BASE_URL}/tasks/{id}/duplicate")
    assert r2.status_code == 201
    # wait for notifications
    time.sleep(3)
    resp = requests.get(f"{BASE_URL}/debug/notifications")
    js = resp.json()
    assert any(n['task_id'] == id for n in js['notifications'])

