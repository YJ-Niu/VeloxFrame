"""第七十九轮行为对照探针：D.replace regex dict（78 轮顺延）/
str.cat 混合 label outer / gb.agg dict 命名深度 / D.to_csv file-like /
S.resample asfreq / D.ffill limit / S.pct_change periods=2 /
gb.ohlc 全缺失组 / D.unstack / S.str.split n / D.corr method='pearson' /
SGB.apply 深度 / D.nsmallest / gb.var / D.melt value_name /
S.rolling min_periods=1 / D.set_axis axis=1 / S.resample ffill。

用法: .venv/bin/python testing/verify/behavior_probe_round79.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: str.cat join='outer' 混合类型 label 按类型分组序
（int/float 组在前值排序，str 组在后值排序：[1,'a'] ∪ ['a',2] → [1,2,'a']）；
D.unstack() 单层列 → Series (MI 索引 (列, 行) 序)；
S.to_markdown pd 需 tabulate（单侧验证面，不入探针）；
S.rolling win_type 需 scipy（阻塞，不入探针）；
S.diff(freq=) 64 轮已锁（不入探针）。
"""

import io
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

def drdg_u():
    return rpd.DataFrame({"a": ["abc", "def"]})


def drdg_p():
    return pd.DataFrame({"a": ["abc", "def"]})


def scmx_u():
    return rpd.Series(["x", "y"], index=[1, "a"])


def scmx_p():
    return pd.Series(["x", "y"], index=[1, "a"])


def scmx2_u():
    return rpd.Series(["p", "q"], index=["a", 2])


def scmx2_p():
    return pd.Series(["p", "q"], index=["a", 2])


def gng_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gng_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dtcs2_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0]})


def dtcs2_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]})


def srasf_u():
    return rpd.Series(
        [1.0, 3.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


def srasf_p():
    return pd.Series(
        [1.0, 3.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


def dfflm_u():
    return rpd.DataFrame({"a": [1.0, None, None, 3.0]})


def dfflm_p():
    return pd.DataFrame({"a": [1.0, None, None, 3.0]})


def spcp_u():
    return rpd.Series([1.0, 2.0, 4.0, 8.0])


def spcp_p():
    return pd.Series([1.0, 2.0, 4.0, 8.0])


def gohl2_u():
    return rpd.Series([1.0, None, None, None])


def gohl2_p():
    return pd.Series([1.0, None, None, None])


def dunst_u():
    return rpd.DataFrame({"x": [1.0, 3.0], "y": [2.0, 4.0]}, index=[1, 2])


def dunst_p():
    return pd.DataFrame({"x": [1.0, 3.0], "y": [2.0, 4.0]}, index=[1, 2])


def splt_u():
    return rpd.Series(["ab", "cd"])


def splt_p():
    return pd.Series(["ab", "cd"])


def dcrp_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [3.0, 2.0, 1.0]})


def dcrp_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [3.0, 2.0, 1.0]})


def gapl_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gapl_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dnsml_u():
    return rpd.DataFrame({"a": [3.0, 1.0, 3.0, 2.0]})


def dnsml_p():
    return pd.DataFrame({"a": [3.0, 1.0, 3.0, 2.0]})


def gvar_u():
    return rpd.Series([1.0, 3.0, 2.0, 10.0])


def gvar_p():
    return pd.Series([1.0, 3.0, 2.0, 10.0])


def dmelt_u():
    return rpd.DataFrame({"id": ["a", "a"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def dmelt_p():
    return pd.DataFrame({"id": ["a", "a"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def srmp_u():
    return rpd.Series([1.0, None, 3.0])


def srmp_p():
    return pd.Series([1.0, None, 3.0])


def dsax_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]})


def dsax_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]})


