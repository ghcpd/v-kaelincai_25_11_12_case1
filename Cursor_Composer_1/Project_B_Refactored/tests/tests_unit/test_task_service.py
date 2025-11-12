"""
Unit tests for TaskService.
Tests business logic in isolation with mocked dependencies.
"""

import json
import os
import sys
import uuid
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from services.task_service import TaskService
from repositories.task_repo import TaskRepository, AttachmentRepository, NotificationRepository
from scheduler.scheduler import NotificationService
from utils.types import Task


class MockTaskRepository:
    """Mock task repository for testing."""
    
    def __init__(self):
        self.tasks = {}
    
    def create_task(self, task):
        self.tasks[task.task_id] = task
        return task
    
    def get_task(self, task_id):
        return self.tasks.get(task_id)
    
    def update_task(self, task_id, updates):
        task = self.tasks.get(task_id)
        if not task:
            return None
        for key, value in updates.items():
            setattr(task, key, value)
        return task
    
    def delete_task(self, task_id):
        if task_id in self.tasks:
            del self.tasks[task_id]
            return True
        return False
    
    def task_exists(self, task_id):
        return task_id in self.tasks
    
    def list_tasks(self, filters=None):
        return list(self.tasks.values())
    
    def search_tasks(self, query, filters=None):
        results = []
        for task in self.tasks.values():
            if query.lower() in task.title.lower() or query.lower() in task.description.lower():
                results.append(task)
        return results
    
    def get_task_statistics(self, filters=None):
        from utils.types import TaskStatistics
        return TaskStatistics(
            total=len(self.tasks),
            by_status={},
            by_priority={},
            with_due_date=0,
            with_attachments=0,
            overdue=0
        )


class MockAttachmentRepository:
    """Mock attachment repository for testing."""
    
    def __init__(self):
        self.attachments = {}
    
    def create_attachment(self, attachment):
        self.attachments[attachment.attachment_id] = attachment
        return attachment
    
    def get_attachments(self, task_id):
        return [att for att in self.attachments.values() if att.task_id == task_id]
    
    def delete_attachment(self, attachment_id):
        if attachment_id in self.attachments:
            del self.attachments[attachment_id]
            return True
        return False


class MockNotificationRepository:
    """Mock notification repository for testing."""
    
    def __init__(self):
        self.notifications = []
    
    def create_notification(self, notification):
        self.notifications.append(notification)
        return notification
    
    def get_notifications(self, task_id=None):
        if task_id:
            return [n for n in self.notifications if n.task_id == task_id]
        return self.notifications
    
    def mark_notification_sent(self, notification_id):
        for n in self.notifications:
            if n.notification_id == notification_id:
                n.sent = True


class MockNotificationService:
    """Mock notification service for testing."""
    
    def __init__(self):
        self.scheduled = []
    
    def schedule_notification(self, notification_id, task_id, notification_type, scheduled_time):
        self.scheduled.append({
            "notification_id": notification_id,
            "task_id": task_id,
            "notification_type": notification_type,
            "scheduled_time": scheduled_time
        })
    
    def cancel_notifications(self, task_id):
        self.scheduled = [s for s in self.scheduled if s['task_id'] != task_id]
    
    def clear_notifications(self):
        self.scheduled.clear()


class TestTaskService:
    """Unit tests for TaskService."""
    
    def setup_method(self):
        """Set up test environment."""
        self.task_repo = MockTaskRepository()
        self.attachment_repo = MockAttachmentRepository()
        self.notification_repo = MockNotificationRepository()
        self.notification_service = MockNotificationService()
        
        self.service = TaskService(
            task_repo=self.task_repo,
            attachment_repo=self.attachment_repo,
            notification_repo=self.notification_repo,
            notification_service=self.notification_service
        )
    
    def test_create_task_success(self):
        """Test successful task creation."""
        data = {
            "title": "Test Task",
            "description": "Test description",
            "priority": "high"
        }
        
        result = self.service.create_task(data)
        
        assert result["status_code"] == 201
        assert "task_id" in result
        assert result["title"] == "Test Task"
        assert result["priority"] == "high"
        assert result["status"] == "pending"  # Default
    
    def test_create_task_validation_error(self):
        """Test task creation with validation error."""
        data = {
            "title": 123  # Invalid type
        }
        
        result = self.service.create_task(data)
        
        assert result["status_code"] == 400
        assert "error" in result
    
    def test_get_task_success(self):
        """Test successful task retrieval."""
        # Create a task first
        data = {"title": "Test Task"}
        create_result = self.service.create_task(data)
        task_id = create_result["task_id"]
        
        # Get the task
        result = self.service.get_task(task_id)
        
        assert result["status_code"] == 200
        assert result["task_id"] == task_id
        assert result["title"] == "Test Task"
    
    def test_get_task_not_found(self):
        """Test getting non-existent task."""
        result = self.service.get_task("non-existent-id")
        
        assert result["status_code"] == 404
        assert "error" in result
    
    def test_update_task_success(self):
        """Test successful task update."""
        # Create a task first
        data = {"title": "Original Title"}
        create_result = self.service.create_task(data)
        task_id = create_result["task_id"]
        
        # Update the task
        update_data = {
            "title": "Updated Title",
            "status": "in_progress"
        }
        result = self.service.update_task(task_id, update_data)
        
        assert result["status_code"] == 200
        assert result["title"] == "Updated Title"
        assert result["status"] == "in_progress"
    
    def test_delete_task_success(self):
        """Test successful task deletion."""
        # Create a task first
        data = {"title": "Task to Delete"}
        create_result = self.service.create_task(data)
        task_id = create_result["task_id"]
        
        # Delete the task
        result = self.service.delete_task(task_id)
        
        assert result["status_code"] == 200
        assert "message" in result
        
        # Verify task is deleted
        get_result = self.service.get_task(task_id)
        assert get_result["status_code"] == 404


def run_tests():
    """Run all unit tests."""
    test_instance = TestTaskService()
    results = []
    
    test_methods = [m for m in dir(test_instance) if m.startswith('test_')]
    
    for test_method in test_methods:
        try:
            test_instance.setup_method()
            method = getattr(test_instance, test_method)
            method()
            results.append({"test": test_method, "status": "PASS"})
        except AssertionError as e:
            results.append({"test": test_method, "status": "FAIL", "error": str(e)})
        except Exception as e:
            results.append({"test": test_method, "status": "ERROR", "error": str(e)})
    
    return results


if __name__ == "__main__":
    results = run_tests()
    print(json.dumps(results, indent=2))
    
    passed = sum(1 for r in results if r["status"] == "PASS")
    total = len(results)
    print(f"\nTests passed: {passed}/{total}")

