"""第六十六轮行为对照探针：S.pct_change fill_method / D.pivot_table aggfunc='min' /
SGB.corrwith / D.corrwith DF other / S.reindex 时间 method='ffill' /
D.ffill limit / S.bfill limit / gb.cumsum / D.sort_values kind /
S.nlargest keep='last' / D.nlargest n / S.diff periods=2 /
D.shift fill_value / gb.get_group / D.compare 2 列 / S.to_frame name /
DGB.quantile 标量 / D.apply raw=True。

用法: .venv/bin/python testing/verify/behavior_probe_round66.py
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


def srep_r(s, nd=10):
    """Series 归一 + 浮点容差（10 位小数，用于运算序差异公式）。"""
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

def pc_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def pc_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def pvt_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b"], "k": ["x", "y", "x"], "v": [5.0, 2.0, 3.0]}
    )


def pvt_p():
    return pd.DataFrame(
        {"g": ["a", "a", "b"], "k": ["x", "y", "x"], "v": [5.0, 2.0, 3.0]}
    )


def gcow_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0]),
        rpd.Series([1.0, 2.0, 4.0, 3.0]),
    )


def gcow_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0]),
        pd.Series([1.0, 2.0, 4.0, 3.0]),
    )


def dcw_u():
    return (
        rpd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [4.0, 3.0, 2.0, 1.0]}),
        rpd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [1.0, 2.0, 3.0, 4.0]}),
    )


def dcw_p():
    return (
        pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [4.0, 3.0, 2.0, 1.0]}),
        pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [1.0, 2.0, 3.0, 4.0]}),
    )


def rmx_u():
    idx = ["2024-01-01", "2024-01-03", "2024-01-05"]
    return rpd.Series([1.0, 2.0, 4.0], index=pd.DatetimeIndex(idx))


def rmx_p():
    idx = ["2024-01-01", "2024-01-03", "2024-01-05"]
    return pd.Series([1.0, 2.0, 4.0], index=pd.DatetimeIndex(idx))


def ffl_u():
    return rpd.DataFrame({"a": [1.0, None, None, 3.0]})


def ffl_p():
    return pd.DataFrame({"a": [1.0, None, None, 3.0]})


def bfl_u():
    return rpd.Series([None, None, 3.0])


def bfl_p():
    return pd.Series([None, None, 3.0])


def csm_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def csm_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sv_u():
    return rpd.DataFrame({"a": [2.0, 1.0, 3.0], "b": [5.0, 6.0, 7.0]})


def sv_p():
    return pd.DataFrame({"a": [2.0, 1.0, 3.0], "b": [5.0, 6.0, 7.0]})


def nlg_u():
    return rpd.Series([4.0, 3.0, 3.0, 2.0])


def nlg_p():
    return pd.Series([4.0, 3.0, 3.0, 2.0])


def nlgd_u():
    return rpd.DataFrame({"a": [1.0, 3.0, 2.0], "b": [9.0, 8.0, 7.0]})


def nlgd_p():
    return pd.DataFrame({"a": [1.0, 3.0, 2.0], "b": [9.0, 8.0, 7.0]})


def dfl_u():
    return rpd.Series([1.0, 2.0, 4.0, 8.0])


def dfl_p():
    return pd.Series([1.0, 2.0, 4.0, 8.0])


def shf_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def shf_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def gg_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gg_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def cmp_u():
    return (
        rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]}),
        rpd.DataFrame({"a": [1.0, 9.0], "b": [3.0, 8.0]}),
    )


def cmp_p():
    return (
        pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]}),
        pd.DataFrame({"a": [1.0, 9.0], "b": [3.0, 8.0]}),
    )


def tf_u():
    return rpd.Series([1.0, 2.0])


def tf_p():
    return pd.Series([1.0, 2.0])


def gq_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b", "b"], "v": [1.0, 2.0, 3.0, 10.0]}
    )


def gq_p():
    return pd.DataFrame(
        {"g": ["a", "a", "b", "b"], "v": [1.0, 2.0, 3.0, 10.0]}
    )


def app_u():
    return rpd.DataFrame({"a": [1.0, 5.0], "b": [3.0, 2.0]})


def app_p():
    return pd.DataFrame({"a": [1.0, 5.0], "b": [3.0, 2.0]})


# ---------- S.pct_change fill_method / D.pivot_table aggfunc='min' ----------

t("S.pct_change fill_method", lambda: pc_u().pct_change(fill_method="pad"), lambda: pc_p().pct_change(fill_method="pad"))
t("D.pivot_table min", lambda: drep(pvt_u().pivot_table(index="g", columns="k", values="v", aggfunc="min")), lambda: drep(pvt_p().pivot_table(index="g", columns="k", values="v", aggfunc="min")))

# ---------- SGB.corrwith / D.corrwith DF other ----------

t("SGB.corrwith", lambda: srep(gcow_u()[0].groupby([0, 0, 1, 1]).corrwith(gcow_u()[1])), lambda: srep(gcow_p()[0].groupby([0, 0, 1, 1]).corrwith(gcow_p()[1])))
t("D.corrwith DF", lambda: srep_r(dcw_u()[0].corrwith(dcw_u()[1])), lambda: srep_r(dcw_p()[0].corrwith(dcw_p()[1])))

# ---------- S.reindex 时间 ffill / D.ffill limit ----------

def _rmx(f):
    new = pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-04", "2024-01-05"])
    return list(f().reindex(new, method="ffill").values)

t("S.reindex time ffill", lambda: _rmx(rmx_u), lambda: _rmx(rmx_p))
t("D.ffill limit", lambda: drep(ffl_u().ffill(limit=1)), lambda: drep(ffl_p().ffill(limit=1)))

# ---------- S.bfill limit / gb.cumsum ----------

t("S.bfill limit", lambda: srep(bfl_u().bfill(limit=1)), lambda: srep(bfl_p().bfill(limit=1)))
t("gb.cumsum", lambda: srep(csm_u().groupby([0, 0, 1, 1]).cumsum()), lambda: srep(csm_p().groupby([0, 0, 1, 1]).cumsum()))

# ---------- D.sort_values kind / S.nlargest keep='last' ----------

t("D.sort_values kind", lambda: drep(sv_u().sort_values("a", kind="mergesort")), lambda: drep(sv_p().sort_values("a", kind="mergesort")))
t("S.nlargest keep last", lambda: srep(nlg_u().nlargest(2, keep="last")), lambda: srep(nlg_p().nlargest(2, keep="last")))

# ---------- D.nlargest n / S.diff periods=2 ----------

t("D.nlargest n", lambda: drep(nlgd_u().nlargest(2, "a")), lambda: drep(nlgd_p().nlargest(2, "a")))
t("S.diff periods=2", lambda: srep(dfl_u().diff(periods=2)), lambda: srep(dfl_p().diff(periods=2)))

# ---------- D.shift fill_value / gb.get_group ----------

t("D.shift fill_value", lambda: drep(shf_u().shift(1, fill_value=0.0)), lambda: drep(shf_p().shift(1, fill_value=0.0)))
t("gb.get_group", lambda: srep(gg_u().groupby([0, 0, 1, 1]).get_group(1)), lambda: srep(gg_p().groupby([0, 0, 1, 1]).get_group(1)))

# ---------- D.compare 2 列 / S.to_frame name ----------

t("D.compare 2col", lambda: drep(cmp_u()[0].compare(cmp_u()[1])), lambda: drep(cmp_p()[0].compare(cmp_p()[1])))
t("S.to_frame name", lambda: drep(tf_u().to_frame(name="x")), lambda: drep(tf_p().to_frame(name="x")))

# ---------- DGB.quantile 标量 / D.apply raw=True ----------

t("DGB.quantile scalar", lambda: drep(gq_u().groupby("g").quantile(0.25)), lambda: drep(gq_p().groupby("g").quantile(0.25)))
t("D.apply raw", lambda: srep(app_u().apply(lambda a: a.max(), axis=0, raw=True)), lambda: srep(app_p().apply(lambda a: a.max(), axis=0, raw=True)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
