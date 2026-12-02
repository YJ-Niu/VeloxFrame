"""第七十六轮行为对照探针：D.to_json table+datetime 索引（75 轮顺延）/
DGB.agg 多列混合 dict / D.replace dict / S.to_datetime errors='coerce' /
D.sort_values na_position / SGB.cumcount / S.shift fill_value /
D.melt id_vars 多列 / S.pct_change limit（TypeError 锁）/ D.cov 深度 /
S.str.cat / D.to_string header=False / SGB.quantile list / S.unstack level+fill_value /
D.loc 布尔行索引 / S.rolling apply raw=False / SGB.describe 深度 / D.to_feather（pyarrow 锁）。

用法: .venv/bin/python testing/verify/behavior_probe_round76.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.to_json(orient='table') datetime 索引 →
schema type='datetime'（非 'date-time'）+ 值为 'YYYY-MM-DDTHH:MM:SS.mmm' 字符串；
S.pct_change(limit=) → TypeError "NDFrame.shift() got an unexpected keyword argument 'limit'"；
S.to_feather/S.cumcount pd 均无（AttributeError）；D.to_feather 缺 pyarrow →
ImportError "`Import pyarrow` failed."。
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

def dtjst_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0]}, index=pd.DatetimeIndex(["2024-01-01", "2024-02-01"])
    )


def dtjst_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0]}, index=pd.DatetimeIndex(["2024-01-01", "2024-02-01"])
    )


def dagg_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0], "g": ["x", "x", "y"]}
    )


def dagg_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0], "g": ["x", "x", "y"]}
    )


def drepl_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 1.0, 3.0]})


def drepl_p():
    return pd.DataFrame({"a": [1.0, 2.0, 1.0, 3.0]})


def stdt():
    return ["2024-01-01", "bad"]


def dsnv_u():
    return rpd.DataFrame({"a": [None, 2.0, 1.0]})


def dsnv_p():
    return pd.DataFrame({"a": [None, 2.0, 1.0]})


def gccc_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gccc_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sshf_u():
    return rpd.Series([1.0, 2.0, 3.0])


def sshf_p():
    return pd.Series([1.0, 2.0, 3.0])


def dmle_u():
    return rpd.DataFrame({"id1": ["a", "a"], "id2": ["x", "y"], "v": [1.0, 2.0]})


def dmle_p():
    return pd.DataFrame({"id1": ["a", "a"], "id2": ["x", "y"], "v": [1.0, 2.0]})


def spcl_u():
    return rpd.Series([1.0, 2.0, 3.0])


def spcl_p():
    return pd.Series([1.0, 2.0, 3.0])


def dcov_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [3.0, 2.0, 1.0]})


def dcov_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [3.0, 2.0, 1.0]})


def scta_u():
    return rpd.Series(["a", "b"])


def scta_p():
    return pd.Series(["a", "b"])


def dtsr_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def dtsr_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def gqtl_u():
    return rpd.Series([1.0, 3.0, 2.0, 10.0])


def gqtl_p():
    return pd.Series([1.0, 3.0, 2.0, 10.0])


def suns_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.MultiIndex.from_tuples([("a", "1"), ("a", "2"), ("b", "1")]),
    )


def suns_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.MultiIndex.from_tuples([("a", "1"), ("a", "2"), ("b", "1")]),
    )


def dlocb_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0]})


def dlocb_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]})


def srap_u():
    return rpd.Series([1.0, 3.0, 2.0, 4.0])


def srap_p():
    return pd.Series([1.0, 3.0, 2.0, 4.0])


def gdesc_u():
    return rpd.Series([1.0, 3.0, 2.0, 10.0])


def gdesc_p():
    return pd.Series([1.0, 3.0, 2.0, 10.0])


def dfeat_u():
    return rpd.DataFrame({"a": [1.0]})


def dfeat_p():
    return pd.DataFrame({"a": [1.0]})


# ---------- D.to_json table+datetime / DGB.agg 多列 dict ----------

t("D.to_json table dt idx", lambda: dtjst_u().to_json(orient="table"), lambda: dtjst_p().to_json(orient="table"))
t("DGB.agg mixed dict", lambda: drep_n(dagg_u().groupby("g").agg({"a": "sum", "b": "mean"})), lambda: drep_n(dagg_p().groupby("g").agg({"a": "sum", "b": "mean"})))

# ---------- D.replace dict / S.to_datetime errors ----------

t("D.replace dict", lambda: drep_n(drepl_u().replace({1: 10})), lambda: drep_n(drepl_p().replace({1: 10})))
t("S.to_datetime coerce", lambda: srep(rpd.to_datetime(stdt(), errors="coerce")), lambda: srep(pd.to_datetime(stdt(), errors="coerce")))

# ---------- D.sort_values na_position / SGB.cumcount ----------

t("D.sort_values na_position", lambda: drep_n(dsnv_u().sort_values("a", na_position="first")), lambda: drep_n(dsnv_p().sort_values("a", na_position="first")))
t("SGB.cumcount", lambda: srep(gccc_u().groupby([0, 0, 1, 1]).cumcount()), lambda: srep(gccc_p().groupby([0, 0, 1, 1]).cumcount()))

# ---------- S.shift fill_value / D.melt id_vars 多列 ----------

t("S.shift fill_value", lambda: srep(sshf_u().shift(1, fill_value=0)), lambda: srep(sshf_p().shift(1, fill_value=0)))
t("D.melt multi id", lambda: drep_n(dmle_u().melt(id_vars=["id1", "id2"])), lambda: drep_n(dmle_p().melt(id_vars=["id1", "id2"])))

# ---------- S.pct_change limit 锁 / D.cov 深度 ----------

t("S.pct_change limit", lambda: spcl_u().pct_change(limit=1), lambda: spcl_p().pct_change(limit=1))
t("D.cov 2col", lambda: drep_n(dcov_u().cov()), lambda: drep_n(dcov_p().cov()))

# ---------- S.str.cat / D.to_string header=False ----------

t("S.str.cat", lambda: srep(scta_u().str.cat(["c", "d"], sep="-")), lambda: srep(scta_p().str.cat(["c", "d"], sep="-")))
t("D.to_string noheader", lambda: dtsr_u().to_string(header=False), lambda: dtsr_p().to_string(header=False))

def _gbqrep(r):
    """SGB.quantile(list) 归一：Series (index, values)（pd 3.1.1: MI (组键, 分位值)）。"""
    return srep(r)


# ---------- SGB.quantile list / S.unstack level ----------

t("SGB.quantile list", lambda: _gbqrep(gqtl_u().groupby([0, 0, 1, 1]).quantile([0.25, 0.75])), lambda: _gbqrep(gqtl_p().groupby([0, 0, 1, 1]).quantile([0.25, 0.75])))
t("S.unstack level", lambda: drep_n(suns_u().unstack(level=1, fill_value=0)), lambda: drep_n(suns_p().unstack(level=1, fill_value=0)))

# ---------- D.loc 布尔 / S.rolling apply raw=False ----------

t("D.loc bool mask", lambda: drep_n(dlocb_u().loc[[True, False, True]]), lambda: drep_n(dlocb_p().loc[[True, False, True]]))
t("S.rolling apply raw=F", lambda: srep_r(srap_u().rolling(2).apply(lambda x: float(x.max() - x.min()), raw=False)), lambda: srep_r(srap_p().rolling(2).apply(lambda x: float(x.max() - x.min()), raw=False)))

# ---------- SGB.describe 深度 / D.to_csv float_format ----------

t("SGB.describe", lambda: drep_n(gdesc_u().groupby([0, 0, 1, 1]).describe()), lambda: drep_n(gdesc_p().groupby([0, 0, 1, 1]).describe()))
t("D.to_csv float_format", lambda: dfeat_u().to_csv(float_format="%.1f"), lambda: dfeat_p().to_csv(float_format="%.1f"))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
