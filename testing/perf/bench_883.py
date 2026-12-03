"""8.83 微基准：concat Rust 内核（fast path vs fallback 对照）。

运行: $V/.venv/bin/python -u testing/perf/bench_883.py
8.82 基线: df.concat 2x500k x 4 = 102.7 ms（纯 Python 路径）
"""
import time

from veloxframe import DataFrame, Series
import veloxframe as vf


def best(fn, n=3):
    best_t = 1e9
    for _ in range(n):
        a = time.perf_counter()
        fn()
        b = time.perf_counter()
        best_t = min(best_t, b - a)
    return best_t * 1000


N = 500_000

# fast path: 同 schema 4 列（int/int/float/str）
frames = [
    DataFrame({
        "c0": range(N),
        "c1": [i % 1000 for i in range(N)],
        "c2": [float(i) for i in range(N)],
        "c3": ["s%d" % (i % 100) for i in range(N)],
    })
    for _ in range(2)
]
print(f"df.concat 同schema 2x{N}x4: {best(lambda: vf.concat(frames)):.1f} ms")

# fast path: 4 帧
frames4 = [
    DataFrame({"a": range(N // 4), "b": [float(i) for i in range(N // 4)]})
    for _ in range(4)
]
print(f"df.concat 同schema 4x{N // 4}x2: {best(lambda: vf.concat(frames4)):.1f} ms")

# fast path: 含 None 的 int 列
frames_null = [
    DataFrame({"a": [None if i % 10 == 0 else i for i in range(N)]})
    for _ in range(2)
]
print(f"df.concat 含None int 2x{N}x1: {best(lambda: vf.concat(frames_null)):.1f} ms")

# Series fast path
ss_int = [Series(range(N)), Series([i % 7 for i in range(N)])]
print(f"s.concat int 2x{N}: {best(lambda: vf.concat(ss_int)):.1f} ms")
ss_float = [Series([float(i) for i in range(N)]),
            Series([i * 0.5 for i in range(N)])]
print(f"s.concat float 2x{N}: {best(lambda: vf.concat(ss_float)):.1f} ms")

# fallback: 缺列（原 Python 路径）
frames_mixed = [
    DataFrame({"c0": range(N), "c1": [i % 1000 for i in range(N)]}),
    DataFrame({"c1": [i % 500 for i in range(N)], "c2": [float(i) for i in range(N)]}),
]
print(f"df.concat 缺列fallback 2x{N}: {best(lambda: vf.concat(frames_mixed)):.1f} ms")

# fallback: Series str
ts = [Series(["s%d" % (i % 100) for i in range(N)]) for _ in range(2)]
print(f"s.concat str fallback 2x{N}: {best(lambda: vf.concat(ts)):.1f} ms")
