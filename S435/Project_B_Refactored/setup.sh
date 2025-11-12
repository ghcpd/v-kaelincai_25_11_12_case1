#!/usr/bin/env bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt

python - <<'PY'
from src.repositories import task_repo
from src.scheduler import scheduler

# init DB and start scheduler
task_repo.init_db()
scheduler.start()
print('DB and scheduler initialized')
PY
