from typing import Any, Dict


def validate_task_payload(payload: Dict[str, Any]) -> None:
    if not isinstance(payload, dict):
        raise TypeError('payload must be a dict')
    if 'title' not in payload or not payload['title']:
        raise ValueError('title required')


