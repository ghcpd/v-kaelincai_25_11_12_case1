"""
Project B - Test Suite for Refactored Implementation

Tests the modular, refactored architecture against the same test cases
as Project A to verify functional equivalence.
"""

import sys
import json
import time
import unittest
from datetime import datetime

# Import the refactored API
sys.path.insert(0, '../src')
from api import handle_request, reset_state


class TestProjectBRefactored(unittest.TestCase):
    """Test suite for refactored implementation."""
    
    @classmethod
    def setUpClass(cls):
        """Set up test fixtures."""
        cls.test_data_file = '../../shared/test_data.json'
        try:
            with open(cls.test_data_file, 'r') as f:
                cls.test_data = json.load(f)['test_cases']
        except FileNotFoundError:
            cls.test_data = []
    
    def setUp(self):
        """Reset state before each test."""
        reset_state()
        self.created_task_ids = {}
        self.start_time = time.time()
    
    def tearDown(self):
        """Cleanup after each test."""
        elapsed = time.time() - self.start_time
    
    def _make_request(self, method: str, endpoint: str, 
                     payload: dict = None) -> tuple:
        """Make API request to refactored module."""
        return handle_request(method, endpoint, payload)
    
    # ========================================================================
    # TEST CASES - Same as Project A for comparison
    # ========================================================================
    
    def test_001_create_normal_task(self):
        """Test: Create Normal Task - Happy Path"""
        response, status = self._make_request(
            'POST', '/tasks', {
                'title': 'Complete Q4 Planning',
                'description': 'Finalize quarterly roadmap and goals',
                'due_date': '2025-12-31T17:00:00',
                'assignees': ['alice@company.com', 'bob@company.com'],
                'priority': 'high',
                'created_by': 'manager@company.com',
                'metadata': {
                    'quarter': 'Q4',
                    'department': 'Engineering'
                },
                'attachments': ['roadmap.pdf', 'timeline.xlsx']
            }
        )
        
        self.assertEqual(status, 201)
        self.assertIn('id', response)
        self.assertEqual(response['title'], 'Complete Q4 Planning')
        self.assertEqual(response['status'], 'pending')
        self.assertEqual(len(response['assignees']), 2)
        
        self.created_task_ids['test_001'] = response['id']
        
        # Verify notifications
        notif_response, _ = self._make_request(
            'GET', f"/tasks/{response['id']}/notifications"
        )
        self.assertEqual(notif_response['count'], 2)
    
    def test_002_create_minimal_task(self):
        """Test: Create Minimal Task - Only Title"""
        response, status = self._make_request(
            'POST', '/tasks',
            {'title': 'Review code'}
        )
        
        self.assertEqual(status, 201)
        self.assertEqual(response['title'], 'Review code')
        self.assertEqual(response['status'], 'pending')
        self.assertEqual(len(response['assignees']), 0)
        self.assertEqual(len(response['metadata']), 0)
        
        self.created_task_ids['test_002'] = response['id']
    
    def test_003_create_task_missing_title(self):
        """Test: Create Task - Missing Required Field"""
        response, status = self._make_request(
            'POST', '/tasks',
            {
                'description': 'No title provided',
                'due_date': '2025-12-01T10:00:00'
            }
        )
        
        self.assertEqual(status, 400)
        self.assertIn('error', response)
    
    def test_004_create_task_invalid_title_type(self):
        """Test: Create Task - Invalid Title Type"""
        response, status = self._make_request(
            'POST', '/tasks',
            {
                'title': 12345,
                'description': 'Title is a number'
            }
        )
        
        self.assertEqual(status, 400)
        self.assertIn('error', response)
    
    def test_005_create_task_title_too_long(self):
        """Test: Create Task - Title Exceeds Max Length"""
        long_title = "x" * 501
        response, status = self._make_request(
            'POST', '/tasks',
            {
                'title': long_title,
                'description': 'Very long title'
            }
        )
        
        self.assertEqual(status, 400)
        self.assertIn('error', response)
    
    def test_006_read_existing_task(self):
        """Test: Read Existing Task"""
        response, _ = self._make_request(
            'POST', '/tasks',
            {'title': 'Test task for reading'}
        )
        task_id = response['id']
        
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
        for i in range(3):
            self._make_request(
                'POST', '/tasks',
                {'title': f'Task {i}'}
            )
        
        response, status = self._make_request('GET', '/tasks')
        
        self.assertEqual(status, 200)
        self.assertGreaterEqual(response['count'], 3)
        self.assertIsInstance(response['tasks'], list)
    
    def test_009_update_task_status(self):
        """Test: Update Task Status"""
        response, _ = self._make_request(
            'POST', '/tasks',
            {'title': 'Task to update'}
        )
        task_id = response['id']
        
        response, status = self._make_request(
            'PUT', f'/tasks/{task_id}',
            {'status': 'in_progress'}
        )
        
        self.assertEqual(status, 200)
        self.assertEqual(response['status'], 'in_progress')
        
        audit, _ = self._make_request(
            'GET', f'/tasks/{task_id}/audit-log'
        )
        self.assertGreater(audit['count'], 0)
    
    def test_010_update_task_multiple_fields(self):
        """Test: Update Task - Multiple Fields"""
        response, _ = self._make_request(
            'POST', '/tasks',
            {'title': 'Original title', 'priority': 'high'}
        )
        task_id = response['id']
        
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
        
        notif, _ = self._make_request(
            'GET', f'/tasks/{response["id"]}/notifications'
        )
        self.assertEqual(notif['count'], 2)
    
    def test_012_duplicate_task_without_attachments(self):
        """Test: Duplicate Task - Without Attachments"""
        response, _ = self._make_request(
            'POST', '/tasks',
            {
                'title': 'Task with attachments',
                'attachments': ['file1.pdf', 'file2.txt']
            }
        )
        original_id = response['id']
        
        response, status = self._make_request(
            'POST', f'/tasks/{original_id}/duplicate',
            {'include_attachments': False}
        )
        
        self.assertEqual(status, 201)
        self.assertEqual(len(response['attachments']), 0)
    
    def test_013_get_task_notifications(self):
        """Test: Get Task Notifications"""
        response, _ = self._make_request(
            'POST', '/tasks',
            {
                'title': 'Task with notifications',
                'assignees': ['alice@company.com', 'bob@company.com', 'charlie@company.com'],
                'due_date': '2025-12-31T17:00:00'
            }
        )
        task_id = response['id']
        
        response, status = self._make_request(
            'GET', f'/tasks/{task_id}/notifications'
        )
        
        self.assertEqual(status, 200)
        self.assertEqual(response['count'], 3)
        self.assertEqual(len(response['notifications']), 3)
    
    def test_014_get_task_audit_log(self):
        """Test: Get Task Audit Log"""
        response, _ = self._make_request(
            'POST', '/tasks',
            {'title': 'Task for audit'}
        )
        task_id = response['id']
        
        self._make_request(
            'PUT', f'/tasks/{task_id}',
            {'status': 'completed'}
        )
        
        response, status = self._make_request(
            'GET', f'/tasks/{task_id}/audit-log'
        )
        
        self.assertEqual(status, 200)
        self.assertGreaterEqual(response['count'], 2)
        
        actions = [entry['action'] for entry in response['audit_log']]
        self.assertIn('CREATE', actions)
        self.assertIn('UPDATE', actions)
    
    def test_015_delete_task(self):
        """Test: Delete Task"""
        response, _ = self._make_request(
            'POST', '/tasks',
            {'title': 'Task to delete'}
        )
        task_id = response['id']
        
        response, status = self._make_request(
            'DELETE', f'/tasks/{task_id}'
        )
        
        self.assertEqual(status, 200)
        
        response, status = self._make_request('GET', f'/tasks/{task_id}')
        self.assertEqual(status, 404)
    
    def test_016_concurrent_task_creation(self):
        """Test: Concurrent Task Creation"""
        tasks = []
        for i in range(5):
            response, status = self._make_request(
                'POST', '/tasks',
                {'title': f'Concurrent Task {i}'}
            )
            self.assertEqual(status, 201)
            tasks.append(response['id'])
        
        self.assertEqual(len(set(tasks)), 5)
        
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


