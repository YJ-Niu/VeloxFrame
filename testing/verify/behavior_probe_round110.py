"""第一百一十轮行为对照探针：D.cov 14 列混合缺失 has_missing_global（109
轮后 14 列、风险项）/ S.cov n=12 ddof=12 含 None（109 轮后 n-ddof=0 num≠0、风险项）/
D.corr 13 列含 11 全缺失 kendall（109 轮后 13 列、风险项）/ DGB.transform list
含 7 str+2 callable 混合（109 轮后深度混合、风险项）/ D.stack MI 列 14 级
level=5（109 轮后 14 级、风险项）/ S.str.wrap width=11（109 轮后 width=11、风险项）/
D.pivot_table margins aggfunc=list values=list 7 values（110 轮后 7 values
list aggfunc、风险项）/ D.cov n=12 含缺失 ddof=2 混合（109 轮后确认、风险项）/
S.resample 'W-MON' 十一点三周（109 轮后深度、风险项）/ D.stack MI 行 14 级+MI 列
2 级 level=1（110 轮后 14 级行、风险项）/ SGB.agg 13 lambda（110 轮后 13
lambda、风险项）/ S.str.strip Unicode 混合中文+emoji+符号+数字+标点（110 轮后深度、风险项）/
D.cov n=13 无缺失 ddof=12（110 轮后确认、风险项）/ S.str.title 混合 Unicode 多语言
含法文（110 轮后法文、风险项）/ D.unstack MI 行 13 级+MI 列 3 级 level=2（110 轮后
13 级行、风险项）/ S.resample 'W' 十二点三周（110 轮后十二点、风险项）/ D.cov n=14
含缺失 ddof=1（110 轮后 n=14、风险项）/ S.cov 全有效列 ddof=10（110 轮后确认、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round110.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.cov 14 列混合缺失 has_missing_global 全体 ddof=1；
S.cov n=12 ddof=12（n-ddof=0）num≠0 → inf；D.cov n=13 无缺失 ddof=12 →
[[182.0, 364.0], [364.0, 728.0]]。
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

def dc14mix_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "h": [1.0, None, 3.0, None, 5.0, 6.0, None, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "i": [None, None, None, 4.0, 5.0, 6.0, 7.0, None, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "j": [1.0, None, None, None, 5.0, 6.0, 7.0, 8.0, None, 10.0, 11.0, 12.0, 13.0, 14.0],
            "k": [None, None, None, None, 5.0, 6.0, 7.0, 8.0, 9.0, None, 11.0, 12.0, 13.0, 14.0],
            "l": [None, None, None, None, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "m": [None, None, None, None, None, None, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "n": [None, None, None, None, None, None, None, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
        }
    )


def dc14mix_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "h": [1.0, None, 3.0, None, 5.0, 6.0, None, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "i": [None, None, None, 4.0, 5.0, 6.0, 7.0, None, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "j": [1.0, None, None, None, 5.0, 6.0, 7.0, 8.0, None, 10.0, 11.0, 12.0, 13.0, 14.0],
            "k": [None, None, None, None, 5.0, 6.0, 7.0, 8.0, 9.0, None, 11.0, 12.0, 13.0, 14.0],
            "l": [None, None, None, None, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "m": [None, None, None, None, None, None, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "n": [None, None, None, None, None, None, None, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
        }
    )


def scov1212_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, None]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, None]),
    )


def scov1212_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, None]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, None]),
    )


def dckend1311_u():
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
            "m": [None, None, None],
        }
    )


def dckend1311_p():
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
            "m": [None, None, None],
        }
    )


def dgbtscs8_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgbtscs8_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def _lam1_s3c(df):
    return df.sum()


def _lam2_s3c(df):
    return df.max()


def dst145_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2", "y2", "z2", "a2"),
                ("c", "v", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2", "y2", "z2", "a2"),
            ]
        ),
    )


def dst145_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2", "y2", "z2", "a2"),
                ("c", "v", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2", "y2", "z2", "a2"),
            ]
        ),
    )


def sswr11_u():
    return rpd.Series(["hello world", "a b c d e f g h i j k l"])


def sswr11_p():
    return pd.Series(["hello world", "a b c d e f g h i j k l"])


def dpivvv8_u():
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
            "v7": [25.0, 26.0, 27.0, 28.0],
        }
    )


def dpivvv8_p():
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
            "v7": [25.0, 26.0, 27.0, 28.0],
        }
    )


def dcmixn12d2_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
         "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0]}
    )


def dcmixn12d2_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
         "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0]}
    )


def srwmon11_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-15", "2024-01-16", "2024-01-17",
                "2024-01-19", "2024-01-21",
            ]
        ),
    )


def srwmon11_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-15", "2024-01-16", "2024-01-17",
                "2024-01-19", "2024-01-21",
            ]
        ),
    )


def dst1421_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u", "v", "w", "x2"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w", "x", "y", "z", "a2"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst1421_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u", "v", "w", "x2"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w", "x", "y", "z", "a2"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgag13l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgag13l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ssshcp_u():
    return rpd.Series(["  你好!\U0001F389@123.456  ", "中#文456,789;901  "])


def ssshcp_p():
    return pd.Series(["  你好!\U0001F389@123.456  ", "中#文456,789;901  "])


def dcn13d12_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
         "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0]}
    )


def dcn13d12_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0],
         "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0]}
    )


def sstfr_u():
    return rpd.Series(["bonjour café", "naïve éclair"])


def sstfr_p():
    return pd.Series(["bonjour café", "naïve éclair"])


def duns133l2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u", "v", "w"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w", "x", "y", "z"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def duns133l2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u", "v", "w"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v", "w", "x", "y", "z"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def srw12wk_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-06", "2024-01-08", "2024-01-10",
                "2024-01-12", "2024-01-13", "2024-01-14",
                "2024-01-15", "2024-01-17", "2024-01-19",
            ]
        ),
    )


def srw12wk_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-06", "2024-01-08", "2024-01-10",
                "2024-01-12", "2024-01-13", "2024-01-14",
                "2024-01-15", "2024-01-17", "2024-01-19",
            ]
        ),
    )


def dcmixn14d1_u():
    return rpd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0],
        }
    )


def dcmixn14d1_p():
    return pd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0],
        }
    )


def scovall10_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0]),
    )


def scovall10_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0]),
    )


# ---------- D.cov 14列混合 / S.cov n=12 ddof=12 ----------

t("D.cov 14列混合 ddof=0", lambda: drep_n(dc14mix_u().cov(ddof=0)), lambda: drep_n(dc14mix_p().cov(ddof=0)))
t("S.cov n=12 ddof=12", lambda: norm(scov1212_u()[0].cov(scov1212_u()[1], ddof=12)), lambda: norm(scov1212_p()[0].cov(scov1212_p()[1], ddof=12)))

# ---------- D.corr 13列11全缺失 / DGB.transform 7str+2callable ----------

t("D.corr 13列11全缺失 kendall", lambda: drep_n(dckend1311_u().corr(method="kendall")), lambda: drep_n(dckend1311_p().corr(method="kendall")))
t("DGB.transform 7str+2callable", lambda: drep_n(dgbtscs8_u().groupby("g").transform(["sum", _lam1_s3c, "mean", _lam2_s3c, "min", "prod", "count", "std", "var"])), lambda: drep_n(dgbtscs8_p().groupby("g").transform(["sum", _lam1_s3c, "mean", _lam2_s3c, "min", "prod", "count", "std", "var"])))

# ---------- D.stack MI列14级 level=5 / S.str.wrap width=11 ----------

t("D.stack MI列14级 level=5", lambda: drep_n(dst145_u().stack(level=5)), lambda: drep_n(dst145_p().stack(level=5)))
t("S.str.wrap width=11", lambda: srep(sswr11_u().str.wrap(11)), lambda: srep(sswr11_p().str.wrap(11)))

# ---------- D.pivot_table margins list 7values / D.cov n=12含缺失 ddof=2 ----------

t("D.pivot_table margins list 7values", lambda: drep_n(dpivvv8_u().pivot_table(values=["v1", "v2", "v3", "v4", "v5", "v6", "v7"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)), lambda: drep_n(dpivvv8_p().pivot_table(values=["v1", "v2", "v3", "v4", "v5", "v6", "v7"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)))
t("D.cov n=12含缺失 ddof=2", lambda: drep_n(dcmixn12d2_u().cov(ddof=2)), lambda: drep_n(dcmixn12d2_p().cov(ddof=2)))

# ---------- S.resample W-MON 十一点三周 / D.stack 14行+2列 level=1 ----------

t("S.resample W-MON 十一点三周", lambda: srep_r(srwmon11_u().resample("W-MON").mean()), lambda: srep_r(srwmon11_p().resample("W-MON").mean()))
t("D.stack 14行+2列 level=1", lambda: drep_n(dst1421_u().stack(level=1)), lambda: drep_n(dst1421_p().stack(level=1)))

# ---------- SGB.agg 13 lambda / S.str.strip 中文+emoji+符号+数字+标点 ----------

t("SGB.agg 13 lambda", lambda: drep_n(sgag13l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod(), lambda x: x.count(), lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean()])), lambda: drep_n(sgag13l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod(), lambda x: x.count(), lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean()])))
t("S.str.strip 中文+emoji+符号+数字+标点", lambda: srep(ssshcp_u().str.strip("!@#0123456789.,")), lambda: srep(ssshcp_p().str.strip("!@#0123456789.,")))

# ---------- D.cov n=13 无缺失 ddof=12 / S.str.title 法文 ----------

t("D.cov n=13 无缺失 ddof=12", lambda: drep_n(dcn13d12_u().cov(ddof=12)), lambda: drep_n(dcn13d12_p().cov(ddof=12)))
t("S.str.title 法文", lambda: srep(sstfr_u().str.title()), lambda: srep(sstfr_p().str.title()))

# ---------- D.unstack 13行+3列 level=2 / S.resample W 十二点三周 ----------

t("D.unstack 13行+3列 level=2", lambda: drep_n(duns133l2_u().unstack(level=2)), lambda: drep_n(duns133l2_p().unstack(level=2)))
t("S.resample W 十二点三周", lambda: srep_r(srw12wk_u().resample("W").mean()), lambda: srep_r(srw12wk_p().resample("W").mean()))

# ---------- D.cov n=14 含缺失 ddof=1 / S.cov 全有效列 ddof=10 ----------

t("D.cov n=14 含缺失 ddof=1", lambda: drep_n(dcmixn14d1_u().cov(ddof=1)), lambda: drep_n(dcmixn14d1_p().cov(ddof=1)))
t("S.cov 全有效列 ddof=10", lambda: round(norm(scovall10_u()[0].cov(scovall10_u()[1], ddof=10)), 10), lambda: round(norm(scovall10_p()[0].cov(scovall10_p()[1], ddof=10)), 10))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
