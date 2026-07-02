"""Persistence layer.

TaskRepository is the contract; JsonTaskRepository is the v1 implementation.
Swapping to SQLite in v2 = new class, zero changes elsewhere.
This layer NEVER prints — errors are raised as StorageError.
"""
from __future__ import annotations

import json
import os
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path

from .models import StorageError, Task

DEFAULT_DATA_FILE = Path.home() / ".todo" / "tasks.json"


class TaskRepository(ABC):
    @abstractmethod
    def get_all(self) -> list[Task]: ...

    @abstractmethod
    def get(self, task_id: int) -> Task | None: ...

    @abstractmethod
    def add(self, task: Task) -> Task: ...

    @abstractmethod
    def update(self, task: Task) -> None: ...

    @abstractmethod
    def delete(self, task_id: int) -> None: ...

    @abstractmethod
    def next_id(self) -> int: ...


class JsonTaskRepository(TaskRepository):
    def __init__(self, path: Path = DEFAULT_DATA_FILE):
        self.path = path

    # ---- internal I/O ----

    def _load(self) -> list[Task]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return [Task.from_dict(d) for d in raw]
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            raise StorageError(
                f"Data file {self.path} is corrupt or unreadable: {e}"
            ) from e
        except OSError as e:
            raise StorageError(f"Cannot read {self.path}: {e}") from e

    def _save(self, tasks: list[Task]) -> None:
        """Atomic write: dump to a temp file, then rename over the target."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = json.dumps([t.to_dict() for t in tasks], indent=2)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(data)
            os.replace(tmp, self.path)
        except OSError as e:
            raise StorageError(f"Cannot write {self.path}: {e}") from e

    # ---- contract ----

    def get_all(self) -> list[Task]:
        return self._load()

    def get(self, task_id: int) -> Task | None:
        return next((t for t in self._load() if t.id == task_id), None)

    def add(self, task: Task) -> Task:
        tasks = self._load()
        tasks.append(task)
        self._save(tasks)
        return task

    def update(self, task: Task) -> None:
        tasks = self._load()
        for i, t in enumerate(tasks):
            if t.id == task.id:
                tasks[i] = task
                self._save(tasks)
                return
        # Caller (service) is responsible for existence checks; keep repo dumb.
        tasks.append(task)
        self._save(tasks)

    def delete(self, task_id: int) -> None:
        tasks = [t for t in self._load() if t.id != task_id]
        self._save(tasks)

    def next_id(self) -> int:
        tasks = self._load()
        return (max((t.id for t in tasks), default=0)) + 1
