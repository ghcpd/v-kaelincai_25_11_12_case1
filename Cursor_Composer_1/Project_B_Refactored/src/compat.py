"""
Compatibility layer to match Project A's interface.
This allows Project B tests to use the same interface as Project A.
"""

import os
from .main import create_task_service
from .repositories.task_repo import TaskRepository, AttachmentRepository, NotificationRepository
from .scheduler.scheduler import Scheduler, NotificationService

# Global instances
_task_api = None
_task_repo = None
_attachment_repo = None
_notification_repo = None
_scheduler = None
_notification_service = None


def _initialize():
    """Initialize all components."""
    global _task_api, _task_repo, _attachment_repo, _notification_repo, _scheduler, _notification_service
    
    db_path = os.getenv("DB_PATH", "tasks.db")
    
    # Create repositories
    _task_repo = TaskRepository(db_path)
    _attachment_repo = AttachmentRepository(db_path)
    _notification_repo = NotificationRepository(db_path)
    
    # Create scheduler and notification service
    _scheduler = Scheduler()
    _notification_service = NotificationService(_scheduler)
    _scheduler.start()
    
    # Create service and API
    from .services.task_service import TaskService
    from .api.routes import TaskAPI
    
    task_service = TaskService(
        task_repo=_task_repo,
        attachment_repo=_attachment_repo,
        notification_repo=_notification_repo,
        notification_service=_notification_service
    )
    
    _task_api = TaskAPI(task_service)


def handle_create_task(request_data):
    """Handle POST /tasks request."""
    if _task_api is None:
        _initialize()
    return _task_api.handle_create_task(request_data)


def handle_get_task(task_id):
    """Handle GET /tasks/{task_id} request."""
    if _task_api is None:
        _initialize()
    return _task_api.handle_get_task(task_id)


def handle_update_task(task_id, request_data):
    """Handle PUT /tasks/{task_id} request."""
    if _task_api is None:
        _initialize()
    return _task_api.handle_update_task(task_id, request_data)


def handle_delete_task(task_id):
    """Handle DELETE /tasks/{task_id} request."""
    if _task_api is None:
        _initialize()
    return _task_api.handle_delete_task(task_id)


def handle_list_tasks(query_params=None):
    """Handle GET /tasks request."""
    if _task_api is None:
        _initialize()
    return _task_api.handle_list_tasks(query_params)


def handle_duplicate_task(task_id, request_data=None):
    """Handle POST /tasks/{task_id}/duplicate request."""
    if _task_api is None:
        _initialize()
    return _task_api.handle_duplicate_task(task_id, request_data)


def handle_add_attachment(task_id, request_data):
    """Handle POST /tasks/{task_id}/attachments request."""
    if _task_api is None:
        _initialize()
    return _task_api.handle_add_attachment(task_id, request_data)


def handle_get_attachments(task_id):
    """Handle GET /tasks/{task_id}/attachments request."""
    if _task_api is None:
        _initialize()
    return _task_api.handle_get_attachments(task_id)


def handle_delete_attachment(task_id, attachment_id):
    """Handle DELETE /tasks/{task_id}/attachments/{attachment_id} request."""
    if _task_api is None:
        _initialize()
    return _task_api.handle_delete_attachment(task_id, attachment_id)


def reset_database():
    """Reset the database (for testing)."""
    global _task_repo
    if _task_repo is None:
        _initialize()
    _task_repo.reset_database()
    if _notification_service:
        _notification_service.clear_notifications()


def clear_notifications():
    """Clear all notifications (for testing)."""
    global _notification_service
    if _notification_service is None:
        _initialize()
    _notification_service.clear_notifications()


def start_scheduler():
    """Start the scheduler."""
    global _scheduler
    if _scheduler is None:
        _initialize()
    _scheduler.start()


def stop_scheduler():
    """Stop the scheduler."""
    global _scheduler
    if _scheduler:
        _scheduler.stop()


def get_notifications(task_id=None):
    """Get notifications."""
    global _notification_service
    if _notification_service is None:
        _initialize()
    return _notification_service.get_notifications(task_id)


def get_db_connection():
    """Get database connection (for compatibility)."""
    global _task_repo
    if _task_repo is None:
        _initialize()
    return _task_repo._get_connection()


# For compatibility with Project A tests
_db_connections = {}
_db_lock = None
_db_path = None

