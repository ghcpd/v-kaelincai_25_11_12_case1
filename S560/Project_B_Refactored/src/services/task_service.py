from typing import List, Optional, Dict, Any
from repositories.task_repo import TaskRepository
from utils.types import TaskDTO

class TaskService:
    def __init__(self, repo: TaskRepository):
        self.repo = repo

    def create_task(self, payload: Dict[str, Any]) -> int:
        title = payload.get('title')
        due = payload.get('due')
        assignees = payload.get('assignees') or []
        notes = payload.get('notes')
        attachments = payload.get('attachments') or []
        schedule = payload.get('schedule')
        tid = self.repo.create_task(title, due, assignees, notes)
        for a in attachments:
            self.repo.add_attachment(tid, a.get('name', 'file'), a.get('content', ''))
        if schedule and schedule.get('notify_at'):
            self.repo.schedule_notification(tid, schedule['notify_at'])
        return tid

    def get_task(self, task_id: int):
        return self.repo.get_task(task_id)

    def update_task(self, task_id: int, payload: Dict[str, Any]):
        fields = {}
        for k in ['title','due','assignees','notes']:
            if k in payload:
                fields[k] = payload[k]
        return self.repo.update_task(task_id, fields)

    def delete_task(self, task_id: int):
        self.repo.delete_task(task_id)

    def duplicate_task(self, task_id: int, attachments=True, schedule=True):
        return self.repo.duplicate_task(task_id, duplicate_attachments=attachments, duplicate_schedule=schedule)

    def run_scheduler_once(self):
        return self.repo.process_scheduled_jobs()

