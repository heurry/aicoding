"""Command line interface for AI Coding Interview Kit."""

from __future__ import annotations

from pathlib import Path

import typer

from .agent.config import default_config_path, load_config, write_default_config
from .agent.executor import AgentExecutor
from .agent.llm_client import VLLMClient
from .agent.rag import RAGIndex
from .agent.reporter import generate_report_from_events
from .agent.server import serve_latest_events
from .agent.web import serve_agent_ui
from .checker import Level, check_workspace, has_failures
from .generator import create_workspace
from .templates import COMMON_PROMPT_TOOL, list_template_names, resolve_prompt_path

app = typer.Typer(
    help="Create and check AI-assisted coding interview workspaces.",
    no_args_is_help=True,
)
template_app = typer.Typer(help="Inspect bundled document templates.", no_args_is_help=True)
app.add_typer(template_app, name="template")
agent_app = typer.Typer(help="Run a local Codex-style agent with vLLM.", no_args_is_help=True)
agent_config_app = typer.Typer(help="Manage local agent configuration.", no_args_is_help=True)
agent_app.add_typer(agent_config_app, name="config")
app.add_typer(agent_app, name="agent")


def _fail(message: str) -> None:
    typer.secho(message, fg=typer.colors.RED, err=True)
    raise typer.Exit(code=1)


@app.command()
def init(
    name: str = typer.Argument(..., help="Workspace directory to create."),
) -> None:
    """Create a blank interview workflow workspace."""

    target = Path(name)
    try:
        generated = create_workspace(target, project_name=target.name)
    except FileExistsError as exc:
        _fail(str(exc))
    typer.echo(f"Created workspace: {target}")
    typer.echo(f"Generated {len(generated)} files.")


@app.command()
def new(
    requirement: str = typer.Argument(..., help="Original interview requirement."),
    name: str = typer.Option(
        "interview-task",
        "--name",
        "-n",
        help="Workspace directory to create.",
    ),
) -> None:
    """Create a task workspace and save the original requirement."""

    target = Path(name)
    try:
        generated = create_workspace(
            target,
            project_name=target.name,
            requirement=requirement,
            include_original_requirement=True,
        )
    except FileExistsError as exc:
        _fail(str(exc))
    typer.echo(f"Created task workspace: {target}")
    typer.echo(f"Generated {len(generated)} files.")


@template_app.command("list")
def list_templates() -> None:
    """List bundled Markdown templates."""

    names = list_template_names()
    if not names:
        _fail("No templates found.")
    for name in names:
        typer.echo(name)


