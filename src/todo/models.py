"""Domain model: Task, enums and domain exceptions.

This layer knows nothing about storage or the CLI.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

MAX_TITLE_LEN = 120


class Priority(str, Enum):
    LOW = "low"
    MED = "med"
    HIGH = "high"


class Status(str, Enum):
    PENDING = "pending"
    DONE = "done"


# ---------- Domain exceptions ----------

class TodoError(Exception):
    """Base class for all domain errors."""


class ValidationError(TodoError):
    """Invalid user input (bad title, etc.)."""


class TaskNotFoundError(TodoError):
    def __init__(self, task_id: int):
        self.task_id = task_id
        super().__init__(f"Task #{task_id} not found")


class StorageError(TodoError):
    """The data file could not be read or written."""


# ---------- Entity ----------

def _now() -> datetime:
    return datetime.now(timezone.utc)


def validate_title(title: str) -> str:
    title = title.strip()
    if not title:
        raise ValidationError("Title cannot be empty")
    if len(title) > MAX_TITLE_LEN:
        raise ValidationError(f"Title cannot exceed {MAX_TITLE_LEN} characters")
    return title


@dataclass
class Task:
    id: int
    title: str
    priority: Priority = Priority.MED
    tag: str | None = None
    status: Status = Status.PENDING
    created_at: datetime = field(default_factory=_now)
    completed_at: datetime | None = None

    # ---- serialization (used by the JSON repository) ----

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "priority": self.priority.value,
            "tag": self.tag,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Task":
        return cls(
            id=d["id"],
            title=d["title"],
            priority=Priority(d["priority"]),
            tag=d.get("tag"),
            status=Status(d["status"]),
            created_at=datetime.fromisoformat(d["created_at"]),
            completed_at=(
                datetime.fromisoformat(d["completed_at"]) if d.get("completed_at") else None
            ),
        )
