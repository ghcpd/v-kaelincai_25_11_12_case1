"""
Test Suite for Project A - Monolithic Implementation

This test suite validates the monolithic tasks_service module against
the canonical test data. It captures functional behavior, database state,
notifications, and scheduled jobs for comparison with Project B.
"""

import sys
import json
import time
import unittest
from datetime import datetime
from typing import Dict, List, Any, Tuple

# Import the monolithic module
sys.path.insert(0, '../src')
import tasks_service as monolith


class TestProjectAMonolithic(unittest.TestCase):
    """Test suite for monolithic implementation."""
    
    @classmethod
    def setUpClass(cls):
        """Set up test fixtures."""
        cls.test_data_file = '../../shared/test_data.json'
        try:
            with open(cls.test_data_file, 'r') as f:
                cls.test_data = json.load(f)['test_cases']
        except FileNotFoundError:
            # Try alternate path
            cls.test_data = []
    
    def setUp(self):
        """Reset state before each test."""
        monolith.reset_state()
        self.created_task_ids = {}
        self.start_time = time.time()
    
    def tearDown(self):
        """Cleanup after each test."""
        elapsed = time.time() - self.start_time
        logger_instance = monolith.logger
        logger_instance.info(f"Test {self._testMethodName} took {elapsed:.3f}s")
    
    def _get_test_data(self, test_id: str) -> Dict[str, Any]:
        """Get test case data by ID."""
        for test in self.test_data:
            if test['id'] == test_id:
                return test
        return None
    
    def _make_request(self, method: str, endpoint: str, 
                     payload: Dict = None) -> Tuple[Dict, int]:
        """Make API request to monolith."""
        return monolith.handle_request(method, endpoint, payload)
    
    # ========================================================================
    # TEST CASES
    # ========================================================================
    
    def test_001_create_normal_task(self):
        """Test: Create Normal Task - Happy Path"""
        test_data = self._get_test_data('test_001_create_normal_task')
        self.assertIsNotNone(test_data)
        
        response, status = self._make_request(
            'POST', '/tasks', 
            test_data['input_payload']
        )
        
        self.assertEqual(status, 201)
        self.assertIn('id', response)
        self.assertEqual(response['title'], 'Complete Q4 Planning')
        self.assertEqual(response['status'], 'pending')
        self.assertEqual(len(response['assignees']), 2)
        
        # Store for dependent tests
        self.created_task_ids['test_001'] = response['id']
        
        # Verify notifications were created
        notif_response, _ = self._make_request(
            'GET', f"/tasks/{response['id']}/notifications"
        )
        self.assertEqual(notif_response['count'], 2)
    
    def test_002_create_minimal_task(self):
        """Test: Create Minimal Task - Only Title"""
        test_data = self._get_test_data('test_002_create_minimal_task')
        self.assertIsNotNone(test_data)
        
        response, status = self._make_request(
            'POST', '/tasks',
            test_data['input_payload']
        )
        
        self.assertEqual(status, 201)
        self.assertEqual(response['title'], 'Review code')
        self.assertEqual(response['status'], 'pending')
        self.assertEqual(len(response['assignees']), 0)
        self.assertEqual(len(response['metadata']), 0)
        
        self.created_task_ids['test_002'] = response['id']
    
    def test_003_create_task_missing_title(self):
        """Test: Create Task - Missing Required Field"""
        test_data = self._get_test_data('test_003_create_task_missing_title')
        self.assertIsNotNone(test_data)
        
        response, status = self._make_request(
            'POST', '/tasks',
            test_data['input_payload']
        )
        
        self.assertEqual(status, 400)
        self.assertIn('error', response)
    
    def test_004_create_task_invalid_title_type(self):
        """Test: Create Task - Invalid Title Type"""
        test_data = self._get_test_data('test_004_create_task_invalid_title_type')
        self.assertIsNotNone(test_data)
        
        response, status = self._make_request(
            'POST', '/tasks',
            test_data['input_payload']
        )
        
        self.assertEqual(status, 400)
        self.assertIn('error', response)
    
    def test_005_create_task_title_too_long(self):
        """Test: Create Task - Title Exceeds Max Length"""
        test_data = self._get_test_data('test_005_create_task_title_too_long')
        self.assertIsNotNone(test_data)
        
        response, status = self._make_request(
            'POST', '/tasks',
            test_data['input_payload']
        )
        
        self.assertEqual(status, 400)
        self.assertIn('error', response)
    
    def test_006_read_existing_task(self):
        """Test: Read Existing Task"""
        # First create a task
        response, _ = self._make_request(
            'POST', '/tasks',
            {'title': 'Test task for reading'}
        )
        task_id = response['id']
        
        # Now read it
        response, status = self._make_request('GET', f'/tasks/{task_id}')
        
        self.assertEqual(status, 200)
        self.assertEqual(response['id'], task_id)
        self.assertEqual(response['title'], 'Test task for reading')
    
    def test_007_read_nonexistent_task(self):
        """Test: Read Non-Existent Task"""
        response, status = self._make_request(
            'GET', '/tasks/invalid-uuid-000000'
        )
        
        self.assertEqual(status, 404)
        self.assertIn('error', response)
    
    def test_008_list_all_tasks(self):
        """Test: List All Tasks"""
        # Create some tasks
        for i in range(3):
            self._make_request(
                'POST', '/tasks',
                {'title': f'Task {i}'}
            )
        
        # List them
        response, status = self._make_request('GET', '/tasks')
        
        self.assertEqual(status, 200)
        self.assertGreaterEqual(response['count'], 3)
        self.assertIsInstance(response['tasks'], list)
    
    def test_009_update_task_status(self):
        """Test: Update Task Status"""
        # Create a task
        response, _ = self._make_request(
            'POST', '/tasks',
            {'title': 'Task to update'}
        )
        task_id = response['id']
        
        # Update status
        response, status = self._make_request(
            'PUT', f'/tasks/{task_id}',
            {'status': 'in_progress'}
        )
        
        self.assertEqual(status, 200)
        self.assertEqual(response['status'], 'in_progress')
        
        # Verify audit log
        audit, _ = self._make_request(
            'GET', f'/tasks/{task_id}/audit-log'
        )
        self.assertGreater(audit['count'], 0)
    
    def test_010_update_task_multiple_fields(self):
        """Test: Update Task - Multiple Fields"""
        # Create a task
        response, _ = self._make_request(
            'POST', '/tasks',
            {'title': 'Original title', 'priority': 'high'}
        )
        task_id = response['id']
        
        # Update multiple fields
        response, status = self._make_request(
            'PUT', f'/tasks/{task_id}',
            {
                'title': 'Updated title',
                'status': 'completed',
                'priority': 'low'
            }
        )
        
        self.assertEqual(status, 200)
        self.assertEqual(response['title'], 'Updated title')
        self.assertEqual(response['status'], 'completed')
        self.assertEqual(response['priority'], 'low')
    
    def test_011_duplicate_task_with_metadata(self):
        """Test: Duplicate Task - Preserve Metadata"""
        # Create a task with metadata and attachments
        original_payload = {
            'title': 'Original task',
            'description': 'Original description',
            'assignees': ['alice@company.com', 'bob@company.com'],
            'metadata': {
                'quarter': 'Q4',
                'department': 'Engineering'
            },
            'attachments': ['file1.pdf', 'file2.xlsx']
        }
        response, _ = self._make_request('POST', '/tasks', original_payload)
        original_id = response['id']
        
        # Duplicate it
        response, status = self._make_request(
            'POST', f'/tasks/{original_id}/duplicate',
            {'include_attachments': True}
        )
        
        self.assertEqual(status, 201)
        self.assertNotEqual(response['id'], original_id)
        self.assertEqual(response['title'], 'Original task (copy)')
        self.assertEqual(len(response['attachments']), 2)
        self.assertIn('duplicated_from', response['metadata'])
        self.assertEqual(response['metadata']['duplicated_from'], original_id)
        
        # Verify notifications were duplicated
        notif, _ = self._make_request(
            'GET', f'/tasks/{response["id"]}/notifications'
        )
        self.assertEqual(notif['count'], 2)
    
    def test_012_duplicate_task_without_attachments(self):
        """Test: Duplicate Task - Without Attachments"""
        # Create a task with attachments
        response, _ = self._make_request(
            'POST', '/tasks',
            {
                'title': 'Task with attachments',
                'attachments': ['file1.pdf', 'file2.txt']
            }
        )
        original_id = response['id']
        
        # Duplicate without attachments
        response, status = self._make_request(
            'POST', f'/tasks/{original_id}/duplicate',
            {'include_attachments': False}
        )
        
        self.assertEqual(status, 201)
        self.assertEqual(len(response['attachments']), 0)
    
    def test_013_get_task_notifications(self):
        """Test: Get Task Notifications"""
        # Create task with assignees (triggers notifications)
        response, _ = self._make_request(
            'POST', '/tasks',
            {
                'title': 'Task with notifications',
                'assignees': ['alice@company.com', 'bob@company.com'],
                'due_date': '2025-12-31T17:00:00'
            }
        )
        task_id = response['id']
        
        # Get notifications
        response, status = self._make_request(
            'GET', f'/tasks/{task_id}/notifications'
        )
        
        self.assertEqual(status, 200)
        self.assertEqual(response['count'], 2)
        self.assertEqual(len(response['notifications']), 2)
    
    def test_014_get_task_audit_log(self):
        """Test: Get Task Audit Log"""
        # Create and update a task
        response, _ = self._make_request(
            'POST', '/tasks',
            {'title': 'Task for audit'}
        )
        task_id = response['id']
        
        self._make_request(
            'PUT', f'/tasks/{task_id}',
            {'status': 'completed'}
        )
        
        # Get audit log
        response, status = self._make_request(
            'GET', f'/tasks/{task_id}/audit-log'
        )
        
        self.assertEqual(status, 200)
        self.assertGreaterEqual(response['count'], 2)  # CREATE + UPDATE
        
        actions = [entry['action'] for entry in response['audit_log']]
        self.assertIn('CREATE', actions)
        self.assertIn('UPDATE', actions)
    
    def test_015_delete_task(self):
        """Test: Delete Task"""
        # Create a task
        response, _ = self._make_request(
            'POST', '/tasks',
            {'title': 'Task to delete'}
        )
        task_id = response['id']
        
        # Delete it
        response, status = self._make_request(
            'DELETE', f'/tasks/{task_id}'
        )
        
        self.assertEqual(status, 200)
        
        # Verify it's deleted
        response, status = self._make_request('GET', f'/tasks/{task_id}')
        self.assertEqual(status, 404)
    
    def test_016_concurrent_task_creation(self):
        """Test: Concurrent Task Creation"""
        # Create 5 tasks sequentially (simulating concurrency)
        tasks = []
        for i in range(5):
            response, status = self._make_request(
                'POST', '/tasks',
                {'title': f'Concurrent Task {i}'}
            )
            self.assertEqual(status, 201)
            tasks.append(response['id'])
        
        # Verify all are unique
        self.assertEqual(len(set(tasks)), 5)
        
        # Verify all exist
        for task_id in tasks:
            response, status = self._make_request('GET', f'/tasks/{task_id}')
            self.assertEqual(status, 200)
    
    def test_017_invalid_due_date_format(self):
        """Test: Create Task - Invalid Due Date"""
        response, status = self._make_request(
            'POST', '/tasks',
            {
                'title': 'Task with bad date',
                'due_date': 'not-a-date'
            }
        )
        
        self.assertEqual(status, 400)
        self.assertIn('error', response)
    
    def test_018_invalid_assignees_type(self):
        """Test: Create Task - Invalid Assignees Type"""
        response, status = self._make_request(
            'POST', '/tasks',
            {
                'title': 'Task with bad assignees',
                'assignees': 'not-a-list'
            }
        )
        
        self.assertEqual(status, 400)
        self.assertIn('error', response)
    
    def test_019_empty_title(self):
        """Test: Create Task - Empty Title"""
        response, status = self._make_request(
            'POST', '/tasks',
            {'title': ''}
        )
        
        self.assertEqual(status, 400)
        self.assertIn('error', response)
    
    def test_020_metadata_preservation(self):
        """Test: Complex Metadata Preservation"""
        complex_metadata = {
            'nested': {
                'level1': {
                    'level2': 'value'
                }
            },
            'array_data': [1, 2, 3],
            'tags': ['important', 'urgent']
        }
        
        response, status = self._make_request(
            'POST', '/tasks',
            {
                'title': 'Complex metadata task',
                'metadata': complex_metadata
            }
        )
        
        self.assertEqual(status, 201)
        self.assertEqual(response['metadata']['nested']['level1']['level2'], 'value')
        self.assertEqual(response['metadata']['array_data'], [1, 2, 3])
        self.assertIn('important', response['metadata']['tags'])


