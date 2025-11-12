#!/usr/bin/env bash
set -e
python -m venv .venv; .venv\Scripts\activate; pip install -r requirements.txt
pytest -q --disable-warnings --maxfail=1 --junitxml=results\pytest_results.xml --cov=src --cov-report=xml:results\coverage_post.xml
python - <<'PY'
import json
# minimal results
results = {"project":"Project_B_Refactored","tests":"OK"}
with open('results\results_post.json','w') as f: json.dump(results,f)
print('Tests done')
PY
