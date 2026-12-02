"""第一百零四轮行为对照探针：D.cov 8 列混合缺失 has_missing_global（103
轮后 8 列、风险项）/ S.cov n=6 ddof=6 含 None（103 轮后 n-ddof=0 num≠0、风险项）/
D.corr 7 列含 5 全缺失 kendall（103 轮后 7 列、风险项）/ DGB.transform list
含 str+3 callable 混合（103 轮后混合、风险项）/ D.stack MI 列 8 级 level=4（103
轮后 8 级、风险项）/ S.str.wrap width=5（103 轮后 width=5、风险项）/
D.pivot_table margins aggfunc=list values=list 3 values（104 轮后 3 values、风险项）/
D.cov n=6 含缺失 ddof=2 混合（103 轮后确认、风险项）/ S.resample 'W-MON'
七点三周（103 轮后深度、风险项）/ D.stack MI 行 8 级+MI 列 2 级 level=1（104
轮后 8 级行、风险项）/ SGB.agg 7 lambda（104 轮后 7 lambda、风险项）/
S.str.strip 混合字符集含 Unicode（104 轮后 Unicode、风险项）/ D.cov n=7
无缺失 ddof=6（104 轮后确认、风险项）/ S.str.title 混合 Unicode（104 轮后
Unicode、风险项）/ D.unstack MI 行 7 级+MI 列 3 级 level=2（104 轮后 7 级行、
风险项）/ S.resample 'W' 十点三周（104 轮后十点、风险项）/ D.cov n=8 含缺失
ddof=1（104 轮后 n=8、风险项）/ S.cov 全有效列 ddof=4（104 轮后确认、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round104.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.cov 8 列混合缺失 has_missing_global 全体 ddof=1；
S.cov n=6 ddof=6（n-ddof=0）num≠0 → inf；D.cov n=7 无缺失 ddof=6 →
[[28.0, 56.0], [56.0, 112.0]]。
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

def dc8mix_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0, 8.0],
            "h": [1.0, None, 3.0, None, 5.0, 6.0, None, 8.0],
        }
    )


def dc8mix_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0, 8.0],
            "h": [1.0, None, 3.0, None, 5.0, 6.0, None, 8.0],
        }
    )


def scov66_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, None]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, None]),
    )


def scov66_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, None]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, None]),
    )


def dckend75_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
            "e": [3.0, 6.0, 9.0],
            "f": [None, None, None],
            "g": [None, None, None],
        }
    )


def dckend75_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
            "e": [3.0, 6.0, 9.0],
            "f": [None, None, None],
            "g": [None, None, None],
        }
    )


def dgbtscs2_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgbtscs2_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def _lam1_s3c(df):
    return df.sum()


def _lam2_s3c(df):
    return df.max()


def _lam3_s3c(df):
    return df.min()


def dst84_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t", "u2"),
                ("c", "v", "p", "q", "r", "s", "t", "u2"),
            ]
        ),
    )


def dst84_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t", "u2"),
                ("c", "v", "p", "q", "r", "s", "t", "u2"),
            ]
        ),
    )


def sswr5_u():
    return rpd.Series(["hello world", "a b c d e f"])


def sswr5_p():
    return pd.Series(["hello world", "a b c d e f"])


def dpivvv2_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
            "v3": [9.0, 10.0, 11.0, 12.0],
        }
    )


def dpivvv2_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
            "v3": [9.0, 10.0, 11.0, 12.0],
        }
    )


def dcmixn6d2_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0, 6.0], "b": [2.0, 4.0, None, 8.0, 10.0, 12.0]}
    )


def dcmixn6d2_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0, 6.0], "b": [2.0, 4.0, None, 8.0, 10.0, 12.0]}
    )


def srwmon7_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-15",
            ]
        ),
    )


def srwmon7_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-15",
            ]
        ),
    )


def dst821_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r"),
                ("b", "y", "2", "j", "n", "s", "t", "u"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst821_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r"),
                ("b", "y", "2", "j", "n", "s", "t", "u"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgag7l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgag7l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ssshun2_u():
    return rpd.Series(["  a中!  ", "b文456  "])


def ssshun2_p():
    return pd.Series(["  a中!  ", "b文456  "])


def dcn7d6_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
         "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0]}
    )


def dcn7d6_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
         "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0]}
    )


def sstemj_u():
    return rpd.Series(["héllo_123", "aBc_456"])


def sstemj_p():
    return pd.Series(["héllo_123", "aBc_456"])


def duns73l2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q"),
                ("b", "y", "2", "j", "n", "s", "t"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def duns73l2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q"),
                ("b", "y", "2", "j", "n", "s", "t"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def srw10wk_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-06", "2024-01-08", "2024-01-10",
                "2024-01-12", "2024-01-13", "2024-01-14",
                "2024-01-15",
            ]
        ),
    )


def srw10wk_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-06", "2024-01-08", "2024-01-10",
                "2024-01-12", "2024-01-13", "2024-01-14",
                "2024-01-15",
            ]
        ),
    )


def dcmixn8d1_u():
    return rpd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0],
        }
    )


def dcmixn8d1_p():
    return pd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0],
        }
    )


def scovall4_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0]),
    )


def scovall4_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0]),
    )


# ---------- D.cov 8列混合 / S.cov n=6 ddof=6 ----------

t("D.cov 8列混合 ddof=0", lambda: drep_n(dc8mix_u().cov(ddof=0)), lambda: drep_n(dc8mix_p().cov(ddof=0)))
t("S.cov n=6 ddof=6", lambda: norm(scov66_u()[0].cov(scov66_u()[1], ddof=6)), lambda: norm(scov66_p()[0].cov(scov66_p()[1], ddof=6)))

# ---------- D.corr 7列5全缺失 / DGB.transform list str+3 callable ----------

t("D.corr 7列5全缺失 kendall", lambda: drep_n(dckend75_u().corr(method="kendall")), lambda: drep_n(dckend75_p().corr(method="kendall")))
t("DGB.transform list str+3 callable", lambda: drep_n(dgbtscs2_u().groupby("g").transform(["sum", _lam1_s3c, _lam2_s3c, _lam3_s3c])), lambda: drep_n(dgbtscs2_p().groupby("g").transform(["sum", _lam1_s3c, _lam2_s3c, _lam3_s3c])))

# ---------- D.stack MI列8级 level=4 / S.str.wrap width=5 ----------

t("D.stack MI列8级 level=4", lambda: drep_n(dst84_u().stack(level=4)), lambda: drep_n(dst84_p().stack(level=4)))
t("S.str.wrap width=5", lambda: srep(sswr5_u().str.wrap(5)), lambda: srep(sswr5_p().str.wrap(5)))

# ---------- D.pivot_table margins 3 values list / D.cov n=6含缺失 ddof=2 ----------

t("D.pivot_table margins 3 values", lambda: drep_n(dpivvv2_u().pivot_table(values=["v1", "v2", "v3"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)), lambda: drep_n(dpivvv2_p().pivot_table(values=["v1", "v2", "v3"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)))
t("D.cov n=6含缺失 ddof=2", lambda: drep_n(dcmixn6d2_u().cov(ddof=2)), lambda: drep_n(dcmixn6d2_p().cov(ddof=2)))

# ---------- S.resample W-MON 七点三周 / D.stack 8行+2列 level=1 ----------

t("S.resample W-MON 七点三周", lambda: srep_r(srwmon7_u().resample("W-MON").mean()), lambda: srep_r(srwmon7_p().resample("W-MON").mean()))
t("D.stack 8行+2列 level=1", lambda: drep_n(dst821_u().stack(level=1)), lambda: drep_n(dst821_p().stack(level=1)))

# ---------- SGB.agg 7 lambda / S.str.strip Unicode ----------

t("SGB.agg 7 lambda", lambda: drep_n(sgag7l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem()])), lambda: drep_n(sgag7l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem()])))
t("S.str.strip Unicode", lambda: srep(ssshun2_u().str.strip("!中0123456789")), lambda: srep(ssshun2_p().str.strip("!中0123456789")))

# ---------- D.cov n=7 无缺失 ddof=6 / S.str.title Unicode ----------

t("D.cov n=7 无缺失 ddof=6", lambda: drep_n(dcn7d6_u().cov(ddof=6)), lambda: drep_n(dcn7d6_p().cov(ddof=6)))
t("S.str.title Unicode", lambda: srep(sstemj_u().str.title()), lambda: srep(sstemj_p().str.title()))

# ---------- D.unstack 7行+3列 level=2 / S.resample W 十点三周 ----------

t("D.unstack 7行+3列 level=2", lambda: drep_n(duns73l2_u().unstack(level=2)), lambda: drep_n(duns73l2_p().unstack(level=2)))
t("S.resample W 十点三周", lambda: srep_r(srw10wk_u().resample("W").mean()), lambda: srep_r(srw10wk_p().resample("W").mean()))

# ---------- D.cov n=8 含缺失 ddof=1 / S.cov 全有效列 ddof=4 ----------

t("D.cov n=8 含缺失 ddof=1", lambda: drep_n(dcmixn8d1_u().cov(ddof=1)), lambda: drep_n(dcmixn8d1_p().cov(ddof=1)))
t("S.cov 全有效列 ddof=4", lambda: round(norm(scovall4_u()[0].cov(scovall4_u()[1], ddof=4)), 10), lambda: round(norm(scovall4_p()[0].cov(scovall4_p()[1], ddof=4)), 10))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
