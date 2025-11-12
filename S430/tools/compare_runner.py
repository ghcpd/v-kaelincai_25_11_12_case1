import json
import os
import sys
sys.path.insert(0, os.path.abspath('Project_A_Monolith'))
sys.path.insert(0, os.path.abspath('Project_B_Refactored'))
from Project_A_Monolith.src import tasks_service as monolith
from Project_B_Refactored.src.repositories.task_repo import TaskRepository
from Project_B_Refactored.src.scheduler.scheduler import Scheduler
from Project_B_Refactored.src.services.task_service import TaskService

# Load canonical test_data
DATA = json.load(open('test_data.json'))

# prepare monolith env
if os.path.exists(monolith.DB_PATH):
    os.remove(monolith.DB_PATH)
# prepare refactored
repo = TaskRepository('refactor_tasks.db')
if os.path.exists(repo.db_path):
    os.remove(repo.db_path)
repo = TaskRepository('refactor_tasks.db')
sched = Scheduler()
sched.start()
svc = TaskService(repo, sched)

results = {'cases': []}
for case in DATA:
    name = case['name']
    if name == 'concurrent_creates':
        # monolith
        mon_created = []
        for p in case['input']:
            mon_created.append(monolith.create_task(p))
        # refactor
        ref_created = []
        for p in case['input']:
            ref_created.append(svc.create(p))
        results['cases'].append({'name': name, 'monolith': mon_created, 'refactor': ref_created})
    else:
        mon_r = monolith.create_task(case['input'])
        ref_r = svc.create(case['input'])
        results['cases'].append({'name': name, 'monolith': mon_r, 'refactor': ref_r})

open('results/compare_results.json', 'w').write(json.dumps(results, indent=2))
print('compare saved to results/compare_results.json')
