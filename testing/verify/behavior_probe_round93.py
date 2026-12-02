"""第九十三轮行为对照探针：D.corr n=0 min_periods=0 边界（92 轮顺延，
风险项）/ D.corr 字符串列（风险项）/ S.str.split 正则 pat 无效（风险项）/
D.nlargest 多列 NA keep='all' 全 NA（风险项）/ SGB.transform 返回 tuple
len==组大小（88 轮 list 后 tuple）/ S.resample 'W' 三点同周（风险项）/
D.unstack MI 行 2 级+MI 列 level 1 乱序（91 轮 level 0 后 level 1）/
D.bfill axis=1 limit=1 长缺口（84 轮 area 后 limit 深度）/ SGB.agg list
命名函数重复名（风险项）/ S.str.split 正则 pat 字符类+量词组合（风险项）/
D.cov ddof=0 + n=1（92 轮三分支后验证）/ S.resample 'W' 两点跨周（风险项）/
D.stack 1 级 tuple 列+MI 行 2 级乱序 NA（91 轮组合深度）/ SGB.sem
ddof=2 + n=2 组（91 轮后深度）/ D.nlargest 多列 NA+tie 混合 keep='last'
（92 轮 keep=first 后 last）/ S.str.split 正则 pat 多组（风险项）/
D.unstack MI 行 3 级+单层列 level 2（风险项）/ S.resample '3W'（风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round93.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: corr(min_periods=0) n=0 → nan（与 cov 的 -0.0 不同）；
corr 字符串列 → ValueError "could not convert string to float: 'x'"；
agg list 命名函数重复名 = ['f1','f2','f1']（不查重）；resample('3W') 右闭
= 首桶 1 周 (01-07) + 后续 3 周 (01-28)（≠ 21 天窗口）。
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

def dcrmn_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None], "c": [1.0, 2.0, 3.0]})


def dcrmn_p():
    return pd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None], "c": [1.0, 2.0, 3.0]})


def dcrst_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "s": ["x", "y"]})


def dcrst_p():
    return pd.DataFrame({"a": [1.0, 2.0], "s": ["x", "y"]})


def sspev_u():
    return rpd.Series(["abc"])


def sspev_p():
    return pd.Series(["abc"])


def dnnaa_u():
    return rpd.DataFrame({"a": [None, None], "b": [1.0, 1.0]})


def dnnaa_p():
    return pd.DataFrame({"a": [None, None], "b": [1.0, 1.0]})


def gtrtu_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrtu_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def srw3p_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-03", "2024-01-05"]),
    )


def srw3p_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-03", "2024-01-05"]),
    )


def duns1so_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("c", "v"), ("c", "u")]),
    )


def duns1so_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("c", "v"), ("c", "u")]),
    )


def dbflg_u():
    return rpd.DataFrame([[None, None, None, 5.0], [1.0, None, None, None]])


def dbflg_p():
    return pd.DataFrame([[None, None, None, 5.0], [1.0, None, None, None]])


def gagrep_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gagrep_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sspqc_u():
    return rpd.Series(["a1b22c"])


def sspqc_p():
    return pd.Series(["a1b22c"])


def dcvdd0_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None]})


def dcvdd0_p():
    return pd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None]})


def srw2p_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-04", "2024-01-08"])
    )


def srw2p_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-04", "2024-01-08"])
    )


def dst1so2_u():
    return rpd.DataFrame(
        [[1.0, None], [None, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst1so2_p():
    return pd.DataFrame(
        [[1.0, None], [None, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def gsemd2b_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gsemd2b_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dnmtl_u():
    return rpd.DataFrame({"a": [2.0, None, 2.0, 1.0], "b": [1.0, 1.0, 2.0, 1.0]})


def dnmtl_p():
    return pd.DataFrame({"a": [2.0, None, 2.0, 1.0], "b": [1.0, 1.0, 2.0, 1.0]})


def sspmg_u():
    return rpd.Series(["a1b2"])


def sspmg_p():
    return pd.Series(["a1b2"])


def duns30_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("a", "y", "2"), ("b", "x", "1")]),
        columns=["c1", "c2"],
    )


def duns30_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("a", "y", "2"), ("b", "x", "1")]),
        columns=["c1", "c2"],
    )


def srw3w_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-08", "2024-01-15", "2024-01-22"]),
    )


def srw3w_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-08", "2024-01-15", "2024-01-22"]),
    )


def _f1(x):
    return x.sum()


def _f2(x):
    return x.count()


# ---------- D.corr n=0 mp=0 / D.corr 字符串列 ----------

t("D.corr n=0 mp=0", lambda: drep_n(dcrmn_u().corr(min_periods=0)), lambda: drep_n(dcrmn_p().corr(min_periods=0)))
t("D.corr 字符串列", lambda: dcrst_u().corr(), lambda: dcrst_p().corr())

# ---------- S.str.split 正则 pat 无效 / D.nlargest 多列 NA 全 NA ----------

t("S.str.split 正则 pat 无效", lambda: sspev_u().str.split("["), lambda: sspev_p().str.split("["))
t("D.nlargest 多列NA全NA keep=all", lambda: drep_n(dnnaa_u().nlargest(1, ["a", "b"], keep="all")), lambda: drep_n(dnnaa_p().nlargest(1, ["a", "b"], keep="all")))

# ---------- SGB.transform tuple / S.resample 'W' 三点同周 ----------

t("SGB.transform tuple", lambda: srep(gtrtu_u().groupby([1, 0, 1, 0]).transform(lambda g: (1.0, 2.0))), lambda: srep(gtrtu_p().groupby([1, 0, 1, 0]).transform(lambda g: (1.0, 2.0))))
t("S.resample W 三点同周", lambda: srep_r(srw3p_u().resample("W").mean()), lambda: srep_r(srw3p_p().resample("W").mean()))

# ---------- D.unstack 2 级 level1 乱序 / D.bfill axis=1 长缺口 ----------

t("D.unstack 2级 level1 乱序", lambda: drep_n(duns1so_u().unstack(level=1)), lambda: drep_n(duns1so_p().unstack(level=1)))
t("D.bfill axis1 长缺口", lambda: drep_n(dbflg_u().bfill(axis=1, limit=1)), lambda: drep_n(dbflg_p().bfill(axis=1, limit=1)))

# ---------- SGB.agg 重复命名函数 / S.str.split 字符类+量词 ----------

t("SGB.agg 字符串名+lambda", lambda: drep_n(gagrep_u().groupby([0, 0, 1, 1]).agg(["sum", lambda x: x.max()])), lambda: drep_n(gagrep_p().groupby([0, 0, 1, 1]).agg(["sum", lambda x: x.max()])))
t("S.str.split 字符类+量词", lambda: drep_n(sspqc_u().str.split(r"[0-9]+", expand=True)), lambda: drep_n(sspqc_p().str.split(r"[0-9]+", expand=True)))

# ---------- D.cov ddof=0 n=1 / S.resample 'W' 两点跨周 ----------

t("D.cov ddof=0 n=1", lambda: drep_n(dcvdd0_u().cov(ddof=0)), lambda: drep_n(dcvdd0_p().cov(ddof=0)))
t("S.resample W 两点跨周", lambda: srep_r(srw2p_u().resample("W").mean()), lambda: srep_r(srw2p_p().resample("W").mean()))

# ---------- D.stack 1 级 tuple MI 乱序 NA / SGB.sem ddof=2 n=2 ----------

t("D.stack 1级tuple MI乱序NA", lambda: srep(dst1so2_u().stack()), lambda: srep(dst1so2_p().stack()))
t("SGB.sem ddof=2 n=2", lambda: srep_r(gsemd2b_u().groupby([0, 0, 1, 1]).sem(ddof=2)), lambda: srep_r(gsemd2b_p().groupby([0, 0, 1, 1]).sem(ddof=2)))

# ---------- D.nlargest NA+tie keep=last / S.str.split 正则多组 ----------

t("D.nlargest NA+tie keep=last", lambda: drep_n(dnmtl_u().nlargest(2, ["a", "b"], keep="last")), lambda: drep_n(dnmtl_p().nlargest(2, ["a", "b"], keep="last")))
t("S.str.split 正则多组", lambda: drep_n(sspmg_u().str.split(r"(\d)(\d)", expand=True)), lambda: drep_n(sspmg_p().str.split(r"(\d)(\d)", expand=True)))

# ---------- D.unstack 3 级+单层列 level2 / S.resample '3W' ----------

t("D.unstack 3级+单层列 level2", lambda: drep_n(duns30_u().unstack(level=2)), lambda: drep_n(duns30_p().unstack(level=2)))
t("S.resample 3W", lambda: srep_r(srw3w_u().resample("3W").mean()), lambda: srep_r(srw3w_p().resample("3W").mean()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
