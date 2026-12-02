"""第一百零五轮行为对照探针：D.cov 9 列混合缺失 has_missing_global（104
轮后 9 列、风险项）/ S.cov n=7 ddof=7 含 None（104 轮后 n-ddof=0 num≠0、风险项）/
D.corr 8 列含 6 全缺失 kendall（104 轮后 8 列、风险项）/ DGB.transform list
含 2 str+2 callable 混合（104 轮后深度混合、风险项）/ D.stack MI 列 9 级
level=4（104 轮后 9 级、风险项）/ S.str.wrap width=6（104 轮后 width=6、风险项）/
D.pivot_table margins aggfunc=str values=list 3 values（105 轮后组合、风险项）/
D.cov n=7 含缺失 ddof=2 混合（104 轮后确认、风险项）/ S.resample 'W-MON'
八点三周（104 轮后深度、风险项）/ D.stack MI 行 9 级+MI 列 2 级 level=1（105
轮后 9 级行、风险项）/ SGB.agg 8 lambda（105 轮后 8 lambda、风险项）/
S.str.strip Unicode 混合中文+特殊字符（105 轮后深度、风险项）/ D.cov n=8
无缺失 ddof=7（105 轮后确认、风险项）/ S.str.title 混合 Unicode 多语言（105
轮后多语言、风险项）/ D.unstack MI 行 8 级+MI 列 3 级 level=2（105 轮后 8 级行、
风险项）/ S.resample 'W' 十一点三周（105 轮后十一点、风险项）/ D.cov n=9 含缺失
ddof=1（105 轮后 n=9、风险项）/ S.cov 全有效列 ddof=5（105 轮后确认、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round105.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.cov 9 列混合缺失 has_missing_global 全体 ddof=1；
S.cov n=7 ddof=7（n-ddof=0）num≠0 → inf；D.cov n=8 无缺失 ddof=7 →
[[42.0, 84.0], [84.0, 168.0]]。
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

def dc9mix_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0, 9.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0, 8.0, 9.0],
            "h": [1.0, None, 3.0, None, 5.0, 6.0, None, 8.0, 9.0],
            "i": [None, None, None, 4.0, 5.0, 6.0, 7.0, None, 9.0],
        }
    )


def dc9mix_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0, 9.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0],
            "g": [None, None, 3.0, 4.0, 5.0, None, 7.0, 8.0, 9.0],
            "h": [1.0, None, 3.0, None, 5.0, 6.0, None, 8.0, 9.0],
            "i": [None, None, None, 4.0, 5.0, 6.0, 7.0, None, 9.0],
        }
    )


def scov77_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, None]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, None]),
    )


def scov77_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, None]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, None]),
    )


def dckend86_u():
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
        }
    )


def dckend86_p():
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
        }
    )


def dgbtscs3_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgbtscs3_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def _lam1_s3c(df):
    return df.sum()


def _lam2_s3c(df):
    return df.max()


def dst94_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t", "u2", "v2"),
                ("c", "v", "p", "q", "r", "s", "t", "u2", "v2"),
            ]
        ),
    )


def dst94_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s", "t", "u2", "v2"),
                ("c", "v", "p", "q", "r", "s", "t", "u2", "v2"),
            ]
        ),
    )


def sswr6_u():
    return rpd.Series(["hello world", "a b c d e f g"])


def sswr6_p():
    return pd.Series(["hello world", "a b c d e f g"])


def dpivvv3_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
            "v3": [9.0, 10.0, 11.0, 12.0],
        }
    )


def dpivvv3_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
            "v3": [9.0, 10.0, 11.0, 12.0],
        }
    )


def dcmixn7d2_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0],
         "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0]}
    )


def dcmixn7d2_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0],
         "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0]}
    )


def srwmon8_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-15", "2024-01-17",
            ]
        ),
    )


def srwmon8_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-15", "2024-01-17",
            ]
        ),
    )


def dst921_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst921_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r", "s"),
                ("b", "y", "2", "j", "n", "s", "t", "u", "v"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgag8l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgag8l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ssshun3_u():
    return rpd.Series(["  你好!世界  ", "中@文456  "])


def ssshun3_p():
    return pd.Series(["  你好!世界  ", "中@文456  "])


def dcn8d7_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0],
         "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0]}
    )


def dcn8d7_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0],
         "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0]}
    )


def sstmul_u():
    return rpd.Series(["héllo wörld", "café au lait"])


def sstmul_p():
    return pd.Series(["héllo wörld", "café au lait"])


def duns83l2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r"),
                ("b", "y", "2", "j", "n", "s", "t", "u"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def duns83l2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p", "q", "r"),
                ("b", "y", "2", "j", "n", "s", "t", "u"),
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


def dcmixn9d1_u():
    return rpd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0],
        }
    )


def dcmixn9d1_p():
    return pd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0],
        }
    )


def scovall5_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0]),
    )


def scovall5_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0]),
    )


# ---------- D.cov 9列混合 / S.cov n=7 ddof=7 ----------

t("D.cov 9列混合 ddof=0", lambda: drep_n(dc9mix_u().cov(ddof=0)), lambda: drep_n(dc9mix_p().cov(ddof=0)))
t("S.cov n=7 ddof=7", lambda: norm(scov77_u()[0].cov(scov77_u()[1], ddof=7)), lambda: norm(scov77_p()[0].cov(scov77_p()[1], ddof=7)))

# ---------- D.corr 8列6全缺失 / DGB.transform list 2str+2callable ----------

t("D.corr 8列6全缺失 kendall", lambda: drep_n(dckend86_u().corr(method="kendall")), lambda: drep_n(dckend86_p().corr(method="kendall")))
t("DGB.transform 2str+2callable", lambda: drep_n(dgbtscs3_u().groupby("g").transform(["sum", _lam1_s3c, _lam2_s3c, "mean"])), lambda: drep_n(dgbtscs3_p().groupby("g").transform(["sum", _lam1_s3c, _lam2_s3c, "mean"])))

# ---------- D.stack MI列9级 level=4 / S.str.wrap width=6 ----------

t("D.stack MI列9级 level=4", lambda: drep_n(dst94_u().stack(level=4)), lambda: drep_n(dst94_p().stack(level=4)))
t("S.str.wrap width=6", lambda: srep(sswr6_u().str.wrap(6)), lambda: srep(sswr6_p().str.wrap(6)))

# ---------- D.pivot_table margins str 3values / D.cov n=7含缺失 ddof=2 ----------

t("D.pivot_table margins str 3values", lambda: drep_n(dpivvv3_u().pivot_table(values=["v1", "v2", "v3"], index="A", columns="B", aggfunc="sum", margins=True)), lambda: drep_n(dpivvv3_p().pivot_table(values=["v1", "v2", "v3"], index="A", columns="B", aggfunc="sum", margins=True)))
t("D.cov n=7含缺失 ddof=2", lambda: drep_n(dcmixn7d2_u().cov(ddof=2)), lambda: drep_n(dcmixn7d2_p().cov(ddof=2)))

# ---------- S.resample W-MON 八点三周 / D.stack 9行+2列 level=1 ----------

t("S.resample W-MON 八点三周", lambda: srep_r(srwmon8_u().resample("W-MON").mean()), lambda: srep_r(srwmon8_p().resample("W-MON").mean()))
t("D.stack 9行+2列 level=1", lambda: drep_n(dst921_u().stack(level=1)), lambda: drep_n(dst921_p().stack(level=1)))

# ---------- SGB.agg 8 lambda / S.str.strip Unicode 中文+特殊 ----------

t("SGB.agg 8 lambda", lambda: drep_n(sgag8l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod()])), lambda: drep_n(sgag8l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod()])))
t("S.str.strip 中文+特殊", lambda: srep(ssshun3_u().str.strip("!@0123456789 ")), lambda: srep(ssshun3_p().str.strip("!@0123456789 ")))

# ---------- D.cov n=8 无缺失 ddof=7 / S.str.title 多语言 ----------

t("D.cov n=8 无缺失 ddof=7", lambda: drep_n(dcn8d7_u().cov(ddof=7)), lambda: drep_n(dcn8d7_p().cov(ddof=7)))
t("S.str.title 多语言", lambda: srep(sstmul_u().str.title()), lambda: srep(sstmul_p().str.title()))

# ---------- D.unstack 8行+3列 level=2 / S.resample W 十一点三周 ----------

t("D.unstack 8行+3列 level=2", lambda: drep_n(duns83l2_u().unstack(level=2)), lambda: drep_n(duns83l2_p().unstack(level=2)))
t("S.resample W 十一点三周", lambda: srep_r(srw11wk_u().resample("W").mean()), lambda: srep_r(srw11wk_p().resample("W").mean()))

# ---------- D.cov n=9 含缺失 ddof=1 / S.cov 全有效列 ddof=5 ----------

t("D.cov n=9 含缺失 ddof=1", lambda: drep_n(dcmixn9d1_u().cov(ddof=1)), lambda: drep_n(dcmixn9d1_p().cov(ddof=1)))
t("S.cov 全有效列 ddof=5", lambda: round(norm(scovall5_u()[0].cov(scovall5_u()[1], ddof=5)), 10), lambda: round(norm(scovall5_p()[0].cov(scovall5_p()[1], ddof=5)), 10))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
