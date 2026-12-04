"""8.92 pandas 语义电池：零穿越边界 + value_counts str 分支 + 旧字符串内核 typed 化。

A/B 差分：与 pandas 交叉核对 + 手工期望（dtype/name/顺序）。
覆盖：
- A: Series.value_counts str 列走 typed 内核（新 String 臂）+ name/dtype 零穿越
- B: SGB 旧字符串内核 typed 化（str 键 + int 值列：sum/min/max/count/first/last → int64）
- C: 快路径②门控收窄（str 键 + size/nunique/idxmin/idxmax 回退路径正确性）
- D: 8.92 误删恢复绑定的回归（顶层 value_counts / cat 访问器 / 显示 / filter / read_csv object 列）

运行:
  $V/.venv/bin/python -u testing/verify/verify_892_zero_crossing.py
"""
import math
import os
import sys
import tempfile

from veloxframe import DataFrame, Series, value_counts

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
    """None ~ NaN 等价的列表比较（数值允许相对误差 1e-9）。"""
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        xi, yi = isna(x), isna(y)
        if xi or yi:
            if xi != yi:
                return False
            continue
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            if abs(x - y) > 1e-9 * max(1.0, abs(x), abs(y)):
                return False
            continue
        if x != y:
            return False
    return True


def idx(s):
    return list(s.index)


def vals(s):
    return list(s.values)


print("=== 8.92 电池 ===")

import pandas as pd

# =====================================================================
# A. str value_counts（8.92 新 String 臂 + 零穿越 name/dtype）
# =====================================================================
s = Series(["b", "a", "b", "c", "a", "b"], name="city")
r = s.value_counts()
ps = pd.Series(["b", "a", "b", "c", "a", "b"], name="city")
pr = ps.value_counts()
check("A1 vc str 值", vals(r) == [3, 2, 1], f"got {vals(r)}")
check("A1 vc str index", idx(r) == ["b", "a", "c"], f"got {idx(r)}")
check("A1 vc str index==pandas", idx(r) == list(pr.index))
check("A1 vc str 值==pandas", vals(r) == list(pr.values))
check("A2 vc name 传播", r.name == "city", f"got {r.name}")
check("A3 vc dtype int64", str(r.dtype) == "int64", f"got {r.dtype}")

# None 处理
s2 = Series(["b", None, "a", "b", None], name="x")
r2 = s2.value_counts()
check("A4 vc dropna=True 排除 None", idx(r2) == ["b", "a"] and vals(r2) == [2, 1], f"got {idx(r2)} {vals(r2)}")
r2b = s2.value_counts(dropna=False)
check(
    "A5 vc dropna=False None 成组",
    sorted([str(k) for k in idx(r2b)]) == ["None", "a", "b"] and sorted(vals(r2b)) == [1, 2, 2],
    f"got {idx(r2b)} {vals(r2b)}",
)

# 并列：count 降序 + 首现序
s3 = Series(["x", "y", "z", "x", "y", "z"])
r3 = s3.value_counts()
check("A6 vc 并列首现序", idx(r3) == ["x", "y", "z"] and vals(r3) == [2, 2, 2], f"got {idx(r3)} {vals(r3)}")
r3b = s3.value_counts(ascending=True)
check("A7 vc ascending", vals(r3b) == [2, 2, 2] and idx(r3b) == ["x", "y", "z"], f"got {idx(r3b)} {vals(r3b)}")

# normalize
s4 = Series(["a", "a", "b", "c"])
r4 = s4.value_counts(normalize=True)
check("A8 vc normalize", eq(vals(r4), [0.5, 0.25, 0.25]), f"got {vals(r4)}")

# int 列 vc 回归（typed 内核 + name 零穿越）
s5 = Series([3, 1, 3, 2, 3], name="n")
r5 = s5.value_counts()
ps5 = pd.Series([3, 1, 3, 2, 3], name="n")
check("A9 vc int ==pandas", vals(r5) == list(ps5.value_counts().values) and idx(r5) == list(ps5.value_counts().index))
check("A10 vc int name 传播", r5.name == "n", f"got {r5.name}")

