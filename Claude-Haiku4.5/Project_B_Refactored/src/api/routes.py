"""
Project B - API Routes

HTTP API handlers and routing for task operations.
"""

import logging
from typing import Dict, Any, Optional, Tuple

from ..services import TaskService
from ..utils import ValidationError


logger = logging.getLogger(__name__)


class TaskAPIHandler:
    """Handles HTTP requests for task operations."""
    
    def __init__(self):
        self.service = TaskService()
    
    def create_task(self, payload: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
        """POST /tasks - Create a new task."""
        try:
            task = self.service.create_task(payload)
            return task, 201
        except ValidationError as e:
            return {'error': e.message}, 400
        except Exception as e:
            logger.error(f"Error creating task: {e}")
            return {'error': str(e)}, 500
    
    def get_task(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """GET /tasks/:id - Get a task by ID."""
        try:
            task = self.service.get_task(task_id)
            return task, 200
        except ValueError:
            return {'error': 'task not found'}, 404
        except Exception as e:
            logger.error(f"Error getting task: {e}")
            return {'error': str(e)}, 500
    
    def list_tasks(self, status: Optional[str] = None,
                   assigned_to: Optional[str] = None) -> Tuple[Dict[str, Any], int]:
        """GET /tasks - List all tasks."""
        try:
            tasks = self.service.list_tasks(status, assigned_to)
            return {'tasks': tasks, 'count': len(tasks)}, 200
        except Exception as e:
            logger.error(f"Error listing tasks: {e}")
            return {'error': str(e)}, 500
    
    def update_task(self, task_id: str, 
                   payload: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
        """PUT /tasks/:id - Update a task."""
        try:
            task = self.service.update_task(task_id, payload)
            return task, 200
        except ValueError:
            return {'error': 'task not found'}, 404
        except ValidationError as e:
            return {'error': e.message}, 400
        except Exception as e:
            logger.error(f"Error updating task: {e}")
            return {'error': str(e)}, 500
    
    def delete_task(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """DELETE /tasks/:id - Delete a task."""
        try:
            self.service.delete_task(task_id)
            return {'message': 'task deleted'}, 200
        except ValueError:
            return {'error': 'task not found'}, 404
        except Exception as e:
            logger.error(f"Error deleting task: {e}")
            return {'error': str(e)}, 500
    
    def duplicate_task(self, task_id: str,
                      payload: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
        """POST /tasks/:id/duplicate - Duplicate a task."""
        try:
            include_attachments = (payload or {}).get('include_attachments', True)
            task = self.service.duplicate_task(task_id, include_attachments)
            return task, 201
        except ValueError as e:
            return {'error': str(e)}, 404
        except Exception as e:
            logger.error(f"Error duplicating task: {e}")
            return {'error': str(e)}, 500
    
    def get_task_notifications(self, 
                              task_id: str) -> Tuple[Dict[str, Any], int]:
        """GET /tasks/:id/notifications - Get task notifications."""
        try:
            notifications = self.service.get_task_notifications(task_id)
            return {'notifications': notifications, 'count': len(notifications)}, 200
        except Exception as e:
            logger.error(f"Error getting notifications: {e}")
            return {'error': str(e)}, 500
    
    def get_task_audit_log(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """GET /tasks/:id/audit-log - Get task audit log."""
        try:
            entries = self.service.get_task_audit_log(task_id)
            return {'audit_log': entries, 'count': len(entries)}, 200
        except Exception as e:
            logger.error(f"Error getting audit log: {e}")
            return {'error': str(e)}, 500
    
    def get_scheduled_jobs(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """GET /tasks/:id/jobs - Get scheduled jobs for task."""
        try:
            jobs = self.service.get_scheduled_jobs(task_id)
            return {'jobs': jobs, 'count': len(jobs)}, 200
        except Exception as e:
            logger.error(f"Error getting jobs: {e}")
            return {'error': str(e)}, 500


class APIRouter:
    """Routes HTTP requests to appropriate handlers."""
    
    def __init__(self):
        self.handler = TaskAPIHandler()
    
    def route_request(self, method: str, endpoint: str,
                     payload: Optional[Dict] = None) -> Tuple[Dict[str, Any], int]:
        """Route HTTP request to appropriate handler."""
        
        if method == 'POST' and endpoint == '/tasks':
            return self.handler.create_task(payload or {})
        
        elif method == 'GET' and endpoint == '/tasks':
            status = payload.get('status') if payload else None
            assigned_to = payload.get('assigned_to') if payload else None
            return self.handler.list_tasks(status, assigned_to)
        
        elif method == 'GET' and endpoint.startswith('/tasks/'):
            if endpoint.endswith('/notifications'):
                task_id = endpoint.split('/')[2]
                return self.handler.get_task_notifications(task_id)
            elif endpoint.endswith('/audit-log'):
                task_id = endpoint.split('/')[2]
                return self.handler.get_task_audit_log(task_id)
            elif endpoint.endswith('/jobs'):
                task_id = endpoint.split('/')[2]
                return self.handler.get_scheduled_jobs(task_id)
            else:
                task_id = endpoint.split('/')[-1]
                return self.handler.get_task(task_id)
        
        elif method == 'PUT' and endpoint.startswith('/tasks/'):
            task_id = endpoint.split('/')[-1]
            return self.handler.update_task(task_id, payload or {})
        
        elif method == 'DELETE' and endpoint.startswith('/tasks/'):
            task_id = endpoint.split('/')[-1]
            return self.handler.delete_task(task_id)
        
        elif method == 'POST' and endpoint.startswith('/tasks/') and endpoint.endswith('/duplicate'):
            task_id = endpoint.split('/')[2]
            return self.handler.duplicate_task(task_id, payload)
        
        else:
            return {'error': 'not found'}, 404


# Global router instance
_router = APIRouter()


def handle_request(method: str, endpoint: str, 
                  payload: Optional[Dict] = None) -> Tuple[Dict[str, Any], int]:
    """Handle API request - entry point for testing."""
    return _router.route_request(method, endpoint, payload)


def reset_state():
    """Reset all state for testing."""
    from ..repositories import DatabaseConnection
    from ..scheduler import SchedulerService, NotificationService
    
    db = DatabaseConnection()
    if db.conn:
        db.close()
    DatabaseConnection._instance = None
    SchedulerService._instance = None
    NotificationService._instance = None
    
    # Reinitialize
    global _router
    _router = APIRouter()
