from dataclasses import dataclass, asdict
from typing import List, Optional

@dataclass
class TaskDTO:
    id: Optional[int]
    title: str
    due: Optional[str]
    assignees: List[str]
    notes: Optional[str]
    created_at: Optional[str]


@dataclass
class AttachmentDTO:
    id: Optional[int]
    task_id: int
    name: str
    content: str


@dataclass
class ScheduledJobDTO:
    id: Optional[int]
    task_id: int
    notify_at: str
    created_at: Optional[str]


@dataclass
class NotificationDTO:
    id: Optional[int]
    task_id: int
    message: str
    sent_at: Optional[str]

