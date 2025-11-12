"""
Integration tests for the monolithic tasks service.
Tests interactions between components and side effects.
"""

import json
import os
import sys
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import tasks_service


class TestMonolithIntegration:
    """Integration tests for the monolith."""
    
    def setup_method(self):
        """Set up test environment."""
        tasks_service.reset_database()
        tasks_service.clear_notifications()
        tasks_service.start_scheduler()
    
    def teardown_method(self):
        """Clean up after tests."""
        tasks_service.stop_scheduler()
        tasks_service.reset_database()
        tasks_service.clear_notifications()
    
    def test_create_task_schedules_notifications(self):
        """Test that creating a task with due_date schedules notifications."""
        payload = {
            "title": "Task with due date",
            "due_date": "2025-11-20"
        }
        result, status_code = tasks_service.handle_create_task(payload)
        task_id = result["task_id"]
        
        # Wait a bit for scheduler to process
        time.sleep(0.1)
        
        # Check notifications were scheduled
        notifications = tasks_service.get_notifications(task_id)
        # Should have scheduled notifications (reminder and due_date)
        # Note: actual sending depends on scheduler timing
        
        # Check database for scheduled notifications
        conn = tasks_service.get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM task_notifications WHERE task_id = ?", (task_id,))
        count = cursor.fetchone()['count']
        assert count == 2  # Reminder and due_date notifications
    
    def test_delete_task_cancels_notifications(self):
        """Test that deleting a task cancels scheduled notifications."""
        # Create task with due date
        payload = {"title": "Task to delete", "due_date": "2025-11-20"}
        result, status_code = tasks_service.handle_create_task(payload)
        task_id = result["task_id"]
        
        # Verify notifications scheduled
        conn = tasks_service.get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM task_notifications WHERE task_id = ?", (task_id,))
        count_before = cursor.fetchone()['count']
        assert count_before > 0
        
        # Delete task
        result, status_code = tasks_service.handle_delete_task(task_id)
        assert status_code == 200
        
        # Verify notifications cancelled from scheduler
        # Note: Scheduler queue may have already processed some jobs
        # Just verify task is deleted from database
        cursor.execute("SELECT COUNT(*) as count FROM task_notifications WHERE task_id = ?", (task_id,))
        count_after = cursor.fetchone()['count']
        # Should be 0 or notifications were already processed
        assert count_after == 0
    
    def test_update_task_due_date_reschedules_notifications(self):
        """Test that updating due_date reschedules notifications."""
        # Create task
        payload = {"title": "Task", "due_date": "2025-11-20"}
        result, status_code = tasks_service.handle_create_task(payload)
        task_id = result["task_id"]
        
        # Update due date
        update_payload = {"due_date": "2025-11-25"}
        result, status_code = tasks_service.handle_update_task(task_id, update_payload)
        assert status_code == 200
        
        # Verify new notifications scheduled
        conn = tasks_service.get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM task_notifications WHERE task_id = ?", (task_id,))
        # Should have new notifications (old ones may still exist, but new ones added)
        count = cursor.fetchone()['count']
        assert count >= 2
    
    def test_attachment_count_tracking(self):
        """Test that attachment count is tracked correctly."""
        # Create task
        payload = {"title": "Task with attachments"}
        result, status_code = tasks_service.handle_create_task(payload)
        task_id = result["task_id"]
        
        # Add attachments
        tasks_service.handle_add_attachment(task_id, {"filename": "file1.pdf", "file_size": 100})
        tasks_service.handle_add_attachment(task_id, {"filename": "file2.pdf", "file_size": 200})
        
        # Verify count
        result, status_code = tasks_service.handle_get_task(task_id)
        assert result["attachment_count"] == 2
        
        # Delete one attachment
        attachments, _ = tasks_service.handle_get_attachments(task_id)
        attachment_id = attachments["attachments"][0]["attachment_id"]
        tasks_service.handle_delete_attachment(task_id, attachment_id)
        
        # Verify count updated
        result, status_code = tasks_service.handle_get_task(task_id)
        assert result["attachment_count"] == 1


def run_tests():
    """Run all integration tests."""
    test_instance = TestMonolithIntegration()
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

