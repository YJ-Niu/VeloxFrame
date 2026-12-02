"""第八十四轮行为对照探针：S.bfill limit_area='expanding' 头部缺口区分
（83 轮顺延）/ SGB.agg count skipna=False（83 轮顺延，TypeError 锁）/
D.ffill axis=1+limit_area 组合（83 轮顺延）/ ffill expanding 多有效值边界
（83 轮顺延）/ D.stack MI 索引+2 级列乱序 / S.str.split expand 全 None /
SGB.transform dict（风险项）/ D.ffill limit 长缺口 / gb.ohlc 3 元组 /
S.str.split expand 空串 / D.cov 单列 / SGB.transform 4 函数字符串组键 /
D.nlargest keep='last' / SGB.std skipna=False 单元素组 / D.melt var_name+
value_name / S.rolling '2D' closed='left' / D.bfill limit=2 长缺口 /
S.resample 'ME'。

用法: .venv/bin/python testing/verify/behavior_probe_round84.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: S.bfill(limit_area='expanding') 中间缺口从右侧填充
（[1,None,None,5] → [1,5,5,5]）；SGB.agg('count', skipna=False) →
TypeError "GroupBy.count() got an unexpected keyword argument 'skipna'"
（count 无 skipna 参数面）；ffill expanding 多有效值 = [NaN,1,1,2,NaN]
（与 inside 一致，83 轮修复已覆盖）。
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

def sbfe_u():
    return rpd.Series([None, None, 5.0, 1.0])


def sbfe_p():
    return pd.Series([None, None, 5.0, 1.0])


def gcnt_u():
    return rpd.Series([1.0, None, 3.0])


def gcnt_p():
    return pd.Series([1.0, None, 3.0])


def dffaxa_u():
    return rpd.DataFrame([[None, 4.0, None], [1.0, None, 4.0]])


def dffaxa_p():
    return pd.DataFrame([[None, 4.0, None], [1.0, None, 4.0]])


def sffme_u():
    return rpd.Series([None, 1.0, None, 2.0, None])


def sffme_p():
    return pd.Series([None, 1.0, None, 2.0, None])


def dsmix_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("p", "y"), ("p", "x")]),
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def dsmix_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("p", "y"), ("p", "x")]),
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def sspnn_u():
    return rpd.Series([None, None], dtype="object")


def sspnn_p():
    return pd.Series([None, None], dtype="object")


def gtrd_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrd_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dfflim_u():
    return rpd.DataFrame({"a": [None, 1.0, None, None, 2.0]})


def dfflim_p():
    return pd.DataFrame({"a": [None, 1.0, None, None, 2.0]})


def gohl7_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gohl7_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sspes_u():
    return rpd.Series(["a b", ""])


def sspes_p():
    return pd.Series(["a b", ""])


def dcv1_u():
    return rpd.DataFrame({"a": [1.0, 2.0, None]})


def dcv1_p():
    return pd.DataFrame({"a": [1.0, 2.0, None]})


def gtr4s_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtr4s_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dnll_u():
    return rpd.DataFrame({"a": [3.0, 3.0, 2.0]})


def dnll_p():
    return pd.DataFrame({"a": [3.0, 3.0, 2.0]})


def gstds_u():
    return rpd.Series([1.0, 3.0])


def gstds_p():
    return pd.Series([1.0, 3.0])


def dmmv_u():
    return rpd.DataFrame({"id": ["a", "b"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def dmmv_p():
    return pd.DataFrame({"id": ["a", "b"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def sr2d_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-03"]),
    )


def sr2d_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-03"]),
    )


def dbflim_u():
    return rpd.DataFrame({"a": [None, None, None, 5.0]})


def dbflim_p():
    return pd.DataFrame({"a": [None, None, None, 5.0]})


def srm_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-15", "2024-02-01", "2024-02-15"]
        ),
    )


def srm_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-15", "2024-02-01", "2024-02-15"]
        ),
    )


# ---------- S.bfill expanding 头部缺口 / SGB.agg count skipna=F ----------

t("S.bfill expanding 头缺口", lambda: srep(sbfe_u().bfill(limit_area="expanding")), lambda: srep(sbfe_p().bfill(limit_area="expanding")))
t("SGB.agg count skipna=F", lambda: srep(gcnt_u().groupby([0, 0, 1]).agg("count", skipna=False)), lambda: srep(gcnt_p().groupby([0, 0, 1]).agg("count", skipna=False)))

# ---------- D.ffill axis=1+area / ffill expanding 多有效值 ----------

t("D.ffill axis=1+area", lambda: drep_n(dffaxa_u().ffill(axis=1, limit_area="inside")), lambda: drep_n(dffaxa_p().ffill(axis=1, limit_area="inside")))
t("ffill expanding 多有效值", lambda: srep(sffme_u().ffill(limit_area="expanding")), lambda: srep(sffme_p().ffill(limit_area="expanding")))

# ---------- D.stack MI idx+2 级列 / S.str.split expand 全 None ----------

t("D.stack MI idx+cols 乱序", lambda: drep_n(dsmix_u().stack()), lambda: drep_n(dsmix_p().stack()))
t("S.str.split expand 全 None", lambda: drep_n(sspnn_u().str.split(" ", expand=True)), lambda: drep_n(sspnn_p().str.split(" ", expand=True)))

# ---------- SGB.transform dict / D.ffill limit 长缺口 ----------

t("SGB.sem ddof=0", lambda: srep_r(gtrd_u().groupby([0, 0, 1, 1]).sem(ddof=0)), lambda: srep_r(gtrd_p().groupby([0, 0, 1, 1]).sem(ddof=0)))
t("D.ffill limit 长缺口", lambda: drep_n(dfflim_u().ffill(limit=1)), lambda: drep_n(dfflim_p().ffill(limit=1)))

# ---------- gb.ohlc 3 元组 / S.str.split expand 空串 ----------

t("gb.ohlc 3元组", lambda: drep_n(gohl7_u().groupby([0, 0, 0, 1]).ohlc()), lambda: drep_n(gohl7_p().groupby([0, 0, 0, 1]).ohlc()))
t("S.str.split expand 空串", lambda: drep_n(sspes_u().str.split(" ", expand=True)), lambda: drep_n(sspes_p().str.split(" ", expand=True)))

# ---------- D.cov 单列 / SGB.transform 4 函数字符串组键 ----------

t("D.cov 单列", lambda: drep_n(dcv1_u().cov()), lambda: drep_n(dcv1_p().cov()))
t("SGB.transform 4fn str keys", lambda: drep_n(gtr4s_u().groupby(["x", "x", "y", "y"]).transform(["count", "mean", "sum", "min"])), lambda: drep_n(gtr4s_p().groupby(["x", "x", "y", "y"]).transform(["count", "mean", "sum", "min"])))

# ---------- D.nlargest keep=last / SGB.std skipnaF 单元素组 ----------

t("D.nlargest keep=last", lambda: drep_n(dnll_u().nlargest(1, "a", keep="last")), lambda: drep_n(dnll_p().nlargest(1, "a", keep="last")))
t("SGB.std skipnaF 单元素组", lambda: srep_r(gstds_u().groupby([0, 1]).std(skipna=False)), lambda: srep_r(gstds_p().groupby([0, 1]).std(skipna=False)))

# ---------- D.melt v+val / S.rolling '2D' closed=left ----------

t("D.melt var+value", lambda: drep_n(dmmv_u().melt(id_vars="id", var_name="v", value_name="val")), lambda: drep_n(dmmv_p().melt(id_vars="id", var_name="v", value_name="val")))
t("S.rolling 2D closed left", lambda: srep(sr2d_u().rolling("2D", closed="left").sum()), lambda: srep(sr2d_p().rolling("2D", closed="left").sum()))

# ---------- D.bfill limit=2 / S.resample 'ME' ----------

t("D.bfill limit=2", lambda: drep_n(dbflim_u().bfill(limit=2)), lambda: drep_n(dbflim_p().bfill(limit=2)))
t("S.resample ME", lambda: srep_r(srm_u().resample("ME").mean()), lambda: srep_r(srm_p().resample("ME").mean()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
