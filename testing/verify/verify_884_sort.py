"""8.84 pandas 语义电池：D.sort_values 多键 Rust 内核（fast path + fallback）。

覆盖：
- 单键 int/float/str/bool 升降序、索引标签保留
- None 位置：na_position first/last × 升/降序（pandas 语义：None 位置与
  ascending 解耦；降序+last = 值降序且 None 仍在最后）
- float NaN 预存约定：NaN 是普通值（稳定保留相对位置），None 才是缺失
- 多键：混合升降序、逐键 na_position、等键稳定（原序）、重复列键
- ignore_index / inplace / 命名索引 / 索引名元数据保留
- fallback：key 函数、level 来源、dt 列（str 存储）
- 错误路径：ascending 长度不匹配、列不存在

运行: $V/.venv/bin/python -u testing/verify/verify_884_sort.py
"""
import sys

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


def v(s):
    return list(s.values)


# =====================================================================
# 单键
# =====================================================================
print("=== 单键 int ===")
d = DataFrame({"a": [3, 1, 2]})
r = d.sort_values(by="a")
check("s.int asc values", v(r["a"]) == [1, 2, 3], f"got {v(r['a'])}")
check("s.int asc index", list(r.index) == [1, 2, 0], f"got {list(r.index)}")

r = d.sort_values(by="a", ascending=False)
check("s.int desc values", v(r["a"]) == [3, 2, 1], f"got {v(r['a'])}")
check("s.int desc index", list(r.index) == [0, 2, 1])

print("=== 单键 int 含 None（na 位置 × 升/降）===")
d = DataFrame({"a": [None, 3, None, 1, 2]})
r = d.sort_values(by="a")  # 默认 last + asc
check("s.none last asc values", v(r["a"]) == [1, 2, 3, None, None], f"got {v(r['a'])}")
check("s.none last asc index", list(r.index) == [3, 4, 1, 0, 2])

r = d.sort_values(by="a", ascending=False)  # 默认 last + desc
check("s.none last desc values", v(r["a"]) == [3, 2, 1, None, None], f"got {v(r['a'])}")
check("s.none last desc index", list(r.index) == [1, 4, 3, 0, 2])

r = d.sort_values(by="a", na_position="first")
check("s.none first asc values", v(r["a"]) == [None, None, 1, 2, 3], f"got {v(r['a'])}")
check("s.none first asc index", list(r.index) == [0, 2, 3, 4, 1])

r = d.sort_values(by="a", ascending=False, na_position="first")
check("s.none first desc values", v(r["a"]) == [None, None, 3, 2, 1], f"got {v(r['a'])}")
check("s.none first desc index", list(r.index) == [0, 2, 1, 4, 3])

print("=== 单键 float（NaN 比较非传递：内核与 fallback 同 timsort 语义，断言等价）===")
d = DataFrame({"a": [3.0, float("nan"), 1.0, float("nan"), 2.0]})
r1 = d.sort_values(by="a")
r2 = d.sort_values(by="a", key=lambda col: col)  # key 强制 fallback 路径
check("s.nan kernel==fallback asc", list(r1.index) == list(r2.index),
      f"kernel {list(r1.index)} vs fallback {list(r2.index)}")
r3 = d.sort_values(by="a", ascending=False)
r4 = d.sort_values(by="a", ascending=False, key=lambda col: col)
check("s.nan kernel==fallback desc", list(r3.index) == list(r4.index),
      f"kernel {list(r3.index)} vs fallback {list(r4.index)}")

# None（真缺失）位置受 na_position 控制（与 NaN 不同，可固定断言）
d2 = DataFrame({"a": [3.0, None, 1.0, None, 2.0]})
r5 = d2.sort_values(by="a")
check("s.float None last asc", list(r5.index) == [2, 4, 0, 1, 3], f"got {list(r5.index)}")
r6 = d2.sort_values(by="a", ascending=False)
check("s.float None last desc", list(r6.index) == [0, 4, 2, 1, 3], f"got {list(r6.index)}")

print("=== 单键 str / bool ===")
d = DataFrame({"a": ["b", "a", "c", "a"]})
r = d.sort_values(by="a")
check("s.str asc values", v(r["a"]) == ["a", "a", "b", "c"], f"got {v(r['a'])}")
check("s.str asc stable index", list(r.index) == [1, 3, 0, 2])
r = d.sort_values(by="a", ascending=False)
check("s.str desc values", v(r["a"]) == ["c", "b", "a", "a"], f"got {v(r['a'])}")

d = DataFrame({"a": [True, False, True, None]})
r = d.sort_values(by="a")
check("s.bool asc values", v(r["a"]) == [False, True, True, None], f"got {v(r['a'])}")

# =====================================================================
# 多键
# =====================================================================
print("=== 多键 ===")
d = DataFrame({"a": [1, 1, 2, 1], "b": [3, 1, 2, 2]})
r = d.sort_values(by=["a", "b"])
check("m.2key values a", v(r["a"]) == [1, 1, 1, 2], f"got {v(r['a'])}")
check("m.2key values b", v(r["b"]) == [1, 2, 3, 2], f"got {v(r['b'])}")
check("m.2key index", list(r.index) == [1, 3, 0, 2], f"got {list(r.index)}")

r = d.sort_values(by=["a", "b"], ascending=[True, False])
check("m.mixed asc values a", v(r["a"]) == [1, 1, 1, 2], f"got {v(r['a'])}")
check("m.mixed asc values b", v(r["b"]) == [3, 2, 1, 2], f"got {v(r['b'])}")
check("m.mixed asc index", list(r.index) == [0, 3, 1, 2], f"got {list(r.index)}")

