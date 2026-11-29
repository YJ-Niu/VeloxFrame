"""第一百轮行为对照探针：D.cov 4 列混合缺失 has_missing_global（99 轮后
4 列、风险项）/ D.cov 全缺失列 diag（99 轮后确认、风险项）/ S.cov 含 None
数值列 ddof=2（99 轮后 ddof=2、风险项）/ D.corr 3 列含全缺失 kendall（99 轮
后确认、风险项）/ DGB.transform list 含 callable+str 混合（99 轮后混合、风险项）/
D.stack MI 列 4 级 level=-1（99 轮后 -1、风险项）/ S.str.wrap width=1（风险项）/
D.pivot_table margins aggfunc=list values=str（99 轮后 list aggfunc、风险项）/
D.cov n=2 含缺失 ddof=0（99 轮后 n=2、风险项）/ S.resample 'W-MON' 缺失（99
轮后缺失、风险项）/ D.stack MI 行 4 级+MI 列 1 级 level=0（100 轮后 4 级行、
风险项）/ SGB.agg 3 lambda（100 轮后 3 lambda、风险项）/ S.str.strip 混合
字符集（100 轮后深度、风险项）/ D.cov n=3 无缺失 ddof=2（99 轮后确认、风险项）/
S.str.title 全大写（100 轮后全大写、风险项）/ D.unstack MI 行 3 级+MI 列 3 级
level=2（100 轮后 3 级行、风险项）/ S.resample 'W' 六点三周（100 轮后六点、
风险项）/ D.cov n=4 含缺失 ddof=1（100 轮后 n=4、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round100.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: S.cov n-ddof<=0（=0 和 <0）均 → inf（非 nan）；
DGB.transform list callable+str 混合 → MI 列 (var, callable), (var, str)
（per-function、callable 列标签 = 函数对象）；str.wrap width=1 → 每字符一行。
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

def dc4mix_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0],
            "b": [1.0, 2.0, None, 4.0],
            "c": [2.0, 4.0, 6.0, 8.0],
            "d": [3.0, None, 5.0, 6.0],
        }
    )


def dc4mix_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0],
            "b": [1.0, 2.0, None, 4.0],
            "c": [2.0, 4.0, 6.0, 8.0],
            "d": [3.0, None, 5.0, 6.0],
        }
    )


def dcad_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [None, None, None]})


def dcad_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [None, None, None]})


def scovd2_u():
    return rpd.Series([1.0, 2.0, 3.0, None]), rpd.Series([2.0, 4.0, None, 8.0])


def scovd2_p():
    return pd.Series([1.0, 2.0, 3.0, None]), pd.Series([2.0, 4.0, None, 8.0])


def dckend3_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [None, None, None], "c": [2.0, 4.0, 6.0]}
    )


def dckend3_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [None, None, None], "c": [2.0, 4.0, 6.0]}
    )


def dgbtcs_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgbtcs_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dst4n1_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p", "q"), ("c", "v", "p", "q")]
        ),
    )


def dst4n1_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p", "q"), ("c", "v", "p", "q")]
        ),
    )


def sswr1_u():
    return rpd.Series(["hello world", "a b"])


def sswr1_p():
    return pd.Series(["hello world", "a b"])


def dpivml_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
        }
    )


def dpivml_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
        }
    )


def dcmixn2d0_u():
    return rpd.DataFrame({"a": [1.0, None], "b": [2.0, 3.0]})


def dcmixn2d0_p():
    return pd.DataFrame({"a": [1.0, None], "b": [2.0, 3.0]})


def srwmonn_u():
    return rpd.Series(
        [1.0, None, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-05", "2024-01-08"]
        ),
    )


def srwmonn_p():
    return pd.Series(
        [1.0, None, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-05", "2024-01-08"]
        ),
    )


def dst410_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("a", "x", "1", "i"), ("b", "y", "2", "j")]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst410_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("a", "x", "1", "i"), ("b", "y", "2", "j")]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgag3l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgag3l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sssmix_u():
    return rpd.Series(["  a!!  ", "b  !"])


def sssmix_p():
    return pd.Series(["  a!!  ", "b  !"])


def dcn3d2_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 6.0]})


def dcn3d2_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 6.0]})


def sstall_u():
    return rpd.Series(["HELLO", "WORLD"])


def sstall_p():
    return pd.Series(["HELLO", "WORLD"])


def duns33l2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("a", "x", "1"), ("b", "y", "2")]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def duns33l2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("a", "x", "1"), ("b", "y", "2")]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def srw6wk_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-02", "2024-01-05",
                "2024-01-08", "2024-01-11",
                "2024-01-12", "2024-01-15",
            ]
        ),
    )


def srw6wk_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-02", "2024-01-05",
                "2024-01-08", "2024-01-11",
                "2024-01-12", "2024-01-15",
            ]
        ),
    )


def dcmixn4d1_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0, 4.0], "b": [2.0, 4.0, None, 8.0]})


def dcmixn4d1_p():
    return pd.DataFrame({"a": [1.0, None, 3.0, 4.0], "b": [2.0, 4.0, None, 8.0]})


def _lamsum_cs(df):
    return df.sum()


# ---------- D.cov 4列混合 / D.cov 全缺失列 diag ----------

t("D.cov 4列混合 ddof=0", lambda: drep_n(dc4mix_u().cov(ddof=0)), lambda: drep_n(dc4mix_p().cov(ddof=0)))
t("D.cov 全缺失列 diag", lambda: drep_n(dcad_u().cov(ddof=0)), lambda: drep_n(dcad_p().cov(ddof=0)))

# ---------- S.cov 含None ddof=2 / D.corr 3列全缺失 kendall ----------

t("S.cov 含None ddof=2", lambda: norm(scovd2_u()[0].cov(scovd2_u()[1], ddof=2)), lambda: norm(scovd2_p()[0].cov(scovd2_p()[1], ddof=2)))
t("D.corr 3列全缺失 kendall", lambda: drep_n(dckend3_u().corr(method="kendall")), lambda: drep_n(dckend3_p().corr(method="kendall")))

# ---------- DGB.transform list callable+str / D.stack MI列4级 level=-1 ----------

t("DGB.transform list callable+str", lambda: drep_n(dgbtcs_u().groupby("g").transform([_lamsum_cs, "mean"])), lambda: drep_n(dgbtcs_p().groupby("g").transform([_lamsum_cs, "mean"])))
t("D.stack MI列4级 level=-1", lambda: drep_n(dst4n1_u().stack(level=-1)), lambda: drep_n(dst4n1_p().stack(level=-1)))

# ---------- S.str.wrap width=1 / D.pivot_table margins aggfunc=list ----------

t("S.str.wrap width=1", lambda: srep(sswr1_u().str.wrap(1)), lambda: srep(sswr1_p().str.wrap(1)))
t("D.pivot_table margins aggfunc=list", lambda: drep_n(dpivml_u().pivot_table(values="v1", index="A", columns="B", aggfunc=["sum", "mean"], margins=True)), lambda: drep_n(dpivml_p().pivot_table(values="v1", index="A", columns="B", aggfunc=["sum", "mean"], margins=True)))

# ---------- D.cov n=2含缺失 ddof=0 / S.resample W-MON 缺失 ----------

t("D.cov n=2含缺失 ddof=0", lambda: drep_n(dcmixn2d0_u().cov(ddof=0)), lambda: drep_n(dcmixn2d0_p().cov(ddof=0)))
t("S.resample W-MON 缺失", lambda: srep_r(srwmonn_u().resample("W-MON").mean()), lambda: srep_r(srwmonn_p().resample("W-MON").mean()))

# ---------- D.stack MI行4级+MI列1级 level=0 / SGB.agg 3 lambda ----------

t("D.stack 4行+2列 level=1", lambda: drep_n(dst410_u().stack(level=1)), lambda: drep_n(dst410_p().stack(level=1)))
t("SGB.agg 3 lambda", lambda: drep_n(sgag3l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min()])), lambda: drep_n(sgag3l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min()])))

# ---------- S.str.strip 混合字符集 / D.cov n=3 无缺失 ddof=2 ----------

t("S.str.strip 混合字符集", lambda: srep(sssmix_u().str.strip(" !")), lambda: srep(sssmix_p().str.strip(" !")))
t("D.cov n=3 无缺失 ddof=2", lambda: drep_n(dcn3d2_u().cov(ddof=2)), lambda: drep_n(dcn3d2_p().cov(ddof=2)))

# ---------- S.str.title 全大写 / D.unstack 3行+3列 level=2 ----------

t("S.str.title 全大写", lambda: srep(sstall_u().str.title()), lambda: srep(sstall_p().str.title()))
t("D.unstack 3行+3列 level=2", lambda: drep_n(duns33l2_u().unstack(level=2)), lambda: drep_n(duns33l2_p().unstack(level=2)))

# ---------- S.resample W 六点三周 / D.cov n=4 含缺失 ddof=1 ----------

t("S.resample W 六点三周", lambda: srep_r(srw6wk_u().resample("W").mean()), lambda: srep_r(srw6wk_p().resample("W").mean()))
t("D.cov n=4 含缺失 ddof=1", lambda: drep_n(dcmixn4d1_u().cov(ddof=1)), lambda: drep_n(dcmixn4d1_p().cov(ddof=1)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
