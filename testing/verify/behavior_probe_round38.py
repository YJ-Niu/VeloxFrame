"""第三十八轮行为对照探针：interpolate / D.corr-cov / select_dtypes / to_dict /
set_index 多列 / gb value_counts / combine_first / ewm / explode / melt / stack /
rolling mean / tz_localize。

用法: .venv/bin/python testing/verify/behavior_probe_round38.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
"""

import math
import warnings
from datetime import datetime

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
        rows = [[round(v, 10) if isinstance(v, float) else v for v in row] for row in rows]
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

def ip_u():
    return rpd.Series([1.0, None, 3.0, None, 5.0])


def ip_p():
    return pd.Series([1.0, float("nan"), 3.0, float("nan"), 5.0])


def ipd_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, 4.0]})


def ipd_p():
    return pd.DataFrame({"a": [1.0, float("nan"), 3.0], "b": [float("nan"), 2.0, 4.0]})


def co_u():
    return rpd.DataFrame(
        {"x": [1.0, 2.0, 3.0, 4.0], "y": [2.0, 1.0, 4.0, 3.0], "z": [5.0, 4.0, 3.0, 2.0]}
    )


def co_p():
    return pd.DataFrame(
        {"x": [1.0, 2.0, 3.0, 4.0], "y": [2.0, 1.0, 4.0, 3.0], "z": [5.0, 4.0, 3.0, 2.0]}
    )


def sd_u():
    return rpd.DataFrame({"a": [1, 2], "b": [1.5, 2.5], "c": ["x", "y"]})


def sd_p():
    return pd.DataFrame({"a": [1, 2], "b": [1.5, 2.5], "c": ["x", "y"]})


def si_u():
    return rpd.DataFrame(
        {"g": ["a", "b", "a"], "v": [1, 2, 3], "w": [4.0, 5.0, 6.0]}
    )


def si_p():
    return pd.DataFrame({"g": ["a", "b", "a"], "v": [1, 2, 3], "w": [4.0, 5.0, 6.0]})


def cf_u1():
    return rpd.Series([1.0, None, 3.0], index=[0, 1, 2])


def cf_p1():
    return pd.Series([1.0, float("nan"), 3.0], index=[0, 1, 2])


def cf_u2():
    return rpd.Series([None, 20.0, None], index=[1, 2, 3])


def cf_p2():
    return pd.Series([float("nan"), 20.0, float("nan")], index=[1, 2, 3])


def cfd_u1():
    return rpd.DataFrame({"a": [1.0, None], "b": [None, 2.0]})


def cfd_p1():
    return pd.DataFrame({"a": [1.0, float("nan")], "b": [float("nan"), 2.0]})


def cfd_u2():
    return rpd.DataFrame({"a": [10.0, 20.0], "c": [30.0, 40.0]})


def cfd_p2():
    return pd.DataFrame({"a": [10.0, 20.0], "c": [30.0, 40.0]})


def ew_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def ew_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def ex_u():
    return rpd.DataFrame({"a": [[1, 2], [3]], "b": ["x", "y"]})


def ex_p():
    return pd.DataFrame({"a": [[1, 2], [3]], "b": ["x", "y"]})


def mx_u():
    return rpd.DataFrame({"id": [1, 2], "L": [10, 20], "R": [30, 40]})


def mx_p():
    return pd.DataFrame({"id": [1, 2], "L": [10, 20], "R": [30, 40]})


def st_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def st_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


# ---------- interpolate ----------

t("S.interpolate", lambda: srep(ip_u().interpolate()), lambda: srep(ip_p().interpolate()))

def ipt_u():
    return rpd.Series([1.0, None, 3.0, None, None])


def ipt_p():
    return pd.Series([1.0, float("nan"), 3.0, float("nan"), float("nan")])


t("S.interpolate 尾部nan", lambda: srep(ipt_u().interpolate()), lambda: srep(ipt_p().interpolate()))
t("D.interpolate axis=1", lambda: drep(ipd_u().interpolate(axis=1)), lambda: drep(ipd_p().interpolate(axis=1)))

# ---------- corr / cov 矩阵 ----------

t("D.corr", lambda: drep(co_u().corr()), lambda: drep(co_p().corr()))
t("D.cov", lambda: drep(co_u().cov()), lambda: drep(co_p().cov()))

# ---------- select_dtypes ----------

t("D.select_dtypes number", lambda: drep(sd_u().select_dtypes(include="number")), lambda: drep(sd_p().select_dtypes(include="number")))

# ---------- to_dict ----------

t("S.to_dict", lambda: cf_u1().to_dict(), lambda: cf_p1().to_dict())
t("D.to_dict list", lambda: co_u().to_dict(orient="list"), lambda: co_p().to_dict(orient="list"))

# ---------- set_index / gb value_counts ----------

t("D.set_index 2列", lambda: drep(si_u().set_index(["g", "v"])), lambda: drep(si_p().set_index(["g", "v"])))
t("gb.value_counts", lambda: srep(si_u().groupby("g")["v"].value_counts()), lambda: srep(si_p().groupby("g")["v"].value_counts()))

# ---------- combine_first ----------

t("S.combine_first", lambda: srep(cf_u1().combine_first(cf_u2())), lambda: srep(cf_p1().combine_first(cf_p2())))
t("D.combine_first", lambda: drep(cfd_u1().combine_first(cfd_u2())), lambda: drep(cfd_p1().combine_first(cfd_p2())))

# ---------- ewm ----------

# 注: ewm 公式求和顺序差异导致第 15 位浮点差，用 round(12) 容差比对
def ewrow(f):
    try:
        vals = list(f().values)
        return [round(v, 12) if isinstance(v, float) else v for v in vals]
    except Exception as e:
        return f"<{type(e).__name__}: {e}>"


t("S.ewm mean", lambda: ewrow(lambda: ew_u().ewm(span=2).mean()), lambda: ewrow(lambda: ew_p().ewm(span=2).mean()))

# ---------- explode ----------

t("D.explode", lambda: drep(ex_u().explode("a")), lambda: drep(ex_p().explode("a")))
t("S.explode", lambda: srep(ex_u()["a"].explode()), lambda: srep(ex_p()["a"].explode()))

# ---------- melt ----------

t("D.melt", lambda: drep(mx_u().melt(id_vars="id", value_vars=["L", "R"])), lambda: drep(mx_p().melt(id_vars="id", value_vars=["L", "R"])))

# ---------- stack ----------

t("D.stack", lambda: srep(st_u().stack()), lambda: srep(st_p().stack()))

# ---------- rolling ----------

t("S.rolling mean", lambda: srep(ip_u().rolling(2).mean()), lambda: srep(ip_p().rolling(2).mean()))

# ---------- tz_localize ----------

t("Index.tz_localize", lambda: list(rpd.Index([datetime(2024, 1, 1), datetime(2024, 1, 2)]).tz_localize("UTC")), lambda: list(pd.Index([datetime(2024, 1, 1), datetime(2024, 1, 2)]).tz_localize("UTC")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
