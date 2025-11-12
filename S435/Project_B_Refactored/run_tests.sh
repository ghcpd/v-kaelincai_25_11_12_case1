#!/usr/bin/env bash
set -e
ROOT_DIR=$(dirname "$0")
cd "$ROOT_DIR"
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt

# init DB and start server
python - <<'PY'
from src.repositories import task_repo
from src.scheduler import scheduler
from src.api import routes
import threading

task_repo.init_db()
scheduler.start()

def run_server():
    routes.app.run(port=6001, debug=False)

threading.Thread(target=run_server,daemon=True).start()
print('Server started')
PY

sleep 1
pytest --maxfail=1 --disable-warnings -q --cov=src --cov-report=xml:../results/coverage_post.xml
TEST_CODE=$?

# Run harness to produce structured results
python - <<'PY'
from src.harness import run_harness
run_harness()
PY

exit $TEST_CODE