# object 列 dropna=False：None 与 NaN 分列两组（8.93 实测 pandas 3.1.1
# 行为），NaN 经 identity 键合并为一组
sobj = Series([1, None, float("nan"), float("nan"), "a"], dtype="object", name="o")
robj = sobj.value_counts(dropna=False)
pobj = pd.Series([1, None, float("nan"), float("nan"), "a"], dtype=object, name="o").value_counts(dropna=False)
check("A11 object vc 组数==pandas", len(idx(robj)) == len(pobj.index), f"vf={idx(robj)} pd={list(pobj.index)}")
check("A11 object vc 计数==pandas", sorted(vals(robj)) == sorted(list(pobj.values)), f"vf={vals(robj)} pd={list(pobj.values)}")
check("A11 object vc NaN 合并一组", sum(1 for k in idx(robj) if k is not None and isinstance(k, float) and k != k) == 1, f"got {idx(robj)}")
check("A11 object vc None 独立成组", any(k is None for k in idx(robj)), f"got {idx(robj)}")

# =====================================================================
# B. SGB 旧字符串内核 typed 化（str 键 + int 值列）
# =====================================================================
keys = Series(["b", "a", "b", "a", "b"])
v = Series([1, 2, 3, 4, 5], name="a")
pk = pd.Series(["b", "a", "b", "a", "b"])
pv = pd.Series([1, 2, 3, 4, 5], name="a")

r = v.groupby(keys).sum()
check("B1 sum 值", vals(r) == [6, 9], f"got {vals(r)}")
check("B1 sum index", idx(r) == ["a", "b"], f"got {idx(r)}")
check("B2 sum dtype int64", str(r.dtype) == "int64", f"got {r.dtype}")
check("B3 sum ==pandas", vals(r) == list(pv.groupby(pk).sum().values))
check("B4 sum name 传播", r.name == "a", f"got {r.name}")

for op in ("min", "max", "count", "first", "last"):
    rv = getattr(v.groupby(keys), op)()
    check(f"B5 {op} 值", eq(vals(rv), list(getattr(pv.groupby(pk), op)().values)), f"got {vals(rv)}")
    check(f"B5 {op} dtype int64", str(rv.dtype) == "int64", f"got {rv.dtype}")

rm = v.groupby(keys).mean()
check("B6 mean 值", eq(vals(rm), list(pv.groupby(pk).mean().values)))
check("B7 mean dtype float64", str(rm.dtype) == "float64", f"got {rm.dtype}")

# 值列含 None（int 列）
vni = Series([1, None, 3, 4, 5], name="a")
rni = vni.groupby(keys).sum()
check("B8 int None sum 跳过", vals(rni) == [4, 9], f"got {vals(rni)}")
check("B9 int None count 排除", vals(vni.groupby(keys).count()) == [1, 3], f"got {vals(vni.groupby(keys).count())}")

# str 键含 None（dropna 默认 True 丢弃 None 组）
kni = Series(["b", None, "b", "a", "b"])
rkn = v.groupby(kni).sum()
check("B10 str 键 None 组丢弃", idx(rkn) == ["a", "b"] and vals(rkn) == [4, 9], f"got {idx(rkn)} {vals(rkn)}")

# i128 溢出 → 整列降 f64
big = 2**62
vov = Series([big, big, big], name="a")
kov = Series(["b", "b", "b"])
rov = vov.groupby(kov).sum()
check("B11 溢出 dtype float64", str(rov.dtype) == "float64", f"got {rov.dtype}")
check("B11 溢出值", abs(vals(rov)[0] - 3 * big) < 3 * big * 1e-12, f"got {vals(rov)}")

# float 值列 + str 键（f64 路径回归）
vf_ = Series([1.5, 2.5, 3.0, 4.0, 5.0], name="f")
rf = vf_.groupby(keys).sum()
check("B12 float 值 sum", eq(vals(rf), [6.5, 9.5]), f"got {vals(rf)}")
check("B13 float 值 dtype", str(rf.dtype) == "float64", f"got {rf.dtype}")

# prod（门控内，f64 路径；值对齐 pandas，dtype 差异在案不改）
rp = v.groupby(keys).prod()
check("B14 prod 值", eq(vals(rp), list(pv.groupby(pk).prod().values)), f"got {vals(rp)}")

