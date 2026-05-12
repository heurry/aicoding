# Local Codex Agent

Local Codex Agent 是 AI Coding Interview Kit 的高级能力：通过本地 vLLM 的 OpenAI-compatible API 调用模型，完成“理解需求 -> 检索上下文 -> 制定计划 -> 调用工具 -> 验证 -> Review -> 报告”的 Agent 流程。

## 配置

生成默认配置：

```bash
aicoding agent config init
```

默认配置文件为 `aicoding-agent.yaml`：

```yaml
llm:
  base_url: http://127.0.0.1:8000/v1
  model: Qwen/Qwen2.5-Coder-7B-Instruct
  api_key: EMPTY
  timeout_seconds: 300
  max_tokens: 4096
  context_window: 32768
agent:
  mode: plan-execute-replan
  max_steps: 8
  enable_native_tool_call: false
tools:
  allow_write: false
  allow_shell: false
```

默认只允许安全读操作。需要让 Agent 写文件或运行测试时，显式把 `tools.allow_write` 或 `tools.allow_shell` 改为 `true`。

`llm.timeout_seconds` 是单次 vLLM HTTP 请求的等待时间。慢速本地模型建议设置为 `300` 到 `600` 秒；`llm.max_tokens` 用于限制单次模型输出长度。`llm.context_window` 应和 vLLM 的 `--max-model-len` 保持一致。注意 `输入 token + max_tokens` 不能超过上下文窗口，32K 模型通常建议把 `max_tokens` 设为 `4096` 到 `8192`。

如果你的 vLLM 启动时没有设置 `--enable-auto-tool-choice` 和 `--tool-call-parser`，保持 `agent.enable_native_tool_call: false`。此时 Agent 会使用 JSON Action 协议模拟工具调用，不会向 vLLM 请求 `tool_choice=auto`。

## 常用命令

索引当前项目：

```bash
aicoding agent index
```

启动本地对话：

```bash
aicoding agent chat
```

执行一次 Agent 任务：

```bash
aicoding agent run "实现高性能增量数据同步 CLI 工具"
```

Review 当前项目：

```bash
aicoding agent review
```

从最近一次运行生成报告：

```bash
aicoding agent report --task "实现高性能增量数据同步 CLI 工具"
```

启动 SSE 事件流：

```bash
aicoding agent serve
```

访问：

```text
http://127.0.0.1:8765/events
```

启动浏览器界面：

```bash
aicoding agent ui
```

访问：

```text
http://127.0.0.1:8766
```

界面支持输入任务、启动一次 Agent run，并实时展示 `queued`、`plan`、`model`、`tool_call`、`tool_result`、`error`、`final` 等事件。

浏览器界面也可以直接创建标准面试任务工作区：在 `Task Workspace` 中填写目录名和原始需求，点击 `Create Workspace` 后会生成 `original_requirement.md`、`00_problem_brief.md` 到 `07_final_report.md`、`prompts/common/` 和 `src/`。随后按 `需求分析 -> 设计方案 -> 任务拆解 -> 实现任务 -> 测试报告` 的按钮顺序逐步执行 Agent。

## 运行数据

Agent 运行数据保存在：

```text
.aicoding/agent/
├── index.sqlite
├── memory.sqlite
└── runs/
    └── <run_id>/
        ├── events.jsonl
        └── report.md
```

## 工具安全边界

内置工具包括：

- `list_files`
- `read_file`
- `search_text`
- `write_file`
- `apply_patch`
- `run_tests`
- `git_diff`

所有路径都会限制在 workspace 内。`write_file` 和 `apply_patch` 默认关闭，`run_tests` 默认关闭。Shell 命令会拒绝明显危险的命令，例如 `rm -rf` 和 `git reset --hard`。

## Function Call 策略

Agent 优先使用 vLLM/OpenAI-compatible 的原生 `tool_calls`。如果模型不稳定或不支持工具调用，则降级为 JSON Action：
当 `agent.enable_native_tool_call: true` 时，Agent 会向 vLLM 发送 OpenAI-compatible `tools` 和 `tool_choice=auto`。这要求 vLLM 启动参数包含 `--enable-auto-tool-choice` 和匹配模型的 `--tool-call-parser`。

默认 `agent.enable_native_tool_call: false`，Agent 使用 JSON Action：

```json
{"thought": "读取 README", "action": {"tool": "read_file", "args": {"path": "README.md"}}}
```

完成任务时输出：

```json
{"thought": "完成", "final": "最终结果"}
```
