import threading
import time
from typing import Optional

class Scheduler:
    def __init__(self, repo, interval: float = 0.1):
        self.repo = repo
        self.interval = interval
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)

    def _run(self):
        while self._running:
            try:
                processed = self.repo.process_scheduled_jobs()
            except Exception as e:
                print('Scheduler error:', e)
            time.sleep(self.interval)

