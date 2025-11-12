import os
import json

from src.repositories.task_repo import TaskRepository
from src.scheduler.scheduler import Scheduler
from src.services.task_service import TaskService

DATA = json.load(open(os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'test_data.json')))


def setup_module(module):
    # remove db if present
    repo = TaskRepository()
    if os.path.exists(repo.db_path):
        os.remove(repo.db_path)


def test_create_and_get():
    repo = TaskRepository()
    sched = Scheduler()
    svc = TaskService(repo, sched)
    payload = DATA[0]['input']
    r = svc.create(payload)
    assert r['status'] == 201
    t = svc.get(r['task_id'])
    assert t and t['title'] == payload['title']


def test_duplicate_preserve_schedule():
    repo = TaskRepository()
    sched = Scheduler()
    svc = TaskService(repo, sched)
    payload = DATA[1]['input']
    r = svc.create(payload)
    assert r['status'] == 201
    original = r['task_id']
    d = svc.duplicate(original)
    assert d['status'] == 201
    new_task = svc.get(d['task_id'])
    assert new_task['metadata'] == payload['metadata']

