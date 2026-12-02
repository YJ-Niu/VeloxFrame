"""第八十轮行为对照探针：D.unstack MI cols（79 轮顺延）/
D.replace regex 非 str 键（79 轮顺延）/ SGB.agg list+dict 混合锁 /
D.to_csv sep+无头无索引 / S.resample asfreq fill_value /
D.bfill limit / S.pct_change freq='1D' / gb.ohlc 字符串组键 /
D.stack MI cols / S.str.replace n / D.cov min_periods /
SGB.transform callable / D.nlargest 多列 / SGB.std ddof=0 /
D.melt var_name / S.rolling window=1（含缺失）/ D.set_axis axis=0 /
S.resample ohlc。

用法: .venv/bin/python testing/verify/behavior_probe_round80.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.unstack MI cols + 单层索引 → Series
（MI 3 层 (col_lvl1, col_lvl2, row)）；D.replace(regex=True) 非 str 键不替换；
SGB.agg(['sum', {'t': 'mean'}]) → SpecificationError
"nested renamer is not supported"；S.pct_change(freq='1D') 按 freq shift
（缺失位 → NaN）。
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

def duunst_u():
    return rpd.DataFrame(
        [[1.0, 2.0]],
        columns=pd.MultiIndex.from_tuples([("g", "x"), ("g", "y")]),
        index=[1],
    )


def duunst_p():
    return pd.DataFrame(
        [[1.0, 2.0]],
        columns=pd.MultiIndex.from_tuples([("g", "x"), ("g", "y")]),
        index=[1],
    )


def drdn_u():
    return rpd.DataFrame({"a": ["abc", "123"]})


def drdn_p():
    return pd.DataFrame({"a": ["abc", "123"]})


def gmix_u():
    return rpd.Series([1.0, 2.0])


def gmix_p():
    return pd.Series([1.0, 2.0])


def dtcsv_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def dtcsv_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def srfv_u():
    return rpd.Series(
        [1.0, 3.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


def srfv_p():
    return pd.Series(
        [1.0, 3.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


def dbfl_u():
    return rpd.DataFrame({"a": [None, None, 1.0, None]})


def dbfl_p():
    return pd.DataFrame({"a": [None, None, 1.0, None]})


def spcf_u():
    return rpd.Series(
        [1.0, 2.0, 4.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-04"]),
    )


def spcf_p():
    return pd.Series(
        [1.0, 2.0, 4.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-04"]),
    )


def gohl3_u():
    return rpd.Series([1.0, 3.0, 2.0, 10.0])


def gohl3_p():
    return pd.Series([1.0, 3.0, 2.0, 10.0])


def dstc_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("g", "x"), ("g", "y")]),
    )


def dstc_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("g", "x"), ("g", "y")]),
    )


def sstrp_u():
    return rpd.Series(["aaa", "b"])


def sstrp_p():
    return pd.Series(["aaa", "b"])


def dcovp_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [3.0, 2.0, None]})


def dcovp_p():
    return pd.DataFrame({"a": [1.0, None, 3.0], "b": [3.0, 2.0, None]})


def gtrf_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrf_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dnlm_u():
    return rpd.DataFrame({"a": [1.0, 3.0, 2.0, 2.0], "b": [5.0, 1.0, 3.0, 4.0]})


def dnlm_p():
    return pd.DataFrame({"a": [1.0, 3.0, 2.0, 2.0], "b": [5.0, 1.0, 3.0, 4.0]})


def gstd0_u():
    return rpd.Series([1.0, 3.0, 2.0, 10.0])


def gstd0_p():
    return pd.Series([1.0, 3.0, 2.0, 10.0])


def dmvt_u():
    return rpd.DataFrame({"id": ["a", "a"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def dmvt_p():
    return pd.DataFrame({"id": ["a", "a"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def srw1_u():
    return rpd.Series([1.0, None, 3.0])


def srw1_p():
    return pd.Series([1.0, None, 3.0])


def dsax0_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def dsax0_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def srohlc_u():
    return rpd.Series(
        [1.0, 3.0, 2.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-03"]),
    )


def srohlc_p():
    return pd.Series(
        [1.0, 3.0, 2.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-03"]),
    )


# ---------- D.unstack MI cols / D.replace regex 非 str 键 ----------

t("D.unstack MI cols", lambda: srep(duunst_u().unstack()), lambda: srep(duunst_p().unstack()))
t("D.replace regex non-str key", lambda: drep_n(drdn_u().replace({1: 2}, regex=True)), lambda: drep_n(drdn_p().replace({1: 2}, regex=True)))

# ---------- SGB.agg 混合锁 / D.to_csv sep+无头 ----------

t("SGB.agg mixed lock", lambda: gmix_u().groupby([0, 0]).agg(["sum", {"t": "mean"}]), lambda: gmix_p().groupby([0, 0]).agg(["sum", {"t": "mean"}]))
t("D.to_csv sep noheader", lambda: dtcsv_u().to_csv(sep=";", header=False, index=False), lambda: dtcsv_p().to_csv(sep=";", header=False, index=False))

# ---------- S.resample asfreq fill_value / D.bfill limit ----------

t("S.resample asfreq fv", lambda: srep(srfv_u().resample("1D").asfreq(fill_value=0)), lambda: srep(srfv_p().resample("1D").asfreq(fill_value=0)))
t("D.bfill limit", lambda: drep_n(dbfl_u().bfill(limit=1)), lambda: drep_n(dbfl_p().bfill(limit=1)))

# ---------- S.pct_change freq / gb.ohlc 字符串组键 ----------

t("S.pct_change freq", lambda: srep_r(spcf_u().pct_change(freq="1D")), lambda: srep_r(spcf_p().pct_change(freq="1D")))
t("gb.ohlc str keys", lambda: drep_n(gohl3_u().groupby(["x", "x", "y", "y"]).ohlc()), lambda: drep_n(gohl3_p().groupby(["x", "x", "y", "y"]).ohlc()))

# ---------- D.stack MI cols / S.str.replace n ----------

t("D.stack MI cols", lambda: drep_n(dstc_u().stack()), lambda: drep_n(dstc_p().stack()))
t("S.str.replace n", lambda: srep(sstrp_u().str.replace("a", "X", n=1)), lambda: srep(sstrp_p().str.replace("a", "X", n=1)))

# ---------- D.cov min_periods / SGB.transform callable ----------

t("D.cov min_periods", lambda: drep_n(dcovp_u().cov(min_periods=2)), lambda: drep_n(dcovp_p().cov(min_periods=2)))
t("SGB.transform callable", lambda: srep(gtrf_u().groupby([0, 0, 1, 1]).transform(lambda g: g * 2)), lambda: srep(gtrf_p().groupby([0, 0, 1, 1]).transform(lambda g: g * 2)))

# ---------- D.nlargest 多列 / SGB.std ddof=0 ----------

t("D.nlargest multi", lambda: drep_n(dnlm_u().nlargest(2, ["a", "b"])), lambda: drep_n(dnlm_p().nlargest(2, ["a", "b"])))
t("SGB.std ddof=0", lambda: srep_r(gstd0_u().groupby([0, 0, 1, 1]).std(ddof=0)), lambda: srep_r(gstd0_p().groupby([0, 0, 1, 1]).std(ddof=0)))

# ---------- D.melt var_name / S.rolling window=1 ----------

t("D.melt var_name", lambda: drep_n(dmvt_u().melt(id_vars="id", var_name="col")), lambda: drep_n(dmvt_p().melt(id_vars="id", var_name="col")))
t("S.rolling w1", lambda: srep(srw1_u().rolling(1).sum()), lambda: srep(srw1_p().rolling(1).sum()))

# ---------- D.set_axis axis=0 / S.resample ohlc ----------

t("D.set_axis axis=0", lambda: drep_n(dsax0_u().set_axis(["p", "q"], axis=0)), lambda: drep_n(dsax0_p().set_axis(["p", "q"], axis=0)))
t("S.resample ohlc", lambda: drep_n(srohlc_u().resample("1D").ohlc()), lambda: drep_n(srohlc_p().resample("1D").ohlc()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
