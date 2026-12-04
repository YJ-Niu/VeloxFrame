"""8.85 pandas 语义电池：to_numpy Rust 打包 + from_buffer_typed 直构（fast path + fallback）。

覆盖：
- S fast path：int64/float64 无 None（值/dtype/shape/NaN 位保留/1M 规模）
- S fallback：int+None、bool、str、dtype 参数、na_value、空
- D fast path：int+float（f64 提升）、int+bool（bool→0/1）、纯 int、float 含
  NaN、1M×4 规模
- D fallback：int+None（object）、str 列、全 bool（bool dtype）、0 行、dt 列、
  dtype/na_value 参数
- pandas 交叉核对（fast path 帧的 dtype + 值）

运行: $V/.venv/bin/python -u testing/verify/verify_885_to_numpy.py
"""
import math
import sys

import veloxframe as vf
from veloxframe import DataFrame, Series

PASS = 0
FAIL = 0
FAILURES = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"PASS {name}")
    else:
        FAIL += 1
        FAILURES.append(name)
        print(f"FAIL {name} {detail}")


def vals2d(a):
    return [list(row) for row in a]


# =====================================================================
# S fast path
# =====================================================================
print("=== S fast path ===")
s = Series([3, 1, 2])
r = s.to_numpy()
check("s.int dtype", r.dtype == "int64", f"got {r.dtype}")
check("s.int values", list(r) == [3, 1, 2], f"got {list(r)}")
check("s.int shape", r.shape == (3,), f"got {r.shape}")

s = Series([1.5, float("nan"), 3.5])
r = s.to_numpy()
check("s.float nan dtype", r.dtype == "float64", f"got {r.dtype}")
v = list(r)
check("s.float nan vals", v[0] == 1.5 and math.isnan(v[1]) and v[2] == 3.5, f"got {v}")

N = 1_000_000
si = Series(range(N))
r = si.to_numpy()
check("s.int 1M dtype", r.dtype == "int64", f"got {r.dtype}")
check("s.int 1M head/tail", list(r[:2]) == [0, 1] and list(r[-2:]) == [N - 2, N - 1])

sf = Series([float(i) for i in range(N)])
r = sf.to_numpy()
check("s.float 1M dtype", r.dtype == "float64", f"got {r.dtype}")
check("s.float 1M head/tail", list(r[:1]) == [0.0] and list(r[-1:]) == [float(N - 1)])

# =====================================================================
# S fallback（期望 = 8.85 前现行为快照）
# =====================================================================
print("=== S fallback ===")
r = Series([1, None, 3]).to_numpy()
v = list(r)
check("s.int+None", r.dtype == "float64" and v[0] == 1.0 and math.isnan(v[1]) and v[2] == 3.0,
      f"got {r.dtype} {v}")

r = Series([True, False]).to_numpy()
check("s.bool", r.dtype == "bool" and list(r) == [True, False], f"got {r.dtype} {list(r)}")

r = Series(["a", "b"]).to_numpy()
check("s.str values", list(r) == ["a", "b"], f"got {list(r)}")

r = Series([1, 2]).to_numpy(dtype="float64")
check("s.int dtype=float64", r.dtype == "float64" and list(r) == [1.0, 2.0],
      f"got {r.dtype} {list(r)}")

r = Series([1, None]).to_numpy(na_value=0)
v = list(r)
check("s.na_value 现行为", r.dtype == "float64" and v[0] == 1.0 and math.isnan(v[1]),
      f"got {r.dtype} {v}")

r = Series([]).to_numpy()
check("s.empty", len(r) == 0, f"got {r.shape}")

# =====================================================================
# D fast path
# =====================================================================
print("=== D fast path ===")
d = DataFrame({"a": [3, 1], "b": [1.5, 2.5]})
r = d.to_numpy()
check("d.int+float dtype", r.dtype == "float64", f"got {r.dtype}")
check("d.int+float vals", vals2d(r) == [[3.0, 1.5], [1.0, 2.5]], f"got {vals2d(r)}")

d = DataFrame({"a": [True, False], "b": [1, 2]})
r = d.to_numpy()
check("d.bool+int dtype", r.dtype == "int64", f"got {r.dtype}")
check("d.bool+int vals", vals2d(r) == [[1, 1], [0, 2]], f"got {vals2d(r)}")

d = DataFrame({"a": [3, 1], "b": [2, 5]})
r = d.to_numpy()
check("d.int-only dtype", r.dtype == "int64", f"got {r.dtype}")
check("d.int-only vals", vals2d(r) == [[3, 2], [1, 5]], f"got {vals2d(r)}")

