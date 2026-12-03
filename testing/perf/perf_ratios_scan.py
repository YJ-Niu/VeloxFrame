#!/usr/bin/env python3
"""全面速度比扫描：常用操作 vf vs pandas（同机同刻，N=1M）。

用法：.venv/bin/python testing/perf/perf_ratios_scan.py
输出：op | vf ms | pd ms | 比值（>1 = vf 更慢），按比值降序。
"""

import signal
import time

N = 1_000_000
CAP = 15.0  # 单操作墙钟上限（秒）：超时记为 >CAP 并继续


class _OpTimeout(Exception):
    pass


def _alarm_handler(signum, frame):
    raise _OpTimeout()


def best(f, reps=2):
    """best-of-reps 计时，单 rep 超 CAP 秒则中止该操作并记 CAP*1000 ms。"""
    signal.signal(signal.SIGALRM, _alarm_handler)
    b = float("inf")
    try:
        for _ in range(reps):
            signal.setitimer(signal.ITIMER_REAL, CAP)
            t0 = time.perf_counter()
            f()
            b = min(b, time.perf_counter() - t0)
    except _OpTimeout:
        b = CAP
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    return b * 1000


def main():
    import veloxframe as pd
    import pandas as pdp

    data = {f"c{i}": list(range(N)) for i in range(4)}
    df = pd.DataFrame(data)
    pdf = pdp.DataFrame(data)
    s = df["c0"]
    ps = pdf["c0"]
    df4 = pd.DataFrame({f"c{i}": list(range(N)) for i in range(4)})
    pdf4 = pdp.DataFrame({f"c{i}": range(N) for i in range(4)})

    # (名称, vf 调用, pd 调用)
    cases = [
        ("df.copy()", lambda: df.copy(), lambda: pdf.copy()),
        ("df.head(1000)", lambda: df.head(1000), lambda: pdf.head(1000)),
        ("df.tail(1000)", lambda: df.tail(1000), lambda: pdf.tail(1000)),
        ("df.to_dict(4col)", lambda: df4.to_dict(), lambda: pdf4.to_dict()),
        ("df.sort_values(c0)", lambda: df.sort_values("c0"), lambda: pdf.sort_values("c0")),
        ("s.sort_values()", lambda: s.sort_values(), lambda: ps.sort_values()),
        ("df.dropna()", lambda: df.dropna(), lambda: pdf.dropna()),
        ("s.dropna()", lambda: s.dropna(), lambda: ps.dropna()),
        ("s.astype(float64)", lambda: s.astype("float64"), lambda: ps.astype("float64")),
        ("df.fillna(0)", lambda: df.fillna(0), lambda: pdf.fillna(0)),
        ("s.fillna(0)", lambda: s.fillna(0), lambda: ps.fillna(0)),
        ("s.shift(1)", lambda: s.shift(1), lambda: ps.shift(1)),
        ("s.diff(1)", lambda: s.diff(1), lambda: ps.diff(1)),
        ("s.cumsum()", lambda: s.cumsum(), lambda: ps.cumsum()),
        ("s.cummax()", lambda: s.cummax(), lambda: ps.cummax()),
        ("s.ffill()", lambda: s.ffill(), lambda: ps.ffill()),
        ("s.bfill()", lambda: s.bfill(), lambda: ps.bfill()),
        ("s.abs()", lambda: s.abs(), lambda: ps.abs()),
        ("s.round(2)", lambda: s.round(2), lambda: ps.round(2)),
        ("s.sqrt()", lambda: s.sqrt(), lambda: ps.sqrt()),
        ("s.dot(s)", lambda: s.dot(s), lambda: ps.dot(ps)),
        ("s.corr(c1)", lambda: df["c0"].corr(df["c1"]), lambda: pdf["c0"].corr(pdf["c1"])),
        ("s.isin(10项)", lambda: s.isin(list(range(0, N, 100_000))),
         lambda: ps.isin(list(range(0, N, 100_000)))),
        ("s.unique()", lambda: s.unique(), lambda: ps.unique()),
        ("s.value_counts()", lambda: s.value_counts(), lambda: ps.value_counts()),
        ("df.duplicated()", lambda: df.duplicated(), lambda: pdf.duplicated()),
        ("df.drop_duplicates()", lambda: df.drop_duplicates(), lambda: pdf.drop_duplicates()),
        ("df.nlargest(10)", lambda: df.nlargest(10, "c0"), lambda: pdf.nlargest(10, "c0")),
        ("s.rank()", lambda: s.rank(), lambda: ps.rank()),
        ("s.mode()", lambda: s.mode(), lambda: ps.mode()),
        ("s.quantile(0.5)", lambda: s.quantile(0.5), lambda: ps.quantile(0.5)),
        ("df.sum()", lambda: df.sum(), lambda: pdf.sum()),
        ("s.std()", lambda: s.std(), lambda: ps.std()),
        ("s.skew()", lambda: s.skew(), lambda: ps.skew()),
        ("s.rolling(100).mean()", lambda: s.rolling(100).mean(), lambda: ps.rolling(100).mean()),
        ("s.expanding().mean()", lambda: s.expanding().mean(),
         lambda: ps.expanding().mean()),
        ("df.reset_index(drop=True)", lambda: df.reset_index(drop=True),
         lambda: pdf.reset_index(drop=True)),
        ("df[bool mask]", lambda: df[df["c0"] > N // 2],
         lambda: pdf[pdf["c0"] > N // 2]),
        ("df[[c0,c1]] 选列", lambda: df[["c0", "c1"]], lambda: pdf[["c0", "c1"]]),
        ("df.c0 + 1", lambda: df["c0"] + 1, lambda: pdf["c0"] + 1),
        ("df.where(mask,0)", lambda: df.where(df["c0"] > N // 2, 0),
         lambda: pdf.where(pdf["c0"] > N // 2, 0)),
        ("df.mask(mask,0)", lambda: df.mask(df["c0"] > N // 2, 0),
         lambda: pdf.mask(pdf["c0"] > N // 2, 0)),
        ("pd.concat(2帧)", lambda: pd.concat([df4, df4]),
         lambda: pdp.concat([pdf4, pdf4])),
        ("s.to_numpy()", lambda: s.to_numpy(), lambda: ps.to_numpy()),
        ("df.memory_usage()", lambda: df.memory_usage(), lambda: pdf.memory_usage()),
        ("s.pct_change()", lambda: s.pct_change(), lambda: ps.pct_change()),
        ("s.argmax()", lambda: s.argmax(), lambda: ps.argmax()),
        ("s.idxmax()", lambda: s.idxmax(), lambda: ps.idxmax()),
        ("df.clip(0, N//2)", lambda: df.clip(0, N // 2), lambda: pdf.clip(0, N // 2)),
        ("s.clip(0, N//2)", lambda: s.clip(0, N // 2), lambda: ps.clip(0, N // 2)),
        ("s.replace(0,99)", lambda: s.replace(0, 99), lambda: ps.replace(0, 99)),
    ]

    rows = []
    for name, fv, fp in cases:
        try:
            t_vf = best(fv)
        except Exception as e:
            print(f"!! {name}: vf 异常 {type(e).__name__}: {e}")
            continue
        try:
            t_pd = best(fp)
        except Exception as e:
            print(f"!! {name}: pandas 异常 {type(e).__name__}: {e}")
            continue
        rows.append((t_pd / t_vf if t_vf > 0 else float("inf"), name, t_vf, t_pd))

    rows.sort(key=lambda r: -r[0])
    print(f"{'比值(pd/vf)':>12}  {'op':<26} {'vf ms':>9} {'pd ms':>9}")
    for ratio, name, tv, tp in rows:
        flag = " <<<" if ratio < 1.0 else ""
        sv = f">{int(CAP * 1000)}" if tv >= CAP * 1000 else f"{tv:.2f}"
        sp = f">{int(CAP * 1000)}" if tp >= CAP * 1000 else f"{tp:.2f}"
        print(f"{ratio:>12.2f}  {name:<26} {sv:>9} {sp:>9}{flag}")


if __name__ == "__main__":
    main()
