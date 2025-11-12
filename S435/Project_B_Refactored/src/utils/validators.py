def validate_task_payload(payload: dict) -> tuple[bool, str]:
    if 'title' not in payload:
        return False, 'title required'
    return True, ''
