"""第八十九轮行为对照探针：D.cov 单列 / S.str.split 正则 pat（风险项、
re.split 修复）/ D.nlargest keep='last' 多列 / SGB.transform 返回标量+组键
乱序组合 / D.stack 1 级 tuple 列 MI 行乱序 / S.resample 'W' 单点 /
D.unstack level 显式 0+MI 列（风险项）/ D.bfill axis=1 limit_area inside
深度（84 轮修复验证）/ SGB.agg list 命名函数+lambda 混合列名 /
S.str.split expand 混合 None 与空串 / D.cov 字符串列首值非首列 /
S.resample 'W' 空 Series / D.stack MI 行 3 级+1 级 tuple 列 fs=False（风险
项）/ SGB.sem ddof=2 边界（n=2）/ D.nlargest 多列 tie 全部并列（风险项）/
S.str.split 全单字符 / D.unstack MI 行+单层列乱序组合 / S.resample '2W'
origin（风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round89.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: str.split 支持正则 pat（'a1b2c' 按正则 \\d →
['a','b','c']——我方 Python 原生 literal 不匹配，需统一 re.split）；
cov 单列 = 1x1；
stack 1 级 tuple MI 行乱序 = 行原序 4 级展平；resample('W') 空 Series = 空。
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

def dcv1_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0]})


def dcv1_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]})


def sspre_u():
    return rpd.Series(["a1b2c"])


def sspre_p():
    return pd.Series(["a1b2c"])


def dnkl_u():
    return rpd.DataFrame({"a": [3.0, 3.0, 2.0], "b": [1.0, 2.0, 1.0]})


def dnkl_p():
    return pd.DataFrame({"a": [3.0, 3.0, 2.0], "b": [1.0, 2.0, 1.0]})


def gtrsc_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrsc_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dst1so_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst1so_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def srw1_u():
    return rpd.Series([1.0], index=pd.DatetimeIndex(["2024-01-02"]))


def srw1_p():
    return pd.Series([1.0], index=pd.DatetimeIndex(["2024-01-02"]))


def duns02_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def duns02_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dbfins1_u():
    return rpd.DataFrame([[None, 5.0, None], [1.0, None, None]])


def dbfins1_p():
    return pd.DataFrame([[None, 5.0, None], [1.0, None, None]])


def gagnm_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gagnm_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sspmix_u():
    return rpd.Series([None, ""], dtype="object")


def sspmix_p():
    return pd.Series([None, ""], dtype="object")


def dcvnf_u():
    return rpd.DataFrame({"a": ["x", "y"], "b": [1.0, 2.0]})


def dcvnf_p():
    return pd.DataFrame({"a": ["x", "y"], "b": [1.0, 2.0]})


def srwe_u():
    return rpd.Series([], dtype="float64", index=pd.DatetimeIndex([]))


def srwe_p():
    return pd.Series([], dtype="float64", index=pd.DatetimeIndex([]))


def dst31f_u():
    return rpd.DataFrame(
        [[1.0, None], [None, 2.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("b", "y", "2")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst31f_p():
    return pd.DataFrame(
        [[1.0, None], [None, 2.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("b", "y", "2")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def gsemd2_u():
    return rpd.Series([1.0, 2.0])


def gsemd2_p():
    return pd.Series([1.0, 2.0])


def dntie_u():
    return rpd.DataFrame({"a": [2.0, 2.0, 2.0], "b": [1.0, 1.0, 1.0]})


def dntie_p():
    return pd.DataFrame({"a": [2.0, 2.0, 2.0], "b": [1.0, 1.0, 1.0]})


def sspch_u():
    return rpd.Series(["ab", "cd"])


def sspch_p():
    return pd.Series(["ab", "cd"])


def dunsso_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=["x", "y"],
    )


def dunsso_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=["x", "y"],
    )


def sr2wo_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-02", "2024-01-09", "2024-01-16"]),
    )


def sr2wo_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-02", "2024-01-09", "2024-01-16"]),
    )


def _ffn(x):
    return x.sum()


# ---------- D.cov 单列 / S.str.split 正则 pat ----------

t("D.cov 单列", lambda: drep_n(dcv1_u().cov()), lambda: drep_n(dcv1_p().cov()))
t("S.str.split 正则 pat", lambda: drep_n(sspre_u().str.split(r"\d", expand=True)), lambda: drep_n(sspre_p().str.split(r"\d", expand=True)))

# ---------- D.nlargest keep=last 多列 / SGB.transform 标量+乱序 ----------

t("D.nlargest keep=last 多列", lambda: drep_n(dnkl_u().nlargest(1, ["a", "b"], keep="last")), lambda: drep_n(dnkl_p().nlargest(1, ["a", "b"], keep="last")))
t("SGB.transform 标量+乱序", lambda: srep(gtrsc_u().groupby([1, 0, 1, 0]).transform(lambda g: g.sum() * 0)), lambda: srep(gtrsc_p().groupby([1, 0, 1, 0]).transform(lambda g: g.sum() * 0)))

# ---------- D.stack 1 级 tuple MI 行乱序 / S.resample 'W' 单点 ----------

t("D.stack 1级tuple MI行乱序", lambda: srep(dst1so_u().stack()), lambda: srep(dst1so_p().stack()))
t("S.resample W 单点", lambda: srep_r(srw1_u().resample("W").mean()), lambda: srep_r(srw1_p().resample("W").mean()))

# ---------- D.unstack level 0+MI 列 / D.bfill axis=1 inside 深度 ----------

t("D.unstack level0+MI列", lambda: drep_n(duns02_u().unstack(level=0)), lambda: drep_n(duns02_p().unstack(level=0)))
t("D.bfill axis1 inside 深度", lambda: drep_n(dbfins1_u().bfill(axis=1, limit=1, limit_area="inside")), lambda: drep_n(dbfins1_p().bfill(axis=1, limit=1, limit_area="inside")))

# ---------- SGB.agg 命名函数+lambda / S.str.split 混合 None 空串 ----------

t("SGB.agg 命名函数+lambda", lambda: drep_n(gagnm_u().groupby([0, 0, 1, 1]).agg([_ffn, lambda x: x.max()])), lambda: drep_n(gagnm_p().groupby([0, 0, 1, 1]).agg([_ffn, lambda x: x.max()])))
t("S.str.split 混合 None 空串", lambda: drep_n(sspmix_u().str.split(" ", n=1, expand=True)), lambda: drep_n(sspmix_p().str.split(" ", n=1, expand=True)))

# ---------- D.cov 字符串首值非首列 / S.resample 'W' 空 ----------

t("D.cov 字符串首值非首列", lambda: dcvnf_u().cov(), lambda: dcvnf_p().cov())
t("S.resample W 空 Series", lambda: srep_r(srwe_u().resample("W").mean()), lambda: srep_r(srwe_p().resample("W").mean()))

# ---------- D.stack MI 行 3 级+1 级列 fs=F / SGB.sem ddof=2 ----------

t("D.stack MI行3级 NA保留", lambda: srep(dst31f_u().stack()), lambda: srep(dst31f_p().stack()))
t("SGB.sem ddof=2", lambda: srep_r(gsemd2_u().groupby([0, 0]).sem(ddof=2)), lambda: srep_r(gsemd2_p().groupby([0, 0]).sem(ddof=2)))

# ---------- D.nlargest 全 tie / S.str.split 全单字符 ----------

t("D.nlargest 全 tie", lambda: drep_n(dntie_u().nlargest(2, ["a", "b"])), lambda: drep_n(dntie_p().nlargest(2, ["a", "b"])))
t("S.str.split 全单字符", lambda: drep_n(sspch_u().str.split(" ", expand=True)), lambda: drep_n(sspch_p().str.split(" ", expand=True)))

# ---------- D.unstack MI 行+单层列乱序 / S.resample '2W' origin ----------

t("D.unstack MI行+单层列乱序", lambda: drep_n(dunsso_u().unstack()), lambda: drep_n(dunsso_p().unstack()))
t("S.resample 2W origin", lambda: srep_r(sr2wo_u().resample("2W", origin="start").mean()), lambda: srep_r(sr2wo_p().resample("2W", origin="start").mean()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
