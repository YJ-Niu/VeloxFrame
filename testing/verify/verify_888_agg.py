"""8.88 pandas 语义电池：DGB._agg typed 单趟分组聚合内核。

A/B 差分：默认（typed 内核开）与 VF_DISABLE_GROUP_AGG_KERNEL=1（旧路径：旧
字符串内核/逐组回退）两次运行均须 ALL PASS（同一套期望）。

运行:
  $V/.venv/bin/python -u testing/verify/verify_888_agg.py
  VF_DISABLE_GROUP_AGG_KERNEL=1 $V/.venv/bin/python -u testing/verify/verify_888_agg.py
"""
import math
import os
import sys

from veloxframe import DataFrame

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


def vals(obj, c=None):
    """obj 为 DataFrame 时取 c 列；为 Series 时直接取。"""
    s = obj.values if c is None else obj[c].values
    return list(s)


def idx(df):
    return list(df.index)


MODE = (
    "旧路径"
    if os.environ.get("VF_DISABLE_GROUP_AGG_KERNEL") == "1"
    else "typed 内核"
)
print(f"=== 8.88 电池（{MODE}）===")

# --- int by + int/float 值列 × 5 聚合（手工期望）---
df = DataFrame(
    {
        "k": [1, 2, 1, 3, 2, 1],
        "a": [1, 2, 3, 4, 5, 6],
        "b": [1.5, 2.5, None, 4.0, 5.0, 6.0],
    }
)
# 组 1: rows 0,2,5 → a=[1,3,6] b=[1.5,None,6.0]
# 组 2: rows 1,4   → a=[2,5]   b=[2.5,5.0]
# 组 3: row 3      → a=[4]     b=[4.0]
r = df.groupby("k").sum()
check("sum a", vals(r, "a") == [10, 7, 4], f"got {vals(r, 'a')}")
check("sum b", eq(vals(r, "b"), [7.5, 7.5, 4.0]), f"got {vals(r, 'b')}")
check("sum index", idx(r) == [1, 2, 3], f"got {idx(r)}")
check("sum a dtype int", str(r["a"].dtype) == "int64", f"got {r['a'].dtype}")
r = df.groupby("k").mean()
check("mean a", eq(vals(r, "a"), [10 / 3, 3.5, 4.0]), f"got {vals(r, 'a')}")
check("mean b", eq(vals(r, "b"), [3.75, 3.75, 4.0]), f"got {vals(r, 'b')}")
r = df.groupby("k").min()
check("min a", vals(r, "a") == [1, 2, 4], f"got {vals(r, 'a')}")
check("min b", eq(vals(r, "b"), [1.5, 2.5, 4.0]), f"got {vals(r, 'b')}")
r = df.groupby("k").max()
check("max a", vals(r, "a") == [6, 5, 4], f"got {vals(r, 'a')}")
check("max b", eq(vals(r, "b"), [6.0, 5.0, 4.0]), f"got {vals(r, 'b')}")
r = df.groupby("k").count()
check("count a", vals(r, "a") == [3, 2, 1], f"got {vals(r, 'a')}")
check("count b", vals(r, "b") == [2, 2, 1], f"got {vals(r, 'b')}")
check("count dtype int", str(r["a"].dtype) == "int64", f"got {r['a'].dtype}")

# --- int 列含 None ---
dfni = DataFrame({"k": [1, 1, 2], "a": [1, None, 3]})
check("int None sum", vals(dfni.groupby("k").sum()["a"]) == [1, 3])
check("int None count", vals(dfni.groupby("k").count()["a"]) == [1, 1])

# --- 全 None 值组 ---
dfn = DataFrame({"k": [1, 1, 2], "b": [None, None, 5.0]})
check("全None组 sum", eq(vals(dfn.groupby("k").sum()["b"]), [0.0, 5.0]))
check("全None组 mean", eq(vals(dfn.groupby("k").mean()["b"]), [None, 5.0]))
check("全None组 min", eq(vals(dfn.groupby("k").min()["b"]), [None, 5.0]))

# --- as_index=False ---
r = df.groupby("k", as_index=False).sum()
check("as_index=False columns", list(r._columns) == ["k", "a", "b"], f"got {list(r._columns)}")
check("as_index=False k", vals(r, "k") == [1, 2, 3])

# --- sort=True（默认）/ sort=False（首次出现序）---
df2 = DataFrame({"k": [3, 1, 2, 1], "a": [1, 2, 3, 4]})
r = df2.groupby("k", sort=False).sum()
check("sort=False 首次出现序", idx(r) == [3, 1, 2], f"got {idx(r)}")
check("sort=False 值", vals(r, "a") == [1, 6, 3])
r = df2.groupby("k").sum()
check("sort=True 默认", idx(r) == [1, 2, 3], f"got {idx(r)}")
check("sort=True 值", vals(r, "a") == [6, 3, 1])

