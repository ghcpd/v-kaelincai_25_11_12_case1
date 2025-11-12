import json
import os

def compare(pre_path='Project_A_Monolith/results/results_pre.json', post_path='Project_B_Refactored/results/results_post.json'):
    pre = json.load(open(pre_path))
    post = json.load(open(post_path))
    results = {'pre': pre, 'post': post, 'cases': []}
    pre_cases = {c['id']: c for c in pre['results']}
    post_cases = {c['id']: c for c in post['results']}
    for cid, p in pre_cases.items():
        q = post_cases.get(cid)
        results['cases'].append({'id': cid, 'pre_ok': p['ok'], 'post_ok': q['ok'] if q else None})
    with open('results/aggregated_metrics.json', 'w') as f:
        json.dump(results, f, indent=2)
    # simple report
def generate_markdown():
    r = json.load(open('results/aggregated_metrics.json'))
    lines = ['# Aggregated Report\n']
    for c in r['cases']:
        lines.append(f"- {c['id']}: pre_ok={c['pre_ok']}, post_ok={c['post_ok']}")
    open('compare_report.md', 'a').write('\n'.join(lines))

if __name__ == '__main__':
    compare()
    generate_markdown()

