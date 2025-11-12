#!/usr/bin/env bash
set -e
# Create envs and run both projects
cd Project_A_Monolith; bash setup.sh; bash run_tests.sh; cd ..
cd Project_B_Refactored; bash setup.sh; bash run_tests.sh; cd ..
# aggregate
python - <<'PY'
import json, os
pre = json.load(open('Project_A_Monolith/results/results_pre.json'))
post = json.load(open('Project_B_Refactored/results/results_post.json'))
agg = {'pre': pre, 'post': post}
open('results/aggregated_metrics.json','w').write(json.dumps(agg, indent=2))
print('Aggregated metrics saved to results/aggregated_metrics.json')
PY
python tools/compare_runner.py

# Simple code quality checks
python -m pip install flake8 mypy || true
flake8 Project_B_Refactored || true
mypy Project_B_Refactored || true
python - <<'PY'
from datetime import datetime
report = []
report.append('# Compare Report')
report.append('Date: '+str(datetime.now()))
report.append('\n## Summary')
report.append('* Pre: tests ran - see Project_A_Monolith/results/results_pre.json')
report.append('* Post: tests ran - see Project_B_Refactored/results/results_post.json')
open('compare_report.md','w').write('\n'.join(report))
print('compare_report.md generated')
PY