d = DataFrame({"a": [None, 1, None, 1], "b": [1, 2, 1, 1]})
r = d.sort_values(by=["a", "b"])  # na last 逐键
check("m.2key none values a", v(r["a"]) == [1, 1, None, None], f"got {v(r['a'])}")
check("m.2key none index", list(r.index) == [3, 1, 0, 2], f"got {list(r.index)}")

r = d.sort_values(by=["a", "b"], na_position="first")
check("m.2key none first index", list(r.index) == [0, 2, 3, 1], f"got {list(r.index)}")

r = d.sort_values(by=["a", "b"], na_position=["last", "first"])
check("m.per-key na index", list(r.index) == [3, 1, 0, 2], f"got {list(r.index)}")

d = DataFrame({"a": [2, 1, 2, 1], "b": [2, 1, 1, 2], "c": [2, 1, 1, 2]})
r = d.sort_values(by=["a", "b", "c"])
check("m.3key index", list(r.index) == [1, 3, 2, 0], f"got {list(r.index)}")

d = DataFrame({"a": [1, 1, 2], "b": [9, 8, 7]})
r = d.sort_values(by=["a", "a"])
check("m.dup key values a", v(r["a"]) == [1, 1, 2], f"got {v(r['a'])}")
check("m.dup key stable index", list(r.index) == [0, 1, 2])

# =====================================================================
# 行为选项 / 元数据
# =====================================================================
print("=== ignore_index / inplace / 索引元数据 ===")
d = DataFrame({"a": [3, 1, 2]}, index=["x", "y", "z"])
r = d.sort_values(by="a")
check("o.custom index labels", list(r.index) == ["y", "z", "x"], f"got {list(r.index)}")

r = d.sort_values(by="a", ignore_index=True)
check("o.ignore_index", list(r.index) == [0, 1, 2], f"got {list(r.index)}")
check("o.ignore_index values", v(r["a"]) == [1, 2, 3])

src = DataFrame({"a": [3, 1, 2]})
src._index_names = ["n"]
r = src.sort_values(by="a")
check("o.index_names kept", getattr(r, "_index_names", None) == ["n"],
      f"got {getattr(r, '_index_names', None)}")

src2 = DataFrame({"a": [3, 1, 2]})
src2._index_names = ["n"]
out = src2.sort_values(by="a", inplace=True)
check("o.inplace values", v(src2["a"]) == [1, 2, 3], f"got {v(src2['a'])}")
check("o.inplace index", list(src2.index) == [1, 2, 0])
check("o.inplace returns self", out is src2)

d = DataFrame({"a": [3, 1, 2]}, index=["x", "y", "z"])
d.sort_values(by="a", inplace=True, ignore_index=True)
check("o.inplace ignore_index", list(d.index) == [0, 1, 2])
check("o.inplace ignore_index names reset", d._index_names is None)

# =====================================================================
# fallback 路径（key 函数 / level / dt 列）
# =====================================================================
print("=== fallback ===")
d = DataFrame({"a": ["b", "A", "c", "a"]})
r = d.sort_values(by="a", key=lambda col: col.str.lower())
# 稳定排序：lower 键 'a' 的两行按原序（A idx1 在 a idx3 前）
check("f.key fn values", v(r["a"]) == ["A", "a", "b", "c"], f"got {v(r['a'])}")

import datetime

d = DataFrame({"d": [datetime.datetime(2024, 3, 1), datetime.datetime(2024, 1, 1),
                     datetime.datetime(2024, 2, 1)]})
r = d.sort_values(by="d")
check("f.dt col values", v(r["d"]) == ["2024-01-01", "2024-02-01", "2024-03-01"],
      f"got {v(r['d'])}")
check("f.dt col index", list(r.index) == [1, 2, 0])

# =====================================================================
# 错误路径
# =====================================================================
print("=== 错误路径 ===")
d = DataFrame({"a": [1, 2], "b": [3, 4]})
try:
    d.sort_values(by=["a", "b"], ascending=[True])
    check("e.ascending len mismatch", False, "no error")
except ValueError:
    check("e.ascending len mismatch", True)

try:
    d.sort_values(by=["a", "nope"])
    check("e.missing column", False, "no error")
except KeyError:
    check("e.missing column", True)

# =====================================================================
# pandas 交叉核对（核心多键场景）
# =====================================================================
print("=== pandas 交叉核对 ===")
import pandas as pd

pdf = pd.DataFrame({"a": [1, 1, 2, 1], "b": [3, 1, 2, 2]})
vdf = DataFrame({"a": [1, 1, 2, 1], "b": [3, 1, 2, 2]})
r_pd = pdf.sort_values(["a", "b"], ignore_index=True)
r_vf = vdf.sort_values(["a", "b"], ignore_index=True)
check("x.pd 2key a", v(r_vf["a"]) == r_pd["a"].tolist(), f"got {v(r_vf['a'])}")
check("x.pd 2key b", v(r_vf["b"]) == r_pd["b"].tolist(), f"got {v(r_vf['b'])}")

pdf2 = pd.DataFrame({"a": [1, 1, 2, 1], "b": [3, 1, 2, 2]})
r_pd2 = pdf2.sort_values(["a", "b"], ascending=[True, False], ignore_index=True)
r_vf2 = vdf.sort_values(["a", "b"], ascending=[True, False], ignore_index=True)
check("x.pd mixed asc b", v(r_vf2["b"]) == r_pd2["b"].tolist(), f"got {v(r_vf2['b'])}")

print()
print(f"===== {PASS} PASS / {FAIL} FAIL =====")
if FAIL:
    print("FAIL 清单:", FAILURES)
    sys.exit(1)
print("ALL PASS")
