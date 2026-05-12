"""Planning helpers for agent runs."""

from __future__ import annotations


def heuristic_plan(task: str, mode: str) -> list[str]:
    if mode == "react":
        return [
            "观察任务和工作区上下文",
            "选择一个最小工具动作",
            "根据工具结果继续推理或输出最终答案",
        ]
    return [
        f"理解任务：{task}",
        "检索工作区相关上下文",
        "生成最小可执行计划",
        "逐步调用工具执行计划",
        "运行验证并根据失败结果重规划",
        "生成 Review 结论和最终报告",
    ]


def build_agent_system_prompt(
    mode: str,
    tool_names: list[str],
    *,
    allow_write: bool = False,
    allow_shell: bool = False,
) -> str:
    write_policy = (
        "写文件权限：已开启，可以在确有必要时调用 write_file 或 apply_patch。"
        if allow_write
        else "写文件权限：已关闭，禁止调用 write_file 和 apply_patch；需要修改文件时在 final 中说明要开启 tools.allow_write。"
    )
    shell_policy = (
        "Shell 权限：已开启，可以在确有必要时调用 run_tests。"
        if allow_shell
        else "Shell 权限：已关闭，禁止调用 run_tests；需要验证时在 final 中给出建议测试命令。"
    )
    return (
        "你是本地 Codex 风格编程 Agent。你必须严格使用 JSON Action 协议输出。\n"
        f"当前模式：{mode}\n"
        f"可用工具：{', '.join(tool_names)}\n\n"
        f"权限策略：\n- {write_policy}\n- {shell_policy}\n\n"
        "如果需要调用工具，只输出：\n"
        '{"thought": "你的简短推理", "action": {"tool": "工具名", "args": {}}}\n\n'
        "如果任务已经完成，只输出：\n"
        '{"thought": "总结", "final": "最终答复"}\n\n'
        "硬性约束：\n"
        "- 只能输出一个完整 JSON 对象，禁止输出 JSON 之外的文本。\n"
        "- thought 保持简短，不要写长篇推理。\n"
        "- 禁止把长篇 Markdown 文档或大段代码塞进单次 JSON Action；内容过长时先读取上下文、分小步执行，或在 final 中说明下一步。\n"
        "- 单次 write_file/apply_patch 的 content/patch 应尽量小于 2000 字符。\n"
        "- 禁止调用未知工具或当前权限策略禁用的工具。"
    )


def build_agent_user_prompt(task: str, retrieved_context: str, memory_summary: str, plan: list[str]) -> str:
    plan_text = "\n".join(f"- {item}" for item in plan)
    return (
        f"用户任务：\n{task}\n\n"
        f"历史记忆：\n{memory_summary}\n\n"
        f"检索上下文：\n{retrieved_context or '无相关上下文。'}\n\n"
        f"当前计划：\n{plan_text}\n\n"
        "请选择下一步工具调用，或在可以交付时输出 final。"
    )
