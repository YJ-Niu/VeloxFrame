"""8.84 微基准：D.sort_values 多键 Rust 内核。

运行: $V/.venv/bin/python -u testing/perf/bench_884.py
8.80 基线: 多键 cmp_to_key + Python gather ≈ 476ms（1M×4）
"""
import time

from veloxframe import DataFrame

N = 1_000_000

df = DataFrame({
    "c0": [i % 1000 for i in range(N)],
    "c1": [i % 97 for i in range(N)],
    "c2": [float(i % 500) for i in range(N)],
    "c3": [i % 7 for i in range(N)],
})


def best(fn, n=3):
    best_t = 1e9
    for _ in range(n):
        a = time.perf_counter()
        fn()
        b = time.perf_counter()
        best_t = min(best_t, b - a)
    return best_t * 1000


print(f"单键 int (c0):            {best(lambda: df.sort_values(by='c0')):.1f} ms")
print(f"单键 float (c2):          {best(lambda: df.sort_values(by='c2')):.1f} ms")
print(f"双键 (c0,c1):             {best(lambda: df.sort_values(by=['c0', 'c1'])):.1f} ms")
print(f"双键混合升降 (c0,c2):     {best(lambda: df.sort_values(by=['c0', 'c2'], ascending=[True, False])):.1f} ms")
print(f"三键 (c0,c1,c3):          {best(lambda: df.sort_values(by=['c0', 'c1', 'c3'])):.1f} ms")
print(f"单键 ignore_index:        {best(lambda: df.sort_values(by='c0', ignore_index=True)):.1f} ms")