d = DataFrame({"a": [1.5, float("nan")], "b": [3.0, 4.0]})
r = d.to_numpy()
check("d.float nan dtype", r.dtype == "float64", f"got {r.dtype}")
v = vals2d(r)
check("d.float nan vals", v[0][0] == 1.5 and math.isnan(v[1][0]) and v[1][1] == 4.0, f"got {v}")

d = DataFrame({
    "c0": range(N),
    "c1": [i % 1000 for i in range(N)],
    "c2": [float(i) for i in range(N)],
    "c3": [i % 3 for i in range(N)],
})
r = d.to_numpy()
check("d.1M×4 dtype", r.dtype == "float64", f"got {r.dtype}")
check("d.1M×4 shape", r.shape == (N, 4), f"got {r.shape}")
row0 = list(r[0])
rowN = list(r[N - 1])
check("d.1M×4 row0", row0 == [0.0, 0.0, 0.0, 0.0], f"got {row0}")
check("d.1M×4 rowN", rowN == [float(N - 1), float((N - 1) % 1000), float(N - 1), float((N - 1) % 3)],
      f"got {rowN}")

# =====================================================================
# D fallback（期望 = 8.85 前现行为快照）
# =====================================================================
print("=== D fallback ===")
import warnings

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    r = DataFrame({"a": [1, None], "b": [3, 2]}).to_numpy()
check("d.int+None object", str(r.dtype) == "object", f"got {r.dtype}")
check("d.int+None vals", vals2d(r) == [[1.0, 3], [None, 2]], f"got {vals2d(r)}")

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    r = DataFrame({"a": [1, 2], "s": ["x", "y"]}).to_numpy()
check("d.str col vals", vals2d(r) == [[1, "x"], [2, "y"]], f"got {vals2d(r)}")

r = DataFrame({"a": [True, False]}).to_numpy()
check("d.all bool", r.dtype == "bool" and vals2d(r) == [[True], [False]],
      f"got {r.dtype} {vals2d(r)}")

r = DataFrame({"a": [], "b": []}).to_numpy()
check("d.0row shape", r.shape == (0,), f"got {r.shape}")

import datetime

d = DataFrame({"d": [datetime.datetime(2024, 1, 2), datetime.datetime(2024, 1, 1)]})
r = d.to_numpy()
check(
    "d.dt col fallback",
    str(r.dtype) == "object" and vals2d(r) == [["2024-01-02"], ["2024-01-01"]],
    f"got {r.dtype} {vals2d(r)}",
)

r = DataFrame({"a": [3, 1]}).to_numpy(dtype="float64")
check("d.dtype 参数 fallback", r.dtype == "float64" and list(r[:, 0]) == [3.0, 1.0],
      f"got {r.dtype} {list(r[:, 0])}")

# =====================================================================
# pandas 交叉核对（fast path 帧）
# =====================================================================
print("=== pandas 交叉核对 ===")
import pandas as pd

for desc, vf_df, pd_df, dtype_parity in [
    ("int-only",
     DataFrame({"a": [3, 1, 2], "b": [9, 8, 7]}),
     pd.DataFrame({"a": [3, 1, 2], "b": [9, 8, 7]}),
     True),
    ("int+float",
     DataFrame({"a": [3, 1], "b": [1.5, 2.5], "c": [7, 9]}),
     pd.DataFrame({"a": [3, 1], "b": [1.5, 2.5], "c": [7, 9]}),
     True),
    # pandas 3.x bool+int 帧 → object；veloxframe（含 8.85 前列表路径）→ int64
    # —— 预存差距非 8.85 引入，仅断言值一致 + vf 行为锁定
    ("int+bool",
     DataFrame({"a": [True, False], "b": [1, 2]}),
     pd.DataFrame({"a": [True, False], "b": [1, 2]}),
     False),
]:
    rv = vf_df.to_numpy()
    rp = pd_df.to_numpy()
    if dtype_parity:
        check(f"x.pd {desc} dtype", str(rv.dtype) == str(rp.dtype),
              f"vf={rv.dtype} pd={rp.dtype}")
    else:
        check(f"x.pd {desc} dtype 预存差异", str(rv.dtype) == "int64", f"vf={rv.dtype}")
    check(f"x.pd {desc} vals", vals2d(rv) == vals2d(rp), f"vf={vals2d(rv)} pd={vals2d(rp)}")

print()
print(f"===== {PASS} PASS / {FAIL} FAIL =====")
if FAIL:
    print("FAIL 清单:", FAILURES)
    sys.exit(1)
print("ALL PASS")
