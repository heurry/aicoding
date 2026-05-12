# aicoding

`aicoding` 是一个面向本地 AI Coding 工作流的 Agent 平台。它通过 vLLM 或其他 OpenAI-compatible API 调用本地/私有模型，并提供项目索引、上下文检索、任务执行、工具调用、运行事件追踪、报告生成和浏览器界面。

项目重点不是单纯提供一组 Prompt 模板，而是把“理解任务 -> 检索项目上下文 -> 制定计划 -> 调用工具 -> 验证结果 -> 生成报告”的流程沉淀成一个可运行、可审计、可扩展的本地 Agent 系统。

## 核心能力

- 本地 Agent 执行：基于 `plan-execute-replan` 流程执行一次完整 coding 任务。
- OpenAI-compatible 模型接入：默认面向本地 vLLM，也可接入兼容 `/v1/chat/completions` 的服务。
- RAG 项目索引：把 workspace 文件索引到本地 SQLite，供 Agent 检索上下文。
- 工具调用：内置文件读取、文本搜索、写文件、补丁应用、测试运行、Git diff 等工具。
- 安全边界：写文件和运行 shell 默认关闭，路径限制在 workspace 内。
- 事件追踪：记录 `plan`、`model`、`tool_call`、`tool_result`、`final` 等事件。
- 浏览器界面：提供本地 Web UI，用于创建任务、运行 Agent、查看实时事件和结果。
- 报告生成：从运行事件生成 Markdown 报告，便于复盘和交付。
- 工作区模板：保留需求分析、设计、任务拆解、测试计划等模板能力，用作 Agent 执行任务时的结构化工作区。

## 安装

本地开发安装：

```bash
python -m pip install -e ".[dev]"
```

查看命令：

```bash
aicoding --help
aicoding agent --help
```

如果还没有安装入口命令，也可以直接运行：

```bash
python -m aicoding.cli --help
```

## 快速开始

### 1. 准备本地模型服务

启动一个 OpenAI-compatible 的模型服务，例如 vLLM：

```bash
vllm serve Qwen/Qwen2.5-Coder-7B-Instruct \
  --host 127.0.0.1 \
  --port 8000
```

如果使用原生 tool call，请根据模型和 vLLM 版本补充 `--enable-auto-tool-choice` 和对应的 `--tool-call-parser`。默认配置使用 JSON Action 协议，不要求模型服务支持原生 tool call。

### 2. 生成 Agent 配置

在要处理的项目目录中执行：

```bash
aicoding agent config init
```

默认会生成 `aicoding-agent.yaml`：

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

默认配置只允许安全读操作。需要让 Agent 修改文件或运行测试时，再显式打开：

```yaml
tools:
  allow_write: true
  allow_shell: true
```

### 3. 索引项目上下文

```bash
aicoding agent index
```

索引结果会写入：

```text
.aicoding/agent/index.sqlite
```

### 4. 运行一次 Agent 任务

```bash
aicoding agent run "阅读当前项目，修复 README 中过时的项目介绍"
```

运行完成后会输出最终结果，并生成事件和报告路径：

```text
.aicoding/agent/runs/<run_id>/events.jsonl
.aicoding/agent/runs/<run_id>/report.md
```

### 5. 打开浏览器界面

```bash
aicoding agent ui
```

访问：

```text
http://127.0.0.1:8766
```

Web UI 支持创建任务、启动 Agent run，并实时查看排队、规划、模型输出、工具调用、工具结果、错误和最终回答。

## 常用命令

```bash
# 生成默认配置
aicoding agent config init

# 索引当前 workspace
aicoding agent index

# 启动本地对话
aicoding agent chat

# 执行一次完整任务
aicoding agent run "实现一个具体任务"

# Review 当前项目
aicoding agent review

# 从最近一次运行生成报告
aicoding agent report --task "任务名称"

# 启动 SSE 事件流
aicoding agent serve

# 启动浏览器 UI
aicoding agent ui
```

## 运行数据

Agent 运行数据保存在当前 workspace 的 `.aicoding/agent/` 下：

```text
.aicoding/agent/
├── index.sqlite
├── memory.sqlite
└── runs/
    └── <run_id>/
        ├── events.jsonl
        └── report.md
```

这些文件属于本地运行状态，默认不会提交到 Git。

## 工具安全边界

内置工具包括：

- `list_files`
- `read_file`
- `search_text`
- `write_file`
- `apply_patch`
- `run_tests`
- `git_diff`

安全策略：

- 所有路径限制在 workspace 内。
- `write_file` 和 `apply_patch` 默认关闭。
- `run_tests` 默认关闭。
- shell 命令会拒绝明显危险的操作，例如 `rm -rf` 和 `git reset --hard`。
- 是否允许写文件和运行 shell 由 `aicoding-agent.yaml` 控制。

## Function Call 策略

Agent 支持两种工具调用方式。

默认方式是 JSON Action。它不依赖 vLLM 的原生 tool call 能力，模型只需要按约定输出 JSON：

```json
{"thought": "读取 README", "action": {"tool": "read_file", "args": {"path": "README.md"}}}
```

完成任务时输出：

```json
{"thought": "完成", "final": "最终结果"}
```

如果模型服务支持 OpenAI-compatible 原生 `tool_calls`，可以在配置中打开：

```yaml
agent:
  enable_native_tool_call: true
```

此时 vLLM 启动参数也需要包含 `--enable-auto-tool-choice` 和匹配模型的 `--tool-call-parser`。

## 工作区模板

`aicoding` 仍然内置一组结构化工作区模板，用来把一个 coding 任务拆成需求、设计、任务、测试和报告。这些模板现在是 Agent 平台的辅助能力，不是项目的主定位。

创建空工作区：

```bash
aicoding init demo-task
```

基于原始需求创建工作区：

```bash
aicoding new "实现一个增量文件同步 CLI" --name incremental-sync-cli
```

生成的工作区包含：

```text
00_problem_brief.md
01_mvp_scope.md
02_requirements.md
03_design.md
04_tasks.md
05_test_plan.md
06_review_checklist.md
07_final_report.md
prompts/common/
src/
```

查看内置模板和 Prompt：

```bash
aicoding template list
aicoding prompt analyze-requirement
aicoding prompt make-design
aicoding prompt split-tasks
aicoding prompt implement-task
aicoding prompt review-code
aicoding prompt final-report
```

## 项目结构

```text
aicoding/
├── agent/                 # Agent 执行、配置、工具、RAG、事件和 Web UI
├── docs/                  # 项目文档
├── examples/              # 示例工作区
├── prompts/               # 内置 Prompt
├── rubrics/               # 检查清单和评分参考
├── templates/             # 工作区 Markdown 模板
├── tests/                 # 单元测试
├── cli.py                 # Typer CLI 入口
├── generator.py           # 工作区生成逻辑
├── templates.py           # 模板和 Prompt 发现逻辑
└── pyproject.toml
```

## 开发与测试

运行测试：

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest
```

在安装了全局 ROS/launch testing 等 pytest 插件的环境里，建议保留 `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`，避免外部插件影响本项目测试。

检查包入口：

```bash
aicoding --help
aicoding agent --help
```
