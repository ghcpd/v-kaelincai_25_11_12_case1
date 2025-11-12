from typing import Dict, Any, List
import threading
import time
from datetime import datetime

class Scheduler:
    def __init__(self):
        self.jobs: List[Dict[str, Any]] = []
        self.queue: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._running = False

    def start(self):
        if not self._running:
            self._running = True
            self._thread.start()

    def stop(self):
        self._running = False

    def schedule(self, task_id: str, notify_at: str, payload: Dict[str, Any]):
        with self._lock:
            self.jobs.append({'task_id': task_id, 'notify_at': notify_at, 'payload': payload})

    def list_jobs(self):
        with self._lock:
            return list(self.jobs)

    def _poll_loop(self):
        while self._running:
            now = datetime.utcnow()
            with self._lock:
                due = [j for j in self.jobs if datetime.fromisoformat(j['notify_at']) <= now]
                for j in due:
                    self.queue.append({'task_id': j['task_id'], 'payload': j['payload']})
                    self.jobs.remove(j)
            time.sleep(0.5)

    def get_queue(self):
        with self._lock:
            q = list(self.queue)
            self.queue.clear()
        return q

