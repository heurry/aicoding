"""Local Codex-style agent executor."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol
from uuid import uuid4

from .actions import ActionParseError, parse_action
from .config import RuntimeConfig, agent_data_dir
from .events import AgentEvent, EventLogger
from .llm_client import ChatResult, LLMClientError, VLLMClient
from .memory import MemoryStore
from .planner import build_agent_system_prompt, build_agent_user_prompt, heuristic_plan
from .rag import RAGIndex, SearchResult
from .reporter import generate_report
from .tools import ToolRegistry, build_workspace_tools


class ChatClient(Protocol):
    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        tools: list[dict[str, object]] | None = None,
        temperature: float = 0.2,
    ) -> ChatResult:
        ...


@dataclass(frozen=True)
class RunResult:
    run_id: str
    final: str
    events_path: Path
    report_path: Path
    steps: int


class AgentExecutor:
    def __init__(
        self,
        workspace: Path,
        config: RuntimeConfig,
        *,
        llm: ChatClient | None = None,
        tools: ToolRegistry | None = None,
    ) -> None:
        self.workspace = workspace.resolve()
        self.config = config
        self.llm = llm or VLLMClient(config.llm)
        self.tools = tools or build_workspace_tools(self.workspace, config.tools)
        self.rag = RAGIndex(self.workspace, config.workspace)
        self.memory = MemoryStore(self.workspace)

    def run(self, task: str, *, run_id: str | None = None) -> RunResult:
        run_id = run_id or uuid4().hex[:12]
        run_dir = agent_data_dir(self.workspace) / "runs" / run_id
        events_path = run_dir / "events.jsonl"
        report_path = run_dir / "report.md"
        logger = EventLogger(events_path)
        events: list[AgentEvent] = []

        def emit(event: AgentEvent) -> None:
            events.append(event)
            logger.write(event)

        emit(AgentEvent("start", "Agent run started", {"run_id": run_id, "task": task}))
        self.memory.add(self.config.agent.session_id, "task", task)

        try:
            retrieved = self._retrieve(task)
            plan = heuristic_plan(task, self.config.agent.mode)
            emit(AgentEvent("plan", "Plan created", {"items": plan}))
            final = self._loop(task, retrieved, plan, emit)
        except (LLMClientError, ValueError, KeyError) as exc:
            final = f"Agent run failed: {exc}"
            emit(AgentEvent("error", final))

        emit(AgentEvent("final", final))
        self.memory.add(self.config.agent.session_id, "final", final)
        report = generate_report(task, events)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report, encoding="utf-8")
        return RunResult(
            run_id=run_id,
            final=final,
            events_path=events_path,
            report_path=report_path,
            steps=len([event for event in events if event.type == "tool_call"]),
        )

    def _loop(
        self,
        task: str,
        retrieved: list[SearchResult],
        plan: list[str],
        emit: Callable[[AgentEvent], None],
    ) -> str:
        messages = self._initial_messages(task, retrieved, plan)
        final = "达到最大步数，未得到 final 输出。"
        for step in range(1, self.config.agent.max_steps + 1):
            result = self.llm.chat(
                messages,
                tools=self.tools.openai_tools() if self.config.agent.enable_native_tool_call else None,
                temperature=0.2,
            )
            emit(AgentEvent("model", f"Model response at step {step}", {"content": result.content}))
            native_tool = _native_tool_call(result) if self.config.agent.enable_native_tool_call else None
            if native_tool is not None:
                tool_name, tool_args = native_tool
                emit(
                    AgentEvent(
                        "tool_call",
                        f"Calling {tool_name}",
                        {"tool": tool_name, "args": tool_args, "thought": "native tool_call"},
                    )
                )
                tool_result = self.tools.execute(tool_name, tool_args)
                emit(
                    AgentEvent(
                        "tool_result",
                        tool_result.output or tool_result.error,
                        {
                            "tool": tool_name,
                            "success": tool_result.success,
                            "data": tool_result.data,
                            "error": tool_result.error,
                        },
                    )
                )
                messages.append({"role": "assistant", "content": result.content or str(result.tool_calls)})
                messages.append({"role": "user", "content": f"工具结果：{tool_result.to_dict()}"})
                continue
            try:
                action = parse_action(result.content)
            except ActionParseError as exc:
                emit(
                    AgentEvent(
                        "error",
                        f"Invalid JSON Action at step {step}: {exc}",
                        {"content_preview": _truncate(result.content, 1200)},
                    )
                )
                if step >= self.config.agent.max_steps:
                    raise
                messages.append({"role": "assistant", "content": _truncate(result.content, 4000)})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "你的上一次输出不是合法 JSON Action，可能是 JSON 被截断、混入了额外文本，"
                            "或在 content/patch 中生成了过长内容。请重新输出一个完整 JSON 对象。"
                            "不要输出 Markdown 代码块，不要输出 JSON 之外的文字。"
                            "如果当前权限不允许写文件或运行测试，请不要调用对应工具，直接用 final 说明。"
                        ),
                    }
                )
                continue
            if action.final is not None:
                final = action.final
                break
            if not action.tool:
                raise ValueError("JSON Action missing action.tool")
            emit(
                AgentEvent(
                    "tool_call",
                    f"Calling {action.tool}",
                    {"tool": action.tool, "args": action.args, "thought": action.thought},
                )
            )
            tool_result = self.tools.execute(action.tool, action.args)
            emit(
                AgentEvent(
                    "tool_result",
                    tool_result.output or tool_result.error,
                    {
                        "tool": action.tool,
                        "success": tool_result.success,
                        "data": tool_result.data,
                        "error": tool_result.error,
                    },
                )
            )
            messages.append({"role": "assistant", "content": result.content})
            messages.append({"role": "user", "content": f"工具结果：{tool_result.to_dict()}"})
            if not tool_result.success and self.config.agent.mode == "plan-execute-replan":
                emit(AgentEvent("plan", "Tool failed; continue with replanning context"))
        return final

    def _initial_messages(
        self,
        task: str,
        retrieved: list[SearchResult],
        plan: list[str],
    ) -> list[dict[str, str]]:
        context = "\n\n".join(
            f"[{item.path} score={item.score:.3f}]\n{item.chunk}" for item in retrieved
        )
        memory = self.memory.summarize(self.config.agent.session_id)
        return [
            {
                "role": "system",
                "content": build_agent_system_prompt(
                    self.config.agent.mode,
                    self.tools.names(),
                    allow_write=self.config.tools.allow_write,
                    allow_shell=self.config.tools.allow_shell,
                ),
            },
            {
                "role": "user",
                "content": build_agent_user_prompt(task, context, memory, plan),
            },
        ]

    def _retrieve(self, task: str) -> list[SearchResult]:
        if not (agent_data_dir(self.workspace) / "index.sqlite").exists():
            self.rag.index_workspace()
        return self.rag.query(task, limit=5)


def _native_tool_call(result: ChatResult) -> tuple[str, dict[str, object]] | None:
    if not result.tool_calls:
        return None
    function = result.tool_calls[0].get("function", {})
    name = function.get("name")
    raw_args = function.get("arguments") or "{}"
    if not name:
        return None
    args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
    return str(name), args


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "\n...[truncated]"
