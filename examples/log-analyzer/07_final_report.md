# Final Report: Log Analyzer

## Summary

实现了一个日志分析 CLI，支持固定格式日志解析、统计聚合和 JSON 输出。

## How to Run

```bash
PYTHONPATH=examples/log-analyzer/src python -m log_analyzer examples/log-analyzer/sample.log
```

## How to Test

```bash
PYTHONPATH=examples/log-analyzer/src pytest examples/log-analyzer/tests
```

## Known Limitations

- 只支持单行固定格式日志。
- 未做大文件流式优化。
- 未支持自定义日志格式。
