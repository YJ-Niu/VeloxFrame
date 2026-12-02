"""第一百零二轮行为对照探针：D.cov 6 列混合缺失 has_missing_global（101
轮后 6 列、风险项）/ S.cov n=4 ddof=4 含 None（101 轮后 n-ddof=0 num≠0、风险项）/
D.corr 5 列含 3 全缺失 kendall（101 轮后 5 列、风险项）/ DGB.transform list
含 str+callable+str 混合（101 轮后混合、风险项）/ D.stack MI 列 6 级 level=3
（101 轮后 6 级、风险项）/ S.str.wrap width=3（101 轮后 width=3、风险项）/
D.pivot_table margins aggfunc=list values=list（101 轮后 values=list、风险项）/
D.cov n=4 含缺失 ddof=2 混合（101 轮后确认、风险项）/ S.resample 'W-MON'
五点三周（101 轮后深度、风险项）/ D.stack MI 行 6 级+MI 列 2 级 level=1（102
轮后 6 级行、风险项）/ SGB.agg 5 lambda（102 轮后 5 lambda、风险项）/
S.str.strip 混合字符集含数字（102 轮后混合、风险项）/ D.cov n=5 无缺失
ddof=4（102 轮后确认、风险项）/ S.str.title 混合数字+下划线（102 轮后下划线、
风险项）/ D.unstack MI 行 5 级+MI 列 3 级 level=2（102 轮后 5 级行、风险项）/
S.resample 'W' 八点三周（102 轮后八点、风险项）/ D.cov n=6 含缺失 ddof=1（102
轮后 n=6、风险项）/ S.cov 全有效列 ddof=2（102 轮后确认、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round102.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.cov 6 列混合缺失 has_missing_global 全体 ddof=1；
S.cov n=4 ddof=4（n-ddof=0）num≠0 → inf；D.cov n=5 无缺失 ddof=4 →
[[10.0, 20.0], [20.0, 40.0]]。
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

def dc6mix_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0],
        }
    )


def dc6mix_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0],
        }
    )


def scov44_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, None]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, None]),
    )


def scov44_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, None]),
        pd.Series([2.0, 4.0, 6.0, 8.0, None]),
    )


def dckend53_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
            "e": [3.0, 6.0, 9.0],
        }
    )


def dckend53_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
            "e": [3.0, 6.0, 9.0],
        }
    )


def dgbtscs_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgbtscs_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dst63_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s"),
                ("c", "v", "p", "q", "r", "s"),
            ]
        ),
    )


def dst63_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [
                ("c", "u", "p", "q", "r", "s"),
                ("c", "v", "p", "q", "r", "s"),
            ]
        ),
    )


def sswr3_u():
    return rpd.Series(["hello world", "a b c d"])


def sswr3_p():
    return pd.Series(["hello world", "a b c d"])


def dpivvv_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
        }
    )


def dpivvv_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
        }
    )


def dcmixn4d2_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0], "b": [2.0, 4.0, None, 8.0]}
    )


def dcmixn4d2_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0], "b": [2.0, 4.0, None, 8.0]}
    )


def srwmon5_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03",
                "2024-01-05", "2024-01-08", "2024-01-10",
            ]
        ),
    )


def srwmon5_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03",
                "2024-01-05", "2024-01-08", "2024-01-10",
            ]
        ),
    )


def dst621_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p"),
                ("b", "y", "2", "j", "n", "q"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst621_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m", "p"),
                ("b", "y", "2", "j", "n", "q"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgag5l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgag5l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ssshmix_u():
    return rpd.Series(["  a123!  ", "b456  "])


def ssshmix_p():
    return pd.Series(["  a123!  ", "b456  "])


def dcn5d4_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0], "b": [2.0, 4.0, 6.0, 8.0, 10.0]}
    )


def dcn5d4_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0, 5.0], "b": [2.0, 4.0, 6.0, 8.0, 10.0]}
    )


def sstun_u():
    return rpd.Series(["hello_123", "aBc_456"])


def sstun_p():
    return pd.Series(["hello_123", "aBc_456"])


def duns53l2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m"),
                ("b", "y", "2", "j", "n"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def duns53l2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [
                ("a", "x", "1", "i", "m"),
                ("b", "y", "2", "j", "n"),
            ]
        ),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def srw8wk_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-14", "2024-01-15",
            ]
        ),
    )


def srw8wk_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-03", "2024-01-05",
                "2024-01-08", "2024-01-10", "2024-01-12",
                "2024-01-14", "2024-01-15",
            ]
        ),
    )


def dcmixn6d1_u():
    return rpd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0],
        }
    )


def dcmixn6d1_p():
    return pd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0],
        }
    )


def scovall2_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0]),
    )


def scovall2_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0]),
    )


def _lam_mid(df):
    return df.mean()


# ---------- D.cov 6列混合 / S.cov n=4 ddof=4 ----------

t("D.cov 6列混合 ddof=0", lambda: drep_n(dc6mix_u().cov(ddof=0)), lambda: drep_n(dc6mix_p().cov(ddof=0)))
t("S.cov n=4 ddof=4", lambda: norm(scov44_u()[0].cov(scov44_u()[1], ddof=4)), lambda: norm(scov44_p()[0].cov(scov44_p()[1], ddof=4)))

# ---------- D.corr 5列3全缺失 / DGB.transform list str+callable+str ----------

t("D.corr 5列3全缺失 kendall", lambda: drep_n(dckend53_u().corr(method="kendall")), lambda: drep_n(dckend53_p().corr(method="kendall")))
t("DGB.transform list str+callable+str", lambda: drep_n(dgbtscs_u().groupby("g").transform(["sum", _lam_mid, "mean"])), lambda: drep_n(dgbtscs_p().groupby("g").transform(["sum", _lam_mid, "mean"])))

# ---------- D.stack MI列6级 level=3 / S.str.wrap width=3 ----------

t("D.stack MI列6级 level=3", lambda: drep_n(dst63_u().stack(level=3)), lambda: drep_n(dst63_p().stack(level=3)))
t("S.str.wrap width=3", lambda: srep(sswr3_u().str.wrap(3)), lambda: srep(sswr3_p().str.wrap(3)))

# ---------- D.pivot_table margins values=list / D.cov n=4含缺失 ddof=2 ----------

t("D.pivot_table margins values=list", lambda: drep_n(dpivvv_u().pivot_table(values=["v1", "v2"], index="A", columns="B", aggfunc="sum", margins=True)), lambda: drep_n(dpivvv_p().pivot_table(values=["v1", "v2"], index="A", columns="B", aggfunc="sum", margins=True)))
t("D.cov n=4含缺失 ddof=2", lambda: drep_n(dcmixn4d2_u().cov(ddof=2)), lambda: drep_n(dcmixn4d2_p().cov(ddof=2)))

# ---------- S.resample W-MON 五点三周 / D.stack 6行+2列 level=1 ----------

t("S.resample W-MON 五点三周", lambda: srep_r(srwmon5_u().resample("W-MON").mean()), lambda: srep_r(srwmon5_p().resample("W-MON").mean()))
t("D.stack 6行+2列 level=1", lambda: drep_n(dst621_u().stack(level=1)), lambda: drep_n(dst621_p().stack(level=1)))

# ---------- SGB.agg 5 lambda / S.str.strip 混合字符集 ----------

t("SGB.agg 5 lambda", lambda: drep_n(sgag5l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std()])), lambda: drep_n(sgag5l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std()])))
t("S.str.strip 混合字符集", lambda: srep(ssshmix_u().str.strip("0123456789!")), lambda: srep(ssshmix_p().str.strip("0123456789!")))

# ---------- D.cov n=5 无缺失 ddof=4 / S.str.title 混合数字+下划线 ----------

t("D.cov n=5 无缺失 ddof=4", lambda: drep_n(dcn5d4_u().cov(ddof=4)), lambda: drep_n(dcn5d4_p().cov(ddof=4)))
t("S.str.title 数字+下划线", lambda: srep(sstun_u().str.title()), lambda: srep(sstun_p().str.title()))

# ---------- D.unstack 5行+3列 level=2 / S.resample W 八点三周 ----------

t("D.unstack 5行+3列 level=2", lambda: drep_n(duns53l2_u().unstack(level=2)), lambda: drep_n(duns53l2_p().unstack(level=2)))
t("S.resample W 八点三周", lambda: srep_r(srw8wk_u().resample("W").mean()), lambda: srep_r(srw8wk_p().resample("W").mean()))

# ---------- D.cov n=6 含缺失 ddof=1 / S.cov 全有效列 ddof=2 ----------

t("D.cov n=6 含缺失 ddof=1", lambda: drep_n(dcmixn6d1_u().cov(ddof=1)), lambda: drep_n(dcmixn6d1_p().cov(ddof=1)))
t("S.cov 全有效列 ddof=2", lambda: round(norm(scovall2_u()[0].cov(scovall2_u()[1], ddof=2)), 10), lambda: round(norm(scovall2_p()[0].cov(scovall2_p()[1], ddof=2)), 10))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
