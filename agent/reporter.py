"""Final report generation for agent runs."""

from __future__ import annotations

from pathlib import Path

from .events import AgentEvent, read_events


def generate_report(task: str, events: list[AgentEvent]) -> str:
    tool_events = [event for event in events if event.type in {"tool_call", "tool_result"}]
    errors = [event for event in events if event.type == "error"]
    final = next((event.message for event in reversed(events) if event.type == "final"), "")
    tests = [
        event
        for event in events
        if event.type == "tool_result" and event.data.get("tool") == "run_tests"
    ]
    return "\n".join(
        [
            "# Agent Run Report",
            "",
            "## Task",
            "",
            task,
            "",
            "## Implemented Scope",
            "",
            "- 已执行 Agent 计划、上下文检索和工具调用流程。",
            "- 已记录事件日志、工具结果和最终输出。",
            "",
            "## Tool Calls",
            "",
            _format_tool_events(tool_events),
            "",
            "## Test Results",
            "",
            _format_tests(tests),
            "",
            "## Review Conclusion",
            "",
            final or "本次运行未产生 final 输出。",
            "",
            "## Known Limitations",
            "",
            "- 第一版 Agent 依赖本地 vLLM 的 OpenAI-compatible 接口质量。",
            "- 写文件和 shell 默认关闭，需要显式配置开启。",
            "- RAG 使用轻量本地词法检索，后续可替换为向量模型。",
            "",
            "## Errors",
            "",
            _format_errors(errors),
        ]
    )


def generate_report_from_events(task: str, events_path: Path) -> str:
    return generate_report(task, read_events(events_path))


def _format_tool_events(events: list[AgentEvent]) -> str:
    if not events:
        return "- 无工具调用。"
    lines = []
    for event in events:
        tool = event.data.get("tool", "")
        lines.append(f"- [{event.type}] {tool}: {event.message}")
    return "\n".join(lines)


def _format_tests(events: list[AgentEvent]) -> str:
    if not events:
        return "- 未运行测试。"
    lines = []
    for event in events:
        status = "通过" if event.data.get("success") else "失败"
        lines.append(f"- {status}: {event.message}")
    return "\n".join(lines)


def _format_errors(events: list[AgentEvent]) -> str:
    if not events:
        return "- 无。"
    return "\n".join(f"- {event.message}" for event in events)
