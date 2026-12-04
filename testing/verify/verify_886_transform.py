"""8.86 pandas 语义电池：groupby transform Rust 单趟分组状态内核。

A/B 差分：默认（内核开）与 VF_DISABLE_GROUP_TRANSFORM_KERNEL=1（逐组旧路径）
两次运行均须 ALL PASS（同一套期望 + pandas 交叉核对）。

运行:
  $V/.venv/bin/python -u testing/verify/verify_886_transform.py
  VF_DISABLE_GROUP_TRANSFORM_KERNEL=1 $V/.venv/bin/python -u testing/verify/verify_886_transform.py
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


def col(df, c):
    return list(df[c].values)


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
print(f"=== 8.86 电池（{MODE}）===")

nan = float("nan")

# --- cumsum（int + float 列、int 键、行序回填）---
df = DataFrame({"k": [1, 2, 1, 2, 1], "a": [1, 1, 2, 10, 3], "b": [0.5, 2.0, 1.5, 3.0, 4.0]})
r = df.groupby("k").transform("cumsum")
check("cumsum int 值", col(r, "a") == [1, 1, 3, 11, 6], f"got {col(r, 'a')}")
check("cumsum float 值", col(r, "b") == [0.5, 2.0, 2.0, 5.0, 6.0], f"got {col(r, 'b')}")
check("cumsum int dtype", str(r["a"].dtype) == "int64", f"got {r['a'].dtype}")
check("cumsum index 保留", list(r.index) == list(df.index))

# --- cumprod int ---
df = DataFrame({"k": [1, 1, 2, 2], "a": [2, 3, 4, 5]})
r = df.groupby("k").transform("cumprod")
check("cumprod int", col(r, "a") == [2, 6, 4, 20], f"got {col(r, 'a')}")

# --- cummin/cummax float ---
df = DataFrame({"k": [1, 1, 1], "a": [3.0, 1.0, 2.0]})
check(
    "cummin float",
    col(df.groupby("k").transform("cummin"), "a") == [3.0, 1.0, 1.0],
    f"got {col(df.groupby('k').transform('cummin'), 'a')}",
)
check(
    "cummax float",
    col(df.groupby("k").transform("cummax"), "a") == [3.0, 3.0, 3.0],
)

# --- diff int ---
df = DataFrame({"k": [1, 1, 1, 2, 2], "a": [5, 3, 8, 7, 1]})
r = col(df.groupby("k").transform("diff"), "a")
check("diff int", eq(r, [None, -2, 5, None, -6]), f"got {r}")

# --- diff None 传播（镜像逐组 S.diff）---
df = DataFrame({"k": [1, 1, 1], "a": [1.0, None, 3.0]})
check("diff None 中", eq(col(df.groupby("k").transform("diff"), "a"), [None, None, None]))
df = DataFrame({"k": [1, 1, 1], "a": [None, 1.0, 3.0]})
check("diff None 首", eq(col(df.groupby("k").transform("diff"), "a"), [None, None, 2.0]))

# --- shift int ---
df = DataFrame({"k": [1, 1, 2, 2], "a": [5, 6, 7, 8]})
check("shift int", eq(col(df.groupby("k").transform("shift"), "a"), [None, 5, None, 7]))

# --- shift None 传播 ---
df = DataFrame({"k": [1, 1, 1], "a": [None, 1.0, None]})
check("shift None", eq(col(df.groupby("k").transform("shift"), "a"), [None, None, 1.0]))

# --- pct_change int ---
df = DataFrame({"k": [1, 1, 1], "a": [10, 20, 40]})
r = col(df.groupby("k").transform("pct_change"), "a")
check("pct_change int", eq(r, [None, 1.0, 1.0]), f"got {r}")
check(
    "pct_change dtype float",
    str(df.groupby("k").transform("pct_change")["a"].dtype) == "float64",
)

# --- pct_change prev=0（0/0→缺失、x/0→±inf）---
df = DataFrame({"k": [1, 1, 1], "a": [0, 0, 5]})
r = col(df.groupby("k").transform("pct_change"), "a")
check("pct_change 0/0→缺失", isna(r[1]), f"got {r}")
check("pct_change 5/0→inf", r[2] == float("inf"), f"got {r}")

# --- pct_change None ---
df = DataFrame({"k": [1, 1, 1], "a": [1.0, None, 2.0]})
check("pct_change None", eq(col(df.groupby("k").transform("pct_change"), "a"), [None, None, None]))

# --- None 键 dropna=True（默认：不属于任何组）---
df = DataFrame({"k": [1, None, 1], "a": [1, 2, 3]})
check("dropna=True None 键", eq(col(df.groupby("k").transform("cumsum"), "a"), [1, None, 4]))

# --- None 键 dropna=False（合成一组）---
df = DataFrame({"k": [1, None, 1, None], "a": [1, 2, 3, 4]})
r = df.groupby("k", dropna=False).transform("cumsum")
check("dropna=False None 键", eq(col(r, "a"), [1, 2, 4, 6]), f"got {col(r, 'a')}")

# --- float 键 NaN（每行独立成组，镜像 Python 元组不等语义）---
df = DataFrame({"k": [1.0, nan, 1.0, nan], "a": [1, 10, 2, 20]})
check(
    "float 键 NaN 独立组",
    eq(col(df.groupby("k").transform("cumsum"), "a"), [1, 10, 3, 20]),
    f"got {col(df.groupby('k').transform('cumsum'), 'a')}",
)

# --- float 键 -0.0 ~ 0.0 同组（Python 相等语义）---
df = DataFrame({"k": [0.0, -0.0], "a": [1, 2]})
check(
    "float 键 -0.0/0.0 同组",
    eq(col(df.groupby("k").transform("cumsum"), "a"), [1, 3]),
    f"got {col(df.groupby('k').transform('cumsum'), 'a')}",
)

# --- str 键 / bool 键 ---
df = DataFrame({"k": ["a", "b", "a"], "a": [1, 1, 2]})
check("str 键", eq(col(df.groupby("k").transform("cumsum"), "a"), [1, 1, 3]))
df = DataFrame({"k": [True, False, True], "a": [1, 2, 3]})
check("bool 键", eq(col(df.groupby("k").transform("cumsum"), "a"), [1, 2, 4]))

# --- 回退路径（门控外）正确性 ---
df = DataFrame({"k": [1, 2], "k2": ["x", "y"], "a": [1, 2]})
check("多键 by 回退", eq(col(df.groupby(["k", "k2"]).transform("cumsum"), "a"), [1, 2]))
df = DataFrame({"k": [1, 1, 1, 1], "a": [1, 2, 3, 4]})
check("shift args 回退", eq(col(df.groupby("k").transform("shift", 2), "a"), [None, None, 1, 2]))
df = DataFrame({"k": [1, 1], "s": ["a", "b"]})
check("str 列回退", eq(col(df.groupby("k").transform("cumsum"), "s"), ["a", "ab"]))

# --- pandas 交叉核对（None ~ NaN 等价）---
import pandas as pd

for op in ("cumsum", "cumprod", "cummin", "cummax", "diff", "shift", "pct_change"):
    vf_df = DataFrame(
        {"k": [1, 2, 1, None, 2, 1], "a": [1, 1, 2, 3, 4, 5], "b": [1.5, 2.5, None, 4.5, 0.0, 5.5]}
    )
    pd_df = pd.DataFrame(
        {"k": [1, 2, 1, None, 2, 1], "a": [1, 1, 2, 3, 4, 5], "b": [1.5, 2.5, None, 4.5, 0.0, 5.5]}
    )
    rv = vf_df.groupby("k").transform(op)
    rp = pd_df.groupby("k").transform(op)
    for c in ("a", "b"):
        check(
            f"x.pd {op} {c}",
            eq(col(rv, c), list(rp[c])),
            f"vf={col(rv, c)} pd={list(rp[c])}",
        )

print()
print(f"===== {PASS} PASS / {FAIL} FAIL（{MODE}）=====")
if FAIL:
    print("FAIL 清单:", FAILURES)
    sys.exit(1)
print("ALL PASS")
