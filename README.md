# ✨ todo-cli

Colorful terminal todo manager built with **Typer + Rich** (brew/npm-style UX).
Layered architecture: `CLI → Service → Repository → JSON`.

## Quick start

```bash
pip install -e .
todo add "Study logistic regression" -p high -t exam
todo list
todo done 1
todo stats
```

## Commands

| Command | Description |
|---------|-------------|
| `todo add TITLE [-p low\|med\|high] [-t TAG]` | Add a task |
| `todo list [-s pending\|done] [-p ...] [-t ...]` | Colored table (filterable) |
| `todo done ID` | Mark as done |
| `todo rm ID [--force]` | Delete (asks confirmation) |
| `todo edit ID [--title ...] [-p ...] [-t ...]` | Edit a task |
| `todo clear` | Remove all completed |
| `todo stats` | Summary panel |

Data lives in `~/.todo/tasks.json` (human-readable, atomic writes).
`NO_COLOR=1` disables colors. Exit codes: `0` ok · `1` user error · `2` storage error.

## Architecture

```
cli.py         Typer + Rich — only layer that prints
service.py     business rules, validation, filtering
repository.py  TaskRepository ABC + JsonTaskRepository (SQLite-ready)
models.py      Task, Priority, Status, domain exceptions
```

## Tests

```bash
pip install -e ".[dev]"
pytest        # 19 tests: repository, service, CLI
```

## v2 ideas
SQLite repository (drop-in via the ABC) · due dates · interactive TUI (`textual`).
