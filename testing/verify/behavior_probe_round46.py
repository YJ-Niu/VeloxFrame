"""第四十六轮行为对照探针：D.align / S.combine / gb.pad-nlargest / D.set_axis / S.rename /
Index.rename / dt.is_month_start-quarter_start-year_start / describe percentiles-include /
S.autocorr / D.sem / skew / read_csv names / to_csv date_format。

用法: .venv/bin/python testing/verify/behavior_probe_round46.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
"""

import io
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

def al_u():
    return rpd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def al_p():
    return pd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def al2_u():
    return rpd.DataFrame({"a": [9.0]}, index=["y"])


def al2_p():
    return pd.DataFrame({"a": [9.0]}, index=["y"])


def cb_u():
    return rpd.Series([1.0, 2.0, 3.0])


def cb_p():
    return pd.Series([1.0, 2.0, 3.0])


def gb_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b", "b"], "v": [1.0, None, 10.0, 20.0]}
    )


def gb_p():
    return pd.DataFrame({"g": ["a", "a", "b", "b"], "v": [1.0, float("nan"), 10.0, 20.0]})


def dtf_u():
    return rpd.Series(
        [datetime(2024, 1, 1), datetime(2024, 3, 15), datetime(2024, 12, 31)]
    )


def dtf_p():
    return pd.Series(
        [datetime(2024, 1, 1), datetime(2024, 3, 15), datetime(2024, 12, 31)]
    )


def dsc_u():
    return rpd.Series([1.0, 2.0, 3.0, 100.0])


def dsc_p():
    return pd.Series([1.0, 2.0, 3.0, 100.0])


def dscd_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": ["x", "y", "z"], "c": [1, 2, 3]}
    )


def dscd_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": ["x", "y", "z"], "c": [1, 2, 3]})


# ---------- D.align ----------

t("D.align", lambda: [drep(x) for x in al_u().align(al2_u())], lambda: [drep(x) for x in al_p().align(al2_p())])

# ---------- S.combine ----------

t("S.combine", lambda: srep(cb_u().combine(cb_u() * 10, lambda s1, s2: s1 if s1 > 1 else s2)), lambda: srep(cb_p().combine(cb_p() * 10, lambda s1, s2: s1 if s1 > 1 else s2)))

# ---------- gb.pad / nlargest ----------

t("gb.pad", lambda: srep(gb_u().groupby("g")["v"].pad()), lambda: srep(gb_p().groupby("g")["v"].pad()))
t("gb.nlargest", lambda: srep(gb_u().groupby("g")["v"].nlargest(1)), lambda: srep(gb_p().groupby("g")["v"].nlargest(1)))

# ---------- D.set_axis / S.rename / Index.rename ----------

t("D.set_axis", lambda: drep(rpd.DataFrame({"a": [1.0]}).set_axis(["c1"])), lambda: drep(pd.DataFrame({"a": [1.0]}).set_axis(["c1"])))
t("S.rename", lambda: srep(rpd.Series([1.0], index=["old"]).rename("new_name")), lambda: srep(pd.Series([1.0], index=["old"]).rename("new_name")))
t("Index.rename", lambda: list(rpd.Index([1, 2]).rename("idx")), lambda: list(pd.Index([1, 2]).rename("idx")))

# ---------- dt.is_month_start / is_quarter_start / is_year_start ----------

t("S.dt.is_month_start", lambda: srep(dtf_u().dt.is_month_start), lambda: srep(dtf_p().dt.is_month_start))
t("S.dt.is_quarter_start", lambda: srep(dtf_u().dt.is_quarter_start), lambda: srep(dtf_p().dt.is_quarter_start))
t("S.dt.is_year_start", lambda: srep(dtf_u().dt.is_year_start), lambda: srep(dtf_p().dt.is_year_start))

# ---------- describe percentiles / include ----------

t("S.describe percentiles", lambda: srep(dsc_u().describe(percentiles=[0.1, 0.9])), lambda: srep(dsc_p().describe(percentiles=[0.1, 0.9])))
t("D.describe include", lambda: drep(dscd_u().describe(include=["int64"])), lambda: drep(dscd_p().describe(include=["int64"])))

# ---------- S.autocorr / D.sem / skew ----------

# autocorr 浮点求和顺序第 16 位差 → round(12) 容差
t("S.autocorr", lambda: round(dsc_u().autocorr(), 12), lambda: round(dsc_p().autocorr(), 12))
t("D.sem", lambda: drep(dscd_u().sem()), lambda: drep(dscd_p().sem()))
t("S.skew", lambda: dsc_u().skew(), lambda: dsc_p().skew())
t("D.skew", lambda: drep(dscd_u().skew()), lambda: drep(dscd_p().skew()))

# ---------- read_csv names ----------

t(
    "read_csv names",
    lambda: drep(rpd.read_csv(io.StringIO("1,x\n2,y\n"), names=["a", "b"])),
    lambda: drep(pd.read_csv(io.StringIO("1,x\n2,y\n"), names=["a", "b"])),
)

# ---------- to_csv date_format ----------

def cdf_u():
    buf = io.StringIO()
    rpd.DataFrame({"d": [datetime(2024, 1, 2, 3, 4)]}).to_csv(buf, date_format="%Y/%m/%d")
    return buf.getvalue()


def cdf_p():
    buf = io.StringIO()
    pd.DataFrame({"d": [datetime(2024, 1, 2, 3, 4)]}).to_csv(buf, date_format="%Y/%m/%d")
    return buf.getvalue()


t("D.to_csv date_format", cdf_u, cdf_p)

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
