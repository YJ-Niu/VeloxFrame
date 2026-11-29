"""第七十五轮行为对照探针：D.asfreq 行为（74 轮记录更正：pd 3.1.1 存在，非超集）/
S.to_timestamp how='end' / gb.ohlc 字符串组键 / D.pivot index 多列（MI）/
S.rolling center / D.corrwith 深度 / S.idxmax 全缺失（ValueError 锁）/
D.drop columns 参数 / S.to_period freq / D.set_index 深度 /
gb.get_group 字符串键 / S.round 负数深度 / D.nlargest keep='all' /
S.align join='inner' / D.stack future_stack=False / gb.median 奇数深度 /
S.to_frame name / D.to_json date_format。

用法: .venv/bin/python testing/verify/behavior_probe_round75.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: S.idxmax 全缺失抛 ValueError "Encountered all NA values"；
D.stack(future_stack=False) 仍可用（新形态 MI 索引）；
S.to_timestamp(how='end') = period 月末（2024-01-31T23:59:59.999999）；
D.asfreq 存在（NDFrame.asfreq，非 2.0 移除）。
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

def dasf_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def dasf_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def stst_u():
    return rpd.Series(
        [1.0, 2.0], index=rpd.PeriodIndex(["2024-01", "2024-02"], freq="M")
    )


def stst_p():
    return pd.Series(
        [1.0, 2.0], index=pd.PeriodIndex(["2024-01", "2024-02"], freq="M")
    )


def gohl_u():
    return rpd.Series([1.0, None, 3.0, 4.0])


def gohl_p():
    return pd.Series([1.0, None, 3.0, 4.0])


def dptmi_u():
    return rpd.DataFrame(
        {
            "g1": ["a", "a", "b"],
            "g2": ["x", "y", "x"],
            "k": ["p", "p", "q"],
            "v": [1.0, 2.0, 3.0],
        }
    )


def dptmi_p():
    return pd.DataFrame(
        {
            "g1": ["a", "a", "b"],
            "g2": ["x", "y", "x"],
            "k": ["p", "p", "q"],
            "v": [1.0, 2.0, 3.0],
        }
    )


def srcl_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def srcl_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def dcor_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [1.0, 3.0, 2.0]})


def dcor_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [1.0, 3.0, 2.0]})


def sima_u():
    return rpd.Series([None, None], index=[5, 6])


def sima_p():
    return pd.Series([None, None], index=[5, 6])


def ddrc_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]})


def ddrc_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]})


def spto_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-15", "2024-02-20"])
    )


def spto_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-15", "2024-02-20"])
    )


def dsin_u():
    return rpd.DataFrame({"a": ["x", "x", "y"], "b": [1.0, 2.0, 3.0]})


def dsin_p():
    return pd.DataFrame({"a": ["x", "x", "y"], "b": [1.0, 2.0, 3.0]})


def ggrp_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def ggrp_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def srnd_u():
    return rpd.Series([12.5, 15.5, 23.5])


def srnd_p():
    return pd.Series([12.5, 15.5, 23.5])


def dnlg_u():
    return rpd.DataFrame({"a": [3.0, 1.0, 3.0, 2.0]})


def dnlg_p():
    return pd.DataFrame({"a": [3.0, 1.0, 3.0, 2.0]})


def saln_u():
    return rpd.Series([1.0, 2.0], index=[0, 1])


def saln_p():
    return pd.Series([1.0, 2.0], index=[0, 1])


def saln2_u():
    return rpd.Series([9.0, 8.0], index=[1, 2])


def saln2_p():
    return pd.Series([9.0, 8.0], index=[1, 2])


def dstk_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]})


def dstk_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]})


def gmed_u():
    return rpd.Series([1.0, 4.0, 7.0])


def gmed_p():
    return pd.Series([1.0, 4.0, 7.0])


def stfr_u():
    return rpd.Series([1.0, 2.0])


def stfr_p():
    return pd.Series([1.0, 2.0])


def dtjs_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0]}, index=pd.DatetimeIndex(["2024-01-01", "2024-02-01"])
    )


def dtjs_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0]}, index=pd.DatetimeIndex(["2024-01-01", "2024-02-01"])
    )


# ---------- D.asfreq 行为 / S.to_timestamp how='end' ----------

t("D.asfreq behavior", lambda: drep(dasf_u().asfreq("1D")), lambda: drep(dasf_p().asfreq("1D")))
t("S.to_timestamp end", lambda: srep(stst_u().to_timestamp(how="end")), lambda: srep(stst_p().to_timestamp(how="end")))

# ---------- gb.ohlc 字符串组键 / D.pivot index 多列 ----------

t("gb.ohlc str keys", lambda: drep_n(gohl_u().groupby(["x", "x", "y", "y"]).ohlc()), lambda: drep_n(gohl_p().groupby(["x", "x", "y", "y"]).ohlc()))
t("D.pivot MI index", lambda: drep(dptmi_u().pivot(index=["g1", "g2"], columns="k", values="v")), lambda: drep(dptmi_p().pivot(index=["g1", "g2"], columns="k", values="v")))

# ---------- S.rolling center / D.corrwith 深度 ----------

t("S.rolling center", lambda: srep_r(srcl_u().rolling(2, center=True).mean()), lambda: srep_r(srcl_p().rolling(2, center=True).mean()))
t("D.corrwith depth", lambda: srep_r(dcor_u().corrwith(rpd.DataFrame({"a": [2.0, 4.0, 6.0], "b": [3.0, 1.0, 2.0]}))), lambda: srep_r(dcor_p().corrwith(pd.DataFrame({"a": [2.0, 4.0, 6.0], "b": [3.0, 1.0, 2.0]}))))

# ---------- S.idxmax 全缺失锁 / D.drop columns ----------

t("S.idxmax all-missing", lambda: sima_u().idxmax(), lambda: sima_p().idxmax())
t("D.drop columns", lambda: drep_n(ddrc_u().drop(columns=["a"])), lambda: drep_n(ddrc_p().drop(columns=["a"])))

# ---------- S.to_period freq / D.set_index 深度 ----------

t("S.to_period M", lambda: srep(spto_u().to_period("M")), lambda: srep(spto_p().to_period("M")))
t("D.set_index depth", lambda: drep_n(dsin_u().set_index("a")), lambda: drep_n(dsin_p().set_index("a")))

# ---------- gb.get_group 字符串键 / S.round 负数 ----------

t("gb.get_group str", lambda: srep(ggrp_u().groupby(["x", "x", "y", "y"]).get_group("y")), lambda: srep(ggrp_p().groupby(["x", "x", "y", "y"]).get_group("y")))
t("S.round negative", lambda: srep_r(srnd_u().round(-1)), lambda: srep_r(srnd_p().round(-1)))

# ---------- D.nlargest keep='all' / S.align join='inner' ----------

t("D.nlargest keep=all", lambda: drep_n(dnlg_u().nlargest(2, "a", keep="all")), lambda: drep_n(dnlg_p().nlargest(2, "a", keep="all")))
t("S.align inner", lambda: tuple(srep(x) for x in saln_u().align(saln2_u(), join="inner")), lambda: tuple(srep(x) for x in saln_p().align(saln2_p(), join="inner")))

# ---------- D.stack fs=False / gb.median 奇数 ----------

t("D.stack fs=False", lambda: drep_n(dstk_u().stack(future_stack=False)), lambda: drep_n(dstk_p().stack(future_stack=False)))
t("gb.median odd", lambda: srep_r(gmed_u().groupby([0, 0, 0]).median()), lambda: srep_r(gmed_p().groupby([0, 0, 0]).median()))

# ---------- S.to_frame name / D.to_json date_format ----------

t("S.to_frame name", lambda: drep(stfr_u().to_frame(name="x")), lambda: drep(stfr_p().to_frame(name="x")))
t("D.to_json iso", lambda: dtjs_u().to_json(date_format="iso"), lambda: dtjs_p().to_json(date_format="iso"))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
