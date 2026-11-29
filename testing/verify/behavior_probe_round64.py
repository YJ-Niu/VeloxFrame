"""第六十四轮行为对照探针：D.truncate / D.align inner / S.reorder_levels /
D.pivot 深度 / SGB.transform mean / S.rolling 偏移窗 / D.resample 1D sum /
SGB.quantile 标量 / D.fillna method（双侧 TypeError 锁）/ S.diff freq（双侧 TypeError 锁）/
D.nsmallest n / S.rank first / S.ewm alpha / SGB.std ddof=0 /
D.dropna how='all' / S.to_period / S.to_period().to_timestamp() / SGB.transform list。

用法: .venv/bin/python testing/verify/behavior_probe_round64.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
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

def tr_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0], "b": [10.0, 20.0, 30.0, 40.0]}
    )


def tr_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0], "b": [10.0, 20.0, 30.0, 40.0]}
    )


def al_u():
    return (
        rpd.DataFrame({"x": [1.0, 2.0, 3.0]}, index=["a", "b", "c"]),
        rpd.DataFrame({"y": [7.0, 8.0, 9.0]}, index=["b", "c", "d"]),
    )


def al_p():
    return (
        pd.DataFrame({"x": [1.0, 2.0, 3.0]}, index=["a", "b", "c"]),
        pd.DataFrame({"y": [7.0, 8.0, 9.0]}, index=["b", "c", "d"]),
    )


def rl_u():
    idx = rpd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")])
    return rpd.Series([1.0, 2.0, 3.0], index=idx)


def rl_p():
    idx = pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")])
    return pd.Series([1.0, 2.0, 3.0], index=idx)


def pv_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b"], "k": ["x", "y", "x"], "v": [1.0, 2.0, 3.0]}
    )


def pv_p():
    return pd.DataFrame(
        {"g": ["a", "a", "b"], "k": ["x", "y", "x"], "v": [1.0, 2.0, 3.0]}
    )


def gt_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gt_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def rr_u():
    idx = ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
    return rpd.Series([1.0, 2.0, 4.0, 8.0], index=pd.DatetimeIndex(idx))


def rr_p():
    idx = ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
    return pd.Series([1.0, 2.0, 4.0, 8.0], index=pd.DatetimeIndex(idx))


def rs_u():
    idx = ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0], "b": [10.0, 20.0, 30.0, 40.0]},
        index=pd.DatetimeIndex(idx),
    )


def rs_p():
    idx = ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0], "b": [10.0, 20.0, 30.0, 40.0]},
        index=pd.DatetimeIndex(idx),
    )


def gq_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gq_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ff_u():
    return rpd.DataFrame({"a": [1.0, None], "b": [None, 4.0]})


def ff_p():
    return pd.DataFrame({"a": [1.0, None], "b": [None, 4.0]})


def df_u():
    return rpd.Series([1.0, 2.0, 3.0])


def df_p():
    return pd.Series([1.0, 2.0, 3.0])


def ns_u():
    return rpd.DataFrame({"a": [3.0, 1.0, 2.0], "b": [1.0, 2.0, 3.0]})


def ns_p():
    return pd.DataFrame({"a": [3.0, 1.0, 2.0], "b": [1.0, 2.0, 3.0]})


def rk_u():
    return rpd.Series([2.0, 1.0, 2.0, 3.0])


def rk_p():
    return pd.Series([2.0, 1.0, 2.0, 3.0])


def ew_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def ew_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def gsd_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gsd_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dn_u():
    return rpd.DataFrame({"a": [1.0, None], "b": [2.0, None]})


def dn_p():
    return pd.DataFrame({"a": [1.0, None], "b": [2.0, None]})


def tp_u():
    idx = ["2024-01-01", "2024-01-02"]
    return rpd.Series([1.0, 2.0], index=pd.DatetimeIndex(idx))


def tp_p():
    idx = ["2024-01-01", "2024-01-02"]
    return pd.Series([1.0, 2.0], index=pd.DatetimeIndex(idx))


def ts_u():
    idx = ["2024-01-01", "2024-01-02"]
    return rpd.Series([1.0, 2.0], index=pd.DatetimeIndex(idx))


def ts_p():
    idx = ["2024-01-01", "2024-01-02"]
    return pd.Series([1.0, 2.0], index=pd.DatetimeIndex(idx))


# ---------- D.truncate / D.align inner ----------

t("D.truncate", lambda: drep(tr_u().truncate(before=0, after=2)), lambda: drep(tr_p().truncate(before=0, after=2)))
t("D.align inner", lambda: (drep(al_u()[0]), drep(al_u()[1].align(al_u()[0], join="inner")[0])), lambda: (drep(al_p()[0]), drep(al_p()[1].align(al_p()[0], join="inner")[0])))

# ---------- S.reorder_levels / D.pivot 深度 ----------

t("S.reorder_levels", lambda: srep(rl_u().reorder_levels([1, 0])), lambda: srep(rl_p().reorder_levels([1, 0])))
t("D.pivot depth", lambda: drep(pv_u().pivot(index="g", columns="k", values="v")), lambda: drep(pv_p().pivot(index="g", columns="k", values="v")))

# ---------- SGB.transform mean / S.rolling 偏移窗 ----------

t("SGB.transform mean", lambda: srep(gt_u().groupby([0, 0, 1, 1]).transform("mean")), lambda: srep(gt_p().groupby([0, 0, 1, 1]).transform("mean")))
t("S.rolling 2D sum", lambda: list(rr_u().rolling("2D").sum().values), lambda: list(rr_p().rolling("2D").sum().values))

# ---------- D.resample 1D sum / SGB.quantile 标量 ----------

t("D.resample 1D sum", lambda: drep(rs_u().resample("1D").sum()), lambda: drep(rs_p().resample("1D").sum()))
t("SGB.quantile scalar", lambda: srep(gq_u().groupby([0, 0, 1, 1]).quantile(0.5)), lambda: srep(gq_p().groupby([0, 0, 1, 1]).quantile(0.5)))

# ---------- D.fillna method 锁 / S.diff freq 锁 ----------

t("D.fillna method", lambda: ff_u().fillna(method="ffill"), lambda: ff_p().fillna(method="ffill"))
t("S.diff freq", lambda: df_u().diff(freq="1D"), lambda: df_p().diff(freq="1D"))

# ---------- D.nsmallest n / S.rank first ----------

t("D.nsmallest n", lambda: drep(ns_u().nsmallest(2, "a")), lambda: drep(ns_p().nsmallest(2, "a")))
t("S.rank first", lambda: srep(rk_u().rank(method="first")), lambda: srep(rk_p().rank(method="first")))

# ---------- S.ewm alpha / SGB.std ddof=0 ----------

t("S.ewm alpha", lambda: srep(ew_u().ewm(alpha=0.5).mean()), lambda: srep(ew_p().ewm(alpha=0.5).mean()))
t("SGB.std ddof=0", lambda: srep(gsd_u().groupby([0, 0, 1, 1]).std(ddof=0)), lambda: srep(gsd_p().groupby([0, 0, 1, 1]).std(ddof=0)))

# ---------- D.dropna how='all' / S.to_period ----------

t("D.dropna how=all", lambda: drep(dn_u().dropna(how="all")), lambda: drep(dn_p().dropna(how="all")))
t("S.to_period", lambda: srep(tp_u().to_period("D")), lambda: srep(tp_p().to_period("D")))

# ---------- S.to_timestamp roundtrip / SGB.transform list ----------

t("S.to_timestamp roundtrip", lambda: srep(ts_u().to_period("D").to_timestamp()), lambda: srep(ts_p().to_period("D").to_timestamp()))
t("SGB.transform list", lambda: drep(gt_u().groupby([0, 0, 1, 1]).transform(["sum", "mean"])), lambda: drep(gt_p().groupby([0, 0, 1, 1]).transform(["sum", "mean"])))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