class TestProjectAFunctionalEquivalence(unittest.TestCase):
    """Test functional equivalence metrics for Project A."""
    
    def setUp(self):
        """Reset state."""
        monolith.reset_state()
    
    def test_database_state_consistency(self):
        """Verify database state remains consistent across operations."""
        # Create task
        response, _ = monolith.handle_request(
            'POST', '/tasks',
            {'title': 'DB consistency test'}
        )
        task_id = response['id']
        
        # Update task
        monolith.handle_request(
            'PUT', f'/tasks/{task_id}',
            {'status': 'completed'}
        )
        
        # Delete task
        monolith.handle_request('DELETE', f'/tasks/{task_id}')
        
        # Verify deletion
        response, status = monolith.handle_request('GET', f'/tasks/{task_id}')
        self.assertEqual(status, 404)
    
    def test_notification_queue_captures_all_events(self):
        """Verify all notifications are captured in queue."""
        notif_queue = monolith.NotificationQueue()
        notif_queue.clear()
        
        # Create task with assignees
        monolith.handle_request(
            'POST', '/tasks',
            {
                'title': 'Notification test',
                'assignees': ['alice@company.com', 'bob@company.com', 'charlie@company.com'],
                'due_date': '2025-12-31T17:00:00'
            }
        )
        
        notifications = notif_queue.get_all()
        self.assertEqual(len(notifications), 3)
        
        recipients = [n['recipient'] for n in notifications]
        self.assertIn('alice@company.com', recipients)
        self.assertIn('bob@company.com', recipients)
        self.assertIn('charlie@company.com', recipients)
    
    def test_scheduler_job_creation_and_tracking(self):
        """Verify scheduled jobs are properly created and tracked."""
        scheduler = monolith.SchedulerService()
        scheduler.clear()
        
        # Schedule a job
        job_id = scheduler.schedule_job('task-123', 'send_notification', '2025-12-31T17:00:00')
        
        jobs = scheduler.get_jobs('task-123')
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]['id'], job_id)
        self.assertEqual(jobs[0]['status'], 'pending')
        
        # Mark complete
        scheduler.mark_job_complete(job_id)
        jobs = scheduler.get_jobs('task-123')
        self.assertEqual(jobs[0]['status'], 'completed')


def run_tests_and_collect_results():
    """Run all tests and collect detailed results."""
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestProjectAMonolithic))
    suite.addTests(loader.loadTestsFromTestCase(TestProjectAFunctionalEquivalence))
    
    # Run with verbose output
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result


if __name__ == '__main__':
    result = run_tests_and_collect_results()
    sys.exit(0 if result.wasSuccessful() else 1)
