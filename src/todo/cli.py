"""Presentation layer: Typer commands + Rich rendering.

Only this file prints. Domain errors are caught here and rendered as panels.
Exit codes: 0 ok · 1 user error · 2 storage error (NFR-4).
"""
from __future__ import annotations

from datetime import datetime, timezone

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .models import Priority, Status, StorageError, TodoError
from .repository import JsonTaskRepository
from .service import TaskService

app = typer.Typer(help="✨ Colorful terminal todo manager", no_args_is_help=True)
console = Console()  # Rich honors NO_COLOR and non-TTY pipes automatically (NFR-1)

PRIORITY_STYLE = {Priority.HIGH: "bold red", Priority.MED: "yellow", Priority.LOW: "dim"}
PRIORITY_ICON = {Priority.HIGH: "▲", Priority.MED: "●", Priority.LOW: "▽"}


def _service() -> TaskService:
    return TaskService(JsonTaskRepository())


def _fail(message: str, code: int) -> None:
    console.print(Panel(f"[red]{message}[/red]", title="✖ Error", border_style="red"))
    raise typer.Exit(code)


def _handle(fn):
    """Run a service call translating domain errors into exit codes."""
    try:
        return fn()
    except StorageError as e:
        _fail(str(e), 2)
    except TodoError as e:
        _fail(str(e), 1)


def _age(dt: datetime) -> str:
    delta = datetime.now(timezone.utc) - dt
    if delta.days > 0:
        return f"{delta.days}d"
    hours = delta.seconds // 3600
    return f"{hours}h" if hours else f"{delta.seconds // 60}m"


# --------------------------------------------------------------- FR-1
@app.command()
def add(
    title: str = typer.Argument(..., help="Task title"),
    priority: Priority = typer.Option(Priority.MED, "--priority", "-p"),
    tag: str = typer.Option(None, "--tag", "-t"),
):
    """Add a new task."""
    task = _handle(lambda: _service().add(title, priority, tag))
    style = PRIORITY_STYLE[task.priority]
    console.print(
        f"[green]✔[/green] Added [bold]#{task.id}[/bold] "
        f"[{style}]{PRIORITY_ICON[task.priority]} {task.priority.value}[/{style}] — {task.title}"
    )


# --------------------------------------------------------------- FR-2 / FR-3
@app.command("list")
def list_cmd(
    status: Status = typer.Option(None, "--status", "-s"),
    priority: Priority = typer.Option(None, "--priority", "-p"),
    tag: str = typer.Option(None, "--tag", "-t"),
):
    """List tasks in a colored table."""
    tasks = _handle(lambda: _service().list(status, priority, tag))
    if not tasks:
        console.print(Panel("[dim]Nothing here — add one with[/dim] [cyan]todo add \"...\"[/cyan]",
                            title="📋 Empty", border_style="dim"))
        return

    table = Table(title="📋 Tasks", header_style="bold cyan", border_style="dim")
    table.add_column("ID", justify="right", style="bold")
    table.add_column("")
    table.add_column("Title")
    table.add_column("Priority")
    table.add_column("Tag", style="magenta")
    table.add_column("Age", justify="right", style="dim")

    for t in tasks:
        done = t.status == Status.DONE
        icon = "[green]✔[/green]" if done else "[yellow]○[/yellow]"
        title_txt = f"[green strike dim]{t.title}[/green strike dim]" if done else t.title
        pstyle = PRIORITY_STYLE[t.priority]
        table.add_row(
            str(t.id), icon, title_txt,
            f"[{pstyle}]{PRIORITY_ICON[t.priority]} {t.priority.value}[/{pstyle}]",
            t.tag or "—", _age(t.created_at),
        )
    console.print(table)


# --------------------------------------------------------------- FR-4
@app.command()
def done(task_id: int = typer.Argument(..., metavar="ID")):
    """Mark a task as done."""
    task = _handle(lambda: _service().complete(task_id))
    console.print(f"[green]✔ Completed[/green] #{task.id} — [strike dim]{task.title}[/strike dim] 🎉")


# --------------------------------------------------------------- FR-5
@app.command()
def rm(
    task_id: int = typer.Argument(..., metavar="ID"),
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation"),
):
    """Delete a task."""
    svc = _service()
    task = _handle(lambda: svc._get_or_raise(task_id))
    if not force and not typer.confirm(f"Delete #{task.id} “{task.title}”?"):
        console.print("[dim]Aborted.[/dim]")
        raise typer.Exit(0)
    _handle(lambda: svc.delete(task_id))
    console.print(f"[red]✖ Deleted[/red] #{task_id} — {task.title}")


# --------------------------------------------------------------- FR-6
@app.command()
def edit(
    task_id: int = typer.Argument(..., metavar="ID"),
    title: str = typer.Option(None, "--title"),
    priority: Priority = typer.Option(None, "--priority", "-p"),
    tag: str = typer.Option(None, "--tag", "-t"),
):
    """Edit title, priority or tag."""
    if title is None and priority is None and tag is None:
        _fail("Nothing to edit — pass --title, -p or -t", 1)
    task = _handle(lambda: _service().edit(task_id, title, priority, tag))
    console.print(f"[green]✔ Updated[/green] #{task.id} — {task.title}")


# --------------------------------------------------------------- FR-7
@app.command()
def clear():
    """Remove all completed tasks."""
    n = _handle(lambda: _service().clear_done())
    console.print(f"[green]✔[/green] Removed [bold]{n}[/bold] completed task(s) 🧹")


# --------------------------------------------------------------- FR-8
@app.command()
def stats():
    """Show summary statistics."""
    s = _handle(lambda: _service().stats())
    bp = s["by_priority"]
    body = (
        f"[bold]Total:[/bold] {s['total']}   "
        f"[yellow]○ Pending:[/yellow] {s['pending']}   "
        f"[green]✔ Done:[/green] {s['done']}\n\n"
        f"[bold]Pending by priority[/bold]\n"
        f"  [bold red]▲ high[/bold red]  {bp['high']}\n"
        f"  [yellow]● med[/yellow]   {bp['med']}\n"
        f"  [dim]▽ low[/dim]   {bp['low']}"
    )
    console.print(Panel(body, title="📊 Stats", border_style="cyan"))


if __name__ == "__main__":
    app()
