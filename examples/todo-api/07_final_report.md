# Final Report: Todo API

## Summary

实现了一个轻量 Todo 服务层 API，支持 CRUD、本地 JSON 持久化和 pytest 测试。

## How to Test

```bash
PYTHONPATH=examples/todo-api/src pytest examples/todo-api/tests
```

## Implemented Scope

- 创建、查询、更新、删除 Todo。
- 空标题校验。
- 不存在 ID 错误。
- JSON 文件持久化。

## Known Limitations

- 未实现 HTTP 服务。
- 未处理并发写入。
- 未实现用户权限。
