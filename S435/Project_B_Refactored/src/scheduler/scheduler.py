"""
Simple in-memory scheduler for notifications. Start/stop and keep a queue of scheduled jobs
"""
from datetime import datetime
import threading
import time
from typing import Any, Dict, List, Optional

SCHEDULED: List[Dict[str, Any]] = []
NOTIFICATIONS: List[Dict[str, Any]] = []

_stop_event = threading.Event()
_worker: Optional[threading.Thread] = None


def schedule_notification(task_id: str, when: datetime):
    SCHEDULED.append({'id': str(task_id)+'-'+str(len(SCHEDULED)), 'task_id': task_id, 'when': when.isoformat()})


def remove_jobs_for_task(task_id: str):
    global SCHEDULED
    SCHEDULED = [j for j in SCHEDULED if j['task_id'] != task_id]


def get_notifications() -> List[Dict[str, Any]]:
    return NOTIFICATIONS


def get_scheduled() -> List[Dict[str, Any]]:
    return SCHEDULED


def _loop(stop_event: threading.Event):
    while not stop_event.is_set():
        now = datetime.utcnow()
        jobs = [j for j in list(SCHEDULED) if datetime.fromisoformat(j['when']) <= now]
        for j in jobs:
            NOTIFICATIONS.append({'task_id': j['task_id'], 'time': datetime.utcnow().isoformat()})
            try:
                SCHEDULED.remove(j)
            except ValueError:
                pass
        time.sleep(0.5)


def start():
    global _worker
    if _worker is None or not _worker.is_alive():
        _stop_event.clear()
        _worker = threading.Thread(target=_loop, args=(_stop_event,))
        _worker.daemon = True
        _worker.start()


def stop():
    _stop_event.set()
    if _worker:
        _worker.join(timeout=2)

