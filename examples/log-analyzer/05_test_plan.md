# Test Plan: Log Analyzer

## Unit Tests

- 单元测试：合法日志解析。
- 单元测试：非法日志解析失败。
- 单元测试：统计聚合。

## Integration Tests

- CLI 读取 sample.log 并输出 JSON。

## Manual Demo Tests

- 手工运行 CLI。
- 手工检查 ERROR message 是否被提取。
