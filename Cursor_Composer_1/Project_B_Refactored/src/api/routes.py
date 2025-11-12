"""
API layer - HTTP handlers and route definitions.
Handles request/response formatting and delegates to service layer.
"""

from typing import Dict, Any, Tuple, Optional

from ..services.task_service import TaskService


class TaskAPI:
    """API handlers for task operations."""
    
    def __init__(self, task_service: TaskService):
        """Initialize API with task service."""
        self.task_service = task_service
    
    def handle_create_task(self, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
        """Handle POST /tasks request."""
        result = self.task_service.create_task(request_data)
        status_code = result.pop('status_code', 500)
        return result, status_code
    
    def handle_get_task(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """Handle GET /tasks/{task_id} request."""
        result = self.task_service.get_task(task_id)
        status_code = result.pop('status_code', 500)
        return result, status_code
    
    def handle_update_task(self, task_id: str, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
        """Handle PUT /tasks/{task_id} request."""
        result = self.task_service.update_task(task_id, request_data)
        status_code = result.pop('status_code', 500)
        return result, status_code
    
    def handle_delete_task(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """Handle DELETE /tasks/{task_id} request."""
        result = self.task_service.delete_task(task_id)
        status_code = result.pop('status_code', 500)
        return result, status_code
    
    def handle_list_tasks(self, query_params: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
        """Handle GET /tasks request."""
        result = self.task_service.list_tasks(query_params)
        status_code = result.pop('status_code', 500)
        return result, status_code
    
    def handle_duplicate_task(self, task_id: str, request_data: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
        """Handle POST /tasks/{task_id}/duplicate request."""
        new_title = None
        if request_data and 'title' in request_data:
            new_title = request_data['title']
        result = self.task_service.duplicate_task(task_id, new_title)
        status_code = result.pop('status_code', 500)
        return result, status_code
    
    def handle_add_attachment(self, task_id: str, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
        """Handle POST /tasks/{task_id}/attachments request."""
        filename = request_data.get('filename')
        file_size = request_data.get('file_size', 0)
        
        if not filename:
            return {"error": "Filename is required", "status_code": 400}, 400
        
        result = self.task_service.add_attachment(task_id, filename, file_size)
        status_code = result.pop('status_code', 500)
        return result, status_code
    
    def handle_get_attachments(self, task_id: str) -> Tuple[Dict[str, Any], int]:
        """Handle GET /tasks/{task_id}/attachments request."""
        result = self.task_service.get_attachments(task_id)
        status_code = result.pop('status_code', 500)
        return result, status_code
    
    def handle_delete_attachment(self, task_id: str, attachment_id: str) -> Tuple[Dict[str, Any], int]:
        """Handle DELETE /tasks/{task_id}/attachments/{attachment_id} request."""
        result = self.task_service.delete_attachment(task_id, attachment_id)
        status_code = result.pop('status_code', 500)
        return result, status_code
    
    def handle_search_tasks(self, query: str, query_params: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
        """Handle GET /tasks/search?q=... request."""
        result = self.task_service.search_tasks(query, query_params)
        status_code = result.pop('status_code', 500)
        return result, status_code
    
    def handle_get_statistics(self, query_params: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], int]:
        """Handle GET /tasks/statistics request."""
        result = self.task_service.get_statistics(query_params)
        status_code = result.pop('status_code', 500)
        return result, status_code

