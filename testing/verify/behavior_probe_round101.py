"""第一百零一轮行为对照探针：D.cov 5 列混合缺失 has_missing_global（100
轮后 5 列、风险项）/ S.cov n=3 ddof=3 含 None（100 轮后 n-ddof=0 num≠0、风险项）/
D.corr 4 列含 2 全缺失 kendall（100 轮后 4 列、风险项）/ DGB.transform list
含 2 callable（100 轮后 2 callable、风险项）/ D.stack MI 列 5 级 level=2（100
轮后 5 级、风险项）/ S.str.wrap width=2（100 轮后 width=2、风险项）/
D.pivot_table margins aggfunc=list values=str margins_name（100 轮后组合、风险项）/
D.cov n=3 含缺失 ddof=2 混合（100 轮后确认、风险项）/ S.resample 'W-MON'
缺失+跨年（100 轮后组合、风险项）/ D.stack MI 行 5 级+MI 列 2 级 level=1（101
轮后 5 级行、风险项）/ SGB.agg 4 lambda（101 轮后 4 lambda、风险项）/
S.str.strip 数字字符集（101 轮后数字、风险项）/ D.cov n=4 无缺失 ddof=3（100
轮后确认、风险项）/ S.str.title 混合数字（101 轮后数字、风险项）/ D.unstack MI
行 4 级+MI 列 3 级 level=1（101 轮后 4 级行、风险项）/ S.resample 'W' 七点三周
（101 轮后七点、风险项）/ D.cov n=5 含缺失 ddof=1（101 轮后 n=5、风险项）/
S.cov 全有效列 ddof=0（101 轮后无缺失、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round101.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.cov 5 列混合缺失 has_missing_global 全体 ddof=1；
S.cov n=3 ddof=3（n-ddof=0）num≠0 → inf；D.cov n=4 无缺失 ddof=3 →
[[5.0, 10.0], [10.0, 20.0]]。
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

def dc5mix_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0],
            "b": [1.0, 2.0, None, 4.0, 5.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0],
            "d": [3.0, None, 5.0, 6.0, 7.0],
            "e": [None, 2.0, 3.0, 4.0, None],
        }
    )


def dc5mix_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0],
            "b": [1.0, 2.0, None, 4.0, 5.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0],
            "d": [3.0, None, 5.0, 6.0, 7.0],
            "e": [None, 2.0, 3.0, 4.0, None],
        }
    )


def scov33_u():
    return rpd.Series([1.0, 2.0, 3.0, None]), rpd.Series([2.0, 4.0, 6.0, None])


def scov33_p():
    return pd.Series([1.0, 2.0, 3.0, None]), pd.Series([2.0, 4.0, 6.0, None])


def dckend42_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
        }
    )


def dckend42_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
        }
    )


def dgbt2c_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgbt2c_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dst52_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r"),
                ("c", "v", "p", "q", "r"),
            ]
        ),
    )


def dst52_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r"),
                ("c", "v", "p", "q", "r"),
            ]
        ),
    )


def sswr2_u():
    return rpd.Series(["hello world", "a b c"])


def sswr2_p():
    return pd.Series(["hello world", "a b c"])


def dpivmln_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
        }
    )


def dpivmln_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
        }
    )


def dcmixn3d2_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [2.0, 4.0, None]})


def dcmixn3d2_p():
    return pd.DataFrame({"a": [1.0, None, 3.0], "b": [2.0, 4.0, None]})


def srwmonny_u():
    return rpd.Series(
        [1.0, None, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2023-12-25", "2023-12-29", "2024-01-01", "2024-01-08"]
        ),
    )


def srwmonny_p():
    return pd.Series(
        [1.0, None, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2023-12-25", "2023-12-29", "2024-01-01", "2024-01-08"]
        ),
    )


def dst521_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m"),
                ("b", "y", "2", "j", "n"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst521_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m"),
                ("b", "y", "2", "j", "n"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgag4l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgag4l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sssdig_u():
    return rpd.Series(["  a123  ", "b456!"])


def sssdig_p():
    return pd.Series(["  a123  ", "b456!"])


def dcn4d3_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [2.0, 4.0, 6.0, 8.0]})


def dcn4d3_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [2.0, 4.0, 6.0, 8.0]})


def sstnum_u():
    return rpd.Series(["hello123", "aBc456"])


def sstnum_p():
    return pd.Series(["hello123", "aBc456"])


def duns43l1_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i"),
                ("b", "y", "2", "j"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def duns43l1_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i"),
                ("b", "y", "2", "j"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def srw7wk_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03",
                "2024-01-05", "2024-01-08",
                "2024-01-10", "2024-01-12", "2024-01-15",
            ]
        ),
    )


def srw7wk_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03",
                "2024-01-05", "2024-01-08",
                "2024-01-10", "2024-01-12", "2024-01-15",
            ]
        ),
    )


def dcmixn5d1_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0], "b": [2.0, 4.0, None, 8.0, 10.0]}
    )


def dcmixn5d1_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0], "b": [2.0, 4.0, None, 8.0, 10.0]}
    )


def scovall_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0]), rpd.Series([2.0, 4.0, 6.0, 8.0])


def scovall_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0]), pd.Series([2.0, 4.0, 6.0, 8.0])


def _lam1_cs(df):
    return df.sum()


def _lam2_cs(df):
    return df.max()


# ---------- D.cov 5列混合 / S.cov n=3 ddof=3 ----------

t("D.cov 5列混合 ddof=0", lambda: drep_n(dc5mix_u().cov(ddof=0)), lambda: drep_n(dc5mix_p().cov(ddof=0)))
t("S.cov n=3 ddof=3", lambda: norm(scov33_u()[0].cov(scov33_u()[1], ddof=3)), lambda: norm(scov33_p()[0].cov(scov33_p()[1], ddof=3)))

# ---------- D.corr 4列2全缺失 / DGB.transform list 2 callable ----------

t("D.corr 4列2全缺失 kendall", lambda: drep_n(dckend42_u().corr(method="kendall")), lambda: drep_n(dckend42_p().corr(method="kendall")))
t("DGB.transform list 2 callable", lambda: drep_n(dgbt2c_u().groupby("g").transform([_lam1_cs, _lam2_cs])), lambda: drep_n(dgbt2c_p().groupby("g").transform([_lam1_cs, _lam2_cs])))

# ---------- D.stack MI列5级 level=2 / S.str.wrap width=2 ----------

t("D.stack MI列5级 level=2", lambda: drep_n(dst52_u().stack(level=2)), lambda: drep_n(dst52_p().stack(level=2)))
t("S.str.wrap width=2", lambda: srep(sswr2_u().str.wrap(2)), lambda: srep(sswr2_p().str.wrap(2)))

# ---------- D.pivot_table margins list MN / D.cov n=3含缺失 ddof=2 ----------

t("D.pivot_table margins list MN", lambda: drep_n(dpivmln_u().pivot_table(values="v1", index="A", columns="B", aggfunc=["sum", "mean"], margins=True, margins_name="Total")), lambda: drep_n(dpivmln_p().pivot_table(values="v1", index="A", columns="B", aggfunc=["sum", "mean"], margins=True, margins_name="Total")))
t("D.cov n=3含缺失 ddof=2", lambda: drep_n(dcmixn3d2_u().cov(ddof=2)), lambda: drep_n(dcmixn3d2_p().cov(ddof=2)))

# ---------- S.resample W-MON 缺失+跨年 / D.stack 5行+2列 level=1 ----------

t("S.resample W-MON 缺失+跨年", lambda: srep_r(srwmonny_u().resample("W-MON").mean()), lambda: srep_r(srwmonny_p().resample("W-MON").mean()))
t("D.stack 5行+2列 level=1", lambda: drep_n(dst521_u().stack(level=1)), lambda: drep_n(dst521_p().stack(level=1)))

# ---------- SGB.agg 4 lambda / S.str.strip 数字字符集 ----------

t("SGB.agg 4 lambda", lambda: drep_n(sgag4l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean()])), lambda: drep_n(sgag4l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean()])))
t("S.str.strip 数字字符集", lambda: srep(sssdig_u().str.strip("0123456789")), lambda: srep(sssdig_p().str.strip("0123456789")))

# ---------- D.cov n=4 无缺失 ddof=3 / S.str.title 混合数字 ----------

t("D.cov n=4 无缺失 ddof=3", lambda: drep_n(dcn4d3_u().cov(ddof=3)), lambda: drep_n(dcn4d3_p().cov(ddof=3)))
t("S.str.title 混合数字", lambda: srep(sstnum_u().str.title()), lambda: srep(sstnum_p().str.title()))

# ---------- D.unstack 4行+3列 level=1 / S.resample W 七点三周 ----------

t("D.unstack 4行+3列 level=1", lambda: drep_n(duns43l1_u().unstack(level=1)), lambda: drep_n(duns43l1_p().unstack(level=1)))
t("S.resample W 七点三周", lambda: srep_r(srw7wk_u().resample("W").mean()), lambda: srep_r(srw7wk_p().resample("W").mean()))

# ---------- D.cov n=5 含缺失 ddof=1 / S.cov 全有效列 ddof=0 ----------

t("D.cov n=5 含缺失 ddof=1", lambda: drep_n(dcmixn5d1_u().cov(ddof=1)), lambda: drep_n(dcmixn5d1_p().cov(ddof=1)))
t("S.cov 全有效列 ddof=0", lambda: norm(scovall_u()[0].cov(scovall_u()[1], ddof=0)), lambda: norm(scovall_p()[0].cov(scovall_p()[1], ddof=0)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
