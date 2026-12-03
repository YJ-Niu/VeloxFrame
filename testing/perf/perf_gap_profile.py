#!/usr/bin/env python3
"""top 差距聚焦剖析：cProfile 各操作的耗时分布（N 视操作选 1M/100k）。

用法：.venv/bin/python testing/perf/perf_gap_profile.py [op]
不传 op 则跑全部；op 名与 OPF 键一致。
"""

import cProfile
import pstats
import sys
import io

N = 1_000_000
NK = 100_000  # 病态操作（duplicated 等）用 100k 揭示复杂度


def build():
    import veloxframe as pd

    df = pd.DataFrame({f"c{i}": list(range(N)) for i in range(4)})
    s = df["c0"]
    return df, s


def main():
    df, s = build()
    dfk = df.head(NK)

    OPF = {
        "duplicated": (lambda: dfk.duplicated(), "100k"),
        "drop_duplicates": (lambda: dfk.drop_duplicates(), "100k"),
        "dropna": (lambda: df.dropna(), "1M"),
        "sort_values": (lambda: df.sort_values("c0"), "1M"),
        "round": (lambda: s.round(2), "1M"),
        "std": (lambda: s.std(), "1M"),
        "clip": (lambda: df.clip(0, N // 2), "1M"),
        "copy": (lambda: df.copy(), "1M"),
        "concat": (lambda: __import__("veloxframe").concat([df, df]), "1M"),
        "to_numpy": (lambda: s.to_numpy(), "1M"),
        "reset_index": (lambda: df.reset_index(drop=True), "1M"),
        "memory_usage": (lambda: df.memory_usage(), "1M"),
        "c0_add1": (lambda: df["c0"] + 1, "1M"),
        "bool_mask": (lambda: df[df["c0"] > N // 2], "1M"),
        "value_counts": (lambda: s.value_counts(), "1M"),
        "nlargest": (lambda: df.nlargest(10, "c0"), "1M"),
    }

    which = sys.argv[1] if len(sys.argv) > 1 else None
    for name, (f, scale) in OPF.items():
        if which and name != which:
            continue
        pr = cProfile.Profile()
        pr.enable()
        try:
            f()
        except Exception as e:
            print(f"=== {name} ({scale}) 异常 {type(e).__name__}: {e}")
            continue
        pr.disable()
        buf = io.StringIO()
        ps = pstats.Stats(pr, stream=buf).sort_stats("tottime")
        ps.print_stats(8)
        # 总耗时
        total = sum(v[2] for v in pr.getstats().stats.values())
        print(f"\n=== {name} ({scale}) 总 {total*1000:.1f}ms — top by tottime ===")
        print(buf.getvalue())


if __name__ == "__main__":
    main()
