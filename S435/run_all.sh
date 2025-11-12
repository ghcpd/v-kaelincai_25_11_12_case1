#!/usr/bin/env bash
set -e
ROOT=$(pwd)
START_TIME=$(date -u +%s)

# Run Project A tests
cd Project_A_Monolith
./run_tests.sh || true
cd "$ROOT"

# Run Project B tests
cd Project_B_Refactored
./run_tests.sh || true
cd "$ROOT"
END_TIME=$(date -u +%s)
DURATION=$((END_TIME-START_TIME))
export START_TIME END_TIME DURATION

python - <<'PY'
import json, os
r={'start_time': int(os.environ.get('START_TIME')), 'end_time': int(os.environ.get('END_TIME')), 'duration': int(os.environ.get('DURATION'))}
open('results/run_times.json','w').write(json.dumps(r))
print('Wrote run_times.json')
PY


# Aggregate results
python - <<'PY'
import json, os, xml.etree.ElementTree as ET
res = {}
for name, path in [('pre','Project_A_Monolith/results/results_pre.json'), ('post','Project_B_Refactored/results/results_post.json')]:
    if os.path.exists(path):
        with open(path) as f:
            res[name]=json.load(f)
    else:
        res[name]={'status':'missing'}

# summarise coverage
cov_pre = 'Project_A_Monolith/results/coverage_pre.xml'
cov_post = 'Project_B_Refactored/results/coverage_post.xml'
def read_cov(path):
    if not os.path.exists(path):
        return None
    root = ET.parse(path).getroot()
    return float(root.get('line-rate', '0'))
pre_cov = read_cov(cov_pre)
post_cov = read_cov(cov_post)

with open('compare_report.md','w') as f:
    f.write('# Compare Report\n\n')
    f.write('## Results summary\n')
    f.write('\nResults Pre: ' + json.dumps(res.get('pre',{})) + '\n')
    f.write('\nResults Post: ' + json.dumps(res.get('post',{})) + '\n')
    f.write('\n## Coverage\n')
    f.write('Pre coverage: ' + str(pre_cov) + '\n')
    f.write('Post coverage: ' + str(post_cov) + '\n')
    if pre_cov is not None and post_cov is not None:
        f.write('Delta: ' + str(post_cov - pre_cov) + '\n')
print('Report generated')
PY

# run simple linters and type checks
pip install mypy flake8 >/dev/null || true
mypy Project_A_Monolith/src || true
mypy Project_B_Refactored/src || true
flake8 Project_A_Monolith/src || true
flake8 Project_B_Refactored/src || true

# generate simple aggregate metrics
python scripts/compare_results.py || true

echo 'Done'
