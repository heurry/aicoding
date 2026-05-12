# Workflow

AI Coding Interview Kit 的核心流程是把模糊面试需求转成可验证交付。

## Steps

1. 保存原始需求到 `original_requirement.md`。
2. 用 `00_problem_brief.md` 分析问题、输入输出、约束和不确定点。
3. 用 `01_mvp_scope.md` 锁定必须实现和暂不实现的内容。
4. 用 `03_design.md` 明确技术栈、模块、接口和错误处理。
5. 用 `04_tasks.md` 拆成可独立验收的小任务。
6. 每次只让 AI 实现一个任务。
7. 用 `05_test_plan.md` 把验收标准转成测试。
8. 用 `06_review_checklist.md` 做代码 Review。
9. 用 `07_final_report.md` 交付运行方式、测试结果和已知限制。

## Command Flow

```bash
aicoding new "实现一个 Todo API，支持增删改查和本地持久化"
aicoding prompt analyze-requirement
aicoding prompt implement-task
aicoding check interview-task
```
