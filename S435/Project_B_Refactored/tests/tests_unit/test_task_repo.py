from src.repositories import task_repo
from datetime import datetime

def setup_module(module):
    task_repo.init_db()
    conn = task_repo.get_connection()
    conn.execute('DELETE FROM tasks')
    conn.commit()
    conn.close()


def test_insert_and_get():
    t = {'id':'r1','title':'Repo1','due': '2025-11-21T00:00:00','assignees':[], 'attachments':[], 'metadata': {}, 'notify':True}
    task_repo.insert_task(t)
    got = task_repo.get_task_by_id('r1')
    assert got['title']=='Repo1'


def test_update_delete():
    t = task_repo.get_task_by_id('r1')
    upd = task_repo.update_task('r1', {'title':'Repo1X'})
    assert upd['title']=='Repo1X'
    ok = task_repo.delete_task('r1')
    assert ok
    assert task_repo.get_task_by_id('r1') is None
