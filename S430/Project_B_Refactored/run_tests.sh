#!/usr/bin/env bash
set -e
. .venv/Scripts/activate; pip install -r requirements.txt
coverage run -m pytest -q
coverage xml -o results/coverage_post.xml || true
python - <<'PY'
import json, time
res = {'tests': [], 'timestamp': time.time()}
res['tests'].append({'name': 'refactor_tests', 'status': 'ran'})
json.dump(res, open('results/results_post.json', 'w'))
print('results written')
PY
