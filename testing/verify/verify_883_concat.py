"""8.83 pandas 语义电池：concat Rust 内核（fast path 门控 + fallback 回退）。

覆盖：
- Series fast path（int64/float64/bool 同 dtype）：值/索引/ignore_index/含 None/
  name 丢弃/单对象/多对象
- Series fallback（str 存储 / dtype 不一致 / 混合原始值 / 提升语义）
- DataFrame axis=0 fast path（同 schema + 纯类型化列）：值/索引/自定义索引/
  含 None/str 列/ignore_index/同对象重复
- DataFrame axis=0 fallback（缺列 outer/inner、跨帧 dtype 不一致、dt 列、
  0 行帧、混合原始值）
- 错误路径（空 objs、混类型输入）

运行: $V/.venv/bin/python -u testing/verify/verify_883_concat.py
"""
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


def vals(s):
    return list(s.values)


# =====================================================================
# Series concat — fast path（int64/float64/bool 同 dtype）
# =====================================================================
print("=== Series fast path: int64 ===")
s1 = Series([1, 2, 3])
s2 = Series([4, None, 6])
r = vf.concat([s1, s2])
check("s.int values", vals(r) == [1, 2, 3, 4, None, 6], f"got {vals(r)}")
check("s.int index", list(r.index) == [0, 1, 2, 0, 1, 2], f"got {list(r.index)}")
check("s.int dtype", r.dtype == "int64", f"got {r.dtype}")
check("s.int name dropped", r.name is None)

r = vf.concat([s1])
check("s.int single", vals(r) == [1, 2, 3] and list(r.index) == [0, 1, 2])

r = vf.concat([s1, s2, Series([7])])
check("s.int 3frames", vals(r) == [1, 2, 3, 4, None, 6, 7], f"got {vals(r)}")

r = vf.concat([s1, s2], ignore_index=True)
check("s.int ignore_index", list(r.index) == [0, 1, 2, 3, 4, 5])

s3 = Series([10, 11], index=[5, 6])
s4 = Series([12], index=[9])
r = vf.concat([s3, s4])
check("s.int custom index", vals(r) == [10, 11, 12] and list(r.index) == [5, 6, 9],
      f"got {list(r.index)}")

print("=== Series fast path: float64 ===")
f1 = Series([1.5, 2.5])
f2 = Series([float("nan"), 4.5])
r = vf.concat([f1, f2])
v = vals(r)
check("s.float values", v[0] == 1.5 and v[1] == 2.5 and v[2] != v[2] and v[3] == 4.5,
      f"got {v}")
check("s.float dtype", r.dtype == "float64", f"got {r.dtype}")

print("=== Series fast path: bool ===")
b1 = Series([True, False])
b2 = Series([None, True])
r = vf.concat([b1, b2])
check("s.bool values", vals(r) == [True, False, None, True], f"got {vals(r)}")
check("s.bool dtype", r.dtype == "bool", f"got {r.dtype}")

# =====================================================================
# Series concat — fallback（str / dtype 不一致 / 混合）
# =====================================================================
print("=== Series fallback: str ===")
t1 = Series(["a", "b"])
t2 = Series(["c", None])
r = vf.concat([t1, t2])
check("s.str values", vals(r) == ["a", "b", "c", None], f"got {vals(r)}")
check("s.str index", list(r.index) == [0, 1, 0, 1])

r = vf.concat([t1, t2], ignore_index=True)
check("s.str ignore_index", list(r.index) == [0, 1, 2, 3])

print("=== Series fallback: dtype 不一致（提升语义）===")
r = vf.concat([s1, f1])  # int + float → float64
check("s.int+float dtype", r.dtype == "float64", f"got {r.dtype}")
check("s.int+float values", vals(r) == [1.0, 2.0, 3.0, 1.5, 2.5], f"got {vals(r)}")
check("s.int+float index", list(r.index) == [0, 1, 2, 0, 1], f"got {list(r.index)}")

