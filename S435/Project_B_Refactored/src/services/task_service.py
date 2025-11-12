from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import uuid

from src.repositories import task_repo
from src.scheduler import scheduler


def create_task(payload: Dict[str, Any]) -> Dict[str, Any]:
    title = payload['title']
    due = payload.get('due', datetime.utcnow().isoformat())
    assignees = payload.get('assignees', [])
    attachments = payload.get('attachments', [])
    metadata = payload.get('metadata', {})
    notify = payload.get('notify', True)
    description = payload.get('description', '')
    task_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    task = {
        'id': task_id,
        'title': title,
        'description': description,
        'due': due,
        'assignees': assignees,
        'attachments': attachments,
        'metadata': metadata,
        'notify': notify,
        'created_at': now,
        'updated_at': now
    }
    task_repo.insert_task(task)
    if notify:
        # schedule: due - 1 minute
        try:
            dt_due = datetime.fromisoformat(due)
        except Exception:
            dt_due = datetime.utcnow()
        scheduler.schedule_notification(task_id, dt_due - timedelta(minutes=1))
    return task


def get_task(task_id: str) -> Optional[Dict[str, Any]]:
    return task_repo.get_task_by_id(task_id)


def update_task(task_id: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return task_repo.update_task(task_id, payload)


def delete_task(task_id: str) -> bool:
    # unschedule
    scheduler.remove_jobs_for_task(task_id)
    return task_repo.delete_task(task_id)


def duplicate_task(task_id: str) -> Optional[Dict[str, Any]]:
    task = get_task(task_id)
    if not task:
        return None
    new_task_payload = {k: task[k] for k in ['title', 'due', 'assignees', 'attachments', 'metadata', 'notify', 'description'] if k in task}
    new_task_payload['title'] = task['title'] + ' (copy)'
    return create_task(new_task_payload)

