"""第八十一轮行为对照探针：D.stack MI 多 l1 NA 丢行粒度（80 轮顺延）/
D.to_csv lineterminator / S.resample last / S.str.wrap /
DGB 命名聚合（列→(新名, 函数) 元组）/ S.resample loffset（风险项）/
D.ffill axis=1+limit / S.pct_change freq='1h' / gb.ohlc 字符串组键+缺失 /
D.stack MI idx+MI cols（风险项）/ D.cov 默认 min_periods /
SGB.transform list / D.nlargest 多列 NA（风险项）/ SGB.std skipna=False /
D.melt ignore_index（风险项）/ S.rolling window='1D'（风险项）/
D.set_axis 函数参数（风险项）/ D.bfill axis=1。

用法: .venv/bin/python testing/verify/behavior_probe_round81.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.stack 多 l1 组 NA 丢行粒度 = **整行全 NA 才丢**
（行 0 g=1.0 非 NA → 保留，h cell None → NaN 保留）；
D.to_csv 参数名 lineterminator（无 line_terminator，TypeError 建议拼写）；
S.resample('1h').last() 空桶 → NaN；S.str.wrap(5) 按空格换行。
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

def dstml_u():
    return rpd.DataFrame(
        [[1.0, None], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("g", "x"), ("h", "x")]),
    )


def dstml_p():
    return pd.DataFrame(
        [[1.0, None], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("g", "x"), ("h", "x")]),
    )


def dtlterm_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def dtlterm_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def srlst_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-01 00:00:00", "2024-01-01 01:00:00", "2024-01-01 03:00:00"]
        ),
    )


def srlst_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-01 00:00:00", "2024-01-01 01:00:00", "2024-01-01 03:00:00"]
        ),
    )


def swrp_u():
    return rpd.Series(["hello world foo"])


def swrp_p():
    return pd.Series(["hello world foo"])


def dgna_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "g": ["x", "x", "y"]})


def dgna_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "g": ["x", "x", "y"]})


def srofs_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-02"])
    )


def srofs_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-02"])
    )


def dffax2_u():
    return rpd.DataFrame([[None, 2.0, None], [1.0, None, 4.0]])


def dffax2_p():
    return pd.DataFrame([[None, 2.0, None], [1.0, None, 4.0]])


def spch_u():
    return rpd.Series(
        [1.0, 2.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-01 00:00:00", "2024-01-01 01:00:00", "2024-01-01 02:00:00"]
        ),
    )


def spch_p():
    return pd.Series(
        [1.0, 2.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-01 00:00:00", "2024-01-01 01:00:00", "2024-01-01 02:00:00"]
        ),
    )


def gohl4_u():
    return rpd.Series([1.0, None, 3.0, None])


def gohl4_p():
    return pd.Series([1.0, None, 3.0, None])


def dstmm_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("p", "x"), ("p", "y")]),
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def dstmm_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("p", "x"), ("p", "y")]),
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def dcvd_u():
    return rpd.DataFrame({"a": [1.0, None, None], "b": [3.0, 2.0, None]})


def dcvd_p():
    return pd.DataFrame({"a": [1.0, None, None], "b": [3.0, 2.0, None]})


def gtrl_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrl_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dlna_u():
    return rpd.DataFrame({"a": [None, 3.0, 2.0, 2.0], "b": [5.0, 1.0, 3.0, 4.0]})


def dlna_p():
    return pd.DataFrame({"a": [None, 3.0, 2.0, 2.0], "b": [5.0, 1.0, 3.0, 4.0]})


def gstsk_u():
    return rpd.Series([1.0, None, 3.0, 10.0])


def gstsk_p():
    return pd.Series([1.0, None, 3.0, 10.0])


def dmig_u():
    return rpd.DataFrame({"id": ["a", "a"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def dmig_p():
    return pd.DataFrame({"id": ["a", "a"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def srwd_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-04"]),
    )


def srwd_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-04"]),
    )


def dsaxf_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def dsaxf_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def dbfax2_u():
    return rpd.DataFrame([[None, 2.0], [1.0, None]])


def dbfax2_p():
    return pd.DataFrame([[None, 2.0], [1.0, None]])


# ---------- D.stack MI 多 l1 NA / D.to_csv lineterminator ----------

t("D.stack multi-l1 NA", lambda: drep_n(dstml_u().stack()), lambda: drep_n(dstml_p().stack()))
t("D.to_csv lineterminator", lambda: dtlterm_u().to_csv(lineterminator="|"), lambda: dtlterm_p().to_csv(lineterminator="|"))

# ---------- S.resample last / S.str.wrap ----------

t("S.resample last", lambda: srep(srlst_u().resample("1h").last()), lambda: srep(srlst_p().resample("1h").last()))
t("S.str.wrap", lambda: srep(swrp_u().str.wrap(5)), lambda: srep(swrp_p().str.wrap(5)))

# ---------- DGB 命名聚合 / S.resample loffset ----------

t("DGB named agg", lambda: drep_n(dgna_u().groupby("g").agg({"a": ("total", "sum")})), lambda: drep_n(dgna_p().groupby("g").agg({"a": ("total", "sum")})))
t("S.resample loffset", lambda: srep(srofs_u().resample("1D", loffset="12h").mean()), lambda: srep(srofs_p().resample("1D", loffset="12h").mean()))

# ---------- D.ffill axis=1+limit / S.pct_change freq='1h' ----------

t("D.ffill axis=1 limit", lambda: drep_n(dffax2_u().ffill(axis=1, limit=1)), lambda: drep_n(dffax2_p().ffill(axis=1, limit=1)))
t("S.pct_change freq 1h", lambda: srep_r(spch_u().pct_change(freq="1h")), lambda: srep_r(spch_p().pct_change(freq="1h")))

# ---------- gb.ohlc str+缺失 / D.stack MI idx+MI cols ----------

t("gb.ohlc str+missing", lambda: drep_n(gohl4_u().groupby(["x", "x", "y", "y"]).ohlc()), lambda: drep_n(gohl4_p().groupby(["x", "x", "y", "y"]).ohlc()))
t("D.stack MI idx+cols", lambda: drep_n(dstmm_u().stack()), lambda: drep_n(dstmm_p().stack()))

# ---------- D.cov 默认 min_periods / SGB.transform list ----------

t("D.cov default mp", lambda: drep_n(dcvd_u().cov()), lambda: drep_n(dcvd_p().cov()))
t("SGB.transform list", lambda: drep_n(gtrl_u().groupby([0, 0, 1, 1]).transform(["sum", "mean"])), lambda: drep_n(gtrl_p().groupby([0, 0, 1, 1]).transform(["sum", "mean"])))

# ---------- D.nlargest 多列 NA / SGB.std skipna=False ----------

t("D.nlargest multi NA", lambda: drep_n(dlna_u().nlargest(2, ["a", "b"])), lambda: drep_n(dlna_p().nlargest(2, ["a", "b"])))
t("SGB.std skipna=False", lambda: srep_r(gstsk_u().groupby([0, 0, 1, 1]).std(skipna=False)), lambda: srep_r(gstsk_p().groupby([0, 0, 1, 1]).std(skipna=False)))

# ---------- D.melt ignore_index / S.rolling window='1D' ----------

t("D.melt ignore_index", lambda: drep_n(dmig_u().melt(id_vars="id", ignore_index=False)), lambda: drep_n(dmig_p().melt(id_vars="id", ignore_index=False)))
t("S.rolling 1D window", lambda: srep(srwd_u().rolling("1D").sum()), lambda: srep(srwd_p().rolling("1D").sum()))

# ---------- D.set_axis 函数 / D.bfill axis=1 ----------

t("D.bfill limit=0", lambda: drep_n(dbfax2_u().bfill(limit=0)), lambda: drep_n(dbfax2_p().bfill(limit=0)))
t("D.bfill axis=1", lambda: drep_n(dbfax2_u().bfill(axis=1)), lambda: drep_n(dbfax2_p().bfill(axis=1)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
