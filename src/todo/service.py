"""Business layer. All rules live here; no printing, no file access."""
from __future__ import annotations

from datetime import datetime, timezone

from .models import Priority, Status, Task, TaskNotFoundError, validate_title
from .repository import TaskRepository


class TaskService:
    def __init__(self, repo: TaskRepository):
        self.repo = repo

    # ---- FR-1 ----
    def add(self, title: str, priority: Priority = Priority.MED, tag: str | None = None) -> Task:
        task = Task(
            id=self.repo.next_id(),
            title=validate_title(title),
            priority=priority,
            tag=tag.strip() if tag else None,
        )
        return self.repo.add(task)

    # ---- FR-2 / FR-3 ----
    def list(
        self,
        status: Status | None = None,
        priority: Priority | None = None,
        tag: str | None = None,
    ) -> list[Task]:
        tasks = self.repo.get_all()
        if status:
            tasks = [t for t in tasks if t.status == status]
        if priority:
            tasks = [t for t in tasks if t.priority == priority]
        if tag:
            tasks = [t for t in tasks if t.tag == tag]
        # pending first, then high→low priority, then oldest first
        order = {Priority.HIGH: 0, Priority.MED: 1, Priority.LOW: 2}
        tasks.sort(key=lambda t: (t.status == Status.DONE, order[t.priority], t.created_at))
        return tasks

    def _get_or_raise(self, task_id: int) -> Task:
        task = self.repo.get(task_id)
        if task is None:
            raise TaskNotFoundError(task_id)
        return task

    # ---- FR-4 ----
    def complete(self, task_id: int) -> Task:
        task = self._get_or_raise(task_id)
        task.status = Status.DONE
        task.completed_at = datetime.now(timezone.utc)
        self.repo.update(task)
        return task

    # ---- FR-5 ----
    def delete(self, task_id: int) -> Task:
        task = self._get_or_raise(task_id)
        self.repo.delete(task_id)
        return task

    # ---- FR-6 ----
    def edit(
        self,
        task_id: int,
        title: str | None = None,
        priority: Priority | None = None,
        tag: str | None = None,
    ) -> Task:
        task = self._get_or_raise(task_id)
        if title is not None:
            task.title = validate_title(title)
        if priority is not None:
            task.priority = priority
        if tag is not None:
            task.tag = tag.strip() or None
        self.repo.update(task)
        return task

    # ---- FR-7 ----
    def clear_done(self) -> int:
        done = [t for t in self.repo.get_all() if t.status == Status.DONE]
        for t in done:
            self.repo.delete(t.id)
        return len(done)

    # ---- FR-8 ----
    def stats(self) -> dict:
        tasks = self.repo.get_all()
        return {
            "total": len(tasks),
            "pending": sum(t.status == Status.PENDING for t in tasks),
            "done": sum(t.status == Status.DONE for t in tasks),
            "by_priority": {
                p.value: sum(t.priority == p and t.status == Status.PENDING for t in tasks)
                for p in Priority
            },
        }
