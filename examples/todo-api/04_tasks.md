# Tasks: Todo API

## T-001 Implement Todo Model

目标：
实现 Todo 数据结构和序列化。

验收标准：
- Todo 可以转成 dict。
- Todo 可以从 dict 还原。

## T-002 Implement CRUD Service

目标：
实现 create、list、get、update、delete。

验收标准：
- CRUD 主链路通过。
- 查询不存在 ID 返回明确异常。

## T-003 Implement Persistence

目标：
将 Todo 列表保存到 JSON 文件并可重新加载。

验收标准：
- 新 service 可以读取已有数据。

## T-004 Add Tests and Final Report

目标：
补充自动化测试和交付说明。

验收标准：
- pytest 通过。
- final report 包含运行命令和已知限制。
