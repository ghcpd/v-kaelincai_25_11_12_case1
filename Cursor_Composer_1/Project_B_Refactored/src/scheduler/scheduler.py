"""
Scheduler module for handling background jobs and notifications.
"""

import threading
import time
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
import logging

logger = logging.getLogger(__name__)


class Scheduler:
    """Background job scheduler."""
    
    def __init__(self):
        """Initialize the scheduler."""
        self._queue: List[Dict[str, Any]] = []
        self._scheduled_jobs: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._running = False
        self._worker_thread: Optional[threading.Thread] = None
        self._notification_handler: Optional[Callable] = None
    
    def start(self):
        """Start the scheduler worker."""
        if self._running:
            return
        
        self._running = True
        self._worker_thread = threading.Thread(target=self._worker, daemon=True)
        self._worker_thread.start()
        logger.info("Scheduler started")
    
    def stop(self):
        """Stop the scheduler worker."""
        self._running = False
        if self._worker_thread:
            self._worker_thread.join(timeout=2)
        logger.info("Scheduler stopped")
    
    def schedule_job(self, job: Dict[str, Any]):
        """Schedule a job."""
        with self._lock:
            self._queue.append(job)
            if 'notification_id' in job:
                self._scheduled_jobs[job['notification_id']] = job
    
    def cancel_jobs(self, task_id: str):
        """Cancel all jobs for a task."""
        with self._lock:
            self._queue[:] = [job for job in self._queue if job.get('task_id') != task_id]
            to_remove = [nid for nid, job in self._scheduled_jobs.items() if job.get('task_id') == task_id]
            for nid in to_remove:
                del self._scheduled_jobs[nid]
    
    def set_notification_handler(self, handler: Callable):
        """Set the notification handler callback."""
        self._notification_handler = handler
    
    def _worker(self):
        """Worker thread that processes scheduled jobs."""
        while self._running:
            try:
                now = datetime.utcnow()
                jobs_to_process = []
                
                with self._lock:
                    remaining_jobs = []
                    for job in self._queue:
                        scheduled_time = datetime.fromisoformat(job['scheduled_time'])
                        if scheduled_time <= now:
                            jobs_to_process.append(job)
                        else:
                            remaining_jobs.append(job)
                    self._queue[:] = remaining_jobs
                
                # Process jobs
                for job in jobs_to_process:
                    self._process_job(job)
                
                time.sleep(1)  # Check every second
            except Exception as e:
                logger.error(f"Scheduler error: {e}")
                time.sleep(1)
    
    def _process_job(self, job: Dict[str, Any]):
        """Process a scheduled job."""
        try:
            notification_id = job.get('notification_id')
            task_id = job.get('task_id')
            notification_type = job.get('notification_type')
            
            if self._notification_handler:
                self._notification_handler(task_id, notification_type)
            
            # Remove from scheduled jobs
            with self._lock:
                if notification_id and notification_id in self._scheduled_jobs:
                    del self._scheduled_jobs[notification_id]
        except Exception as e:
            logger.error(f"Error processing job: {e}")
    
    def get_queue_size(self) -> int:
        """Get the current queue size."""
        with self._lock:
            return len(self._queue)
    
    def get_scheduled_jobs_count(self) -> int:
        """Get the number of scheduled jobs."""
        with self._lock:
            return len(self._scheduled_jobs)
    
    def clear(self):
        """Clear all scheduled jobs."""
        with self._lock:
            self._queue.clear()
            self._scheduled_jobs.clear()


class NotificationService:
    """Service for managing notifications."""
    
    def __init__(self, scheduler: Scheduler):
        """Initialize notification service."""
        self.scheduler = scheduler
        self._notifications: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        self.scheduler.set_notification_handler(self._emit_notification)
    
    def schedule_notification(self, notification_id: str, task_id: str, 
                            notification_type: str, scheduled_time: str):
        """Schedule a notification."""
        job = {
            "notification_id": notification_id,
            "task_id": task_id,
            "notification_type": notification_type,
            "scheduled_time": scheduled_time,
            "created_at": datetime.utcnow().isoformat()
        }
        self.scheduler.schedule_job(job)
    
    def cancel_notifications(self, task_id: str):
        """Cancel all notifications for a task."""
        self.scheduler.cancel_jobs(task_id)
    
    def _emit_notification(self, task_id: str, notification_type: str):
        """Emit a notification."""
        notification = {
            "task_id": task_id,
            "notification_type": notification_type,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        with self._lock:
            self._notifications.append(notification)
        
        logger.info(f"Notification emitted: {notification_type} for task {task_id}")
    
    def get_notifications(self, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get notifications, optionally filtered by task_id."""
        with self._lock:
            if task_id:
                return [n for n in self._notifications if n['task_id'] == task_id]
            return self._notifications.copy()
    
    def clear_notifications(self):
        """Clear all notifications."""
        with self._lock:
            self._notifications.clear()

