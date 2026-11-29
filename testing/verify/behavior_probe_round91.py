"""第九十一轮行为对照探针：S.str.split 正则特殊字符 pat（风险项）/
D.cov min_periods>共同有效（风险项）/ D.nlargest 多列 NA+tie keep='all'
（风险项）/ SGB.transform 返回 list 混合组大小（风险项）/ D.stack MI 行 2
级+1 级 tuple 列 MI 行乱序 NA（风险项）/ S.resample 'W' 半周点（风险项）/
D.unstack MI 行 3 级+MI 列 level 中间层（风险项）/ D.bfill axis=1
limit_area inside 中间多缺口（风险项）/ SGB.agg list 命名函数 3 个混合
（风险项）/ S.str.split 正则量词 pat（风险项）/ D.cov 字符串列+全 None
列+数值列 3 种（风险项）/ S.resample 'W' 周首点（风险项）/ D.stack MI
行+MI 列全 NA fs=True（风险项）/ SGB.sem ddof 显式 1+单元素组（风险项）/
D.nlargest 单列 NA keep='last'（风险项）/ S.str.split 正则字符类
pat（风险项）/ D.unstack MI 行 2 级+单层列 level 0（风险项）/ S.resample
'W' 三点跨两周（风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round91.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: str.split(r'\\.') 特殊字符 = re.split 行为；
cov(min_periods=3) 共同有效 2 → 全 NaN；transform 返回 list 混合组大小
（组 3 长度 2）→ ValueError；resample('W') 周首点 = 1 桶 01-07。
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

def sspspc_u():
    return rpd.Series(["a.b", "axb"])


def sspspc_p():
    return pd.Series(["a.b", "axb"])


def dcvmp_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, 4.0]})


def dcvmp_p():
    return pd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, 4.0]})


def dnna_u():
    return rpd.DataFrame({"a": [2.0, None, 2.0, 1.0], "b": [1.0, 1.0, 1.0, 1.0]})


def dnna_p():
    return pd.DataFrame({"a": [2.0, None, 2.0, 1.0], "b": [1.0, 1.0, 1.0, 1.0]})


def gtrmix_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0, 11.0])


def gtrmix_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0, 11.0])


def dst2so_u():
    return rpd.DataFrame(
        [[1.0, None], [None, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst2so_p():
    return pd.DataFrame(
        [[1.0, None], [None, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def srwmid_u():
    return rpd.Series([1.0], index=pd.DatetimeIndex(["2024-01-04"]))


def srwmid_p():
    return pd.Series([1.0], index=pd.DatetimeIndex(["2024-01-04"]))


def duns3m_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("a", "y", "1"), ("b", "x", "2")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def duns3m_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("a", "y", "1"), ("b", "x", "2")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dbfmul_u():
    return rpd.DataFrame([[None, None, 5.0, None], [1.0, None, None, 4.0]])


def dbfmul_p():
    return pd.DataFrame([[None, None, 5.0, None], [1.0, None, None, 4.0]])


def gaffn3_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gaffn3_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sspqw_u():
    return rpd.Series(["a11b222c"])


def sspqw_p():
    return pd.Series(["a11b222c"])


def dcv3t_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "s": ["x", "y"], "b": [None, None]})


def dcv3t_p():
    return pd.DataFrame({"a": [1.0, 2.0], "s": ["x", "y"], "b": [None, None]})


def srwst_u():
    return rpd.Series([1.0], index=pd.DatetimeIndex(["2024-01-01"]))


def srwst_p():
    return pd.Series([1.0], index=pd.DatetimeIndex(["2024-01-01"]))


def dstallna_u():
    return rpd.DataFrame(
        [[None, None], [None, None]],
        index=pd.MultiIndex.from_tuples([("p", "x"), ("q", "y")]),
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def dstallna_p():
    return pd.DataFrame(
        [[None, None], [None, None]],
        index=pd.MultiIndex.from_tuples([("p", "x"), ("q", "y")]),
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def gsems1_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gsems1_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dnsl_u():
    return rpd.DataFrame({"a": [None, 3.0, 3.0]})


def dnsl_p():
    return pd.DataFrame({"a": [None, 3.0, 3.0]})


def sspcls_u():
    return rpd.Series(["a1b2c3"])


def sspcls_p():
    return pd.Series(["a1b2c3"])


def duns20_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")]),
        columns=["c1", "c2"],
    )


def duns20_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")]),
        columns=["c1", "c2"],
    )


def srw3p_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-04", "2024-01-08"]),
    )


def srw3p_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-04", "2024-01-08"]),
    )


def _ffs(x):
    return x.sum()


def _ffm(x):
    return x.mean()


def _ffc(x):
    return x.count()


# ---------- S.str.split 正则特殊字符 / D.cov min_periods>共同 ----------

t("S.str.split 正则特殊字符", lambda: drep_n(sspspc_u().str.split(r"\.", expand=True)), lambda: drep_n(sspspc_p().str.split(r"\.", expand=True)))
t("D.cov min_periods>共同", lambda: drep_n(dcvmp_u().cov(min_periods=3)), lambda: drep_n(dcvmp_p().cov(min_periods=3)))

# ---------- D.nlargest 多列 NA+tie keep=all / SGB.transform 混合组大小 ----------

t("D.nlargest 多列 NA+tie keep=all", lambda: drep_n(dnna_u().nlargest(2, ["a", "b"], keep="all")), lambda: drep_n(dnna_p().nlargest(2, ["a", "b"], keep="all")))
t("SGB.transform 混合组大小", lambda: gtrmix_u().groupby([0, 0, 1, 1, 1]).transform(lambda g: [1.0, 2.0]), lambda: gtrmix_p().groupby([0, 0, 1, 1, 1]).transform(lambda g: [1.0, 2.0]))

# ---------- D.stack MI 行 2 级乱序 NA / S.resample 'W' 半周点 ----------

t("D.stack MI行2级乱序 NA", lambda: srep(dst2so_u().stack()), lambda: srep(dst2so_p().stack()))
t("S.resample W 半周点", lambda: srep_r(srwmid_u().resample("W").mean()), lambda: srep_r(srwmid_p().resample("W").mean()))

# ---------- D.unstack 3 级 level 中间层 / D.bfill axis=1 中间多缺口 ----------

t("D.unstack 3级 level 中间层", lambda: drep_n(duns3m_u().unstack(level=1)), lambda: drep_n(duns3m_p().unstack(level=1)))
t("D.bfill axis1 中间多缺口", lambda: drep_n(dbfmul_u().bfill(axis=1, limit=1, limit_area="inside")), lambda: drep_n(dbfmul_p().bfill(axis=1, limit=1, limit_area="inside")))

# ---------- SGB.agg 3 命名函数混合 / S.str.split 正则量词 ----------

t("SGB.agg 3命名函数混合", lambda: drep_n(gaffn3_u().groupby([0, 0, 1, 1]).agg([_ffs, _ffm, _ffc])), lambda: drep_n(gaffn3_p().groupby([0, 0, 1, 1]).agg([_ffs, _ffm, _ffc])))
t("S.str.split 正则量词", lambda: drep_n(sspqw_u().str.split(r"\d+", expand=True)), lambda: drep_n(sspqw_p().str.split(r"\d+", expand=True)))

# ---------- D.cov 3 种列 / S.resample 'W' 周首点 ----------

t("D.cov 3种列", lambda: dcv3t_u().cov(), lambda: dcv3t_p().cov())
t("S.resample W 周首点", lambda: srep_r(srwst_u().resample("W").mean()), lambda: srep_r(srwst_p().resample("W").mean()))

# ---------- D.stack MI 行+MI 列全 NA / SGB.sem 显式 1+单元素组 ----------

t("D.stack MI行+列全NA", lambda: drep_n(dstallna_u().stack()), lambda: drep_n(dstallna_p().stack()))
t("SGB.sem 显式1+单元素组", lambda: srep_r(gsems1_u().groupby([0, 0, 1, 1]).sem(ddof=1)), lambda: srep_r(gsems1_p().groupby([0, 0, 1, 1]).sem(ddof=1)))

# ---------- D.nlargest 单列 NA keep=last / S.str.split 正则字符类 ----------

t("D.nlargest 单列NA keep=last", lambda: drep_n(dnsl_u().nlargest(1, "a", keep="last")), lambda: drep_n(dnsl_p().nlargest(1, "a", keep="last")))
t("S.str.split 正则字符类", lambda: drep_n(sspcls_u().str.split(r"[0-9]", expand=True)), lambda: drep_n(sspcls_p().str.split(r"[0-9]", expand=True)))

# ---------- D.unstack 2 级 level 0 / S.resample 'W' 三点跨两周 ----------

t("D.unstack 2级 level0", lambda: drep_n(duns20_u().unstack(level=0)), lambda: drep_n(duns20_p().unstack(level=0)))
t("S.resample W 三点跨两周", lambda: srep_r(srw3p_u().resample("W").mean()), lambda: srep_r(srw3p_p().resample("W").mean()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
