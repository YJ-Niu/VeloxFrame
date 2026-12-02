"""veloxframe workload 基线（与 perf_pandas_baseline.py 完全同口径，供性能验收对照）。

用途：测试文档（TESTING.md）性能验收节的主对照——同一 workload（N=1M）在
veloxframe 上的 cProfile 总耗时，与 pandas 基线（perf_pandas_baseline.py）比较。
验收判据：veloxframe 总耗时 < pandas 基线（Rust 层必须快过纯 Python 参考）。

用法: .venv/bin/python testing/perf/perf_vf_baseline.py
口径: 1 次预热 + 1 次 cProfile 计时；workload 函数体与 perf_hotspots.py 一致。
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




def main() -> None:
    workload()  # 预热
    pr = cProfile.Profile()
    pr.enable()
    workload()
    pr.disable()
    buf = io.StringIO()
    pstats.Stats(pr, stream=buf).sort_stats("tottime").print_stats(15)
    out = buf.getvalue()
    first = out.splitlines()[0]
    print(f"veloxframe baseline: {first}")
    print(out)


if __name__ == "__main__":
    main()