@app.command(context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
def prompt(
    ctx: typer.Context,
    first: str = typer.Argument(..., help="Prompt name, or prompt tool when two arguments are used."),
) -> None:
    """Print a common prompt, with optional tool-specific override fallback."""

    args = [first, *ctx.args]
    if len(args) == 1:
        tool = COMMON_PROMPT_TOOL
        name = args[0]
    elif len(args) == 2:
        tool, name = args
    else:
        _fail("Usage: aicoding prompt <name> or aicoding prompt <tool> <name>")

    try:
        prompt_path = resolve_prompt_path(tool, name)
    except FileNotFoundError as exc:
        _fail(str(exc))
    typer.echo(prompt_path.read_text(encoding="utf-8"))


@app.command()
def check(
    path: str = typer.Argument(".", help="Workspace path to check."),
) -> None:
    """Run structural checks on an interview workflow workspace."""

    results = check_workspace(Path(path))
    typer.echo("AI Coding Workflow Check")
    for result in results:
        color = {
            Level.OK: typer.colors.GREEN,
            Level.WARN: typer.colors.YELLOW,
            Level.FAIL: typer.colors.RED,
        }[result.level]
        typer.secho(f"[{result.level.value}] {result.message}", fg=color)
    if has_failures(results):
        raise typer.Exit(code=1)


@agent_config_app.command("init")
def agent_config_init(
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace directory."),
    overwrite: bool = typer.Option(False, "--force", help="Overwrite an existing config file."),
) -> None:
    """Create a local agent config file."""

    path = default_config_path(Path(workspace).resolve())
    try:
        write_default_config(path, overwrite=overwrite)
    except FileExistsError as exc:
        _fail(str(exc))
    typer.echo(f"Created agent config: {path}")


@agent_app.command("index")
def agent_index(
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace directory."),
    config: str = typer.Option(None, "--config", help="Agent config path."),
) -> None:
    """Index workspace files for local RAG retrieval."""

    workspace_path = Path(workspace).resolve()
    runtime_config = _load_agent_config(workspace_path, config)
    count = RAGIndex(workspace_path, runtime_config.workspace).index_workspace()
    typer.echo(f"Indexed {count} chunks into {workspace_path / '.aicoding/agent/index.sqlite'}")


@agent_app.command("chat")
def agent_chat(
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace directory."),
    config: str = typer.Option(None, "--config", help="Agent config path."),
    stream: bool = typer.Option(True, "--stream/--no-stream", help="Use streaming output."),
) -> None:
    """Start a simple local vLLM chat session."""

    workspace_path = Path(workspace).resolve()
    runtime_config = _load_agent_config(workspace_path, config)
    client = VLLMClient(runtime_config.llm)
    messages: list[dict[str, str]] = []
    typer.echo("Local agent chat. Type 'exit' to quit.")
    while True:
        user_text = typer.prompt("you")
        if user_text.strip().lower() in {"exit", "quit"}:
            break
        messages.append({"role": "user", "content": user_text})
        if stream:
            chunks = []
            for chunk in client.stream_chat(messages):
                chunks.append(chunk)
                typer.echo(chunk, nl=False)
            typer.echo()
            assistant_text = "".join(chunks)
        else:
            result = client.chat(messages)
            assistant_text = result.content
            typer.echo(assistant_text)
        messages.append({"role": "assistant", "content": assistant_text})


@agent_app.command("run")
def agent_run(
    task: str = typer.Argument(..., help="Task for the local agent."),
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace directory."),
    config: str = typer.Option(None, "--config", help="Agent config path."),
) -> None:
    """Run a complete local agent task."""

    workspace_path = Path(workspace).resolve()
    runtime_config = _load_agent_config(workspace_path, config)
    result = AgentExecutor(workspace_path, runtime_config).run(task)
    typer.echo(result.final)
    typer.echo(f"Events: {result.events_path}")
    typer.echo(f"Report: {result.report_path}")


@agent_app.command("review")
def agent_review(
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace directory."),
    config: str = typer.Option(None, "--config", help="Agent config path."),
) -> None:
    """Ask the local agent to review the current workspace."""

    task = "Review the current project against its requirements, tasks, tests, and known risks."
    workspace_path = Path(workspace).resolve()
    runtime_config = _load_agent_config(workspace_path, config)
    result = AgentExecutor(workspace_path, runtime_config).run(task)
    typer.echo(result.final)
    typer.echo(f"Report: {result.report_path}")


@agent_app.command("report")
def agent_report(
    task: str = typer.Option("Local agent run", "--task", help="Task title for the report."),
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace directory."),
) -> None:
    """Generate a report from the latest agent run events."""

    workspace_path = Path(workspace).resolve()
    events_path = _latest_events_path(workspace_path)
    if events_path is None:
        _fail("No agent run events found.")
    report = generate_report_from_events(task, events_path)
    report_path = events_path.parent / "report.md"
    report_path.write_text(report, encoding="utf-8")
    typer.echo(f"Report: {report_path}")


@agent_app.command("serve")
def agent_serve(
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace directory."),
    host: str = typer.Option("127.0.0.1", "--host", help="SSE host."),
    port: int = typer.Option(8765, "--port", help="SSE port."),
) -> None:
    """Serve latest agent events through a local SSE endpoint."""

    typer.echo(f"Serving SSE at http://{host}:{port}/events")
    serve_latest_events(Path(workspace).resolve(), host=host, port=port)


@agent_app.command("ui")
def agent_ui(
    workspace: str = typer.Option(".", "--workspace", "-w", help="Workspace directory."),
    config: str = typer.Option(None, "--config", help="Agent config path."),
    host: str = typer.Option("127.0.0.1", "--host", help="UI host."),
    port: int = typer.Option(8766, "--port", help="UI port."),
) -> None:
    """Serve a browser UI for local agent conversations and run traces."""

    workspace_path = Path(workspace).resolve()
    runtime_config = _load_agent_config(workspace_path, config)
    typer.echo(f"Serving Agent UI at http://{host}:{port}")
    serve_agent_ui(workspace_path, runtime_config, host=host, port=port)


def _load_agent_config(workspace: Path, config: str | None):
    return load_config(Path(config).resolve() if config else default_config_path(workspace))


def _latest_events_path(workspace: Path) -> Path | None:
    runs_dir = workspace / ".aicoding" / "agent" / "runs"
    if not runs_dir.exists():
        return None
    runs = sorted(path for path in runs_dir.iterdir() if path.is_dir())
    if not runs:
        return None
    events_path = runs[-1] / "events.jsonl"
    return events_path if events_path.exists() else None


if __name__ == "__main__":
    app()