# --- float 键（-0.0/0.0 同组）---
df3 = DataFrame({"k": [0.0, -0.0, 1.0], "a": [1, 2, 3]})
r = df3.groupby("k").sum()
check("float 键 -0.0/0.0 同组", len(idx(r)) == 2 and vals(r, "a") == [3, 3], f"got {idx(r)} {vals(r, 'a')}")

# --- str 键 ---
df4 = DataFrame({"k": ["b", "a", "b"], "a": [1, 2, 3]})
r = df4.groupby("k").sum()
check("str 键", idx(r) == ["a", "b"] and vals(r, "a") == [2, 4], f"got {idx(r)} {vals(r, 'a')}")

# --- bool 键 ---
df5 = DataFrame({"k": [True, False, True], "a": [1, 2, 3]})
r = df5.groupby("k").sum()
check("bool 键", idx(r) == [False, True] and vals(r, "a") == [2, 4], f"got {idx(r)} {vals(r, 'a')}")

# --- None 键 ---
df6 = DataFrame({"k": [1, None, 1, None], "a": [1, 2, 3, 4]})
r = df6.groupby("k").sum()
check("dropna=True None 键", idx(r) == [1] and vals(r, "a") == [4], f"got {idx(r)} {vals(r, 'a')}")
r = df6.groupby("k", dropna=False).sum()
check(
    "dropna=False None 键",
    idx(r) == [1, None] and vals(r, "a") == [4, 6],
    f"got {idx(r)} {vals(r, 'a')}",
)

# --- 全 None 键（dropna=True → 空结果）---
df7 = DataFrame({"k": [None, None], "a": [1, 2]})
r = df7.groupby("k").sum()
check("全None键 空结果", len(idx(r)) == 0 and vals(r, "a") == [])

# --- 回退路径（门控外：str 值列 / bool 值列 / 多键 by）---
df8 = DataFrame({"k": [1, 1, 2], "s": ["x", "y", "z"], "a": [1, 2, 3]})
r = df8.groupby("k").sum()
check(
    "str 值列回退",
    vals(r, "s") == [0.0, 0.0] and vals(r, "a") == [3, 3],
    f"got {vals(r, 's')} {vals(r, 'a')}",
)
df9 = DataFrame({"k": [1, 1, 2], "f": [True, False, True], "a": [1, 2, 3]})
r = df9.groupby("k").sum()
check("bool 值列回退", vals(r, "f") == [0.0, 0.0] and vals(r, "a") == [3, 3])
df10 = DataFrame({"k1": [1, 1, 2], "k2": ["x", "y", "x"], "a": [1, 2, 3]})
r = df10.groupby(["k1", "k2"]).sum()
check("多键 by 回退", vals(r, "a") == [1, 2, 3], f"got {vals(r, 'a')}")

# --- pandas 交叉核对 ---
import pandas as pd

vdf = DataFrame(
    {
        "k": [1, 2, 1, 3, 2, 1],
        "a": [1, 2, 3, 4, 5, 6],
        "b": [1.5, 2.5, None, 4.0, 5.0, 6.0],
    }
)
pdf = pd.DataFrame(
    {
        "k": [1, 2, 1, 3, 2, 1],
        "a": [1, 2, 3, 4, 5, 6],
        "b": [1.5, 2.5, float("nan"), 4.0, 5.0, 6.0],
    }
)
for op in ("sum", "mean", "min", "max", "count"):
    rv = vdf.groupby("k").__getattribute__(op)()
    rp = pdf.groupby("k").__getattribute__(op)()
    for c in ("a", "b"):
        check(
            f"x.pd {op} {c}",
            eq(vals(rv, c), list(rp[c])),
            f"vf={vals(rv, c)} pd={list(rp[c])}",
        )
    check(f"x.pd {op} index", idx(rv) == list(rp.index), f"vf={idx(rv)} pd={list(rp.index)}")

# --- 200k 规模健全性 ---
N = 200_000
dfb = DataFrame({"k": [i % 500 for i in range(N)], "a": [i % 7 for i in range(N)]})
r = dfb.groupby("k").sum()
check("200k sum shape", len(idx(r)) == 500 and len(vals(r, "a")) == 500)
check("200k sum 总和", sum(vals(r, "a")) == sum(i % 7 for i in range(N)))

print()
print(f"===== {PASS} PASS / {FAIL} FAIL（{MODE}）=====")
if FAIL:
    print("FAIL 清单:", FAILURES)
    sys.exit(1)
print("ALL PASS")
