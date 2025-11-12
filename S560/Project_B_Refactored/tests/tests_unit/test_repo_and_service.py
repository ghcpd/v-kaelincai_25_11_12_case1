import os
import sys
import json
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

import pytest
from repositories.task_repo import TaskRepository
from services.task_service import TaskService

@pytest.fixture
def tmp_repo(tmp_path):
    dbfile = tmp_path / 'tasks_b.db'
    repo = TaskRepository(str(dbfile))
    repo.init_db()
    return repo


def test_repo_basic_create_and_get(tmp_repo):
    tid = tmp_repo.create_task('Hello','2025-01-01', ['a'], 'notes')
    task = tmp_repo.get_task(tid)
    assert task['title'] == 'Hello'
    assert task['assignees'] == ['a']


def test_service_duplicate_preserve(tmp_repo):
    service = TaskService(tmp_repo)
    payload = {'title':'Sync','assignees':['b'],'attachments':[{'name':'A','content':'C'}], 'schedule':{'notify_at':'2000-01-01T00:00:00'}}
    tid = service.create_task(payload)
    dup = service.duplicate_task(tid, True, True)
    t = service.get_task(dup)
    assert len(t['attachments']) == 1
    assert len(t['scheduled_jobs']) == 1


def test_scheduler_process(tmp_repo):
    service = TaskService(tmp_repo)
    payload = {'title':'Job','assignees':['x'],'schedule':{'notify_at':'2000-01-01T00:00:00'}}
    tid = service.create_task(payload)
    processed = service.run_scheduler_once()
    assert processed >= 1

