"""8.85 微基准：to_numpy Rust 打包 + from_buffer_typed 直构。

运行: $V/.venv/bin/python -u testing/perf/bench_885.py
8.82 基线: df.to_numpy(1M×4 int+float) = 919 ms / s.to_numpy(1M int) = 123 ms
"""
import time

from veloxframe import DataFrame, Series

N = 1_000_000
df = DataFrame({
    "c0": range(N),
    "c1": [i % 1000 for i in range(N)],
    "c2": [float(i) for i in range(N)],
    "c3": [i % 3 for i in range(N)],
})
df_int = DataFrame({
    "c0": range(N),
    "c1": [i % 1000 for i in range(N)],
    "c2": [i % 7 for i in range(N)],
    "c3": [i % 5 for i in range(N)],
})
s_int = Series(range(N))
s_float = Series([float(i) for i in range(N)])
df_str = DataFrame({
    "c0": range(N),
    "c1": ["s%d" % (i % 100) for i in range(N)],
})


def t(fn, n=3):
    best = 1e9
    for _ in range(n):
        a = time.perf_counter()
        fn()
        b = time.perf_counter()
        best = min(best, b - a)
    return best * 1000


print(f"df.to_numpy int+float 1M×4: {t(lambda: df.to_numpy()):8.1f} ms  (基线 919)")
print(f"df.to_numpy int 1M×4:       {t(lambda: df_int.to_numpy()):8.1f} ms")
print(f"s.to_numpy int 1M:          {t(lambda: s_int.to_numpy()):8.1f} ms  (基线 123)")
print(f"s.to_numpy float 1M:        {t(lambda: s_float.to_numpy()):8.1f} ms")
print(f"df.to_numpy str fallback:   {t(lambda: df_str.to_numpy()):8.1f} ms")
