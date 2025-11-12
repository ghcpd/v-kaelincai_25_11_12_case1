#!/usr/bin/env bash
set -e
ROOT_DIR=$(dirname "$0")
cd "$ROOT_DIR"
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt

# clear DB
python - <<'PY'
from src.tasks_service import init_db, clear_all_data
init_db()
clear_all_data()
print('DB initialized')
PY

# start server in background
python -u -c "from src.tasks_service import run_server; run_server(port=5001, debug=False)" &
SERVER_PID=$!
sleep 1

pytest --maxfail=1 --disable-warnings -q --cov=src --cov-report=xml:../results/coverage_pre.xml
TEST_CODE=$?

# stop server
kill $SERVER_PID || true

# Run harness to produce structured results
python - <<'PY'
from src.harness import run_harness
run_harness()
PY

# record time
python - <<'PY'
import json, time
with open('../results/results_pre.json','w') as f:
    json.dump({'status':'completed','time': time.time()}, f)
print('Done')
PY
exit $TEST_CODE
