# Tasks: Log Analyzer

## T-001 Implement Parser

目标：
实现日志行解析。

验收标准：
- 合法行返回 LogRecord。
- 非法行抛出 LogParseError。

## T-002 Implement Analyzer

目标：
实现总量、level、service 和 error messages 统计。

验收标准：
- 多行输入可以得到正确聚合结果。

## T-003 Implement CLI

目标：
从文件读取日志并输出 JSON。

验收标准：
- CLI 可以读取 sample.log。
- 输出包含 total、by_level、by_service、errors。

## T-004 Add Tests and Final Report

目标：
补充测试和交付说明。

验收标准：
- pytest 通过。
- final report 包含运行命令和已知限制。
