"""
Project B - Scheduler Service

Manages background job scheduling and execution.
"""

import threading
from typing import List, Dict, Any, Optional

from ..utils import generate_id, get_current_timestamp
from ..repositories import JobRepository, DatabaseConnection


class SchedulerService:
    """Manages scheduled jobs."""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance.jobs = []
                    cls._instance.job_repo = JobRepository()
        return cls._instance
    
    def schedule_job(self, task_id: str, job_type: str, 
                    scheduled_time: str) -> str:
        """
        Schedule a background job.
        
        Args:
            task_id: ID of the task
            job_type: Type of job to schedule
            scheduled_time: When to execute the job
            
        Returns:
            Job ID
        """
        job_id = generate_id()
        created_at = get_current_timestamp()
        
        job = self.job_repo.create_job(job_id, task_id, job_type, scheduled_time, created_at)
        self.jobs.append(job)
        
        return job_id
    
    def get_jobs(self, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get scheduled jobs."""
        if task_id:
            return [j for j in self.jobs if j['task_id'] == task_id]
        return self.jobs.copy()
    
    def mark_job_complete(self, job_id: str):
        """Mark a job as complete."""
        for job in self.jobs:
            if job['id'] == job_id:
                job['status'] = 'completed'
                self.job_repo.update_job_status(job_id, 'completed')
                break
    
    def clear(self):
        """Clear all jobs."""
        self.jobs = []


class NotificationService:
    """Manages notifications."""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance.notifications = []
        return cls._instance
    
    def enqueue_notification(self, notification: Dict[str, Any]):
        """Add notification to queue."""
        notification['enqueued_at'] = get_current_timestamp()
        self.notifications.append(notification)
    
    def get_all_notifications(self) -> List[Dict[str, Any]]:
        """Get all notifications."""
        return self.notifications.copy()
    
    def clear(self):
        """Clear all notifications."""
        self.notifications = []
