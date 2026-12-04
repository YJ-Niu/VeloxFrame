"""8.82 微基准：groupby 提升 + unique/idxmax/nunique/reset_index/memory_usage/选列/to_numpy/concat。"""
import time

import veloxframe
from veloxframe import DataFrame, Series

N = 1_000_000
df = DataFrame(
    {
        "c0": range(N),
        "c1": [i % 1000 for i in range(N)],
        "c2": [float(i) for i in range(N)],
        "c3": [i % 3 for i in range(N)],
    }
)
s = Series(range(N))
a1 = df.iloc[:500_000]
a2 = df.iloc[500_000:]


def t(fn, n=3):
    best = 1e9
    for _ in range(n):
        a = time.perf_counter()
        fn()
        b = time.perf_counter()
        best = min(best, b - a)
    return best * 1000


print(f"groupby(c1).cumsum     : {t(lambda: df.groupby('c1').cumsum()):8.1f} ms")
print(f"groupby(c1).shift(2)   : {t(lambda: df.groupby('c1').shift(2)):8.1f} ms")
print(f"groupby(c1,c3).sum()   : {t(lambda: df.groupby(['c1', 'c3']).sum()):8.1f} ms")
print(f"groupby(c1).transform  : {t(lambda: df.groupby('c1').transform('cumsum')):8.1f} ms")
print(f"s.unique               : {t(lambda: s.unique()):8.1f} ms")
print(f"s.idxmax               : {t(lambda: s.idxmax()):8.1f} ms")
print(f"s.nunique              : {t(lambda: s.nunique()):8.1f} ms")
print(f"df.reset_index(drop)   : {t(lambda: df.reset_index(drop=True)):8.1f} ms")
print(f"df.memory_usage        : {t(lambda: df.memory_usage()):8.1f} ms")
print(f"df[[c0,c1]]            : {t(lambda: df[['c0', 'c1']]):8.1f} ms")
print(f"df.to_numpy            : {t(lambda: df.to_numpy()):8.1f} ms")
print(f"s.to_numpy             : {t(lambda: s.to_numpy()):8.1f} ms")
print(f"concat(2x500k)         : {t(lambda: veloxframe.concat([a1, a2])):8.1f} ms")
