"""8.88 微基准：DGB._agg typed 单趟分组聚合内核。

运行: $V/.venv/bin/python -u testing/perf/bench_888.py
进程内 A/B：VF_DISABLE_GROUP_AGG_KERNEL env 开关按调用时读取，
同进程可切换旧/新路径。基线（旧路径）~490ms/op（8.88 前剖析值）。
"""
import os
import time

from veloxframe import DataFrame

N = 1_000_000
df = DataFrame(
    {
        "k": [i % 1000 for i in range(N)],
        "a": [i % 100 for i in range(N)],
        "b": [float(i) for i in range(N)],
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


for op in ("sum", "mean", "min", "max", "count"):
    os.environ.pop("VF_DISABLE_GROUP_AGG_KERNEL", None)
    new = t(lambda: df.groupby("k").__getattribute__(op)())
    os.environ["VF_DISABLE_GROUP_AGG_KERNEL"] = "1"
    old = t(lambda: df.groupby("k").__getattribute__(op)(), n=2)
    os.environ.pop("VF_DISABLE_GROUP_AGG_KERNEL", None)
    print(
        f"df.groupby(k).{op:5s}() 1M×1000组×2值列:"
        f" new {new:7.1f} ms  old {old:7.1f} ms  ({old / new:5.1f}x)"
    )
