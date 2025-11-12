import os
import json
import requests
from datetime import datetime, timedelta

BASE_URL = os.environ.get('MONOLITH_URL', 'http://127.0.0.1:5001')


def test_db_and_scheduler_state():
    # Create a task
    payload = {'title': 'IntegrationTask', 'due': (datetime.utcnow()+timedelta(seconds=2)).isoformat(), 'assignees': ['int'], 'notify': True}
    r = requests.post(f"{BASE_URL}/tasks", json=payload)
    assert r.status_code == 201
    tid = r.json()['id']
    # check DB via GET
    r2 = requests.get(f"{BASE_URL}/tasks/{tid}")
    assert r2.status_code == 200
    # wait for scheduler
    import time
    time.sleep(3)
    r3 = requests.get(f"{BASE_URL}/debug/notifications")
    data = r3.json()
    found = any(n['task_id'] == tid for n in data['notifications'])
    assert found

