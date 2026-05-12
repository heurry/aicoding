# AI Coding Interview Kit

一个面向 AI Coding 面试场景的开发流程模板与 CLI 工具，用来把面试官给出的模糊需求，快速整理成需求分析、MVP 范围、技术设计、任务拆解、测试计划、Review 清单和最终交付报告。

这个项目的目标不是让 AI 一次性生成完整代码，而是帮助你在面试中展示一套可控、可解释、可验证的 AI 辅助开发流程。

## 项目价值

在 AI Coding 面试中，重要的不只是代码生成速度，还包括：

- 是否能理解和澄清需求。
- 是否能控制 MVP 范围。
- 是否能把任务拆成可独立验证的小步骤。
- 是否能约束 AI 每次只实现一个任务。
- 是否能把验收标准转成测试。
- 是否能 Review 代码质量和边界条件。
- 是否能输出清晰的交付说明。

## 安装

本地开发安装：

```bash
python -m pip install -e ".[dev]"
```

如果没有安装入口命令，也可以直接使用：

```bash
python -m aicoding.cli --help
```

## 完整使用示例

下面用一个完整面试任务演示工作流。

### 1. 定义初始需求

建议把面试官给出的原始需求先整理成结构化格式：

```text
我想做一个：高性能增量数据同步 CLI 工具。

目标用户是：
需要在本地目录之间同步大量文件的开发者、测试工程师和运维人员。

核心问题是：
每次同步全量复制太慢，需要只同步新增或变更文件，并能清楚看到同步结果。

必须实现的功能：
1. 支持从源目录同步到目标目录。
2. 只同步新增或变更文件，跳过未变化文件。
3. 支持 dry-run，预览将要同步的文件。
4. 基于文件大小和修改时间判断文件是否变化。
5. 输出同步结果统计，并处理常见错误。
```

在面试中不要直接让 AI 写完整项目，先创建标准工作区：

```bash
aicoding new "我想做一个：高性能增量数据同步 CLI 工具。目标用户是：需要在本地目录之间同步大量文件的开发者、测试工程师和运维人员。核心问题是：每次同步全量复制太慢，需要只同步新增或变更文件，并能清楚看到同步结果。必须实现的功能：1. 支持从源目录同步到目标目录。2. 只同步新增或变更文件，跳过未变化文件。3. 支持 dry-run，预览将要同步的文件。4. 基于文件大小和修改时间判断文件是否变化。5. 输出同步结果统计，并处理常见错误。" --name incremental-sync-cli
```

生成目录：

```text
incremental-sync-cli/
├── original_requirement.md
├── 00_problem_brief.md
├── 01_mvp_scope.md
├── 02_requirements.md
├── 03_design.md
├── 04_tasks.md
├── 05_test_plan.md
├── 06_review_checklist.md
├── 07_final_report.md
├── prompts/
│   └── common/
└── src/
```

### Prompt 使用顺序

| 阶段 | 使用命令 | 输入上下文 | 输出落点 |
| --- | --- | --- | --- |
| 需求分析 | `aicoding prompt analyze-requirement` | 原始需求或 `original_requirement.md` | `00_problem_brief.md` |
| 技术设计 | `aicoding prompt make-design` | `00_problem_brief.md`、`01_mvp_scope.md`、`02_requirements.md` | `03_design.md` |
| 任务拆解 | `aicoding prompt split-tasks` | `00_problem_brief.md`、`01_mvp_scope.md`、`03_design.md` | `04_tasks.md` |
| 单任务实现 | `aicoding prompt implement-task` | `04_tasks.md` 中指定任务和相关设计文档 | 代码、测试和实现说明 |
| 代码 Review | `aicoding prompt review-code` | 需求、设计、任务、测试计划和当前代码 | `06_review_checklist.md` |
| 最终交付 | `aicoding prompt final-report` | 需求、任务、测试结果和 Review 结论 | `07_final_report.md` |

### 2. 分析需求

先查看原始需求：

```bash
cat incremental-sync-cli/original_requirement.md
```

然后使用通用 Prompt 辅助填写 `00_problem_brief.md`：

```bash
aicoding prompt analyze-requirement
```

把 AI 输出整理到 `00_problem_brief.md`。这一阶段只做需求分析，不写代码。建议明确：

- 核心问题：如何判断文件是否需要同步。
- 输入：源目录、目标目录、可选参数。
- 输出：同步结果、跳过数量、失败列表。
- 约束：本地文件系统、增量同步、基础性能。
- 需要确认的问题：是否需要删除目标端多余文件、是否需要校验 hash、是否需要并发。

### 3. 定义 MVP 范围

填写 `01_mvp_scope.md`，把范围控制在面试可交付版本：

必须实现：

- 从源目录复制新增文件到目标目录。
- 对比文件大小和修改时间，只同步变化文件。
- 支持 `--dry-run`，只展示将要同步的文件。
- 输出统计信息：新增、更新、跳过、失败。
- 对源目录不存在、目标路径不可写等错误给出明确提示。
- 提供 pytest 测试。

暂不实现：

- 分布式同步。
- 远程对象存储。
- 复杂权限系统。
- 文件内容 hash 全量校验。
- 高级并发调度。

### 4. 生成技术设计

