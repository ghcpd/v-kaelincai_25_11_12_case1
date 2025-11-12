"""
Service layer for task business logic.
Handles business rules and orchestrates repository and scheduler operations.
"""

import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

from ..repositories.task_repo import TaskRepository, AttachmentRepository, NotificationRepository
from ..scheduler.scheduler import NotificationService
from ..utils.types import Task, Attachment, Notification, TaskFilters, TaskStatistics
from ..utils.validators import validate_task_data, sanitize_task_data


class TaskService:
    """Service for task business logic."""
    
    def __init__(self, task_repo: TaskRepository, attachment_repo: AttachmentRepository,
                 notification_repo: NotificationRepository, notification_service: NotificationService):
        """Initialize task service with dependencies."""
        self.task_repo = task_repo
        self.attachment_repo = attachment_repo
        self.notification_repo = notification_repo
        self.notification_service = notification_service
    
    def create_task(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new task."""
        # Validate input
        is_valid, error_msg = validate_task_data(data)
        if not is_valid:
            return {"error": error_msg, "status_code": 400}
        
        # Sanitize data
        data = sanitize_task_data(data)
        
        # Create task object
        task_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        
        task = Task(
            task_id=task_id,
            title=data['title'],
            description=data.get('description', ''),
            due_date=data.get('due_date'),
            status=data.get('status', 'pending'),
            priority=data.get('priority', 'medium'),
            created_at=now,
            updated_at=now,
            assignees=data.get('assignees', []),
            tags=data.get('tags', []),
            metadata=data.get('metadata', {})
        )
        
        try:
            # Save to repository
            task = self.task_repo.create_task(task)
            
            # Schedule notifications if due date is set
            if task.due_date:
                self._schedule_task_notifications(task.task_id, task.due_date)
            
            result = task.to_dict()
            result["status_code"] = 201
            return result
        except Exception as e:
            return {"error": f"Internal server error: {str(e)}", "status_code": 500}
    
    def get_task(self, task_id: str) -> Dict[str, Any]:
        """Get a task by ID."""
        task = self.task_repo.get_task(task_id)
        if not task:
            return {"error": "Task not found", "status_code": 404}
        
        result = task.to_dict()
        result["status_code"] = 200
        return result
    
    def update_task(self, task_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing task."""
        # Check if task exists
        existing_task = self.task_repo.get_task(task_id)
        if not existing_task:
            return {"error": "Task not found", "status_code": 404}
        
        # Validate update data
        is_valid, error_msg = validate_task_data(data)
        if not is_valid:
            return {"error": error_msg, "status_code": 400}
        
        # Sanitize data
        data = sanitize_task_data(data)
        
        # Prepare updates
        updates = {}
        for key in ['title', 'description', 'due_date', 'status', 'priority', 'assignees', 'tags', 'metadata']:
            if key in data:
                updates[key] = data[key]
        
        # Reschedule notifications if due date changed
        if 'due_date' in updates and updates['due_date']:
            self._schedule_task_notifications(task_id, updates['due_date'])
        
        try:
            updated_task = self.task_repo.update_task(task_id, updates)
            if not updated_task:
                return {"error": "Task not found", "status_code": 404}
            
            result = updated_task.to_dict()
            result["status_code"] = 200
            return result
        except Exception as e:
            return {"error": f"Internal server error: {str(e)}", "status_code": 500}
    
    def delete_task(self, task_id: str) -> Dict[str, Any]:
        """Delete a task."""
        if not self.task_repo.task_exists(task_id):
            return {"error": "Task not found", "status_code": 404}
        
        try:
            # Cancel scheduled notifications
            self.notification_service.cancel_notifications(task_id)
            
            # Delete task
            success = self.task_repo.delete_task(task_id)
            if not success:
                return {"error": "Task not found", "status_code": 404}
            
            return {"message": "Task deleted successfully", "status_code": 200}
        except Exception as e:
            return {"error": f"Internal server error: {str(e)}", "status_code": 500}
    
    def list_tasks(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """List tasks with optional filters."""
        try:
            task_filters = TaskFilters(**filters) if filters else None
            tasks = self.task_repo.list_tasks(task_filters)
            
            return {
                "tasks": [task.to_dict() for task in tasks],
                "count": len(tasks),
                "status_code": 200
            }
        except Exception as e:
            return {"error": f"Internal server error: {str(e)}", "status_code": 500}
    
    def duplicate_task(self, task_id: str, new_title: Optional[str] = None) -> Dict[str, Any]:
        """Duplicate an existing task with all attachments and metadata."""
        # Get original task
        original_task = self.task_repo.get_task(task_id)
        if not original_task:
            return {"error": "Task not found", "status_code": 404}
        
        # Prepare new task data
        new_task_data = {
            "title": new_title or f"{original_task.title} (Copy)",
            "description": original_task.description,
            "due_date": original_task.due_date,
            "status": "pending",
            "priority": original_task.priority,
            "assignees": original_task.assignees.copy(),
            "tags": original_task.tags.copy(),
            "metadata": original_task.metadata.copy()
        }
        
        # Create new task
        result = self.create_task(new_task_data)
        if 'error' in result:
            return result
        
        new_task_id = result['task_id']
        
        # Copy attachments
        try:
            original_attachments = self.attachment_repo.get_attachments(task_id)
            for orig_attachment in original_attachments:
                new_attachment = Attachment(
                    attachment_id=str(uuid.uuid4()),
                    task_id=new_task_id,
                    filename=orig_attachment.filename,
                    file_size=orig_attachment.file_size,
                    uploaded_at=datetime.utcnow().isoformat()
                )
                self.attachment_repo.create_attachment(new_attachment)
            
            # Update attachment count
            self.task_repo.update_task(new_task_id, {"attachment_count": len(original_attachments)})
            
            # Copy scheduled notifications
            original_notifications = self.notification_repo.get_notifications(task_id)
            for orig_notif in original_notifications:
                if not orig_notif.sent:
                    new_notification_id = str(uuid.uuid4())
                    new_notif = Notification(
                        notification_id=new_notification_id,
                        task_id=new_task_id,
                        notification_type=orig_notif.notification_type,
                        scheduled_time=orig_notif.scheduled_time,
                        sent=False,
                        created_at=datetime.utcnow().isoformat()
                    )
                    self.notification_repo.create_notification(new_notif)
                    self.notification_service.schedule_notification(
                        new_notification_id, new_task_id,
                        orig_notif.notification_type, orig_notif.scheduled_time
                    )
            
            # Return duplicated task
            return self.get_task(new_task_id)
        except Exception as e:
            return {"error": f"Internal server error: {str(e)}", "status_code": 500}
    
    def add_attachment(self, task_id: str, filename: str, file_size: int) -> Dict[str, Any]:
        """Add an attachment to a task."""
        if not self.task_repo.task_exists(task_id):
            return {"error": "Task not found", "status_code": 404}
        
        if not filename or not isinstance(filename, str):
            return {"error": "Filename is required and must be a string", "status_code": 400}
        
        if not isinstance(file_size, int) or file_size < 0:
            return {"error": "File size must be a non-negative integer", "status_code": 400}
        
        try:
            attachment = Attachment(
                attachment_id=str(uuid.uuid4()),
                task_id=task_id,
                filename=filename,
                file_size=file_size,
                uploaded_at=datetime.utcnow().isoformat()
            )
            
            attachment = self.attachment_repo.create_attachment(attachment)
            
            # Update attachment count
            task = self.task_repo.get_task(task_id)
            if task:
                self.task_repo.update_task(task_id, {"attachment_count": task.attachment_count + 1})
            
            result = attachment.to_dict()
            result["status_code"] = 201
            return result
        except Exception as e:
            return {"error": f"Internal server error: {str(e)}", "status_code": 500}
    
    def get_attachments(self, task_id: str) -> Dict[str, Any]:
        """Get all attachments for a task."""
        if not self.task_repo.task_exists(task_id):
            return {"error": "Task not found", "status_code": 404}
        
        try:
            attachments = self.attachment_repo.get_attachments(task_id)
            return {
                "attachments": [att.to_dict() for att in attachments],
                "count": len(attachments),
                "status_code": 200
            }
        except Exception as e:
            return {"error": f"Internal server error: {str(e)}", "status_code": 500}
    
    def delete_attachment(self, task_id: str, attachment_id: str) -> Dict[str, Any]:
        """Delete an attachment from a task."""
        if not self.task_repo.task_exists(task_id):
            return {"error": "Task not found", "status_code": 404}
        
        try:
            success = self.attachment_repo.delete_attachment(attachment_id)
            if not success:
                return {"error": "Attachment not found", "status_code": 404}
            
            # Update attachment count
            task = self.task_repo.get_task(task_id)
            if task:
                self.task_repo.update_task(task_id, {"attachment_count": max(0, task.attachment_count - 1)})
            
            return {"message": "Attachment deleted successfully", "status_code": 200}
        except Exception as e:
            return {"error": f"Internal server error: {str(e)}", "status_code": 500}
    
    def search_tasks(self, query: str, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Search tasks by title or description."""
        if not query or not isinstance(query, str):
            return {"error": "Query string is required", "status_code": 400}
        
        try:
            task_filters = TaskFilters(**filters) if filters else None
            tasks = self.task_repo.search_tasks(query, task_filters)
            
            return {
                "tasks": [task.to_dict() for task in tasks],
                "count": len(tasks),
                "query": query,
                "status_code": 200
            }
        except Exception as e:
            return {"error": f"Internal server error: {str(e)}", "status_code": 500}
    
    def get_statistics(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Get task statistics."""
        try:
            task_filters = TaskFilters(**filters) if filters else None
            stats = self.task_repo.get_task_statistics(task_filters)
            
            result = stats.to_dict()
            result["status_code"] = 200
            return result
        except Exception as e:
            return {"error": f"Internal server error: {str(e)}", "status_code": 500}
    
    def _schedule_task_notifications(self, task_id: str, due_date: str):
        """Schedule notifications for a task based on due date."""
        try:
            due_dt = datetime.strptime(due_date, '%Y-%m-%d')
            
            # Schedule reminder 1 day before
            reminder_time = (due_dt - timedelta(days=1)).isoformat()
            reminder_id = str(uuid.uuid4())
            reminder_notif = Notification(
                notification_id=reminder_id,
                task_id=task_id,
                notification_type='reminder',
                scheduled_time=reminder_time,
                sent=False,
                created_at=datetime.utcnow().isoformat()
            )
            self.notification_repo.create_notification(reminder_notif)
            self.notification_service.schedule_notification(reminder_id, task_id, "reminder", reminder_time)
            
            # Schedule due date notification
            due_time = due_dt.isoformat()
            due_id = str(uuid.uuid4())
            due_notif = Notification(
                notification_id=due_id,
                task_id=task_id,
                notification_type='due_date',
                scheduled_time=due_time,
                sent=False,
                created_at=datetime.utcnow().isoformat()
            )
            self.notification_repo.create_notification(due_notif)
            self.notification_service.schedule_notification(due_id, task_id, "due_date", due_time)
            
            # Update task notification flag
            self.task_repo.update_task(task_id, {"notification_scheduled": True})
        except Exception as e:
            # Log error but don't fail task creation
            import logging
            logging.error(f"Error scheduling notifications: {e}")

