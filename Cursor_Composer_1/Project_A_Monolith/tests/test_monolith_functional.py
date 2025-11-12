"""
Functional tests for the monolithic tasks service.
Tests the external API behavior and side effects.
"""

import json
import os
import sys
import time
import threading
from datetime import datetime

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import tasks_service


class TestMonolithFunctional:
    """Functional tests for the monolith."""
    
    def setup_method(self):
        """Set up test environment."""
        # Reset database
        tasks_service.reset_database()
        tasks_service.clear_notifications()
        # Start scheduler
        tasks_service.start_scheduler()
        self.created_task_ids = []
    
    def teardown_method(self):
        """Clean up after tests."""
        tasks_service.stop_scheduler()
        tasks_service.reset_database()
        tasks_service.clear_notifications()
    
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
        
        result, status_code = tasks_service.handle_create_task(payload)
        
        assert status_code == 201
        assert "task_id" in result
        assert result["title"] == payload["title"]
        assert result["status"] == payload["status"]
        assert result["priority"] == payload["priority"]
        
        self.created_task_ids.append(result["task_id"])
    
    def test_get_task_normal(self):
        """Test normal task retrieval."""
        # Create a task first
        payload = {"title": "Test Task"}
        result, status_code = tasks_service.handle_create_task(payload)
        task_id = result["task_id"]
        
        # Get the task
        result, status_code = tasks_service.handle_get_task(task_id)
        
        assert status_code == 200
        assert result["task_id"] == task_id
        assert result["title"] == payload["title"]
    
    def test_update_task_normal(self):
        """Test normal task update."""
        # Create a task first
        payload = {"title": "Original Title"}
        result, status_code = tasks_service.handle_create_task(payload)
        task_id = result["task_id"]
        
        # Update the task
        update_payload = {
            "title": "Updated Title",
            "status": "in_progress",
            "priority": "urgent"
        }
        result, status_code = tasks_service.handle_update_task(task_id, update_payload)
        
        assert status_code == 200
        assert result["title"] == update_payload["title"]
        assert result["status"] == update_payload["status"]
        assert result["priority"] == update_payload["priority"]
    
    def test_delete_task_normal(self):
        """Test normal task deletion."""
        # Create a task first
        payload = {"title": "Task to Delete"}
        result, status_code = tasks_service.handle_create_task(payload)
        task_id = result["task_id"]
        
        # Delete the task
        result, status_code = tasks_service.handle_delete_task(task_id)
        
        assert status_code == 200
        assert "message" in result
        
        # Verify task is deleted
        result, status_code = tasks_service.handle_get_task(task_id)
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
        result, status_code = tasks_service.handle_create_task(payload)
        original_task_id = result["task_id"]
        
        # Add attachment
        attachment_result, _ = tasks_service.handle_add_attachment(
            original_task_id,
            {"filename": "document.pdf", "file_size": 1024}
        )
        
        # Duplicate the task
        duplicate_result, status_code = tasks_service.handle_duplicate_task(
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
        attachments, _ = tasks_service.handle_get_attachments(duplicate_result["task_id"])
        assert attachments["count"] == 1
    
    def test_create_task_minimal(self):
        """Test creating task with only required fields."""
        payload = {"title": "Minimal Task"}
        result, status_code = tasks_service.handle_create_task(payload)
        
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
        result, status_code = tasks_service.handle_create_task(payload)
        
        assert status_code == 201
        assert len(result["title"]) == 500
        assert len(result["description"]) == 10000
    
    def test_create_task_invalid_types(self):
        """Test creating task with invalid types."""
        payload = {
            "title": 12345,
            "description": ["not", "a", "string"]
        }
        result, status_code = tasks_service.handle_create_task(payload)
        
        assert status_code == 400
        assert "error" in result
        assert "string" in result["error"].lower()
    
    def test_concurrent_creates(self):
        """Test concurrent task creation."""
        results = []
        errors = []
        
        def create_task(index):
            try:
                payload = {"title": f"Concurrent Task {index}"}
                result, status_code = tasks_service.handle_create_task(payload)
                results.append((result, status_code))
            except Exception as e:
                errors.append(str(e))
        
        threads = []
        for i in range(5):
            thread = threading.Thread(target=create_task, args=(i,))
            threads.append(thread)
            thread.start()
        
        for thread in threads:
            thread.join()
        
        assert len(results) == 5
        assert all(status == 201 for _, status in results)
        assert len(set(r["task_id"] for r, _ in results)) == 5  # All unique IDs


def run_tests():
    """Run all functional tests."""
    test_instance = TestMonolithFunctional()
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

