"""第八十五轮行为对照探针：S.bfill axis=1 limit_area（84 轮顺延，修复验证）/
D.unstack fill_value（矩形，原 None 保留）/ D.unstack MI 索引结构缺口
fill_value（风险项）/ D.stack 混合缺失行（修复验证）/ S.str.split expand
重复分隔符 / D.cov 全缺失列（风险项）/ D.nlargest 多列 keep='last' /
SGB.std 全缺失组 / D.melt value_vars 子集 / S.rolling '2D' min_periods=2 /
D.bfill limit=1 双缺口 / S.resample '2ME' / SGB.sem ddof=2 边界 /
D.stack future_stack=False NA 保留 / D.to_csv lineterminator+na_rep /
S.resample '1D' origin（风险项）/ SGB.transform callable 异形状（风险项）/
D.stack MI 列 future_stack=False。

用法: .venv/bin/python testing/verify/behavior_probe_round85.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: unstack(fill_value=-1) 对矩形原 None 不生效
（fill_value 仅填 pivot 结构缺口）；SGB.std 全缺失组/单元素组 → NaN；
SGB.transform(list) 任意长度 → NotImplementedError（issue #58318，我方已对齐）。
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

def dbfa_u():
    return rpd.DataFrame([[None, 5.0, 1.0], [1.0, None, 4.0]])


def dbfa_p():
    return pd.DataFrame([[None, 5.0, 1.0], [1.0, None, 4.0]])


def dunsfv_u():
    return rpd.DataFrame({"x": [1.0, None], "y": [3.0, 4.0]})


def dunsfv_p():
    return pd.DataFrame({"x": [1.0, None], "y": [3.0, 4.0]})


def dunsmi_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")]),
        columns=["c1", "c2"],
    )


def dunsmi_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")]),
        columns=["c1", "c2"],
    )


def dstmx_u():
    return rpd.DataFrame(
        {"a": [None, 1.0, None], "b": [None, 2.0, 4.0]}
    )


def dstmx_p():
    return pd.DataFrame(
        {"a": [None, 1.0, None], "b": [None, 2.0, 4.0]}
    )


def sspdd_u():
    return rpd.Series(["a,,b", "c"])


def sspdd_p():
    return pd.Series(["a,,b", "c"])


def dcvna_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [None, None]})


def dcvna_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [None, None]})


def dnllm_u():
    return rpd.DataFrame(
        {"a": [3.0, 3.0, 2.0, 2.0], "b": [1.0, 1.0, 5.0, 5.0]}
    )


def dnllm_p():
    return pd.DataFrame(
        {"a": [3.0, 3.0, 2.0, 2.0], "b": [1.0, 1.0, 5.0, 5.0]}
    )


def gstda_u():
    return rpd.Series([None, None, 3.0])


def gstda_p():
    return pd.Series([None, None, 3.0])


def dmvv_u():
    return rpd.DataFrame(
        {"id": ["a", "b"], "x": [1.0, 2.0], "y": [3.0, 4.0], "z": [5.0, 6.0]}
    )


def dmvv_p():
    return pd.DataFrame(
        {"id": ["a", "b"], "x": [1.0, 2.0], "y": [3.0, 4.0], "z": [5.0, 6.0]}
    )


def sr2mp_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-03"]),
    )


def sr2mp_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-03"]),
    )


def dbf2g_u():
    return rpd.DataFrame({"a": [None, None, 5.0, None, None]})


def dbf2g_p():
    return pd.DataFrame({"a": [None, None, 5.0, None, None]})


def sr2me_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-15", "2024-02-01",
                "2024-02-15", "2024-03-01", "2024-03-15",
            ]
        ),
    )


def sr2me_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-01", "2024-01-15", "2024-02-01",
                "2024-02-15", "2024-03-01", "2024-03-15",
            ]
        ),
    )


def gsem2_u():
    return rpd.Series([1.0, 3.0])


def gsem2_p():
    return pd.Series([1.0, 3.0])


def dstfs_u():
    return rpd.DataFrame({"a": [None, 1.0], "b": [None, 2.0]})


def dstfs_p():
    return pd.DataFrame({"a": [None, 1.0], "b": [None, 2.0]})


def dcsr_u():
    return rpd.DataFrame({"a": [1.0, None]})


def dcsr_p():
    return pd.DataFrame({"a": [1.0, None]})


def sror_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-02", "2024-01-03", "2024-01-04"]),
    )


def sror_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-02", "2024-01-03", "2024-01-04"]),
    )


def gtrsh_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrsh_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dstfsmi_u():
    return rpd.DataFrame(
        [[None, None], [1.0, 2.0]],
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def dstfsmi_p():
    return pd.DataFrame(
        [[None, None], [1.0, 2.0]],
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


# ---------- S.bfill axis=1+area / D.unstack fill_value ----------

t("S.bfill axis=1+area", lambda: drep_n(dbfa_u().bfill(axis=1, limit_area="inside")), lambda: drep_n(dbfa_p().bfill(axis=1, limit_area="inside")))
t("D.unstack fill_value", lambda: srep(dunsfv_u().unstack(fill_value=-1)), lambda: srep(dunsfv_p().unstack(fill_value=-1)))

# ---------- D.unstack MI 结构缺口 / D.stack 混合缺失行 ----------

t("D.unstack MI+fill_value", lambda: drep_n(dunsmi_u().unstack(fill_value=-1)), lambda: drep_n(dunsmi_p().unstack(fill_value=-1)))
t("D.stack 混合缺失行", lambda: srep(dstmx_u().stack()), lambda: srep(dstmx_p().stack()))

# ---------- S.str.split expand 重复分隔符 / D.cov 全缺失列 ----------

t("S.str.split expand 重复分隔符", lambda: drep_n(sspdd_u().str.split(",", expand=True)), lambda: drep_n(sspdd_p().str.split(",", expand=True)))
t("D.cov 全缺失列", lambda: drep_n(dcvna_u().cov()), lambda: drep_n(dcvna_p().cov()))

# ---------- D.nlargest 多列 keep=last / SGB.std 全缺失组 ----------

t("D.nlargest 多列 keep=last", lambda: drep_n(dnllm_u().nlargest(2, ["a", "b"], keep="last")), lambda: drep_n(dnllm_p().nlargest(2, ["a", "b"], keep="last")))
t("SGB.std 全缺失组", lambda: srep_r(gstda_u().groupby([0, 1, 1]).std()), lambda: srep_r(gstda_p().groupby([0, 1, 1]).std()))

# ---------- D.melt value_vars / S.rolling '2D' mp=2 ----------

t("D.melt value_vars 子集", lambda: drep_n(dmvv_u().melt(id_vars="id", value_vars=["x", "z"])), lambda: drep_n(dmvv_p().melt(id_vars="id", value_vars=["x", "z"])))
t("S.rolling 2D mp=2", lambda: srep(sr2mp_u().rolling("2D", min_periods=2).sum()), lambda: srep(sr2mp_p().rolling("2D", min_periods=2).sum()))

# ---------- D.bfill limit=1 双缺口 / S.resample '2ME' ----------

t("D.bfill limit=1 双缺口", lambda: drep_n(dbf2g_u().bfill(limit=1)), lambda: drep_n(dbf2g_p().bfill(limit=1)))
t("S.resample 2ME", lambda: srep_r(sr2me_u().resample("2ME").mean()), lambda: srep_r(sr2me_p().resample("2ME").mean()))

# ---------- SGB.sem ddof=2 / D.stack future_stack=False ----------

t("SGB.sem ddof=2 边界", lambda: srep_r(gsem2_u().groupby([0, 1]).sem(ddof=2)), lambda: srep_r(gsem2_p().groupby([0, 1]).sem(ddof=2)))
t("D.stack fs=False NA 保留", lambda: srep(dstfs_u().stack(future_stack=False)), lambda: srep(dstfs_p().stack(future_stack=False)))

# ---------- D.to_csv lineterm+na_rep / S.resample '1D' origin ----------

t("D.to_csv lineterm+na_rep", lambda: dcsr_u().to_csv(lineterminator="|", na_rep="NA"), lambda: dcsr_p().to_csv(lineterminator="|", na_rep="NA"))
t("S.resample 1D origin", lambda: srep_r(sror_u().resample("1D", origin="start").mean()), lambda: srep_r(sror_p().resample("1D", origin="start").mean()))

# ---------- SGB.transform callable 异形状 / D.stack MI 列 fs=False ----------

t("SGB.transform callable 异形状", lambda: srep(gtrsh_u().groupby([0, 0, 1, 1]).transform(lambda g: g.head(1))), lambda: srep(gtrsh_p().groupby([0, 0, 1, 1]).transform(lambda g: g.head(1))))
t("D.stack MI 列 fs=False", lambda: drep_n(dstfsmi_u().stack(future_stack=False)), lambda: drep_n(dstfsmi_p().stack(future_stack=False)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