使用设计 Prompt：

```bash
aicoding prompt make-design
```

然后把输出写入 `03_design.md`。推荐设计：

```text
src/
├── incremental_sync/
│   ├── __init__.py
│   ├── cli.py
│   ├── scanner.py
│   ├── syncer.py
│   └── models.py
└── tests/
    ├── test_scanner.py
    ├── test_syncer.py
    └── test_cli.py
```

建议模块职责：

- `scanner.py`：扫描源目录和目标目录，判断新增、变更、跳过。
- `syncer.py`：执行复制或 dry-run。
- `models.py`：定义同步计划和统计结果。
- `cli.py`：解析命令行参数并输出结果。

### 5. 拆分任务

使用任务拆解 Prompt：

```bash
aicoding prompt split-tasks
```

把输出写入 `04_tasks.md`，拆成小任务，例如：

```text
T-001 初始化 Python 包结构和 CLI 入口
T-002 实现文件扫描和变更判断
T-003 实现 dry-run 同步计划
T-004 实现真实文件复制
T-005 实现统计输出和错误处理
T-006 补充单元测试和 CLI 测试
T-007 Review 并输出 final report
```

每个任务都要写清楚：

- 目标。
- 涉及文件。
- 验收标准。
- 测试命令。

### 6. 每次只让 AI 实现一个任务

例如只实现 T-001：

```bash
aicoding prompt implement-task
```

给 AI 的实际指令可以写成：

```text
现在只实现 04_tasks.md 里的 T-001。
要求：
1. 只创建项目结构和 CLI 入口。
2. 不要实现文件扫描、同步逻辑或后续任务。
3. 写完后说明修改了哪些文件。
4. 给出运行命令和测试命令。
```

完成 T-001 并验证后，再继续 T-002、T-003。这样可以避免 AI 一次性过度实现，也方便面试官看到你的工程控制能力。

### 7. 编写测试计划

填写 `05_test_plan.md`，把验收标准转成测试：

- 单元测试：文件大小相同且修改时间相同，应跳过。
- 单元测试：源文件不存在于目标目录，应标记为新增。
- 单元测试：源文件大小不同，应标记为更新。
- CLI 测试：`--dry-run` 不应实际复制文件。
- CLI 测试：真实同步后目标目录包含新增文件。
- 错误测试：源目录不存在时返回非 0 退出码。

### 8. Review 和交付检查

实现完成后运行结构检查：

```bash
aicoding check incremental-sync-cli
```

再使用 Review Prompt：

```bash
aicoding prompt review-code
```

重点检查：

- 是否满足 MVP。
- 是否有过度实现。
- 是否覆盖 dry-run、跳过、更新、错误路径。
- 是否有不必要复杂设计。
- 测试命令是否稳定通过。

最后使用交付报告 Prompt：

```bash
aicoding prompt final-report
```

把输出整理到 `07_final_report.md`，包括：

- 已实现功能。
- 运行命令。
- 测试命令。
- 测试结果。
- Review 结论。
- 已知限制。
- 后续可改进项。
- 面试讲解要点。

## 常用命令

创建空白工作区：

```bash
aicoding init my-demo
```

从需求创建任务工作区：

```bash
aicoding new "请实现高性能增量数据同步 CLI 工具" --name incremental-sync-cli
```

查看模板列表：

```bash
aicoding template list
```

查看通用 Prompt：

```bash
aicoding prompt implement-task
aicoding prompt final-report
```

兼容工具名写法：

```bash
aicoding prompt codex implement-task
```

检查工作区结构：

```bash
aicoding check incremental-sync-cli
```

## 开发与测试

运行项目自身测试：

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest
```

运行 lint：

```bash
ruff check .
```

运行示例项目测试：

```bash
PYTHONPATH=examples/todo-api/src pytest examples/todo-api/tests
PYTHONPATH=examples/log-analyzer/src pytest examples/log-analyzer/tests
```

## 本地 Codex Agent

项目还提供一个本地 Agent Runtime，可以通过 vLLM 暴露的 OpenAI-compatible 接口调用本地模型，覆盖上下文检索、计划执行、工具调用、SSE 事件流、记忆和报告生成。

生成配置：

```bash
aicoding agent config init
```

索引当前项目：

```bash
aicoding agent index
```

运行一次 Agent 任务：

```bash
aicoding agent run "实现高性能增量数据同步 CLI 工具"
```

启动本地浏览器界面：

```bash
aicoding agent ui
```

打开：

```text
http://127.0.0.1:8766
```

在网页中按这个顺序执行：

1. 在 `Task Workspace` 区域填写 `Name`，例如 `incremental-sync-cli`。
2. 在需求输入框粘贴初始需求，点击 `Create Workspace`。这一步会生成 `original_requirement.md`、`00_problem_brief.md` 到 `07_final_report.md`、`prompts/common/` 和 `src/`。
3. 依次点击 `需求分析`、`设计方案`、`任务拆解`、`实现任务`、`测试报告`，每次按钮会把当前步骤的指令填入对话框。
4. 检查指令后点击 `Run Agent`，右侧 `Run Trace` 会展示模型输出、工具调用、工具结果和最终答复。

查看本地 Agent 详细说明：

```bash
cat docs/local_agent.md
```
