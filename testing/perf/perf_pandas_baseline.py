"""pandas workload 基线（与 perf_hotspots.py 完全同口径，供性能验收对照）。

用途：测试文档（TESTING.md）性能验收节的主对照——同一 workload（N=1M）在
pandas 3.1.1 上的 cProfile 总耗时，作为「veloxframe 必须快过 pandas」的基线。

用法: .venv/bin/python testing/perf/perf_pandas_baseline.py
口径: 1 次预热（页缓存/首次分配）+ 1 次 cProfile 计时；workload 函数体与
      testing/perf/perf_hotspots.py 逐项一致（仅 import 换成 pandas）。
"""
import cProfile
import io
import pstats

import pandas as pd

N = 1000000


def workload():
    # --- int Series 逐元素运算（与 perf_hotspots 同口径）---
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


def main() -> None:
    workload()  # 预热
    pr = cProfile.Profile()
    pr.enable()
    workload()
    pr.disable()
    buf = io.StringIO()
    pstats.Stats(pr, stream=buf).sort_stats("tottime").print_stats(15)
    out = buf.getvalue()
    # 首行即 "N function calls in X.XXX seconds"
    first = out.splitlines()[0]
    print(f"pandas baseline: {first}")
    print(out)


if __name__ == "__main__":
    main()
