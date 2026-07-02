"""Tests for repository (T2), service (T3) and CLI (T4–T6)."""
from pathlib import Path

import pytest
from typer.testing import CliRunner

from todo.cli import app
from todo.models import Priority, Status, StorageError, TaskNotFoundError, ValidationError
from todo.repository import JsonTaskRepository
from todo.service import TaskService

runner = CliRunner()


@pytest.fixture
def repo(tmp_path: Path) -> JsonTaskRepository:
    return JsonTaskRepository(tmp_path / "tasks.json")


@pytest.fixture
def svc(repo) -> TaskService:
    return TaskService(repo)


@pytest.fixture
def cli_env(tmp_path, monkeypatch):
    """Point the CLI at an isolated data file."""
    import todo.cli as cli_mod
    monkeypatch.setattr(
        cli_mod, "_service",
        lambda: TaskService(JsonTaskRepository(tmp_path / "tasks.json")),
    )


# ---------------- T2: repository ----------------

class TestRepository:
    def test_crud_roundtrip(self, repo, svc):
        t = svc.add("hello", Priority.HIGH, "x")
        assert repo.get(t.id).title == "hello"
        repo.delete(t.id)
        assert repo.get(t.id) is None

    def test_persistence_between_instances(self, repo, svc, tmp_path):
        svc.add("persist me")
        repo2 = JsonTaskRepository(tmp_path / "tasks.json")
        assert len(repo2.get_all()) == 1

    def test_auto_increment_ids(self, svc):
        a, b = svc.add("a"), svc.add("b")
        svc.delete(a.id)
        c = svc.add("c")
        assert c.id == b.id + 1  # ids never reused downward

    def test_corrupt_file_raises_storage_error(self, tmp_path):
        f = tmp_path / "tasks.json"
        f.write_text("{not json!!")
        with pytest.raises(StorageError):
            JsonTaskRepository(f).get_all()

    def test_empty_when_no_file(self, repo):
        assert repo.get_all() == []


# ---------------- T3: service ----------------

class TestService:
    def test_add_validates_title(self, svc):
        with pytest.raises(ValidationError):
            svc.add("   ")
        with pytest.raises(ValidationError):
            svc.add("x" * 121)

    def test_complete_sets_status_and_timestamp(self, svc):
        t = svc.add("task")
        done = svc.complete(t.id)
        assert done.status == Status.DONE and done.completed_at is not None

    def test_unknown_id_raises(self, svc):
        with pytest.raises(TaskNotFoundError):
            svc.complete(999)
        with pytest.raises(TaskNotFoundError):
            svc.delete(999)
        with pytest.raises(TaskNotFoundError):
            svc.edit(999, title="x")

    def test_filters(self, svc):
        svc.add("a", Priority.HIGH, "exam")
        svc.add("b", Priority.LOW, "home")
        svc.complete(svc.add("c").id)
        assert len(svc.list(status=Status.PENDING)) == 2
        assert len(svc.list(priority=Priority.HIGH)) == 1
        assert svc.list(tag="home")[0].title == "b"

    def test_sort_pending_first_high_first(self, svc):
        svc.add("low", Priority.LOW)
        svc.add("high", Priority.HIGH)
        d = svc.add("donetask")
        svc.complete(d.id)
        titles = [t.title for t in svc.list()]
        assert titles == ["high", "low", "donetask"]

    def test_edit(self, svc):
        t = svc.add("old", Priority.LOW)
        e = svc.edit(t.id, title="new", priority=Priority.HIGH)
        assert (e.title, e.priority) == ("new", Priority.HIGH)

    def test_clear_done(self, svc):
        svc.complete(svc.add("a").id)
        svc.complete(svc.add("b").id)
        svc.add("c")
        assert svc.clear_done() == 2
        assert len(svc.list()) == 1

    def test_stats(self, svc):
        svc.add("a", Priority.HIGH)
        svc.complete(svc.add("b").id)
        s = svc.stats()
        assert (s["total"], s["pending"], s["done"]) == (2, 1, 1)
        assert s["by_priority"]["high"] == 1


# ---------------- T4–T6: CLI ----------------

class TestCli:
    def test_add_and_list(self, cli_env):
        r = runner.invoke(app, ["add", "Study R", "-p", "high", "-t", "exam"])
        assert r.exit_code == 0 and "#1" in r.output
        r = runner.invoke(app, ["list"])
        assert "Study R" in r.output and "exam" in r.output

    def test_done_and_exit_code_on_bad_id(self, cli_env):
        runner.invoke(app, ["add", "t"])
        assert runner.invoke(app, ["done", "1"]).exit_code == 0
        assert runner.invoke(app, ["done", "99"]).exit_code == 1  # NFR-4

    def test_rm_confirmation_and_force(self, cli_env):
        runner.invoke(app, ["add", "t"])
        r = runner.invoke(app, ["rm", "1"], input="n\n")
        assert "Aborted" in r.output
        assert runner.invoke(app, ["rm", "1", "--force"]).exit_code == 0

    def test_edit_requires_a_field(self, cli_env):
        runner.invoke(app, ["add", "t"])
        assert runner.invoke(app, ["edit", "1"]).exit_code == 1
        assert runner.invoke(app, ["edit", "1", "--title", "new"]).exit_code == 0

    def test_clear_and_stats(self, cli_env):
        runner.invoke(app, ["add", "a"])
        runner.invoke(app, ["done", "1"])
        r = runner.invoke(app, ["clear"])
        assert "1" in r.output
        assert runner.invoke(app, ["stats"]).exit_code == 0

    def test_empty_state(self, cli_env):
        r = runner.invoke(app, ["list"])
        assert r.exit_code == 0 and "Empty" in r.output
