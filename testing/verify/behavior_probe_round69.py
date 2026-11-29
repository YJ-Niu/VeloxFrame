"""第六十九轮行为对照探针：S[list] label 索引（68 轮缺口修复验证 + 缺失锁）/
D.fillna dict 深度 / gb.nunique 深度 / S.quantile 深度 / D.clip 深度 /
S.cumsum None / gb.size 深度 / D.replace to_value / S.str upper /
D.to_records / S.agg list 字符串 / D.describe percentiles 深度 /
gb.transform 深度 / S.to_csv float_format / D.nunique 深度 /
S.rank pct / D.cummin axis=1。

用法: .venv/bin/python testing/verify/behavior_probe_round69.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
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

def slst_u():
    return rpd.Series([10.0, 20.0, 30.0], index=[1, 3, 5])


def slst_p():
    return pd.Series([10.0, 20.0, 30.0], index=[1, 3, 5])


def fdic_u():
    return rpd.DataFrame({"a": [1.0, None], "b": [None, 2.0]})


def fdic_p():
    return pd.DataFrame({"a": [1.0, None], "b": [None, 2.0]})


def gnu_u():
    return rpd.Series(["a", "b", None, "a"])


def gnu_p():
    return pd.Series(["a", "b", None, "a"])


def sqa_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def sqa_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def dcl_u():
    return rpd.DataFrame([[1.0, 4.0], [0.5, 3.5]])


def dcl_p():
    return pd.DataFrame([[1.0, 4.0], [0.5, 3.5]])


def csn_u():
    return rpd.Series([1.0, None, 3.0])


def csn_p():
    return pd.Series([1.0, None, 3.0])


def gsz_u():
    return rpd.Series([1.0, None, 3.0, 4.0])


def gsz_p():
    return pd.Series([1.0, None, 3.0, 4.0])


def drp_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 1.0]})


def drp_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 1.0]})


def sst_u():
    return rpd.Series(["a", "b", "cc"])


def sst_p():
    return pd.Series(["a", "b", "cc"])


def trd_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def trd_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def sagg_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def sagg_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def dds_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0]})


def dds_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0]})


def gtr_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtr_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def tcs_u():
    return rpd.Series([1.234, 2.345])


def tcs_p():
    return pd.Series([1.234, 2.345])


def dnu_u():
    return rpd.DataFrame({"a": ["x", None, "x"]})


def dnu_p():
    return pd.DataFrame({"a": ["x", None, "x"]})


def sra_u():
    return rpd.Series([3.0, 1.0, 2.0])


def sra_p():
    return pd.Series([3.0, 1.0, 2.0])


def dcm_u():
    return rpd.DataFrame([[3.0, 1.0], [2.0, 5.0]])


def dcm_p():
    return pd.DataFrame([[3.0, 1.0], [2.0, 5.0]])


# ---------- S[list] label 索引 / S[list] 缺失锁 ----------

t("S[list] labels", lambda: srep(slst_u()[[3, 1]]), lambda: srep(slst_p()[[3, 1]]))
t("S[list] missing", lambda: slst_u()[[99]], lambda: slst_p()[[99]])

# ---------- D.fillna dict 深度 / gb.nunique 深度 ----------

t("D.fillna dict depth", lambda: drep(fdic_u().fillna({"a": 99.0})), lambda: drep(fdic_p().fillna({"a": 99.0})))
t("gb.nunique depth", lambda: srep(gnu_u().groupby(["x", "x", "y", "x"]).nunique(dropna=False)), lambda: srep(gnu_p().groupby(["x", "x", "y", "x"]).nunique(dropna=False)))

# ---------- S.quantile 深度 / D.clip 深度 ----------

t("S.quantile depth", lambda: sqa_u().quantile(0.25), lambda: sqa_p().quantile(0.25))
t("D.clip depth", lambda: drep_n(dcl_u().clip(lower=1.0, upper=3.0)), lambda: drep_n(dcl_p().clip(lower=1.0, upper=3.0)))

# ---------- S.cumsum None / gb.size 深度 ----------

t("S.cumsum None", lambda: srep(csn_u().cumsum()), lambda: srep(csn_p().cumsum()))
t("gb.size depth", lambda: srep(gsz_u().groupby([0, 0, 1, 1]).size()), lambda: srep(gsz_p().groupby([0, 0, 1, 1]).size()))

# ---------- D.replace to_value / S.str upper ----------

t("D.replace to_value", lambda: drep(drp_u().replace(1.0, 99.0)), lambda: drep(drp_p().replace(1.0, 99.0)))
t("S.str upper", lambda: srep(sst_u().str.upper()), lambda: srep(sst_p().str.upper()))

# ---------- D.to_records / S.agg list 字符串 ----------

t("D.to_records", lambda: trd_u().to_records().tolist(), lambda: trd_p().to_records().tolist())
t("S.agg list str", lambda: srep(sagg_u().agg(["sum", "mean"])), lambda: srep(sagg_p().agg(["sum", "mean"])))

# ---------- D.describe percentiles / gb.transform 深度 ----------

t("D.describe pcts", lambda: drep(dds_u().describe(percentiles=[0.5])), lambda: drep(dds_p().describe(percentiles=[0.5])))
t("gb.transform depth", lambda: srep(gtr_u().groupby([0, 0, 1, 1]).transform(lambda g: g * 2)), lambda: srep(gtr_p().groupby([0, 0, 1, 1]).transform(lambda g: g * 2)))

# ---------- S.to_csv float_format / D.nunique 深度 ----------

t("S.to_csv float_format", lambda: (lambda b: (tcs_u().to_csv(b, float_format="%.1f"), b.getvalue())[1])(io.StringIO()), lambda: (lambda b: (tcs_p().to_csv(b, float_format="%.1f"), b.getvalue())[1])(io.StringIO()))
t("D.nunique depth", lambda: srep(dnu_u().nunique(dropna=False)), lambda: srep(dnu_p().nunique(dropna=False)))

# ---------- S.rank pct / D.cummin axis=1 ----------

t("S.rank pct", lambda: srep_r(sra_u().rank(pct=True)), lambda: srep_r(sra_p().rank(pct=True)))
t("D.cummin axis=1", lambda: drep_n(dcm_u().cummin(axis=1)), lambda: drep_n(dcm_p().cummin(axis=1)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
