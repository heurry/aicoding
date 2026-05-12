# Design: Log Analyzer

## Technical Stack

- Python standard library.
- `re` for parsing.
- `collections.Counter` for aggregation.
- argparse for CLI.
- pytest for tests.

## Module Design

- `LogRecord`：结构化日志行。
- `parse_line`：单行解析。
- `analyze_lines`：统计聚合。
- `main`：CLI 入口。
