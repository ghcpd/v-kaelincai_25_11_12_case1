from typing import TypedDict, List, Dict, Any, Optional

class TaskType(TypedDict):
    id: str
    title: str
    description: Optional[str]
    due: Optional[str]
    metadata: Dict[str, Any]
    attachments: List[Dict[str, Any]]

