"""
Project B - Task Service Layer

Contains business logic for task operations, separated from API and data layers.
"""

import logging
from typing import Dict, Any, List, Optional, Tuple

from ..utils import (
    generate_id, get_current_timestamp, TaskValidator, ValidationError
)
from ..repositories import (
    TaskRepository, NotificationRepository, JobRepository, AuditRepository
)
from ..scheduler import SchedulerService, NotificationService


logger = logging.getLogger(__name__)


class TaskService:
    """Service for task operations."""
    
    def __init__(self):
        self.task_repo = TaskRepository()
        self.notif_repo = NotificationRepository()
        self.job_repo = JobRepository()
        self.audit_repo = AuditRepository()
        self.scheduler = SchedulerService()
        self.notification_service = NotificationService()
    
    def create_task(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new task.
        
        Args:
            payload: Task creation payload
            
        Returns:
            Created task
            
        Raises:
            ValidationError: If validation fails
        """
        # Validate
        validated = TaskValidator.validate_create_payload(payload)
        
        # Generate IDs
        task_id = generate_id()
        now = get_current_timestamp()
        
        # Create task in repository
        task = self.task_repo.create_task(
            task_id=task_id,
            title=validated['title'],
            description=validated['description'],
            due_date=validated['due_date'],
            assignees=validated['assignees'],
            created_at=now,
            created_by=validated['created_by'],
            priority=validated['priority'],
            metadata=validated['metadata'],
            attachments=validated['attachments']
        )
        
        # Log audit entry
        self.audit_repo.create_entry(
            generate_id(), 'CREATE', task_id, validated['created_by'], now,
            {'title': task['title']}
        )
        
        # Schedule notifications for assignees
        if task['due_date'] and task['assignees']:
            for assignee in task['assignees']:
                notif_id = generate_id()
                notif = self.notif_repo.create_notification(
                    notif_id, task_id, 'task_assigned', assignee, 
                    task['due_date'], now
                )
                self.notification_service.enqueue_notification(notif)
        
        logger.info(f"Task created: {task_id}")
        return task
    
    def get_task(self, task_id: str) -> Dict[str, Any]:
        """
        Get a task by ID.
        
        Args:
            task_id: Task ID
            
        Returns:
            Task data
            
        Raises:
            ValueError: If task not found
        """
        task = self.task_repo.get_task(task_id)
        if not task:
            raise ValueError(f'task not found')
        logger.info(f"Task retrieved: {task_id}")
        return task
    
    def list_tasks(self, status: Optional[str] = None,
                  assigned_to: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        List tasks.
        
        Args:
            status: Optional status filter
            assigned_to: Optional assignee filter
            
        Returns:
            List of tasks
        """
        tasks = self.task_repo.list_tasks(status)
        
        if assigned_to:
            tasks = [t for t in tasks if assigned_to in t['assignees']]
        
        logger.info(f"Listed {len(tasks)} tasks")
        return tasks
    
    def update_task(self, task_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update a task.
        
        Args:
            task_id: Task ID
            payload: Update payload
            
        Returns:
            Updated task
            
        Raises:
            ValidationError: If validation fails
            ValueError: If task not found
        """
        # Check exists
        if not self.task_repo.get_task(task_id):
            raise ValueError('task not found')
        
        # Validate updates
        updates = TaskValidator.validate_update_payload(payload)
        
        # Update task
        task = self.task_repo.update_task(task_id, updates)
        
        # Log audit
        self.audit_repo.create_entry(
            generate_id(), 'UPDATE', task_id, 'system', 
            get_current_timestamp(), updates
        )
        
        logger.info(f"Task updated: {task_id}")
        return task
    
    def delete_task(self, task_id: str):
        """
        Delete a task and related data.
        
        Args:
            task_id: Task ID
            
        Raises:
            ValueError: If task not found
        """
        if not self.task_repo.delete_task(task_id):
            raise ValueError('task not found')
        
        # Clean up related data
        self.notif_repo.delete_notifications_for_task(task_id)
        self.job_repo.delete_jobs_for_task(task_id)
        
        # Log audit
        self.audit_repo.create_entry(
            generate_id(), 'DELETE', task_id, 'system',
            get_current_timestamp(), {}
        )
        
        logger.info(f"Task deleted: {task_id}")
    
    def duplicate_task(self, task_id: str, 
                      include_attachments: bool = True) -> Dict[str, Any]:
        """
        Duplicate a task.
        
        Args:
            task_id: Source task ID
            include_attachments: Whether to copy attachments
            
        Returns:
            New duplicated task
            
        Raises:
            ValueError: If source task not found
        """
        # Get source task
        source = self.task_repo.get_task(task_id)
        if not source:
            raise ValueError('source task not found')
        
        # Create new task
        new_task_id = generate_id()
        now = get_current_timestamp()
        
        # Prepare metadata
        new_metadata = source['metadata'].copy()
        new_metadata['duplicated_from'] = task_id
        new_metadata['duplication_time'] = now
        
        # Copy attachments if requested
        new_attachments = source['attachments'].copy() if include_attachments else []
        
        # Create new task
        new_task = self.task_repo.create_task(
            task_id=new_task_id,
            title=f"{source['title']} (copy)",
            description=source['description'],
            due_date=source['due_date'],
            assignees=source['assignees'],
            created_at=now,
            created_by=source['created_by'],
            priority=source['priority'],
            metadata=new_metadata,
            attachments=new_attachments
        )
        
        # Duplicate scheduled jobs
        jobs = self.job_repo.get_jobs(task_id)
        for job in jobs:
            self.job_repo.create_job(
                generate_id(), new_task_id, job['job_type'],
                job['scheduled_time'], now
            )
        
        # Duplicate notifications
        notifs = self.notif_repo.get_notifications(task_id)
        for notif in notifs:
            new_notif = self.notif_repo.create_notification(
                generate_id(), new_task_id, notif['type'],
                notif['recipient'], notif['scheduled_time'], now
            )
            self.notification_service.enqueue_notification(new_notif)
        
        # Log audit
        self.audit_repo.create_entry(
            generate_id(), 'DUPLICATE', new_task_id, 'system', now,
            {'source_task_id': task_id}
        )
        
        logger.info(f"Task duplicated: {task_id} -> {new_task_id}")
        return new_task
    
    def get_task_notifications(self, task_id: str) -> List[Dict[str, Any]]:
        """Get all notifications for a task."""
        return self.notif_repo.get_notifications(task_id)
    
    def get_task_audit_log(self, task_id: str) -> List[Dict[str, Any]]:
        """Get audit log for a task."""
        return self.audit_repo.get_entries(task_id)
    
    def get_scheduled_jobs(self, task_id: str) -> List[Dict[str, Any]]:
        """Get scheduled jobs for a task."""
        return self.job_repo.get_jobs(task_id)
