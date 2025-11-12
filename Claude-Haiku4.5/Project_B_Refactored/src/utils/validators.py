"""
Project B - Validators Module

Centralized validation logic extracted from monolith.
"""

from typing import Optional, List, Dict, Any
from .types import (
    validate_task_title,
    validate_due_date,
    validate_assignees,
    validate_metadata
)


class ValidationError(Exception):
    """Custom exception for validation errors."""
    
    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)


class TaskValidator:
    """Validates task input data."""
    
    @staticmethod
    def validate_title(title: Any) -> str:
        """
        Validate and extract title.
        
        Args:
            title: The title value
            
        Returns:
            The validated title
            
        Raises:
            ValidationError: If validation fails
        """
        if 'title' not in locals() or title is None:
            raise ValidationError('title is required')
        if not validate_task_title(title):
            raise ValidationError('invalid title')
        return title
    
    @staticmethod
    def validate_due_date(due_date: Optional[str]) -> Optional[str]:
        """Validate due date."""
        if not validate_due_date(due_date):
            raise ValidationError('invalid due_date format')
        return due_date
    
    @staticmethod
    def validate_assignees(assignees: Optional[List[str]]) -> List[str]:
        """Validate assignees."""
        if not validate_assignees(assignees):
            raise ValidationError('invalid assignees format')
        return assignees or []
    
    @staticmethod
    def validate_metadata(metadata: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Validate metadata."""
        if not validate_metadata(metadata):
            raise ValidationError('invalid metadata')
        return metadata or {}
    
    @staticmethod
    def validate_create_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate complete create task payload.
        
        Args:
            payload: The input payload
            
        Returns:
            Validated and normalized payload
            
        Raises:
            ValidationError: If validation fails
        """
        if not isinstance(payload, dict):
            raise ValidationError('payload must be a dictionary')
        
        if 'title' not in payload:
            raise ValidationError('title is required')
        
        title = TaskValidator.validate_title(payload['title'])
        description = payload.get('description', '')
        due_date = TaskValidator.validate_due_date(payload.get('due_date'))
        assignees = TaskValidator.validate_assignees(payload.get('assignees'))
        metadata = TaskValidator.validate_metadata(payload.get('metadata'))
        
        return {
            'title': title,
            'description': description,
            'due_date': due_date,
            'assignees': assignees,
            'priority': payload.get('priority', 'medium'),
            'created_by': payload.get('created_by', 'system'),
            'metadata': metadata,
            'attachments': payload.get('attachments', [])
        }
    
    @staticmethod
    def validate_update_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate update task payload.
        
        Args:
            payload: The update payload
            
        Returns:
            Validated update fields
            
        Raises:
            ValidationError: If validation fails
        """
        if not isinstance(payload, dict):
            raise ValidationError('payload must be a dictionary')
        
        updates = {}
        allowed_fields = ['title', 'description', 'status', 'due_date', 
                         'assignees', 'priority', 'metadata']
        
        for field in allowed_fields:
            if field not in payload:
                continue
            
            value = payload[field]
            
            if field == 'title':
                if not validate_task_title(value):
                    raise ValidationError(f'invalid {field}')
            elif field == 'due_date':
                if not validate_due_date(value):
                    raise ValidationError(f'invalid {field}')
            elif field == 'assignees':
                if not validate_assignees(value):
                    raise ValidationError(f'invalid {field}')
            elif field == 'metadata':
                if not validate_metadata(value):
                    raise ValidationError(f'invalid {field}')
            
            updates[field] = value
        
        if not updates:
            raise ValidationError('no fields to update')
        
        return updates
