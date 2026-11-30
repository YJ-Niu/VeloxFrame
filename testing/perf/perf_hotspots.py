"""聚焦 profiling：剖析 Series/DataFrame 常见运算，定位 Python 层 for 循环热点。

用法: .venv/bin/python testing/perf/perf_hotspots.py
输出: tottime 排序 top 35（自耗时最高的函数 = 优化候选）。
"""
import cProfile
import io
import pstats

import veloxframe as pd

N = 1000000


def workload():
    # --- int Series 逐元素运算 ---
    s_int = pd.Series(list(range(N)))
    r = []
    r.append(s_int + 1)          # 算术
    r.append(s_int * 2)
    r.append(s_int > N // 2)     # 比较
    r.append(s_int.isin([1, 2, 3]))
    r.append(s_int[s_int > N // 2])  # boolean filter
    r.append(s_int.apply(lambda x: x + 1))  # apply
    # 聚合
    s_int.sum(); s_int.mean(); s_int.max(); s_int.min()
    # --- DataFrame 行/列运算 ---
    df = pd.DataFrame({"a": list(range(N)), "b": list(range(N, 2 * N))})
    df["c"] = df["a"] + df["b"]
    df2 = df[df["a"] > N // 2]
    df.to_dict()
    return r


pr = cProfile.Profile()
pr.enable()
workload()
pr.disable()
buf = io.StringIO()
pstats.Stats(pr, stream=buf).sort_stats("tottime").print_stats(35)
print(buf.getvalue())
