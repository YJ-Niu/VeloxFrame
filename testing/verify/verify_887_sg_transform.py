"""8.87 pandas 语义电池：SGB (SeriesGroupBy) transform Rust 分组状态内核接线。

A/B 差分：默认（内核开）与 VF_DISABLE_GROUP_TRANSFORM_KERNEL=1（逐组旧路径）
两次运行均须 ALL PASS（同一套期望 + pandas 交叉核对）。

运行:
  $V/.venv/bin/python -u testing/verify/verify_887_sg_transform.py
  VF_DISABLE_GROUP_TRANSFORM_KERNEL=1 $V/.venv/bin/python -u testing/verify/verify_887_sg_transform.py
"""
import math
import os
import sys

from veloxframe import Series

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


def isna(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def eq(a, b):
    """None ~ NaN 等价的列表比较。"""
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        xi, yi = isna(x), isna(y)
        if xi or yi:
            if xi != yi:
                return False
            continue
        if x != y:
            return False
    return True


MODE = (
    "旧逐组路径"
    if os.environ.get("VF_DISABLE_GROUP_TRANSFORM_KERNEL") == "1"
    else "Rust 内核"
)
print(f"=== 8.87 电池（{MODE}）===")

nan = float("nan")

# --- cumsum int（by Series int 键）---
s = Series([1, 1, 2, 10, 3], name="a")
k = Series([1, 2, 1, 2, 1])
r = s.groupby(k).transform("cumsum")
check("cumsum int", vals(r) == [1, 1, 3, 11, 6], f"got {vals(r)}")
check("cumsum dtype", str(r.dtype) == "int64", f"got {r.dtype}")
check("cumsum name 保留", r.name == "a")

# --- cumprod/cummin/cummax float ---
s = Series([2.0, 3.0, 4.0, 5.0], name="a")
k = Series([1, 1, 2, 2])
check("cumprod float", vals(s.groupby(k).transform("cumprod")) == [2.0, 6.0, 4.0, 20.0])
s = Series([3.0, 1.0, 2.0], name="a")
k = Series([1, 1, 1])
check("cummin float", vals(s.groupby(k).transform("cummin")) == [3.0, 1.0, 1.0])
check("cummax float", vals(s.groupby(k).transform("cummax")) == [3.0, 3.0, 3.0])

# --- diff int（组首 → None）---
s = Series([5, 3, 8, 7, 1], name="a")
k = Series([1, 1, 1, 2, 2])
check("diff int", eq(vals(s.groupby(k).transform("diff")), [None, -2, 5, None, -6]))

# --- shift int ---
s = Series([5, 6, 7, 8], name="a")
k = Series([1, 1, 2, 2])
check("shift int", eq(vals(s.groupby(k).transform("shift")), [None, 5, None, 7]))

# --- pct_change int（float64；0/0 → 缺失；x/0 → inf）---
s = Series([10, 20, 40], name="a")
k = Series([1, 1, 1])
r = s.groupby(k).transform("pct_change")
check("pct_change int", eq(vals(r), [None, 1.0, 1.0]), f"got {vals(r)}")
check("pct_change dtype", str(r.dtype) == "float64", f"got {r.dtype}")
s = Series([0, 0, 5], name="a")
k = Series([1, 1, 1])
r = vals(s.groupby(k).transform("pct_change"))
check("pct_change 0/0", isna(r[1]), f"got {r}")
check("pct_change x/0", r[2] == float("inf"), f"got {r}")

# --- None 值（skipna / 传播）---
s = Series([1.0, None, 3.0], name="a")
k = Series([1, 1, 1])
check("cumsum None", eq(vals(s.groupby(k).transform("cumsum")), [1.0, None, 4.0]))
check("diff None", eq(vals(s.groupby(k).transform("diff")), [None, None, None]))
s = Series([None, 1.0, None], name="a")
k = Series([1, 1, 1])
check("shift None", eq(vals(s.groupby(k).transform("shift")), [None, None, 1.0]))
check(
    "pct_change None",
    eq(vals(s.groupby(Series([1, 1, 1])).transform("pct_change")), [None, None, None]),
)

# --- None 键 ---
s = Series([1, 2, 3], name="a")
k = Series([1, None, 1])
check("dropna=True None 键", eq(vals(s.groupby(k).transform("cumsum")), [1, None, 4]))
s = Series([1, 2, 3, 4], name="a")
k = Series([1, None, 1, None])
check(
    "dropna=False None 键",
    eq(vals(s.groupby(k, dropna=False).transform("cumsum")), [1, 2, 4, 6]),
)

# --- float 键：NaN 独立组 / -0.0 ~ 0.0 同组 ---
s = Series([1, 10, 2, 20], name="a")
k = Series([1.0, nan, 1.0, nan])
check("float 键 NaN 独立组", eq(vals(s.groupby(k).transform("cumsum")), [1, 10, 3, 20]))
s = Series([1, 2], name="a")
k = Series([0.0, -0.0])
check("float 键 -0.0/0.0 同组", eq(vals(s.groupby(k).transform("cumsum")), [1, 3]))

# --- str 键（内核 String 分支）---
s = Series([1, 1, 2], name="a")
k = Series(["a", "b", "a"])
check("str 键", eq(vals(s.groupby(k).transform("cumsum")), [1, 1, 3]))

# --- scalar by = 单组 = 整列操作 ---
s = Series([1, 2, 3, 4], name="a")
check("scalar by cumsum", eq(vals(s.groupby(5).transform("cumsum")), [1, 3, 6, 10]))
check("scalar by str shift", eq(vals(s.groupby("x").transform("shift")), [None, 1, 2, 3]))

# --- 自定义索引保留 ---
s = Series([1, 2, 3], name="a", index=[10, 20, 30])
k = Series([1, 1, 2])
r = s.groupby(k).transform("cumsum")
check("自定义索引保留", list(r.index) == [10, 20, 30])

# --- 回退路径（门控外）正确性 ---
s = Series([1, 2, 3, 4], name="a")
k = Series([1, 1, 2, 2])
check(
    "callable by 回退",
    eq(vals(s.groupby(lambda v: v % 2).transform("cumsum")), [1, 2, 4, 6]),
)
check("list by 回退", eq(vals(s.groupby([1, 1, 2, 2]).transform("cumsum")), [1, 3, 3, 7]))
s2 = Series([1, 2, 3], name="a")
check(
    "by 长度不匹配回退",
    eq(vals(s2.groupby(Series([1, 1])).transform("cumsum")), [1, 3, None]),
)

# --- pandas 交叉核对（None ~ NaN 等价）---
import pandas as pd

for op in ("cumsum", "cumprod", "cummin", "cummax", "diff", "shift", "pct_change"):
    vs = [1, 1, 2, None, 3, 4]
    vk = [1, 2, 1, None, 2, 1]
    sv = pd.Series(vs, name="a")
    sk = pd.Series(vk)
    rv = vals(Series(vs, name="a").groupby(Series(vk)).transform(op))
    rp = list(sv.groupby(sk).transform(op))
    check(f"x.pd {op}", eq(rv, rp), f"vf={rv} pd={rp}")

print()
print(f"===== {PASS} PASS / {FAIL} FAIL（{MODE}）=====")
if FAIL:
    print("FAIL 清单:", FAILURES)
    sys.exit(1)
print("ALL PASS")
