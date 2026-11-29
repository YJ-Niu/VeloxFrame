"""第一百零三轮行为对照探针：D.cov 7 列混合缺失 has_missing_global（102
轮后 7 列、风险项）/ S.cov n=5 ddof=5 含 None（102 轮后 n-ddof=0 num≠0、风险项）/
D.corr 6 列含 4 全缺失 kendall（102 轮后 6 列、风险项）/ DGB.transform list
含 3 callable（102 轮后 3 callable、风险项）/ D.stack MI 列 7 级 level=3（102
轮后 7 级、风险项）/ S.str.wrap width=4（102 轮后 width=4、风险项）/
D.pivot_table margins aggfunc=list values=list margins_name（102 轮后组合、风险项）/
D.cov n=5 含缺失 ddof=2 混合（102 轮后确认、风险项）/ S.resample 'W-MON'
六点三周（102 轮后深度、风险项）/ D.stack MI 行 7 级+MI 列 2 级 level=1（103
轮后 7 级行、风险项）/ SGB.agg 6 lambda（103 轮后 6 lambda、风险项）/
S.str.strip 混合字符集含特殊字符（103 轮后特殊字符、风险项）/ D.cov n=6
无缺失 ddof=5（103 轮后确认、风险项）/ S.str.title 混合数字+下划线+连字符（103
轮后连字符、风险项）/ D.unstack MI 行 6 级+MI 列 3 级 level=2（103 轮后 6 级行、
风险项）/ S.resample 'W' 九点三周（103 轮后九点、风险项）/ D.cov n=7 含缺失
ddof=1（103 轮后 n=7、风险项）/ S.cov 全有效列 ddof=3（103 轮后确认、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round103.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.cov 7 列混合缺失 has_missing_global 全体 ddof=1；
S.cov n=5 ddof=5（n-ddof=0）num≠0 → inf；D.cov n=6 无缺失 ddof=5 →
[[17.5, 35.0], [35.0, 70.0]]。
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

def dc7mix_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0],
        }
    )


def dc7mix_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0],
        }
    )


def scov55_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, None]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, None]),
    )


def scov55_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, None]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, None]),
    )


def dckend64_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
            "e": [3.0, 6.0, 9.0],
            "f": [None, None, None],
        }
    )


def dckend64_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
            "e": [3.0, 6.0, 9.0],
            "f": [None, None, None],
        }
    )


def dgbt3c_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgbt3c_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dst73_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t"),
                ("c", "v", "p", "q", "r", "s", "t"),
            ]
        ),
    )


def dst73_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t"),
                ("c", "v", "p", "q", "r", "s", "t"),
            ]
        ),
    )


def sswr4_u():
    return rpd.Series(["hello world", "a b c d e"])


def sswr4_p():
    return pd.Series(["hello world", "a b c d e"])


def dpivvvl_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
        }
    )


def dpivvvl_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
        }
    )


def dcmixn5d2_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0], "b": [2.0, 4.0, None, 8.0, 10.0]}
    )


def dcmixn5d2_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0], "b": [2.0, 4.0, None, 8.0, 10.0]}
    )


def srwmon6_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
            ]
        ),
    )


def srwmon6_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
            ]
        ),
    )


def dst721_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q"),
                ("b", "y", "2", "j", "n", "r", "s"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst721_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q"),
                ("b", "y", "2", "j", "n", "r", "s"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgag6l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgag6l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ssshsp_u():
    return rpd.Series(["  a#123!  ", "b@456  "])


def ssshsp_p():
    return pd.Series(["  a#123!  ", "b@456  "])


def dcn6d5_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0]}
    )


def dcn6d5_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0]}
    )


def ssth_u():
    return rpd.Series(["hello_123-456", "aBc_789-012"])


def ssth_p():
    return pd.Series(["hello_123-456", "aBc_789-012"])


def duns63l2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p"),
                ("b", "y", "2", "j", "n", "q"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def duns63l2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p"),
                ("b", "y", "2", "j", "n", "q"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def srw9wk_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-13", "2024-01-14", "2024-01-15",
            ]
        ),
    )


def srw9wk_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-13", "2024-01-14", "2024-01-15",
            ]
        ),
    )


def dcmixn7d1_u():
    return rpd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0],
        }
    )


def dcmixn7d1_p():
    return pd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0],
        }
    )


def scovall3_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0]),
    )


def scovall3_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0]),
    )


def _lam1_3c(df):
    return df.sum()


def _lam2_3c(df):
    return df.max()


def _lam3_3c(df):
    return df.min()


# ---------- D.cov 7列混合 / S.cov n=5 ddof=5 ----------

t("D.cov 7列混合 ddof=0", lambda: drep_n(dc7mix_u().cov(ddof=0)), lambda: drep_n(dc7mix_p().cov(ddof=0)))
t("S.cov n=5 ddof=5", lambda: norm(scov55_u()[0].cov(scov55_u()[1], ddof=5)), lambda: norm(scov55_p()[0].cov(scov55_p()[1], ddof=5)))

# ---------- D.corr 6列4全缺失 / DGB.transform list 3 callable ----------

t("D.corr 6列4全缺失 kendall", lambda: drep_n(dckend64_u().corr(method="kendall")), lambda: drep_n(dckend64_p().corr(method="kendall")))
t("DGB.transform list 3 callable", lambda: drep_n(dgbt3c_u().groupby("g").transform([_lam1_3c, _lam2_3c, _lam3_3c])), lambda: drep_n(dgbt3c_p().groupby("g").transform([_lam1_3c, _lam2_3c, _lam3_3c])))

# ---------- D.stack MI列7级 level=3 / S.str.wrap width=4 ----------

t("D.stack MI列7级 level=3", lambda: drep_n(dst73_u().stack(level=3)), lambda: drep_n(dst73_p().stack(level=3)))
t("S.str.wrap width=4", lambda: srep(sswr4_u().str.wrap(4)), lambda: srep(sswr4_p().str.wrap(4)))

# ---------- D.pivot_table margins list values=list / D.cov n=5含缺失 ddof=2 ----------

t("D.pivot_table margins list VL", lambda: drep_n(dpivvvl_u().pivot_table(values=["v1", "v2"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True, margins_name="Total")), lambda: drep_n(dpivvvl_p().pivot_table(values=["v1", "v2"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True, margins_name="Total")))
t("D.cov n=5含缺失 ddof=2", lambda: drep_n(dcmixn5d2_u().cov(ddof=2)), lambda: drep_n(dcmixn5d2_p().cov(ddof=2)))

# ---------- S.resample W-MON 六点三周 / D.stack 7行+2列 level=1 ----------

t("S.resample W-MON 六点三周", lambda: srep_r(srwmon6_u().resample("W-MON").mean()), lambda: srep_r(srwmon6_p().resample("W-MON").mean()))
t("D.stack 7行+2列 level=1", lambda: drep_n(dst721_u().stack(level=1)), lambda: drep_n(dst721_p().stack(level=1)))

# ---------- SGB.agg 6 lambda / S.str.strip 混合字符集特殊字符 ----------

t("SGB.agg 6 lambda", lambda: drep_n(sgag6l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median()])), lambda: drep_n(sgag6l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median()])))
t("S.str.strip 特殊字符", lambda: srep(ssshsp_u().str.strip("#!@0123456789")), lambda: srep(ssshsp_p().str.strip("#!@0123456789")))

# ---------- D.cov n=6 无缺失 ddof=5 / S.str.title 数字+下划线+连字符 ----------

t("D.cov n=6 无缺失 ddof=5", lambda: drep_n(dcn6d5_u().cov(ddof=5)), lambda: drep_n(dcn6d5_p().cov(ddof=5)))
t("S.str.title 下划线+连字符", lambda: srep(ssth_u().str.title()), lambda: srep(ssth_p().str.title()))

# ---------- D.unstack 6行+3列 level=2 / S.resample W 九点三周 ----------

t("D.unstack 6行+3列 level=2", lambda: drep_n(duns63l2_u().unstack(level=2)), lambda: drep_n(duns63l2_p().unstack(level=2)))
t("S.resample W 九点三周", lambda: srep_r(srw9wk_u().resample("W").mean()), lambda: srep_r(srw9wk_p().resample("W").mean()))

# ---------- D.cov n=7 含缺失 ddof=1 / S.cov 全有效列 ddof=3 ----------

t("D.cov n=7 含缺失 ddof=1", lambda: drep_n(dcmixn7d1_u().cov(ddof=1)), lambda: drep_n(dcmixn7d1_p().cov(ddof=1)))
t("S.cov 全有效列 ddof=3", lambda: round(norm(scovall3_u()[0].cov(scovall3_u()[1], ddof=3)), 10), lambda: round(norm(scovall3_p()[0].cov(scovall3_p()[1], ddof=3)), 10))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
