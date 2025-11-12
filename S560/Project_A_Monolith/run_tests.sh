#!/usr/bin/env bash
set -e
python -m venv .venv; .venv\Scripts\activate; pip install -r requirements.txt
pytest -q --disable-warnings --maxfail=1 --junitxml=results\pytest_results.xml --cov=src --cov-report=xml:results\coverage_pre.xml
python - <<'PY'
import json, os
# Collect a minimal results_pre.json
results = {"project":"Project_A_Monolith","tests":"OK"}
with open('results\results_pre.json','w') as f: json.dump(results,f)
print('Tests done')
PY
