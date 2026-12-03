"""8.87 微基准：SGB.transform Rust 分组状态内核接线 + 惰性 _groups。

运行: $V/.venv/bin/python -u testing/perf/bench_887.py
进程内 A/B：VF_DISABLE_GROUP_TRANSFORM_KERNEL env 开关按调用时读取，
同进程可切换旧/新路径（旧路径 by=Series _compute_groups 已在 8.87 修复
O(n²)→O(n) 物化提升；小尺度 A/B 比加速，1M 绝对计时仅新路径——
旧路径在 1M 下含逐组 1000×(列表构造+内核+scatter)，可用但慢）。
"""
import os
import time

from veloxframe import Series


def t(fn, n=3):
    best = 1e9
    for _ in range(n):
        a = time.perf_counter()
        fn()
        b = time.perf_counter()
        best = min(best, b - a)
    return best * 1000


# --- 1M 绝对计时（新路径）---
N = 1_000_000
s = Series(range(N), name="a")
k = Series([i % 1000 for i in range(N)])
print("=== 1M×1000 组（新路径绝对）===")
for op in ("cumsum", "cumprod", "cummax", "diff", "shift", "pct_change"):
    print(f"sgb.transform({op:10s}): {t(lambda: s.groupby(k).transform(op)):8.1f} ms")

# --- 20k 进程内 A/B（旧 vs 新）---
M = 20_000
s2 = Series(range(M), name="a")
k2 = Series([i % 500 for i in range(M)])
print("=== 20k×500 组 A/B ===")
for op in ("cumsum", "diff", "shift", "pct_change"):
    new = t(lambda: s2.groupby(k2).transform(op))
    os.environ["VF_DISABLE_GROUP_TRANSFORM_KERNEL"] = "1"
    old = t(lambda: s2.groupby(k2).transform(op), n=2)
    del os.environ["VF_DISABLE_GROUP_TRANSFORM_KERNEL"]
    print(
        f"sgb.transform({op:10s}): new {new:7.1f} ms  old {old:7.1f} ms"
        f"  ({old / new:5.1f}x)"
    )
