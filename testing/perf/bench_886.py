"""8.86 微基准：groupby transform Rust 单趟分组状态内核。

运行: $V/.venv/bin/python -u testing/perf/bench_886.py
8.82 基线: df.groupby('c1').transform('cumsum') = 658 ms（1M×4 值列、1000 组）
"""
import time

from veloxframe import DataFrame

N = 1_000_000
df = DataFrame(
    {
        "c0": range(N),
        "c1": [i % 1000 for i in range(N)],
        "c2": [float(i) for i in range(N)],
        "c3": [i % 3 for i in range(N)],
    }
)


def t(fn, n=3):
    best = 1e9
    for _ in range(n):
        a = time.perf_counter()
        fn()
        b = time.perf_counter()
        best = min(best, b - a)
    return best * 1000


print(f"transform('cumsum')     1M×3值×1000组: {t(lambda: df.groupby('c1').transform('cumsum')):8.1f} ms  (基线 658)")
print(f"transform('cumprod')              : {t(lambda: df.groupby('c1').transform('cumprod')):8.1f} ms")
print(f"transform('cummax')               : {t(lambda: df.groupby('c1').transform('cummax')):8.1f} ms")
print(f"transform('diff')                 : {t(lambda: df.groupby('c1').transform('diff')):8.1f} ms")
print(f"transform('shift')                : {t(lambda: df.groupby('c1').transform('shift')):8.1f} ms")
print(f"transform('pct_change')           : {t(lambda: df.groupby('c1').transform('pct_change')):8.1f} ms")
