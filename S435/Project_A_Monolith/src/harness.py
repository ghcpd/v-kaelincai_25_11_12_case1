import json
import os
import requests
from datetime import datetime, timedelta

BASE_URL = os.environ.get('MONOLITH_URL', 'http://127.0.0.1:5001')

TEST_DATA_FILE = os.path.join(os.path.dirname(__file__), '..', '..', 'test_data.json')


def run_harness():
    with open(TEST_DATA_FILE) as f:
        tests = json.load(f)
    results = []
    for case in tests:
        if case['id']=='create_basic':
            r = requests.post(f"{BASE_URL}/tasks", json=case['input'])
            ok = r.status_code == 201
            results.append({'id': case['id'], 'ok': ok, 'status': r.status_code})
        elif case['id']=='duplicate_task':
            r = requests.post(f"{BASE_URL}/tasks", json=case['input'])
            orig = r.json()
            dr = requests.post(f"{BASE_URL}/tasks/{orig['id']}/duplicate")
            ok = dr.status_code == 201
            results.append({'id': case['id'], 'ok': ok, 'status': dr.status_code})
        elif case['id']=='missing_optional':
            r = requests.post(f"{BASE_URL}/tasks", json=case['input'])
            ok = r.status_code == 201 and r.json().get('assignees',[])==[]
            results.append({'id': case['id'], 'ok': ok, 'status': r.status_code})
        elif case['id']=='long_text':
            payload = {'title':'L'*2000, 'due': case['input']['due']}
            r = requests.post(f"{BASE_URL}/tasks", json=payload)
            ok = r.status_code == 201 and len(r.json()['title'])==2000
            results.append({'id': case['id'], 'ok': ok, 'status': r.status_code})
        elif case['id']=='concurrency':
            payload = case['input']
            from concurrent.futures import ThreadPoolExecutor
            def create_once():
                return requests.post(f"{BASE_URL}/tasks", json=payload)
            with ThreadPoolExecutor(max_workers=5) as ex:
                futures = [ex.submit(create_once) for _ in range(5)]
                results_list = [f.result() for f in futures]
            ok = all(r.status_code==201 for r in results_list)
            results.append({'id': case['id'], 'ok': ok, 'count': len(results_list)})
    with open(os.path.join(os.path.dirname(__file__), '..', 'results', 'results_pre.json'), 'w') as f:
        json.dump({'results': results, 'time': datetime.utcnow().isoformat()}, f)

if __name__ == '__main__':
    run_harness()
