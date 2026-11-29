"""第九十五轮行为对照探针：D.corr kendall 字符串列（94 轮 method 阈值后
守卫分支，风险项）/ D.cov min_periods=0 + ddof=1 + n=0（94 轮恒 -0.0 后
回归确认）/ S.str.split 无效正则 pat 含反斜杠（94 轮回退后边界，风险项）/
D.nlargest 单列 object 非数值（86 轮守卫后确认）/ SGB.transform 返回 tuple
组（88 轮后边界，风险项）/ S.resample 'W' 三点跨双周（风险项）/ D.unstack
MI 行 2 级+单层列 level 0 乱序（风险项）/ D.bfill axis=1 limit=None（94 轮
limit=0 ValueError 后 None）/ SGB.agg list 命名函数+字符串名（93 轮后深度，
风险项）/ S.str.split 正则 pat 中文（94 轮回退后编码，风险项）/ D.cov
min_periods=0 + n=0 多列（94 轮恒 -0.0 后多列，风险项）/ S.resample '2W'
单点（风险项）/ D.stack 1 级 tuple 列+MI 行 3 级乱序（91 轮后 3 级行，风险项）/
SGB.sem ddof=0 含缺失组（87 轮后深度）/ D.nlargest 多列 NA+tie keep='first'
重复值（风险项）/ S.str.split 无效正则 pat 特殊字符组合（94 轮回退后组合，
风险项）/ D.unstack MI 行 4 级+MI 列 2 级 level 1（风险项）/ S.resample '3W'
单点（93 轮后确认）。

用法: .venv/bin/python testing/verify/behavior_probe_round95.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: corr(method='kendall') 字符串列 → ValueError；
cov(min_periods=0) 多列对角 n=0 (c,c) → -0.0；
str.split('\\') 值无字面反斜杠 → 无分割；bfill(axis=1) limit=None →
尾部 None 不填充；transform tuple len≠组大小 → ValueError。
"""

import math
import warnings

import pandas as pd
import veloxframe as rpd

warnings.simplefilter("ignore")

FAILS = []


def norm(v):
    """归一化为可比较结构。"""
    if v is None:
        return "<missing>"
    if v is pd.NaT:
        return "<missing>"
    if isinstance(v, float) and math.isnan(v):
        return "<missing>"
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, (list, tuple)):
        return [norm(x) for x in v]
    if isinstance(v, dict):
        return {str(k): norm(x) for k, x in v.items()}
    if isinstance(v, str):
        return v
    if hasattr(v, "tolist"):
        return norm(v.tolist())
    return str(v)


def srep(s):
    """Series 归一为 (index, values)。"""
    return (list(s.index), list(s.values))


def srep_r(s, nd=10):
    """Series 归一 + 浮点容差（10 位小数）。"""
    vals = [
        round(v, nd) if isinstance(v, float) and not math.isnan(v) else v
        for v in s.values
    ]
    return (list(s.index), vals)


def drep(d):
    """DataFrame 归一为 (index, columns, rows)；浮点取 10 位小数容差。"""
    idx = list(d.index)
    cols = list(d.columns)
    try:
        rows = d.to_numpy().tolist()
        rows = [
            [round(v, 10) if isinstance(v, float) else v for v in row] for row in rows
        ]
    except Exception as e:
        rows = f"<to_numpy {type(e).__name__}: {e}>"
    return (idx, cols, rows)


def drep_n(d):
    """drep + 列标签 str 归一（架构偏差 ⑥：我方列标签统一 str）。"""
    idx, cols, rows = drep(d)
    return (idx, [str(c) for c in cols], rows)


def t(name, fa, fb):
    """行为对照: fa=我方, fb=pandas；归一后比较；异常也作为值比较。"""

    def run(f):
        try:
            return f()
        except Exception as e:
            return f"<{type(e).__name__}: {e}>"

    na, nb = norm(run(fa)), norm(run(fb))
    if na != nb:
        print(f"FAIL {name}:\n  us={na!r}\n  pd={nb!r}")
        FAILS.append(name)
    else:
        print(f"PASS {name}")


