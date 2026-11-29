"""第一百零九轮行为对照探针：D.cov 13 列混合缺失 has_missing_global（108
轮后 13 列、风险项）/ S.cov n=11 ddof=11 含 None（108 轮后 n-ddof=0 num≠0、风险项）/
D.corr 12 列含 10 全缺失 kendall（108 轮后 12 列、风险项）/ DGB.transform list
含 6 str+2 callable 混合（108 轮后深度混合、风险项）/ D.stack MI 列 13 级
level=5（108 轮后 13 级、风险项）/ S.str.wrap width=10（108 轮后 width=10、风险项）/
D.pivot_table margins aggfunc=list values=list 6 values（109 轮后 6 values
list aggfunc、风险项）/ D.cov n=11 含缺失 ddof=2 混合（108 轮后确认、风险项）/
S.resample 'W-MON' 十二点三周（108 轮后深度、风险项）/ D.stack MI 行 13 级+MI 列
2 级 level=1（109 轮后 13 级行、风险项）/ SGB.agg 12 lambda（109 轮后 12
lambda、风险项）/ S.str.strip Unicode 混合中文+emoji+符号+数字（109 轮后深度、风险项）/
D.cov n=12 无缺失 ddof=11（109 轮后确认、风险项）/ S.str.title 混合 Unicode 多语言
含日文（109 轮后日文、风险项）/ D.unstack MI 行 12 级+MI 列 3 级 level=2（109 轮后
12 级行、风险项）/ S.resample 'W' 十一点三周（109 轮后十一点、风险项）/ D.cov n=13
含缺失 ddof=1（109 轮后 n=13、风险项）/ S.cov 全有效列 ddof=9（109 轮后确认、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round109.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.cov 13 列混合缺失 has_missing_global 全体 ddof=1；
S.cov n=11 ddof=11（n-ddof=0）num≠0 → inf；D.cov n=12 无缺失 ddof=11 →
[[143.0, 286.0], [286.0, 572.0]]。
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

def dc13mix_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "h": [1.0, None, 3.0, None, 5.0, 6.0, None, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "i": [None, None, None, 4.0, 5.0, 6.0, 7.0, None, 9.0, 10.0, 11.0, 12.0, 13.0],
            "j": [1.0, None, None, None, 5.0, 6.0, 7.0, 8.0, None, 10.0, 11.0, 12.0, 13.0],
            "k": [None, None, None, None, 5.0, 6.0, 7.0, 8.0, 9.0, None, 11.0, 12.0, 13.0],
            "l": [None, None, None, None, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "m": [None, None, None, None, None, None, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
        }
    )


def dc13mix_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "h": [1.0, None, 3.0, None, 5.0, 6.0, None, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "i": [None, None, None, 4.0, 5.0, 6.0, 7.0, None, 9.0, 10.0, 11.0, 12.0, 13.0],
            "j": [1.0, None, None, None, 5.0, 6.0, 7.0, 8.0, None, 10.0, 11.0, 12.0, 13.0],
            "k": [None, None, None, None, 5.0, 6.0, 7.0, 8.0, 9.0, None, 11.0, 12.0, 13.0],
            "l": [None, None, None, None, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "m": [None, None, None, None, None, None, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
        }
    )


def scov1111_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, None]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, None]),
    )


def scov1111_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, None]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, None]),
    )


def dckend1210_u():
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
            "k": [None, None, None],
            "l": [None, None, None],
        }
    )


def dckend1210_p():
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
            "k": [None, None, None],
            "l": [None, None, None],
        }
    )


def dgbtscs7_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgbtscs7_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def _lam1_s3c(df):
    return df.sum()


def _lam2_s3c(df):
    return df.max()


def dst135_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2", "y2", "z2"),
                ("c", "v", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2", "y2", "z2"),
            ]
        ),
    )


def dst135_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2", "y2", "z2"),
                ("c", "v", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2", "y2", "z2"),
            ]
        ),
    )


def sswr10_u():
    return rpd.Series(["hello world", "a b c d e f g h i j k"])


def sswr10_p():
    return pd.Series(["hello world", "a b c d e f g h i j k"])


def dpivvv7_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
            "v3": [9.0, 10.0, 11.0, 12.0],
            "v4": [13.0, 14.0, 15.0, 16.0],
            "v5": [17.0, 18.0, 19.0, 20.0],
            "v6": [21.0, 22.0, 23.0, 24.0],
        }
    )


def dpivvv7_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
            "v3": [9.0, 10.0, 11.0, 12.0],
            "v4": [13.0, 14.0, 15.0, 16.0],
            "v5": [17.0, 18.0, 19.0, 20.0],
            "v6": [21.0, 22.0, 23.0, 24.0],
        }
    )


def dcmixn11d2_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
         "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0]}
    )


def dcmixn11d2_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
         "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0]}
    )


def srwmon12_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-15", "2024-01-16", "2024-01-17",
                "2024-01-18", "2024-01-19", "2024-01-21",
            ]
        ),
    )


def srwmon12_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-15", "2024-01-16", "2024-01-17",
                "2024-01-18", "2024-01-19", "2024-01-21",
            ]
        ),
    )


def dst1321_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u", "v", "w"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w", "x", "y", "z"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst1321_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u", "v", "w"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w", "x", "y", "z"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgag12l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgag12l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ssshcd_u():
    return rpd.Series(["  你好!\U0001F389@123  ", "中#文456 789  "])


def ssshcd_p():
    return pd.Series(["  你好!\U0001F389@123  ", "中#文456 789  "])


def dcn12d11_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
         "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0]}
    )


def dcn12d11_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
         "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0]}
    )


def sstjp_u():
    return rpd.Series(["こんにちは hello", "café über 世界"])


def sstjp_p():
    return pd.Series(["こんにちは hello", "café über 世界"])


def duns123l2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u", "v"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w", "x", "y"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def duns123l2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u", "v"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w", "x", "y"),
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


def dcmixn13d1_u():
    return rpd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0],
        }
    )


def dcmixn13d1_p():
    return pd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0],
        }
    )


def scovall9_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0]),
    )


def scovall9_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0]),
    )


# ---------- D.cov 13列混合 / S.cov n=11 ddof=11 ----------

t("D.cov 13列混合 ddof=0", lambda: drep_n(dc13mix_u().cov(ddof=0)), lambda: drep_n(dc13mix_p().cov(ddof=0)))
t("S.cov n=11 ddof=11", lambda: norm(scov1111_u()[0].cov(scov1111_u()[1], ddof=11)), lambda: norm(scov1111_p()[0].cov(scov1111_p()[1], ddof=11)))

# ---------- D.corr 12列10全缺失 / DGB.transform 6str+2callable ----------

t("D.corr 12列10全缺失 kendall", lambda: drep_n(dckend1210_u().corr(method="kendall")), lambda: drep_n(dckend1210_p().corr(method="kendall")))
t("DGB.transform 6str+2callable", lambda: drep_n(dgbtscs7_u().groupby("g").transform(["sum", _lam1_s3c, "mean", _lam2_s3c, "min", "prod", "count", "std"])), lambda: drep_n(dgbtscs7_p().groupby("g").transform(["sum", _lam1_s3c, "mean", _lam2_s3c, "min", "prod", "count", "std"])))

# ---------- D.stack MI列13级 level=5 / S.str.wrap width=10 ----------

t("D.stack MI列13级 level=5", lambda: drep_n(dst135_u().stack(level=5)), lambda: drep_n(dst135_p().stack(level=5)))
t("S.str.wrap width=10", lambda: srep(sswr10_u().str.wrap(10)), lambda: srep(sswr10_p().str.wrap(10)))

# ---------- D.pivot_table margins list 6values / D.cov n=11含缺失 ddof=2 ----------

t("D.pivot_table margins list 6values", lambda: drep_n(dpivvv7_u().pivot_table(values=["v1", "v2", "v3", "v4", "v5", "v6"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)), lambda: drep_n(dpivvv7_p().pivot_table(values=["v1", "v2", "v3", "v4", "v5", "v6"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)))
t("D.cov n=11含缺失 ddof=2", lambda: drep_n(dcmixn11d2_u().cov(ddof=2)), lambda: drep_n(dcmixn11d2_p().cov(ddof=2)))

# ---------- S.resample W-MON 十二点三周 / D.stack 13行+2列 level=1 ----------

t("S.resample W-MON 十二点三周", lambda: srep_r(srwmon12_u().resample("W-MON").mean()), lambda: srep_r(srwmon12_p().resample("W-MON").mean()))
t("D.stack 13行+2列 level=1", lambda: drep_n(dst1321_u().stack(level=1)), lambda: drep_n(dst1321_p().stack(level=1)))

# ---------- SGB.agg 12 lambda / S.str.strip 中文+emoji+符号+数字 ----------

t("SGB.agg 12 lambda", lambda: drep_n(sgag12l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod(), lambda x: x.count(), lambda x: x.sum(), lambda x: x.max(), lambda x: x.min()])), lambda: drep_n(sgag12l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod(), lambda x: x.count(), lambda x: x.sum(), lambda x: x.max(), lambda x: x.min()])))
t("S.str.strip 中文+emoji+符号+数字", lambda: srep(ssshcd_u().str.strip("!@#0123456789 ")), lambda: srep(ssshcd_p().str.strip("!@#0123456789 ")))

# ---------- D.cov n=12 无缺失 ddof=11 / S.str.title 日文 ----------

t("D.cov n=12 无缺失 ddof=11", lambda: drep_n(dcn12d11_u().cov(ddof=11)), lambda: drep_n(dcn12d11_p().cov(ddof=11)))
t("S.str.title 日文", lambda: srep(sstjp_u().str.title()), lambda: srep(sstjp_p().str.title()))

# ---------- D.unstack 12行+3列 level=2 / S.resample W 十一点三周 ----------

t("D.unstack 12行+3列 level=2", lambda: drep_n(duns123l2_u().unstack(level=2)), lambda: drep_n(duns123l2_p().unstack(level=2)))
t("S.resample W 十一点三周", lambda: srep_r(srw11wk_u().resample("W").mean()), lambda: srep_r(srw11wk_p().resample("W").mean()))

# ---------- D.cov n=13 含缺失 ddof=1 / S.cov 全有效列 ddof=9 ----------

t("D.cov n=13 含缺失 ddof=1", lambda: drep_n(dcmixn13d1_u().cov(ddof=1)), lambda: drep_n(dcmixn13d1_p().cov(ddof=1)))
t("S.cov 全有效列 ddof=9", lambda: round(norm(scovall9_u()[0].cov(scovall9_u()[1], ddof=9)), 10), lambda: round(norm(scovall9_p()[0].cov(scovall9_p()[1], ddof=9)), 10))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