r = vf.concat([s1, t1])  # int + str
check("s.int+str values", vals(r) == [1, 2, 3, "a", "b"], f"got {vals(r)}")

print("=== Series fallback: 混合原始值（object 存储）===")
m1 = Series([1, "a", None])
m2 = Series([2.5, "b"])
r = vf.concat([m1, m2])
check("s.mixed values", vals(r) == [1, "a", None, 2.5, "b"], f"got {vals(r)}")
check("s.mixed index", list(r.index) == [0, 1, 2, 0, 1])

# =====================================================================
# DataFrame concat axis=0 — fast path（同 schema + 纯类型化列）
# =====================================================================
print("=== DataFrame fast path: 同 schema int ===")
d1 = DataFrame({"c0": [1, 2], "c1": [3.5, 4.5], "c2": ["x", "y"]})
# 注：构造器对"int 列表含 None"推断 float64（对齐主流库），Rust 存储的
# int64 列含 None 保持 int64 是另一约定——故 fast path int 用例用纯 int
d2 = DataFrame({"c0": [5, 6], "c1": [6.5, None], "c2": ["z", "w"]})
r = vf.concat([d1, d2])
check("d.int c0", vals(r["c0"]) == [1, 2, 5, 6], f"got {vals(r['c0'])}")
check("d.int c1", vals(r["c1"]) == [3.5, 4.5, 6.5, None], f"got {vals(r['c1'])}")
check("d.int c2", vals(r["c2"]) == ["x", "y", "z", "w"], f"got {vals(r['c2'])}")
check("d.int shape", r.shape == (4, 3), f"got {r.shape}")
check("d.int index", list(r.index) == [0, 1, 0, 1], f"got {list(r.index)}")
check("d.int columns", list(r.columns) == ["c0", "c1", "c2"])
check("d.int dtype c0", r["c0"].dtype == "int64", f"got {r['c0'].dtype}")

r = vf.concat([d1])
check("d.single", r.shape == (2, 3) and vals(r["c0"]) == [1, 2])

r = vf.concat([d1, d2, d1])
check("d.3frames", r.shape == (6, 3), f"got {r.shape}")
check("d.3frames index", list(r.index) == [0, 1, 0, 1, 0, 1])

r = vf.concat([d1, d2], ignore_index=True)
check("d.ignore_index", list(r.index) == [0, 1, 2, 3], f"got {list(r.index)}")

da = DataFrame({"a": [1, 2]}, index=[10, 11])
db = DataFrame({"a": [3]}, index=[20])
r = vf.concat([da, db])
check("d.custom index", vals(r["a"]) == [1, 2, 3] and list(r.index) == [10, 11, 20],
      f"got {list(r.index)}")

r = vf.concat([d1, d1])  # 同对象重复
check("d.same obj twice", vals(r["c0"]) == [1, 2, 1, 2], f"got {vals(r['c0'])}")

print("=== DataFrame fast path: 纯 str 列（object 存储）===")
t1 = DataFrame({"s": ["a", "b"]})
t2 = DataFrame({"s": ["c", None]})
r = vf.concat([t1, t2])
check("d.str values", vals(r["s"]) == ["a", "b", "c", None], f"got {vals(r['s'])}")
check("d.str index", list(r.index) == [0, 1, 0, 1])

# =====================================================================
# DataFrame concat axis=0 — fallback
# =====================================================================
print("=== DataFrame fallback: 缺列 outer ===")
p1 = DataFrame({"c0": [1, 2], "c1": [3, 4]})
p2 = DataFrame({"c1": [5], "c2": [6]})
r = vf.concat([p1, p2])
check("d.outer columns", list(r.columns) == ["c0", "c1", "c2"], f"got {list(r.columns)}")
check("d.outer c0", vals(r["c0"]) == [1, 2, None], f"got {vals(r['c0'])}")
check("d.outer c2", vals(r["c2"]) == [None, None, 6], f"got {vals(r['c2'])}")
check("d.outer index", list(r.index) == [0, 1, 0], f"got {list(r.index)}")

