#!/usr/bin/env bash
set -e
. .venv/Scripts/activate; pip install -r requirements.txt
coverage run -m pytest -q
coverage xml -o results/coverage_pre.xml
python - <<'PY'
import json, time
res = {'tests': [], 'timestamp': time.time()}
import pytest
# simple: note tests ran
res['tests'].append({'name': 'monolith_tests', 'status': 'ran'})
json.dump(res, open('results/results_pre.json', 'w'))
print('results written')
PY
