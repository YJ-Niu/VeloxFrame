# Release Notes

## v1.0.2 (2026-12-04)

> 正式版（1.0.x 系列首个标签化发布；更早的 v2.0.x tag 为旧 rspandas 时代
> 遗留，非同一版本线）。

### 亮点
- Rust 内核：typed 单趟分组聚合（SGB/DGB sum/mean/min/max/count/
  std/var/median，1M×1000 组 11-13ms）与 typed value_counts
  1M×1000 组 1.0ms
- 零穿越边界：SGB/value_counts 结果 Rust 侧构造直接返回（1M 结果构造
  边界 5.8ms → ~1.7ms）
- 性能验收：workload 0.317s
  （回归线 < 0.6s）
- 质量设施：131 文件 / 2611 项探针深度回归库 + 59 用例 A/B 语义电池 +
  993 pytest 用例，全绿