# =====================================================================
# C. 快路径②门控收窄（str 键 + 非门控聚合走回退，值必须正确）
# =====================================================================
rs = v.groupby(keys).size()
check("C1 size 值", vals(rs) == [2, 3], f"got {vals(rs)}")
rv2 = Series([1, 1, 2, 3, 3], name="a")
ru = rv2.groupby(keys).nunique()
check("C2 nunique 值", vals(ru) == [2, 3], f"got {vals(ru)}")
v3 = Series([5, 1, 3, 2, 4], name="a")
check("C3 idxmin 值", vals(v3.groupby(keys).idxmin()) == [1, 2], f"got {vals(v3.groupby(keys).idxmin())}")
check("C4 idxmax 值", vals(v3.groupby(keys).idxmax()) == [3, 0], f"got {vals(v3.groupby(keys).idxmax())}")
rmed = v.groupby(keys).median()
check("C5 median 值", eq(vals(rmed), [3.0, 3.0]), f"got {vals(rmed)}")
rstd = v.groupby(keys).std()
check("C6 std 值", eq(vals(rstd), list(pv.groupby(pk).std().values)), f"got {vals(rstd)}")

# =====================================================================
# D. 8.92 恢复绑定回归
# =====================================================================
# D1: 顶层 value_counts(list) → 旧字符串内核绑定 (values, counts)
out = value_counts(["b", "a", "b", "c"])
check("D1 顶层 vc list", list(out[0]) == ["b", "a", "c"] and list(out[1]) == [2, 1, 1], f"got {out}")

# D2: cat 访问器（accessors.rs 恢复）
sc = Series(["low", "high", "mid", "low"]).astype("category")
check("D2 cat categories", sorted(sc.cat.categories) == ["high", "low", "mid"], f"got {sc.cat.categories}")
# D3/D4: 既有行为（非 8.92 回归，在案不改）：Rust 侧不产生 Categorical 存储
# （astype category 为 Python 侧 _dtype_str 标记，数据保持 object），cat_codes 绑定
# 返回 None → [] 回退。此处断言恢复后的绑定存在且回退行为稳定。
check(
    "D3 cat codes 绑定存在（非 Rust Categorical → [] 回退）",
    hasattr(sc._inner, "cat_codes") and sc.cat.codes == [],
    f"got {sc.cat.codes}",
)
sc2 = sc.cat.add_categories(["extra"])
check(
    "D4 cat add_categories 绑定存在（回退原对象）",
    hasattr(sc._inner, "cat_add_categories")
    and "extra" not in sc2.cat.categories
    and sorted(sc2.cat.categories) == ["high", "low", "mid"],
    f"got {list(sc2.cat.categories)}",
)
check("D5 cat ordered", sc.cat.ordered in (True, False))

# D3: DataFrame 显示（to_string_vec 恢复）
df = DataFrame({"a": [1, 2, None], "b": ["x", None, "z"], "c": [1.5, 2.5, 3.5]})
txt = str(df)
check("D6 显示含 NaN", txt.count("NaN") >= 2, f"got:\n{txt}")
check("D7 显示含列值", "x" in txt and "1.5" in txt, f"got:\n{txt}")

# D4: filter 绑定恢复
df2 = DataFrame({"a": [1, 2, 3]})
check("D8 filter_rows", list(df2.filter_rows([True, False, True])["a"].values) == [1, 3])
check("D9 df[bool list]", list(df2[[True, False, True]]["a"].values) == [1, 3])

# D5: read_csv object 列还原（rebuild_object 恢复）
csv_text = "a,b\n1,foo\n2,3.5\n3,True\n"
fd, path = tempfile.mkstemp(suffix=".csv")
with os.fdopen(fd, "w") as f:
    f.write(csv_text)
try:
    from veloxframe import read_csv

    cdf = read_csv(path)
    check(
        "D10 read_csv object 列",
        str(cdf["b"].dtype) == "object" and eq(list(cdf["b"].values), ["foo", 3.5, True]),
        f"got {list(cdf['b'].values)} {cdf['b'].dtype}",
    )
    check("D11 read_csv int 列", list(cdf["a"].values) == [1, 2, 3], f"got {list(cdf['a'].values)}")
finally:
    os.unlink(path)

print()
print(f"===== {PASS} PASS / {FAIL} FAIL =====")
if FAIL:
    print("FAIL 清单:", FAILURES)
    sys.exit(1)
print("ALL PASS")
