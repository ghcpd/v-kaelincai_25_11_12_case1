"""
Integration tests for Project B - Refactored.
Tests the full stack with real repositories and scheduler.
"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from compat import (
    handle_create_task, handle_get_task, handle_update_task,
    handle_delete_task, handle_list_tasks, handle_duplicate_task,
    handle_add_attachment, handle_get_attachments, handle_delete_attachment,
    reset_database, clear_notifications, start_scheduler, stop_scheduler,
    get_notifications
)


class TestIntegration:
    """Integration tests for Project B."""
    
    def setup_method(self):
        """Set up test environment."""
        os.environ["DB_PATH"] = "test_tasks_refactored.db"
        reset_database()
        clear_notifications()
        start_scheduler()
    
    def teardown_method(self):
        """Clean up after tests."""
        stop_scheduler()
        reset_database()
        clear_notifications()
    
    def test_create_task_normal(self):
        """Test normal task creation."""
        payload = {
            "title": "Complete project documentation",
            "description": "Write comprehensive documentation",
            "due_date": "2025-11-15",
            "status": "pending",
            "priority": "high",
            "assignees": ["alice@example.com", "bob@example.com"],
            "tags": ["documentation", "priority"],
            "metadata": {"project": "refactor-eval", "estimated_hours": 8}
        }
        
        result, status_code = handle_create_task(payload)
        
        assert status_code == 201
        assert "task_id" in result
        assert result["title"] == payload["title"]
        assert result["status"] == payload["status"]
        assert result["priority"] == payload["priority"]
    
    def test_get_task_normal(self):
        """Test normal task retrieval."""
        # Create a task first
        payload = {"title": "Test Task"}
        result, status_code = handle_create_task(payload)
        task_id = result["task_id"]
        
        # Get the task
        result, status_code = handle_get_task(task_id)
        
        assert status_code == 200
        assert result["task_id"] == task_id
        assert result["title"] == payload["title"]
    
    def test_update_task_normal(self):
        """Test normal task update."""
        # Create a task first
        payload = {"title": "Original Title"}
        result, status_code = handle_create_task(payload)
        task_id = result["task_id"]
        
        # Update the task
        update_payload = {
            "title": "Updated Title",
            "status": "in_progress",
            "priority": "urgent"
        }
        result, status_code = handle_update_task(task_id, update_payload)
        
        assert status_code == 200
        assert result["title"] == update_payload["title"]
        assert result["status"] == update_payload["status"]
        assert result["priority"] == update_payload["priority"]
    
    def test_delete_task_normal(self):
        """Test normal task deletion."""
        # Create a task first
        payload = {"title": "Task to Delete"}
        result, status_code = handle_create_task(payload)
        task_id = result["task_id"]
        
        # Delete the task
        result, status_code = handle_delete_task(task_id)
        
        assert status_code == 200
        assert "message" in result
        
        # Verify task is deleted
        result, status_code = handle_get_task(task_id)
        assert status_code == 404
    
    def test_duplicate_task_preserves_metadata(self):
        """Test that duplicating a task preserves attachments, metadata, and notifications."""
        # Create original task
        payload = {
            "title": "Original Task",
            "description": "Task with attachments",
            "due_date": "2025-11-20",
            "assignees": ["charlie@example.com"],
            "tags": ["important"],
            "metadata": {"key": "value"}
        }
        result, status_code = handle_create_task(payload)
        original_task_id = result["task_id"]
        
        # Add attachment
        attachment_result, _ = handle_add_attachment(
            original_task_id,
            {"filename": "document.pdf", "file_size": 1024}
        )
        
        # Duplicate the task
        duplicate_result, status_code = handle_duplicate_task(
            original_task_id,
            {"title": "Duplicated Task"}
        )
        
        assert status_code == 200
        assert duplicate_result["title"] == "Duplicated Task"
        assert duplicate_result["assignees"] == payload["assignees"]
        assert duplicate_result["tags"] == payload["tags"]
        assert duplicate_result["metadata"] == payload["metadata"]
        assert duplicate_result["attachment_count"] == 1
        
        # Verify attachments were copied
        attachments, _ = handle_get_attachments(duplicate_result["task_id"])
        assert attachments["count"] == 1
    
    def test_create_task_minimal(self):
        """Test creating task with only required fields."""
        payload = {"title": "Minimal Task"}
        result, status_code = handle_create_task(payload)
        
        assert status_code == 201
        assert result["title"] == "Minimal Task"
        assert result["status"] == "pending"
        assert result["priority"] == "medium"
        assert result.get("description") == ""
    
    def test_create_task_long_fields(self):
        """Test creating task with extremely long text fields."""
        payload = {
            "title": "A" * 500,
            "description": "B" * 10000
        }
        result, status_code = handle_create_task(payload)
        
        assert status_code == 201
        assert len(result["title"]) == 500
        assert len(result["description"]) == 10000
    
    def test_create_task_invalid_types(self):
        """Test creating task with invalid types."""
        payload = {
            "title": 12345,
            "description": ["not", "a", "string"]
        }
        result, status_code = handle_create_task(payload)
        
        assert status_code == 400
        assert "error" in result
        assert "string" in result["error"].lower()


def run_tests():
    """Run all integration tests."""
    test_instance = TestIntegration()
    results = []
    
    test_methods = [m for m in dir(test_instance) if m.startswith('test_')]
    
    for test_method in test_methods:
        try:
            test_instance.setup_method()
            method = getattr(test_instance, test_method)
            method()
            test_instance.teardown_method()
            results.append({"test": test_method, "status": "PASS"})
        except AssertionError as e:
            results.append({"test": test_method, "status": "FAIL", "error": str(e)})
        except Exception as e:
            results.append({"test": test_method, "status": "ERROR", "error": str(e)})
        finally:
            test_instance.teardown_method()
    
    return results


if __name__ == "__main__":
    results = run_tests()
    print(json.dumps(results, indent=2))
    
    passed = sum(1 for r in results if r["status"] == "PASS")
    total = len(results)
    print(f"\nTests passed: {passed}/{total}")

