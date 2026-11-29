"""第八十六轮行为对照探针：D.stack fs=False 部分 NA 行（85 轮顺延，修复验证）/
SGB.agg list str 2 函数（风险项）/ SGB.agg list 混合 str+callable（风险项）/
D.unstack level=0 显式 MI 索引（风险项）/ D.nlargest 单列 keep='last'
（Rust 路径验证）/ D.stack MI 列 fs=False 部分 NA 行（85 轮顺延）/
S.str.split expand 空分隔符（风险项）/ D.cov 空 DF 全 None 列边界 /
SGB.agg lambda 返回 list（风险项）/ D.nlargest n=0 / D.stack MI 行+MI 列
fs=True 全缺失 / S.str.split expand n=0 / D.cov min_periods=0 /
D.nlargest 全 NA 列 / D.stack 1 级 tuple 非重复（风险项）/ D.stack 1 级
tuple 重复（ValueError 锁）/ S.resample 'W' 周频（风险项）/
D.bfill limit+limit_area 组合。

用法: .venv/bin/python testing/verify/behavior_probe_round86.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: stack(future_stack=False) 部分 NA 按值丢（单层列）；
SGB.agg(['sum','min']) → DataFrame（cols = 函数名、index = 组键）；
1 级 tuple 列 stack → Series（idx (行, 标签)）；1 级 tuple 重复列 →
ValueError "Columns with duplicate values are not supported in stack"；
D.nlargest 单列 keep='last' → 取末；n=0 → 空；S.resample('W') → 周 label。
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

def dstpn_u():
    return rpd.DataFrame({"a": [None, 1.0, 2.0], "b": [3.0, None, 4.0]})


def dstpn_p():
    return pd.DataFrame({"a": [None, 1.0, 2.0], "b": [3.0, None, 4.0]})


def gagl_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gagl_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def gags_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gags_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def duns0_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")]),
        columns=["c1", "c2"],
    )


def duns0_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")]),
        columns=["c1", "c2"],
    )


def dnls_u():
    return rpd.DataFrame({"a": [3.0, 3.0, 2.0]})


def dnls_p():
    return pd.DataFrame({"a": [3.0, 3.0, 2.0]})


def dstpnmi_u():
    return rpd.DataFrame(
        [[1.0, None], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def dstpnmi_p():
    return pd.DataFrame(
        [[1.0, None], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def sspe_u():
    return rpd.Series(["a", "b"])


def sspe_p():
    return pd.Series(["a", "b"])


def dcvemp_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]})[0:0]


def dcvemp_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]})[0:0]


def gagg_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gagg_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dnln_u():
    return rpd.DataFrame({"a": [3.0, 3.0, 2.0]})


def dnln_p():
    return pd.DataFrame({"a": [3.0, 3.0, 2.0]})


def dstall_u():
    return rpd.DataFrame(
        [[None, None], [None, None]],
        index=pd.MultiIndex.from_tuples([("p", "x"), ("q", "y")]),
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def dstall_p():
    return pd.DataFrame(
        [[None, None], [None, None]],
        index=pd.MultiIndex.from_tuples([("p", "x"), ("q", "y")]),
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def sspn0_u():
    return rpd.Series(["a b c"])


def sspn0_p():
    return pd.Series(["a b c"])


def dcvmp_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [1.0, None, 3.0]})


def dcvmp_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [1.0, None, 3.0]})


def dnlna_u():
    return rpd.DataFrame({"a": [None, None, None]})


def dnlna_p():
    return pd.DataFrame({"a": [None, None, None]})


def dst1t_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst1t_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst1n_u():
    return rpd.DataFrame(
        [[1.0, None], [None, 2.0]],
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst1n_p():
    return pd.DataFrame(
        [[1.0, None], [None, 2.0]],
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def srw_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


def srw_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


def dbflc_u():
    return rpd.DataFrame({"a": [None, None, 5.0]})


def dbflc_p():
    return pd.DataFrame({"a": [None, None, 5.0]})


# ---------- D.stack fs=False 部分 NA / SGB.agg list str 2fn ----------

t("D.stack fs=False 部分NA", lambda: srep(dstpn_u().stack(future_stack=False)), lambda: srep(dstpn_p().stack(future_stack=False)))
t("SGB.agg list str 2fn", lambda: drep_n(gagl_u().groupby([0, 0, 1, 1]).agg(["sum", "min"])), lambda: drep_n(gagl_p().groupby([0, 0, 1, 1]).agg(["sum", "min"])))

# ---------- SGB.agg list 混合 / D.unstack level=0 ----------

t("SGB.agg list 混合", lambda: drep_n(gags_u().groupby([0, 0, 1, 1]).agg(["sum", lambda x: x.max()])), lambda: drep_n(gags_p().groupby([0, 0, 1, 1]).agg(["sum", lambda x: x.max()])))
t("D.unstack level=0", lambda: drep_n(duns0_u().unstack(level=0)), lambda: drep_n(duns0_p().unstack(level=0)))

# ---------- D.nlargest 单列 keep=last / D.stack MI 列 fs=False 部分 NA ----------

t("D.nlargest 单列 keep=last", lambda: drep_n(dnls_u().nlargest(1, "a", keep="last")), lambda: drep_n(dnls_p().nlargest(1, "a", keep="last")))
t("D.stack MI 列 fs=False 部分NA", lambda: drep_n(dstpnmi_u().stack(future_stack=False)), lambda: drep_n(dstpnmi_p().stack(future_stack=False)))

# ---------- S.str.split expand 空分隔符 / D.cov 空 DF ----------

t("S.str.split expand 空分隔符", lambda: drep_n(sspe_u().str.split("", expand=True)), lambda: drep_n(sspe_p().str.split("", expand=True)))
t("D.cov 空 DF", lambda: drep_n(dcvemp_u().cov()), lambda: drep_n(dcvemp_p().cov()))

# ---------- SGB.agg lambda 返回 list / D.nlargest n=0 ----------

t("SGB.agg lambda 返回 list", lambda: srep(gagg_u().groupby([0, 0, 1, 1]).agg(lambda x: x.tolist())), lambda: srep(gagg_p().groupby([0, 0, 1, 1]).agg(lambda x: x.tolist())))
t("D.nlargest n=0", lambda: drep_n(dnln_u().nlargest(0, "a")), lambda: drep_n(dnln_p().nlargest(0, "a")))

# ---------- D.stack MI 行+MI 列全缺失 / S.str.split expand n=0 ----------

t("D.stack MI 行+列 全缺失", lambda: drep_n(dstall_u().stack()), lambda: drep_n(dstall_p().stack()))
t("S.str.split expand n=0", lambda: drep_n(sspn0_u().str.split(" ", expand=True, n=0)), lambda: drep_n(sspn0_p().str.split(" ", expand=True, n=0)))

# ---------- D.cov mp=0 / D.nlargest 全 NA 列 ----------

t("D.cov min_periods=0", lambda: drep_n(dcvmp_u().cov(min_periods=0)), lambda: drep_n(dcvmp_p().cov(min_periods=0)))
t("D.nlargest 全 NA 列", lambda: drep_n(dnlna_u().nlargest(2, "a")), lambda: drep_n(dnlna_p().nlargest(2, "a")))

# ---------- D.stack 1 级 tuple 非重复 / 1 级 tuple 重复 ----------

t("D.stack 1级tuple 非重复", lambda: srep(dst1t_u().stack()), lambda: srep(dst1t_p().stack()))
t("D.stack 1级tuple NA保留", lambda: srep(dst1n_u().stack()), lambda: srep(dst1n_p().stack()))

# ---------- S.resample 'W' / D.bfill limit+area 组合 ----------

t("S.resample W 周频", lambda: srep_r(srw_u().resample("W").mean()), lambda: srep_r(srw_p().resample("W").mean()))
t("D.bfill limit+area", lambda: drep_n(dbflc_u().bfill(limit=1, limit_area="inside")), lambda: drep_n(dbflc_p().bfill(limit=1, limit_area="inside")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