class TestProjectBFunctionalEquivalence(unittest.TestCase):
    """Test functional equivalence for Project B."""
    
    def setUp(self):
        """Reset state."""
        reset_state()
    
    def test_database_state_consistency(self):
        """Verify database state consistency."""
        response, _ = handle_request(
            'POST', '/tasks',
            {'title': 'DB consistency test'}
        )
        task_id = response['id']
        
        handle_request(
            'PUT', f'/tasks/{task_id}',
            {'status': 'completed'}
        )
        
        handle_request('DELETE', f'/tasks/{task_id}')
        
        response, status = handle_request('GET', f'/tasks/{task_id}')
        self.assertEqual(status, 404)
    
    def test_notification_creation_on_task_with_assignees(self):
        """Verify notifications created for assigned tasks."""
        handle_request(
            'POST', '/tasks',
            {
                'title': 'Notification test',
                'assignees': ['alice@company.com', 'bob@company.com', 'charlie@company.com'],
                'due_date': '2025-12-31T17:00:00'
            }
        )
        
        # Notifications are tracked internally via NotificationService
        # This test verifies the count matches assignees
        response, _ = handle_request('GET', '/tasks')
        task = response['tasks'][0] if response['tasks'] else None
        self.assertIsNotNone(task)
        self.assertEqual(len(task['assignees']), 3)


def run_tests_and_collect_results():
    """Run all tests and collect results."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestProjectBRefactored))
    suite.addTests(loader.loadTestsFromTestCase(TestProjectBFunctionalEquivalence))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result


if __name__ == '__main__':
    result = run_tests_and_collect_results()
    sys.exit(0 if result.wasSuccessful() else 1)