# ---------- fixtures ----------

def dcrkd_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "s": ["x", "y", "z"]})


def dcrkd_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "s": ["x", "y", "z"]})


def dcvmp1_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None]})


def dcvmp1_p():
    return pd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None]})


def sspebs_u():
    return rpd.Series(["a\x08", "c"])


def sspebs_p():
    return pd.Series(["a\x08", "c"])


def dnobj1_u():
    return rpd.DataFrame({"a": [None, None]})


def dnobj1_p():
    return pd.DataFrame({"a": [None, None]})


def gtrtg_u():
    return rpd.Series([1.0, 2.0, 3.0])


def gtrtg_p():
    return pd.Series([1.0, 2.0, 3.0])


def srw2wk_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-05", "2024-01-08", "2024-01-12"]
        ),
    )


def srw2wk_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-05", "2024-01-08", "2024-01-12"]
        ),
    )


def duns20_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=["c1", "c2"],
    )


def duns20_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=["c1", "c2"],
    )


def dbflnn_u():
    return rpd.DataFrame([[None, None, 5.0, None], [1.0, None, 3.0, None]])


def dbflnn_p():
    return pd.DataFrame([[None, None, 5.0, None], [1.0, None, 3.0, None]])


def gagfn_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gagfn_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sspcn_u():
    return rpd.Series(["中文abc"])


def sspcn_p():
    return pd.Series(["中文abc"])


def dcvmpm_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0], "b": [None, 2.0, None], "c": [None, None, None]}
    )


def dcvmpm_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0], "b": [None, 2.0, None], "c": [None, None, None]}
    )


def srw2w1_u():
    return rpd.Series([1.0], index=pd.DatetimeIndex(["2024-01-02"]))


def srw2w1_p():
    return pd.Series([1.0], index=pd.DatetimeIndex(["2024-01-02"]))


def dst1s3_u():
    return rpd.DataFrame(
        [[1.0, None], [None, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples(
            [("b", "y", "2"), ("a", "x", "1"), ("c", "z", "3")]
        ),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst1s3_p():
    return pd.DataFrame(
        [[1.0, None], [None, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples(
            [("b", "y", "2"), ("a", "x", "1"), ("c", "z", "3")]
        ),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def gsemd0_u():
    return rpd.Series([1.0, 2.0, None, 10.0])


def gsemd0_p():
    return pd.Series([1.0, 2.0, None, 10.0])


def dnmtfd_u():
    return rpd.DataFrame(
        {"a": [2.0, None, 2.0, 2.0], "b": [1.0, 1.0, 1.0, 2.0]}
    )


def dnmtfd_p():
    return pd.DataFrame(
        {"a": [2.0, None, 2.0, 2.0], "b": [1.0, 1.0, 1.0, 2.0]}
    )


def sspecc_u():
    return rpd.Series(["a.b*c?"])


def sspecc_p():
    return pd.Series(["a.b*c?"])


def duns41_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("b", "y", "2", "q"), ("a", "x", "1", "p")]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "v"), ("c", "u")]),
    )


def duns41_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("b", "y", "2", "q"), ("a", "x", "1", "p")]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "v"), ("c", "u")]),
    )


def srw3w1_u():
    return rpd.Series([1.0], index=pd.DatetimeIndex(["2024-01-01"]))


def srw3w1_p():
    return pd.Series([1.0], index=pd.DatetimeIndex(["2024-01-01"]))


def _ffs(x):
    return x.sum()


# ---------- D.corr kendall 字符串列 / D.cov mp=0 ddof=1 n=0 ----------

t("D.corr kendall 字符串列", lambda: dcrkd_u().corr(method="kendall"), lambda: dcrkd_p().corr(method="kendall"))
t("D.cov mp=0 ddof=1 n=0", lambda: drep_n(dcvmp1_u().cov(min_periods=0, ddof=1)), lambda: drep_n(dcvmp1_p().cov(min_periods=0, ddof=1)))

