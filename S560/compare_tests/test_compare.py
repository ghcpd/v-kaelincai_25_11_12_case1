import os
import sys
import json
import sqlite3
import tempfile
import time
from pathlib import Path
import pytest

# Add both project src folders to path
PA = os.path.abspath('Project_A_Monolith/src')
PB = os.path.abspath('Project_B_Refactored/src')
sys.path.insert(0, PA)
sys.path.insert(0, PB)

import tasks_service as A_ts
from api import routes as B_rt

ROOT_TEST_DATA = 'test_data.json'

@pytest.fixture(autouse=True)
def setup_env(tmp_path):
    # New DB per project
    a_db = tmp_path / 'tasks_a.db'
    b_db = tmp_path / 'tasks_b.db'
    os.environ['PROJECT_A_DB'] = str(a_db)
    os.environ['PROJECT_B_DB'] = str(b_db)
    # reload modules so their default DB path picks up the new env var
    import importlib
    importlib.reload(A_ts)
    importlib.reload(B_rt)
    # reinitialize dbs
    A_ts.init_db(str(a_db))
    B_rt.repo.db_path = str(b_db)
    B_rt.repo.init_db()
    yield
    try:
        a_db.unlink()
        b_db.unlink()
    except Exception:
        pass


def run_case_on_service(service_name, client, case):
    # returns output dict
    resp = None
    if case['name'] == 'Create basic task':
        resp = client.post('/tasks', json=case['input'])
    elif case['name'] == 'Duplicate task preserves metadata':
        # set up initial create based on case setup
        setup_create = case['setup']['create']
        r = client.post('/tasks', json=setup_create)
        tid = r.get_json()['id']
        resp = client.post(f'/tasks/{tid}/duplicate', json=case.get('input', {}))
    elif case['name'] == 'Edge case: missing optional fields':
        resp = client.post('/tasks', json=case['input'])
    elif case['name'] == 'Failure mode: DB locked/unavailable':
        os.environ['SIMULATE_DB_FAILURE'] = '1' if service_name == 'A' else '1'
        resp = client.post('/tasks', json=case['input'])
        if 'SIMULATE_DB_FAILURE' in os.environ: del os.environ['SIMULATE_DB_FAILURE']
    elif case['name'] == 'Concurrency: simultaneous creates cause unique IDs but maintain idempotency':
        results = []
        import threading
        def worker():
            r = client.post('/tasks', json=case['input'])
            results.append(r)
        threads = [threading.Thread(target=worker) for _ in range(case.get('parallel_count', 1))]
        for t in threads: t.start()
        for t in threads: t.join()
        resp = results
    else:
        resp = client.get('/')
    return resp


def assert_equivalent_case(case, respA, respB, clientA, clientB):
    # Basic equivalence checks: status codes match (or both lists of same size)
    from typing import List
    if isinstance(respA, list) or isinstance(respB, list):
        # Both should be lists and have equal length
        assert isinstance(respA, list)
        assert isinstance(respB, list)
        codesA = [r.status_code for r in respA]
        codesB = [r.status_code for r in respB]
        assert codesA == codesB
        idsA = [r.get_json().get('id') for r in respA if r.status_code == 201]
        idsB = [r.get_json().get('id') for r in respB if r.status_code == 201]
        assert len(idsA) == len(idsB)
        assert len(set(idsA)) == len(idsA)
        assert len(set(idsB)) == len(idsB)
    else:
        # Both are single responses
        assert not isinstance(respA, list)
        assert not isinstance(respB, list)
        assert respA.status_code == respB.status_code
        if respA.status_code == 201 and 'duplicate_preserves' in case.get('expected_output', {}):
            idA = respA.get_json().get('id')
            idB = respB.get_json().get('id')
            ca = clientA.get(f'/tasks/{idA}').get_json()
            cb = clientB.get(f'/tasks/{idB}').get_json()
            for k in case['expected_output']['duplicate_preserves']:
                assert len(ca[k]) == len(cb[k])


@pytest.mark.parametrize('index', list(range(5)))
def test_compare(index):
    cases = json.load(open(ROOT_TEST_DATA))
    case = cases[index]
    clientA = A_ts.app.test_client()
    clientB = B_rt.app.test_client()
    rA = run_case_on_service('A', clientA, case)
    rB = run_case_on_service('B', clientB, case)
    assert_equivalent_case(case, rA, rB, clientA, clientB)

