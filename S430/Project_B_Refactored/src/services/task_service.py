import uuid
from typing import Dict, Any, Optional
from ..repositories.task_repo import TaskRepository
from ..scheduler.scheduler import Scheduler
from ..utils.validators import validate_task_payload

class TaskService:
    def __init__(self, repo: TaskRepository, scheduler: Scheduler):
        self.repo = repo
        self.scheduler = scheduler

    def create(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        validate_task_payload(payload)
        task_id = str(uuid.uuid4())
        self.repo.insert(task_id, payload['title'], payload.get('description', ''), payload.get('due', None), payload.get('metadata', {}), payload.get('attachments', []))
        if 'schedule_notification' in payload:
            self.scheduler.schedule(task_id, payload['schedule_notification'], {'task_id': task_id})
        return {'status': 201, 'task_id': task_id}

    def get(self, task_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get(task_id)

    def update(self, task_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        updated = self.repo.update(task_id, **payload)
        if payload.get('reschedule_notification'):
            # remove previous schedule for id and add new
            self.scheduler.jobs[:] = [j for j in self.scheduler.jobs if j['task_id'] != task_id]
            self.scheduler.schedule(task_id, payload['reschedule_notification'], {'task_id': task_id})
        return {'status': 200 if updated else 404}

    def delete(self, task_id: str) -> Dict[str, Any]:
        self.repo.delete(task_id)
        # clear schedule
        self.scheduler.jobs[:] = [j for j in self.scheduler.jobs if j['task_id'] != task_id]
        return {'status': 204}

    def duplicate(self, task_id: str) -> Dict[str, Any]:
        existing = self.repo.get(task_id)
        if not existing:
            return {'status': 404}
        new_id = str(uuid.uuid4())
        self.repo.insert(new_id, existing['title'], existing['description'], existing['due'], existing['metadata'], existing['attachments'])
        # duplicate job
        for j in self.scheduler.list_jobs():
            if j['task_id'] == task_id:
                self.scheduler.schedule(new_id, j['notify_at'], j['payload'])
        return {'status': 201, 'task_id': new_id}

