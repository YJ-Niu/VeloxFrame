"""第一百零七轮行为对照探针：D.cov 11 列混合缺失 has_missing_global（106
轮后 11 列、风险项）/ S.cov n=9 ddof=9 含 None（106 轮后 n-ddof=0 num≠0、风险项）/
D.corr 10 列含 8 全缺失 kendall（106 轮后 10 列、风险项）/ DGB.transform list
含 4 str+2 callable 混合（106 轮后深度混合、风险项）/ D.stack MI 列 11 级
level=5（106 轮后 11 级、风险项）/ S.str.wrap width=8（106 轮后 width=8、风险项）/
D.pivot_table margins aggfunc=list values=list 4 values（107 轮后 4 values
list aggfunc、风险项）/ D.cov n=9 含缺失 ddof=2 混合（106 轮后确认、风险项）/
S.resample 'W-MON' 十点三周（106 轮后深度、风险项）/ D.stack MI 行 11 级+MI 列
2 级 level=1（107 轮后 11 级行、风险项）/ SGB.agg 10 lambda（107 轮后 10
lambda、风险项）/ S.str.strip Unicode 混合中文+emoji（107 轮后组合、风险项）/
D.cov n=10 无缺失 ddof=9（107 轮后确认、风险项）/ S.str.title 混合 Unicode 多语言
中文（107 轮后多语言中文、风险项）/ D.unstack MI 行 10 级+MI 列 3 级 level=2
（107 轮后 10 级行、风险项）/ S.resample 'W' 十一点三周（107 轮后十一点、风险项）/
D.cov n=11 含缺失 ddof=1（107 轮后 n=11、风险项）/ S.cov 全有效列 ddof=7（107
轮后确认、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round107.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.cov 11 列混合缺失 has_missing_global 全体 ddof=1；
S.cov n=9 ddof=9（n-ddof=0）num≠0 → inf；D.cov n=10 无缺失 ddof=9 →
[[82.5, 165.0], [165.0, 330.0]]。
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

def dc11mix_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0, 8.0, 9.0, 10.0, 11.0],
            "h": [1.0, None, 3.0, None, 5.0, 6.0, None, 8.0, 9.0, 10.0, 11.0],
            "i": [None, None, None, 4.0, 5.0, 6.0, 7.0, None, 9.0, 10.0, 11.0],
            "j": [1.0, None, None, None, 5.0, 6.0, 7.0, 8.0, None, 10.0, 11.0],
            "k": [None, None, None, None, 5.0, 6.0, 7.0, 8.0, 9.0, None, 11.0],
        }
    )


def dc11mix_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0, 8.0, 9.0, 10.0, 11.0],
            "h": [1.0, None, 3.0, None, 5.0, 6.0, None, 8.0, 9.0, 10.0, 11.0],
            "i": [None, None, None, 4.0, 5.0, 6.0, 7.0, None, 9.0, 10.0, 11.0],
            "j": [1.0, None, None, None, 5.0, 6.0, 7.0, 8.0, None, 10.0, 11.0],
            "k": [None, None, None, None, 5.0, 6.0, 7.0, 8.0, 9.0, None, 11.0],
        }
    )


def scov99_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, None]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, None]),
    )


def scov99_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, None]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, None]),
    )


def dckend108_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
            "e": [3.0, 6.0, 9.0],
            "f": [None, None, None],
            "g": [None, None, None],
            "h": [None, None, None],
            "i": [None, None, None],
            "j": [None, None, None],
        }
    )


def dckend108_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
            "e": [3.0, 6.0, 9.0],
            "f": [None, None, None],
            "g": [None, None, None],
            "h": [None, None, None],
            "i": [None, None, None],
            "j": [None, None, None],
        }
    )


def dgbtscs5_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgbtscs5_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def _lam1_s3c(df):
    return df.sum()


def _lam2_s3c(df):
    return df.max()


def dst115_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2"),
                ("c", "v", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2"),
            ]
        ),
    )


def dst115_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2"),
                ("c", "v", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2"),
            ]
        ),
    )


def sswr8_u():
    return rpd.Series(["hello world", "a b c d e f g h i"])


def sswr8_p():
    return pd.Series(["hello world", "a b c d e f g h i"])


def dpivvv5_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
            "v3": [9.0, 10.0, 11.0, 12.0],
            "v4": [13.0, 14.0, 15.0, 16.0],
        }
    )


def dpivvv5_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
            "v3": [9.0, 10.0, 11.0, 12.0],
            "v4": [13.0, 14.0, 15.0, 16.0],
        }
    )


def dcmixn9d2_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
         "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0]}
    )


def dcmixn9d2_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
         "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0]}
    )


def srwmon10_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-15", "2024-01-17", "2024-01-19",
                "2024-01-21",
            ]
        ),
    )


def srwmon10_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-15", "2024-01-17", "2024-01-19",
                "2024-01-21",
            ]
        ),
    )


def dst1121_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w", "x"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst1121_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w", "x"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgag10l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgag10l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ssshce_u():
    return rpd.Series(["  你好!\U0001F389  ", "中@文456  "])


def ssshce_p():
    return pd.Series(["  你好!\U0001F389  ", "中@文456  "])


def dcn10d9_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
         "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0]}
    )


def dcn10d9_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
         "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0]}
    )


def sstmulcn_u():
    return rpd.Series(["héllo 你好 wörld", "café au 你好 lait"])


def sstmulcn_p():
    return pd.Series(["héllo 你好 wörld", "café au 你好 lait"])


def duns103l2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def duns103l2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def srw11wk_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-06", "2024-01-08", "2024-01-10",
                "2024-01-12", "2024-01-13", "2024-01-14",
                "2024-01-15", "2024-01-17",
            ]
        ),
    )


def srw11wk_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-06", "2024-01-08", "2024-01-10",
                "2024-01-12", "2024-01-13", "2024-01-14",
                "2024-01-15", "2024-01-17",
            ]
        ),
    )


def dcmixn11d1_u():
    return rpd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0],
        }
    )


def dcmixn11d1_p():
    return pd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0],
        }
    )


def scovall7_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0]),
    )


def scovall7_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0]),
    )


# ---------- D.cov 11列混合 / S.cov n=9 ddof=9 ----------

t("D.cov 11列混合 ddof=0", lambda: drep_n(dc11mix_u().cov(ddof=0)), lambda: drep_n(dc11mix_p().cov(ddof=0)))
t("S.cov n=9 ddof=9", lambda: norm(scov99_u()[0].cov(scov99_u()[1], ddof=9)), lambda: norm(scov99_p()[0].cov(scov99_p()[1], ddof=9)))

# ---------- D.corr 10列8全缺失 / DGB.transform 4str+2callable ----------

t("D.corr 10列8全缺失 kendall", lambda: drep_n(dckend108_u().corr(method="kendall")), lambda: drep_n(dckend108_p().corr(method="kendall")))
t("DGB.transform 4str+2callable", lambda: drep_n(dgbtscs5_u().groupby("g").transform(["sum", _lam1_s3c, _lam2_s3c, "mean", "min"])), lambda: drep_n(dgbtscs5_p().groupby("g").transform(["sum", _lam1_s3c, _lam2_s3c, "mean", "min"])))

# ---------- D.stack MI列11级 level=5 / S.str.wrap width=8 ----------

t("D.stack MI列11级 level=5", lambda: drep_n(dst115_u().stack(level=5)), lambda: drep_n(dst115_p().stack(level=5)))
t("S.str.wrap width=8", lambda: srep(sswr8_u().str.wrap(8)), lambda: srep(sswr8_p().str.wrap(8)))

# ---------- D.pivot_table margins list 4values / D.cov n=9含缺失 ddof=2 ----------

t("D.pivot_table margins list 4values", lambda: drep_n(dpivvv5_u().pivot_table(values=["v1", "v2", "v3", "v4"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)), lambda: drep_n(dpivvv5_p().pivot_table(values=["v1", "v2", "v3", "v4"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)))
t("D.cov n=9含缺失 ddof=2", lambda: drep_n(dcmixn9d2_u().cov(ddof=2)), lambda: drep_n(dcmixn9d2_p().cov(ddof=2)))

# ---------- S.resample W-MON 十点三周 / D.stack 11行+2列 level=1 ----------

t("S.resample W-MON 十点三周", lambda: srep_r(srwmon10_u().resample("W-MON").mean()), lambda: srep_r(srwmon10_p().resample("W-MON").mean()))
t("D.stack 11行+2列 level=1", lambda: drep_n(dst1121_u().stack(level=1)), lambda: drep_n(dst1121_p().stack(level=1)))

# ---------- SGB.agg 10 lambda / S.str.strip 中文+emoji ----------

t("SGB.agg 10 lambda", lambda: drep_n(sgag10l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod(), lambda x: x.count(), lambda x: x.sum()])), lambda: drep_n(sgag10l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod(), lambda x: x.count(), lambda x: x.sum()])))
t("S.str.strip 中文+emoji", lambda: srep(ssshce_u().str.strip("!@0123456789 ")), lambda: srep(ssshce_p().str.strip("!@0123456789 ")))

# ---------- D.cov n=10 无缺失 ddof=9 / S.str.title 多语言中文 ----------

t("D.cov n=10 无缺失 ddof=9", lambda: drep_n(dcn10d9_u().cov(ddof=9)), lambda: drep_n(dcn10d9_p().cov(ddof=9)))
t("S.str.title 多语言中文", lambda: srep(sstmulcn_u().str.title()), lambda: srep(sstmulcn_p().str.title()))

# ---------- D.unstack 10行+3列 level=2 / S.resample W 十一点三周 ----------

t("D.unstack 10行+3列 level=2", lambda: drep_n(duns103l2_u().unstack(level=2)), lambda: drep_n(duns103l2_p().unstack(level=2)))
t("S.resample W 十一点三周", lambda: srep_r(srw11wk_u().resample("W").mean()), lambda: srep_r(srw11wk_p().resample("W").mean()))

# ---------- D.cov n=11 含缺失 ddof=1 / S.cov 全有效列 ddof=7 ----------

t("D.cov n=11 含缺失 ddof=1", lambda: drep_n(dcmixn11d1_u().cov(ddof=1)), lambda: drep_n(dcmixn11d1_p().cov(ddof=1)))
t("S.cov 全有效列 ddof=7", lambda: round(norm(scovall7_u()[0].cov(scovall7_u()[1], ddof=7)), 10), lambda: round(norm(scovall7_p()[0].cov(scovall7_p()[1], ddof=7)), 10))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
