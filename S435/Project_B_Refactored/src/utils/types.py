from typing import TypedDict, List, Dict, Any

class Task(TypedDict):
    id: str
    title: str
    description: str
    due: str
    assignees: List[str]
    attachments: List[str]
    metadata: Dict[str, Any]
    notify: bool
    created_at: str
    updated_at: str
