from src.services.task_service import create_task, get_task, duplicate_task, update_task
from src.repositories import task_repo


def setup_module(module):
    task_repo.init_db()
    # clear
    conn = task_repo.get_connection()
    conn.execute('DELETE FROM tasks')
    conn.commit()
    conn.close()


def test_create_and_get():
    payload = {'title':'Unit1','due':'2025-11-18T00:00:00','assignees':['u1']}
    t = create_task(payload)
    assert t['title']=='Unit1'
    got = get_task(t['id'])
    assert got['id'] == t['id']


def test_duplicate():
    payload = {'title':'Unit2','due':'2025-11-19T00:00:00','assignees':['u2'], 'attachments':['a']}
    t = create_task(payload)
    d = duplicate_task(t['id'])
    assert d['title'].endswith('(copy)')
    assert d['attachments'] == t['attachments']


def test_update():
    payload = {'title':'Unit3','due':'2025-11-20T00:00:00','assignees':['u3']}
    t = create_task(payload)
    updated = update_task(t['id'], {'title':'Unit3-Updated'})
    assert updated['title'] == 'Unit3-Updated'