def srff_u():
    return rpd.Series(
        [1.0, 3.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


def srff_p():
    return pd.Series(
        [1.0, 3.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


# ---------- D.replace regex dict / str.cat 混合 label outer ----------

t("D.replace regex dict", lambda: drep_n(drdg_u().replace({"^a": "X", "^d": "Y"}, regex=True)), lambda: drep_n(drdg_p().replace({"^a": "X", "^d": "Y"}, regex=True)))
t("str.cat mixed outer", lambda: srep(scmx_u().str.cat(scmx2_u(), sep="-", join="outer")), lambda: srep(scmx_p().str.cat(scmx2_p(), sep="-", join="outer")))

# ---------- gb.agg dict 命名 / D.to_csv file-like ----------

t("SGB.agg named dict", lambda: drep_n(gng_u().groupby([0, 0, 1, 1]).agg({"total": "sum", "avg": "mean"})), lambda: drep_n(gng_p().groupby([0, 0, 1, 1]).agg({"total": "sum", "avg": "mean"})))
t("D.to_csv file-like", lambda: (lambda b: (dtcs2_u().to_csv(b), b.getvalue())[1])(io.StringIO()), lambda: (lambda b: (dtcs2_p().to_csv(b), b.getvalue())[1])(io.StringIO()))

# ---------- S.resample asfreq / D.ffill limit ----------

t("S.resample asfreq", lambda: srep(srasf_u().resample("1D").asfreq()), lambda: srep(srasf_p().resample("1D").asfreq()))
t("D.ffill limit", lambda: drep_n(dfflm_u().ffill(limit=1)), lambda: drep_n(dfflm_p().ffill(limit=1)))

# ---------- S.pct_change periods=2 / gb.ohlc 全缺失组 ----------

t("S.pct_change p2", lambda: srep_r(spcp_u().pct_change(periods=2)), lambda: srep_r(spcp_p().pct_change(periods=2)))
t("gb.ohlc all-None group", lambda: drep_n(gohl2_u().groupby([0, 0, 1, 1]).ohlc()), lambda: drep_n(gohl2_p().groupby([0, 0, 1, 1]).ohlc()))

# ---------- D.unstack / S.str.split n ----------

t("D.unstack", lambda: srep(dunst_u().unstack()), lambda: srep(dunst_p().unstack()))
t("S.str.split n", lambda: srep(splt_u().str.split("b", n=1)), lambda: srep(splt_p().str.split("b", n=1)))

# ---------- D.corr pearson / SGB.apply ----------

t("D.corr pearson", lambda: drep_n(dcrp_u().corr(method="pearson")), lambda: drep_n(dcrp_p().corr(method="pearson")))
t("SGB.apply sum", lambda: srep(gapl_u().groupby([0, 0, 1, 1]).apply(lambda g: g.sum())), lambda: srep(gapl_p().groupby([0, 0, 1, 1]).apply(lambda g: g.sum())))

# ---------- D.nsmallest / gb.var ----------

t("D.nsmallest", lambda: drep_n(dnsml_u().nsmallest(2, "a")), lambda: drep_n(dnsml_p().nsmallest(2, "a")))
t("SGB.var", lambda: srep_r(gvar_u().groupby([0, 0, 1, 1]).var()), lambda: srep_r(gvar_p().groupby([0, 0, 1, 1]).var()))

# ---------- D.melt value_name / S.rolling min_periods=1 ----------

t("D.melt value_name", lambda: drep_n(dmelt_u().melt(id_vars="id", value_name="val")), lambda: drep_n(dmelt_p().melt(id_vars="id", value_name="val")))
t("S.rolling mp1", lambda: srep(srmp_u().rolling(2, min_periods=1).sum()), lambda: srep(srmp_p().rolling(2, min_periods=1).sum()))

# ---------- D.set_axis axis=1 / S.resample ffill ----------

t("D.set_axis axis=1", lambda: drep_n(dsax_u().set_axis(["x", "y"], axis=1)), lambda: drep_n(dsax_p().set_axis(["x", "y"], axis=1)))
t("S.resample ffill", lambda: srep(srff_u().resample("1D").ffill()), lambda: srep(srff_p().resample("1D").ffill()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