# ---------- S.str.split 反斜杠 / D.nlargest 单列 object ----------

t("S.str.split 反斜杠", lambda: drep_n(sspebs_u().str.split("\\", expand=True)), lambda: drep_n(sspebs_p().str.split("\\", expand=True)))
t("D.nlargest 单列object", lambda: dnobj1_u().nlargest(1, "a"), lambda: dnobj1_p().nlargest(1, "a"))

# ---------- SGB.transform tuple 组 / S.resample 'W' 三点跨双周 ----------

t("SGB.transform tuple 组", lambda: gtrtg_u().groupby([0, 0, 1]).transform(lambda g: (10.0, 20.0, 30.0)), lambda: gtrtg_p().groupby([0, 0, 1]).transform(lambda g: (10.0, 20.0, 30.0)))
t("S.resample W 三点跨双周", lambda: srep_r(srw2wk_u().resample("W").mean()), lambda: srep_r(srw2wk_p().resample("W").mean()))

# ---------- D.unstack MI 行 2 级 level 0 / D.bfill axis=1 limit=None ----------

t("D.unstack 2级+单层 level0", lambda: drep_n(duns20_u().unstack(level=0)), lambda: drep_n(duns20_p().unstack(level=0)))
t("D.bfill axis1 limit=None", lambda: drep_n(dbflnn_u().bfill(axis=1)), lambda: drep_n(dbflnn_p().bfill(axis=1)))

# ---------- SGB.agg 命名+字符串 / S.str.split 正则中文 ----------

t("SGB.agg 命名+字符串", lambda: drep_n(gagfn_u().groupby([0, 0, 1, 1]).agg([_ffs, "sum"])), lambda: drep_n(gagfn_p().groupby([0, 0, 1, 1]).agg([_ffs, "sum"])))
t("S.str.split 正则中文", lambda: drep_n(sspcn_u().str.split("中", expand=True)), lambda: drep_n(sspcn_p().str.split("中", expand=True)))

# ---------- D.cov mp=0 多列 / S.resample '2W' 单点 ----------

t("D.cov mp=0 多列", lambda: drep_n(dcvmpm_u().cov(min_periods=0)), lambda: drep_n(dcvmpm_p().cov(min_periods=0)))
t("S.resample 2W 单点", lambda: srep_r(srw2w1_u().resample("2W").mean()), lambda: srep_r(srw2w1_p().resample("2W").mean()))

# ---------- D.stack 1 级 tuple MI 3 级乱序 / SGB.sem ddof=0 含缺失 ----------

t("D.stack 1级tuple MI行3级乱序", lambda: srep(dst1s3_u().stack()), lambda: srep(dst1s3_p().stack()))
t("SGB.sem ddof=0 含缺失", lambda: srep_r(gsemd0_u().groupby([0, 0, 1, 1]).sem(ddof=0)), lambda: srep_r(gsemd0_p().groupby([0, 0, 1, 1]).sem(ddof=0)))

# ---------- D.nlargest NA+tie keep=first / S.str.split 无效正则组合 ----------

t("D.nlargest NA+tie keep=first", lambda: drep_n(dnmtfd_u().nlargest(2, ["a", "b"], keep="first")), lambda: drep_n(dnmtfd_p().nlargest(2, ["a", "b"], keep="first")))
t("S.str.split 无效正则组合", lambda: drep_n(sspecc_u().str.split("[", n=2, expand=True)), lambda: drep_n(sspecc_p().str.split("[", n=2, expand=True)))

# ---------- D.unstack MI 行 4 级 level 1 / S.resample '3W' 单点 ----------

t("D.unstack MI行4级 level1", lambda: drep_n(duns41_u().unstack(level=1)), lambda: drep_n(duns41_p().unstack(level=1)))
t("S.resample 3W 单点", lambda: srep_r(srw3w1_u().resample("3W").mean()), lambda: srep_r(srw3w1_p().resample("3W").mean()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
