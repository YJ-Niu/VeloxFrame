"""第七十三轮行为对照探针：DGB 键数组模式 agg（72 轮顺延）/ S.to_dict label 键 /
S.nsmallest keep='all' / D.sort_values kind / S.sort_index 降序 /
D.sort_index 多级 / gb.rank 深度 / S.set_axis labels /
D.add_prefix / D.add_suffix / S.reindex copy（弃用仍可用）/
D.loc[0:1] 整型切片 / S.between 默认 / D.select_dtypes include /
gb.std ddof=0 / D.update 深度 / S.repeat axis（ValueError 锁）/ D.repeat（锁）。

用法: .venv/bin/python testing/verify/behavior_probe_round73.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: S.repeat(axis=1) 抛 ValueError
"the 'axis' parameter is not supported in the pandas implementation of repeat()"；
S.reindex(copy=True) 弃用仍可用；D.sort_values kind 可用（mergesort 稳定）。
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

def dgk_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0, 10.0]}, index=[10, 20, 30, 40])


def dgk_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0, 10.0]}, index=[10, 20, 30, 40])


def std_u():
    return rpd.Series([1.0, 2.0], index=["a", "b"])


def std_p():
    return pd.Series([1.0, 2.0], index=["a", "b"])


def sns_u():
    return rpd.Series([3.0, 1.0, 2.0, 1.0])


def sns_p():
    return pd.Series([3.0, 1.0, 2.0, 1.0])


def dsk_u():
    return rpd.DataFrame({"a": [2, 1, 2, 1]})


def dsk_p():
    return pd.DataFrame({"a": [2, 1, 2, 1]})


def ssi_u():
    return rpd.Series([10.0, 20.0, 30.0], index=[2, 0, 1])


def ssi_p():
    return pd.Series([10.0, 20.0, 30.0], index=[2, 0, 1])


def dsi_u():
    idx = rpd.MultiIndex.from_tuples([("a", 2), ("b", 1), ("a", 1)])
    return rpd.DataFrame({"v": [1.0, 2.0, 3.0]}, index=idx)


def dsi_p():
    idx = pd.MultiIndex.from_tuples([("a", 2), ("b", 1), ("a", 1)])
    return pd.DataFrame({"v": [1.0, 2.0, 3.0]}, index=idx)


def grk_u():
    return rpd.Series([3.0, 1.0, 2.0, 10.0])


def grk_p():
    return pd.Series([3.0, 1.0, 2.0, 10.0])


def saa_u():
    return rpd.Series([1.0, 2.0])


def saa_p():
    return pd.Series([1.0, 2.0])


def dap_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]})


def dap_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]})


def das_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]})


def das_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]})


def srcp_u():
    return rpd.Series([1.0, 2.0, 3.0])


def srcp_p():
    return pd.Series([1.0, 2.0, 3.0])


def dloc_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0]})


def dloc_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]})


def sbt_u():
    return rpd.Series([1.0, 2.0, 3.0])


def sbt_p():
    return pd.Series([1.0, 2.0, 3.0])


def sdt_u():
    return rpd.DataFrame({"a": [1], "b": [1.5], "c": ["s"]})


def sdt_p():
    return pd.DataFrame({"a": [1], "b": [1.5], "c": ["s"]})


def gsd_u():
    return rpd.Series([1.0, 3.0, 1.0, 10.0])


def gsd_p():
    return pd.Series([1.0, 3.0, 1.0, 10.0])


def dupd_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [None, 2.0]})


def dupd_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [None, 2.0]})


def srp_u():
    return rpd.Series([1.0, 2.0, 3.0])


def srp_p():
    return pd.Series([1.0, 2.0, 3.0])


def drp_u():
    return rpd.DataFrame({"a": [1.0]})


def drp_p():
    return pd.DataFrame({"a": [1.0]})


# ---------- DGB 键数组 agg（72 轮顺延）/ S.to_dict label 键 ----------

t("DGB key-array agg", lambda: drep(dgk_u().groupby(["x", "x", "y", "y"]).sum()), lambda: drep(dgk_p().groupby(["x", "x", "y", "y"]).sum()))
t("S.to_dict labels", lambda: std_u().to_dict(), lambda: std_p().to_dict())

# ---------- S.nsmallest keep='all' / D.sort_values kind ----------

t("S.nsmallest keep=all", lambda: srep(sns_u().nsmallest(2, keep="all")), lambda: srep(sns_p().nsmallest(2, keep="all")))
t("D.sort_values kind", lambda: drep(dsk_u().sort_values("a", kind="mergesort")), lambda: drep(dsk_p().sort_values("a", kind="mergesort")))

# ---------- S.sort_index 降序 / D.sort_index 多级 ----------

t("S.sort_index desc", lambda: srep(ssi_u().sort_index(ascending=False)), lambda: srep(ssi_p().sort_index(ascending=False)))
t("D.sort_index MI", lambda: drep(dsi_u().sort_index()), lambda: drep(dsi_p().sort_index()))

# ---------- gb.rank 深度 / S.set_axis labels ----------

t("gb.rank depth", lambda: srep(grk_u().groupby([0, 0, 1, 1]).rank()), lambda: srep(grk_p().groupby([0, 0, 1, 1]).rank()))
t("S.set_axis labels", lambda: srep(saa_u().set_axis(["x", "y"])), lambda: srep(saa_p().set_axis(["x", "y"])))

# ---------- D.add_prefix / D.add_suffix ----------

t("D.add_prefix", lambda: drep_n(dap_u().add_prefix("p_")), lambda: drep_n(dap_p().add_prefix("p_")))
t("D.add_suffix", lambda: drep_n(das_u().add_suffix("_s")), lambda: drep_n(das_p().add_suffix("_s")))

# ---------- S.reindex copy / D.loc 整型切片 ----------

t("S.reindex copy", lambda: srep(srcp_u().reindex([1, 2], copy=True)), lambda: srep(srcp_p().reindex([1, 2], copy=True)))
t("D.loc int slice", lambda: drep(dloc_u().loc[0:1]), lambda: drep(dloc_p().loc[0:1]))

# ---------- S.between 默认 / D.select_dtypes include ----------

t("S.between default", lambda: srep(sbt_u().between(2.0, 3.0)), lambda: srep(sbt_p().between(2.0, 3.0)))
t("D.select_dtypes inc", lambda: drep_n(sdt_u().select_dtypes(include=["int64"])), lambda: drep_n(sdt_p().select_dtypes(include=["int64"])))

# ---------- gb.std ddof=0 / D.update 深度 ----------

t("gb.std ddof=0", lambda: srep_r(gsd_u().groupby([0, 0, 1, 1]).std(ddof=0)), lambda: srep_r(gsd_p().groupby([0, 0, 1, 1]).std(ddof=0)))
t("D.update depth", lambda: (lambda d: (d.update(rpd.DataFrame({"a": [9.0, 9.0], "b": [9.0, None]})), drep(d))[1])(dupd_u()), lambda: (lambda d: (d.update(pd.DataFrame({"a": [9.0, 9.0], "b": [9.0, None]})), drep(d))[1])(dupd_p()))

# ---------- S.repeat axis 锁 / D.repeat 锁 ----------

t("S.repeat axis=1", lambda: srp_u().repeat(2, axis=1), lambda: srp_p().repeat(2, axis=1))
t("D.repeat removed", lambda: drp_u().repeat, lambda: drp_p().repeat)

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
