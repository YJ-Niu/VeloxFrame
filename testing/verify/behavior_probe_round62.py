"""第六十二轮行为对照探针：D.describe percentiles / S.describe / D.corr /
S.cov other / SGB.std / D.cumsum axis=1 / S.diff periods=2 / D.nunique dropna /
S.cumcount（pd 已移除，双侧 AttributeError 锁）/ gb.first / gb.last /
gb.cumcount / D.transpose / S.rolling apply raw / SGB.count /
D.select_dtypes include / S.to_frame index（双侧 TypeError 锁）/
D.set_axis 列表 axis=1。

用法: .venv/bin/python testing/verify/behavior_probe_round62.py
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

def dsc_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0], "b": [10.0, 20.0, 30.0, 40.0]}
    )


def dsc_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0], "b": [10.0, 20.0, 30.0, 40.0]}
    )


def sdesc_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sdesc_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def corr_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 6.0], "c": [6.0, 5.0, 4.0]}
    )


def corr_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 6.0], "c": [6.0, 5.0, 4.0]}
    )


def scov_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0]),
        rpd.Series([2.0, 1.0, 4.0, 3.0]),
    )


def scov_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0]),
        pd.Series([2.0, 1.0, 4.0, 3.0]),
    )


def gstd_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gstd_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def csa_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [10.0, 20.0]})


def csa_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [10.0, 20.0]})


def sdiff_u():
    return rpd.Series([1.0, 2.0, 4.0, 8.0])


def sdiff_p():
    return pd.Series([1.0, 2.0, 4.0, 8.0])


def nun_u():
    return rpd.DataFrame({"a": [1.0, None], "b": [None, 4.0]})


def nun_p():
    return pd.DataFrame({"a": [1.0, None], "b": [None, 4.0]})


def cc_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def cc_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def gfl_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def gfl_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def tp_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0], "c": [5.0, 6.0]})


def tp_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0], "c": [5.0, 6.0]})


def rap_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def rap_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def gct_u():
    return rpd.Series([1.0, None, 3.0, 4.0])


def gct_p():
    return pd.Series([1.0, None, 3.0, 4.0])


def sdt_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"], "c": [3, 4]})


def sdt_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"], "c": [3, 4]})


def tfi_u():
    return rpd.Series([1.0, 2.0])


def tfi_p():
    return pd.Series([1.0, 2.0])


def sax_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]})


def sax_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]})


# ---------- D.describe percentiles / S.describe ----------

t("D.describe percentiles", lambda: drep(dsc_u().describe(percentiles=[0.1, 0.9])), lambda: drep(dsc_p().describe(percentiles=[0.1, 0.9])))
t("S.describe", lambda: srep(sdesc_u().describe()), lambda: srep(sdesc_p().describe()))

# ---------- D.corr / S.cov other ----------

t("D.corr", lambda: drep(corr_u().corr()), lambda: drep(corr_p().corr()))
t("S.cov other", lambda: scov_u()[0].cov(scov_u()[1]), lambda: scov_p()[0].cov(scov_p()[1]))

# ---------- SGB.std / D.cumsum axis=1 ----------

t("SGB.std", lambda: srep(gstd_u().groupby([0, 0, 1, 1]).std()), lambda: srep(gstd_p().groupby([0, 0, 1, 1]).std()))
t("D.cumsum axis=1", lambda: drep(csa_u().cumsum(axis=1)), lambda: drep(csa_p().cumsum(axis=1)))

# ---------- S.diff periods=2 / D.nunique dropna ----------

t("S.diff periods=2", lambda: srep(sdiff_u().diff(2)), lambda: srep(sdiff_p().diff(2)))
t("D.nunique dropna=False", lambda: srep(nun_u().nunique(dropna=False)), lambda: srep(nun_p().nunique(dropna=False)))

# ---------- S.cumcount（pd 已移除）/ gb.first / gb.last / gb.cumcount ----------

t("S.cumcount", lambda: cc_u().cumcount(), lambda: cc_p().cumcount())
t("gb.first", lambda: srep(gfl_u().groupby([0, 0, 1, 1]).first()), lambda: srep(gfl_p().groupby([0, 0, 1, 1]).first()))
t("gb.last", lambda: srep(gfl_u().groupby([0, 0, 1, 1]).last()), lambda: srep(gfl_p().groupby([0, 0, 1, 1]).last()))
t("gb.cumcount", lambda: srep(cc_u().groupby([0, 0, 1, 1]).cumcount()), lambda: srep(cc_p().groupby([0, 0, 1, 1]).cumcount()))

# ---------- D.transpose / S.rolling apply raw ----------

t("D.transpose", lambda: drep(tp_u().transpose()), lambda: drep(tp_p().transpose()))
t("S.rolling apply raw", lambda: srep(rap_u().rolling(2).apply(lambda x: x.max() - x.min(), raw=True)), lambda: srep(rap_p().rolling(2).apply(lambda x: x.max() - x.min(), raw=True)))

# ---------- SGB.count / D.select_dtypes include ----------

t("SGB.count", lambda: srep(gct_u().groupby([0, 0, 1, 1]).count()), lambda: srep(gct_p().groupby([0, 0, 1, 1]).count()))
t("D.select_dtypes include", lambda: drep(sdt_u().select_dtypes(include=["number"])), lambda: drep(sdt_p().select_dtypes(include=["number"])))

# ---------- S.to_frame index（双侧 TypeError）/ D.set_axis axis=1 ----------

t("S.to_frame index", lambda: tfi_u().to_frame(index=["p", "q"]), lambda: tfi_p().to_frame(index=["p", "q"]))
t("D.set_axis axis=1", lambda: drep(sax_u().set_axis(["x", "y"], axis=1)), lambda: drep(sax_p().set_axis(["x", "y"], axis=1)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
