#!/usr/bin/env bash
set -e
# Run Project A tests
pushd Project_A_Monolith
./run_tests.sh
popd
# Run Project B tests
pushd Project_B_Refactored
./run_tests.sh
popd
# Collect results
python - <<'PY'
import json,glob,os, subprocess
results = {}
for proj in ['Project_A_Monolith','Project_B_Refactored']:
    rfile = os.path.join(proj,'results', 'results_pre.json') if proj == 'Project_A_Monolith' else os.path.join(proj,'results','results_post.json')
    if os.path.exists(rfile):
        with open(rfile) as f: r = json.load(f)
    else:
        r = {'missing': True}
    # add coverage if exists
    cov = os.path.join(proj,'results','coverage_pre.xml') if proj == 'Project_A_Monolith' else os.path.join(proj,'results','coverage_post.xml')
    if os.path.exists(cov): r['coverage'] = True
    # compute line counts
    if proj == 'Project_A_Monolith':
        src = os.path.join(proj,'src','tasks_service.py')
        if os.path.exists(src): r['lines'] = sum(1 for _ in open(src,'r'))
    else:
        # count lines across src
        total = 0
        for fpath in glob.glob(os.path.join(proj,'src','**','*.py'), recursive=True):
            total += sum(1 for _ in open(fpath,'r'))
        r['lines'] = total
    results[proj] = r
with open('results/aggregated_results.json','w') as f:
    json.dump(results,f,indent=2)
# generate markdown compare
with open('compare_report.md','w') as f:
    f.write('# Compare Report\n\n')
    pre = results['Project_A_Monolith']
    post = results['Project_B_Refactored']
    f.write('## Summary\n')
    f.write('- Project A lines: {}\n'.format(pre.get('lines')))
    f.write('- Project B lines: {}\n'.format(post.get('lines')))
    f.write('\n')
    f.write('## Results\n')
    f.write('Pre:\n')
    f.write(str(pre) + '\n\n')
    f.write('Post:\n')
    f.write(str(post) + '\n')
print('Comparison written')
PY
