"""第六十三轮行为对照探针：D.skew / D.kurtosis / S.product（我方缺失）/
D.product（我方缺失）/ gb.product（双侧无锁项）/ S.swapaxes（双侧已移除锁项）/
D.cummax / S.autocorr / D.corrwith Series / S.rolling center /
S.expanding count / D.expanding max / S.ewm com / gb.idxmin 深度 /
D.isin 深度 / S.isin list / D.mode / S.repeat。

用法: .venv/bin/python testing/verify/behavior_probe_round63.py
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

def sk_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 10.0], "b": [5.0, 4.0, 3.0, 2.0]}
    )


def sk_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 10.0], "b": [5.0, 4.0, 3.0, 2.0]}
    )


def kt_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 10.0], "b": [5.0, 4.0, 3.0, 2.0]}
    )


def kt_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 10.0], "b": [5.0, 4.0, 3.0, 2.0]}
    )


def prod_s_u():
    return rpd.Series([1.0, 2.0, 3.0])


def prod_s_p():
    return pd.Series([1.0, 2.0, 3.0])


def prod_d_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 3.0, 4.0]})


def prod_d_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 3.0, 4.0]})


def gprod_u():
    return rpd.Series([1.0, 2.0, 3.0])


def gprod_p():
    return pd.Series([1.0, 2.0, 3.0])


def swx_u():
    return rpd.Series([1.0, 2.0, 3.0])


def swx_p():
    return pd.Series([1.0, 2.0, 3.0])


def cmmx_u():
    return rpd.DataFrame({"a": [1.0, 3.0, 2.0], "b": [4.0, 1.0, 3.0]})


def cmmx_p():
    return pd.DataFrame({"a": [1.0, 3.0, 2.0], "b": [4.0, 1.0, 3.0]})


def ac_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def ac_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def cw_u():
    return (
        rpd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [4.0, 3.0, 2.0, 1.0]}),
        rpd.Series([1.0, 2.0, 3.0, 4.0]),
    )


def cw_p():
    return (
        pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [4.0, 3.0, 2.0, 1.0]}),
        pd.Series([1.0, 2.0, 3.0, 4.0]),
    )


def rc_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def rc_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def epc_u():
    return rpd.Series([1.0, None, 3.0])


def epc_p():
    return pd.Series([1.0, None, 3.0])


def epx_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 1.0]})


def epx_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 1.0]})


def ewc_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def ewc_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def gim_u():
    return rpd.Series([1.0, None, 0.5, 3.0])


def gim_p():
    return pd.Series([1.0, None, 0.5, 3.0])


def di_u():
    return rpd.DataFrame({"a": [1.0, "x"], "b": ["y", 5.0]})


def di_p():
    return pd.DataFrame({"a": [1.0, "x"], "b": ["y", 5.0]})


def si_u():
    return rpd.Series([1.0, "x", 2.0])


def si_p():
    return pd.Series([1.0, "x", 2.0])


def md_u():
    return rpd.DataFrame({"a": [1.0, 1.0, 2.0], "b": [5.0, 6.0, 5.0]})


def md_p():
    return pd.DataFrame({"a": [1.0, 1.0, 2.0], "b": [5.0, 6.0, 5.0]})


def rp_u():
    return rpd.Series([1.0, 2.0])


def rp_p():
    return pd.Series([1.0, 2.0])


# ---------- D.skew / D.kurtosis ----------

t("D.skew", lambda: srep_r(sk_u().skew()), lambda: srep_r(sk_p().skew()))
t("D.kurtosis", lambda: srep_r(kt_u().kurtosis()), lambda: srep_r(kt_p().kurtosis()))

# ---------- S.product / D.product / gb.product（双侧无锁） / S.swapaxes（双侧移除锁） ----------

t("S.product", lambda: prod_s_u().product(), lambda: prod_s_p().product())
t("D.product", lambda: srep(prod_d_u().product()), lambda: srep(prod_d_p().product()))
t("gb.product", lambda: gprod_u().groupby([0, 0, 1]).product(), lambda: gprod_p().groupby([0, 0, 1]).product())
t("S.swapaxes", lambda: swx_u().swapaxes(0), lambda: swx_p().swapaxes(0))

# ---------- D.cummax / S.autocorr ----------

t("D.cummax", lambda: drep(cmmx_u().cummax()), lambda: drep(cmmx_p().cummax()))
t("S.autocorr", lambda: round(ac_u().autocorr(), 10), lambda: round(ac_p().autocorr(), 10))

# ---------- D.corrwith Series / S.rolling center ----------

t("D.corrwith Series", lambda: srep_r(cw_u()[0].corrwith(cw_u()[1])), lambda: srep_r(cw_p()[0].corrwith(cw_p()[1])))
t("S.rolling center", lambda: srep(rc_u().rolling(3, center=True).mean()), lambda: srep(rc_p().rolling(3, center=True).mean()))

# ---------- S.expanding count / D.expanding max ----------

t("S.expanding count", lambda: srep(epc_u().expanding().count()), lambda: srep(epc_p().expanding().count()))
t("D.expanding max", lambda: drep(epx_u().expanding().max()), lambda: drep(epx_p().expanding().max()))

# ---------- S.ewm com / gb.idxmin 深度 ----------

t("S.ewm com", lambda: srep(ewc_u().ewm(com=1).mean()), lambda: srep(ewc_p().ewm(com=1).mean()))
t("gb.idxmin missing", lambda: srep(gim_u().groupby([0, 0, 1, 1]).idxmin()), lambda: srep(gim_p().groupby([0, 0, 1, 1]).idxmin()))

# ---------- D.isin 深度 / S.isin list ----------

t("D.isin mixed", lambda: drep(di_u().isin([1.0, "x", 5.0])), lambda: drep(di_p().isin([1.0, "x", 5.0])))
t("S.isin list", lambda: srep(si_u().isin(["x", 9.0])), lambda: srep(si_p().isin(["x", 9.0])))

# ---------- D.mode / S.repeat ----------

t("D.mode", lambda: drep(md_u().mode()), lambda: drep(md_p().mode()))
t("S.repeat", lambda: srep(rp_u().repeat(2)), lambda: srep(rp_p().repeat(2)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