print("=== DataFrame fallback: 缺列 inner ===")
r = vf.concat([p1, p2], join="inner")
check("d.inner columns", list(r.columns) == ["c1"], f"got {list(r.columns)}")
check("d.inner c1", vals(r["c1"]) == [3, 4, 5], f"got {vals(r['c1'])}")

print("=== DataFrame fallback: 跨帧 dtype 不一致 ===")
q1 = DataFrame({"c0": [1, 2]})
q2 = DataFrame({"c0": [1.5]})
r = vf.concat([q1, q2])
check("d.dtype mismatch dtype", r["c0"].dtype == "float64", f"got {r['c0'].dtype}")
check("d.dtype mismatch values", vals(r["c0"]) == [1.0, 2.0, 1.5], f"got {vals(r['c0'])}")

print("=== DataFrame fallback: dt 列 ===")
import datetime

dt1 = DataFrame({"d": [datetime.datetime(2024, 1, 1), datetime.datetime(2024, 1, 2)]})
dt2 = DataFrame({"d": [datetime.datetime(2024, 2, 1)]})
r = vf.concat([dt1, dt2])
check("d.dt shape", r.shape == (3, 1), f"got {r.shape}")
v = vals(r["d"])
check("d.dt values str", v == ["2024-01-01", "2024-01-02", "2024-02-01"], f"got {v}")

print("=== DataFrame fallback: 0 行帧 ===")
z1 = DataFrame({"a": []})
z2 = DataFrame({"a": [1, 2]})
r = vf.concat([z1, z2])
check("d.0row mixed", vals(r["a"]) == [1, 2], f"got {vals(r['a'])}")
check("d.0row mixed index", list(r.index) == [0, 1], f"got {list(r.index)}")

r = vf.concat([z1, z1])
check("d.0row both", r.shape == (0, 1), f"got {r.shape}")

print("=== DataFrame fallback: 混合原始值列 ===")
m1 = DataFrame({"m": [1, "a"]})
m2 = DataFrame({"m": [2.5]})
r = vf.concat([m1, m2])
# 预存约定：混合列 Rust 存 str，fallback 物化保留 str（1 → '1'）
check("d.mixed values", vals(r["m"]) == ["1", "a", 2.5], f"got {vals(r['m'])}")

print("=== DataFrame fallback: 不规则自定义索引 ===")
i1 = DataFrame({"a": [1, 2]}, index=[5, 7])
i2 = DataFrame({"a": [3]}, index=[9])
r = vf.concat([i1, i2])
check("d.irreg index", list(r.index) == [5, 7, 9], f"got {list(r.index)}")
check("d.irreg values", vals(r["a"]) == [1, 2, 3])

# =====================================================================
# 错误路径 / 边界
# =====================================================================
print("=== 边界 ===")
r = vf.concat([])
check("empty objs → 空 Series", isinstance(r, Series) and len(r) == 0)

try:
    vf.concat([s1, d1])
    check("mixed Series+DataFrame TypeError", False, "no error")
except TypeError:
    check("mixed Series+DataFrame TypeError", True)

# axis=1 不受本轮改动影响（冒烟）
x1 = DataFrame({"a": [1, 2]}, index=[0, 1])
x2 = DataFrame({"b": [3, 4]}, index=[0, 1])
r = vf.concat([x1, x2], axis=1)
check("axis=1 smoke", r.shape == (2, 2) and vals(r["a"]) == [1, 2] and vals(r["b"]) == [3, 4])

print()
print(f"===== {PASS} PASS / {FAIL} FAIL =====")
if FAIL:
    print("FAIL 清单:", FAILURES)
    sys.exit(1)
print("ALL PASS")
