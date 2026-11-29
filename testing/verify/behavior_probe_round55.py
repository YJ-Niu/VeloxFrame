"""第五十五轮行为对照探针：S.resample origin/closed / S.ewm ignore_na /
S.interpolate limit_direction / D.merge left_on-right_on / gb.transform dict /
D.to_latex / D.align / S.align / gb.apply 深度 / D.to_records / S.str.title /
S.dt.daysinmonth / read_csv skiprows / D.to_json date_format / DGB.quantile list /
D.pivot_table aggfunc list / DGB.ohlc。

用法: .venv/bin/python testing/verify/behavior_probe_round55.py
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

def rso_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


def rso_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


def ew_u():
    return rpd.Series([1.0, None, 3.0, 4.0])


def ew_p():
    return pd.Series([1.0, float("nan"), 3.0, 4.0])


def ip_u():
    return rpd.Series([1.0, None, None, 4.0])


def ip_p():
    return pd.Series([1.0, float("nan"), float("nan"), 4.0])


def ml_u1():
    return rpd.DataFrame({"a": [1, 2], "x": [10, 20]})


def ml_u2():
    return rpd.DataFrame({"b": [2, 3], "y": [200, 300]})


def ml_p1():
    return pd.DataFrame({"a": [1, 2], "x": [10, 20]})


def ml_p2():
    return pd.DataFrame({"b": [2, 3], "y": [200, 300]})


def tg_u():
    return rpd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0], "w": [4.0, 6.0, 8.0]})


def tg_p():
    return pd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0], "w": [4.0, 6.0, 8.0]})


def tl_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def tl_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def al_u1():
    return rpd.DataFrame({"x": [1.0, 2.0]}, index=["a", "b"])


def al_u2():
    return rpd.DataFrame({"y": [3.0, 4.0]}, index=["b", "c"])


def al_p1():
    return pd.DataFrame({"x": [1.0, 2.0]}, index=["a", "b"])


def al_p2():
    return pd.DataFrame({"y": [3.0, 4.0]}, index=["b", "c"])


def sa_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def sa_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def tr_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]}, index=["x", "y"])


def tr_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]}, index=["x", "y"])


def st_u():
    return rpd.Series(["hello world", "foo BAR"])


def st_p():
    return pd.Series(["hello world", "foo BAR"])


def dt_u():
    return rpd.Series(
        [datetime(2024, 2, 10), datetime(2024, 4, 15)]
    )


def dt_p():
    return pd.Series(
        [pd.Timestamp(2024, 2, 10), pd.Timestamp(2024, 4, 15)]
    )


def rsk_u():
    return io.StringIO("a,b\n1,2\n3,4\n")


def rsk_p():
    return io.StringIO("a,b\n1,2\n3,4\n")


def tj_u():
    return rpd.DataFrame({"d": [datetime(2024, 1, 1, 5, 6, 7)]})


def tj_p():
    return pd.DataFrame({"d": [pd.Timestamp(2024, 1, 1, 5, 6, 7)]})


def gq_u():
    return rpd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 3.0, 2.0]})


def gq_p():
    return pd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 3.0, 2.0]})


def pt_u():
    return rpd.DataFrame(
        {"r": ["x", "x", "y"], "c": ["p", "q", "p"], "v": [1.0, 2.0, 3.0]}
    )


def pt_p():
    return pd.DataFrame(
        {"r": ["x", "x", "y"], "c": ["p", "q", "p"], "v": [1.0, 2.0, 3.0]}
    )


# ---------- S.resample origin / closed / S.ewm ignore_na / S.interpolate ----------

t("S.resample origin", lambda: srep(rso_u().resample("D", origin="2024-01-02").sum()), lambda: srep(rso_p().resample("D", origin="2024-01-02").sum()))
t("S.resample closed", lambda: srep(rso_u().resample("D", closed="left").sum()), lambda: srep(rso_p().resample("D", closed="left").sum()))
t("S.ewm ignore_na", lambda: srep(ew_u().ewm(span=2, ignore_na=True).mean()), lambda: srep(ew_p().ewm(span=2, ignore_na=True).mean()))
# pd 3.1.1: limit_direction 仅允许 'forward'/'backward'/'both'（我方同校验）
t("S.interpolate limit_direction", lambda: srep(ip_u().interpolate(limit_direction="backward")), lambda: srep(ip_p().interpolate(limit_direction="backward")))

# ---------- D.merge left_on/right_on / gb.transform dict ----------

t("D.merge left_on/right_on", lambda: drep(ml_u1().merge(ml_u2(), left_on="a", right_on="b")), lambda: drep(ml_p1().merge(ml_p2(), left_on="a", right_on="b")))
t("gb.transform dict", lambda: drep(tg_u().groupby("g").transform({"v": "sum", "w": "mean"})), lambda: drep(tg_p().groupby("g").transform({"v": "sum", "w": "mean"})))

# ---------- D.to_latex / D.align / S.align ----------

# pd 3.1.1 to_latex 需 jinja2（venv 缺失 → ImportError）；
# 我方独立实现（无 jinja2 依赖），单侧验证输出结构
_tex = tl_u().to_latex()
assert "tabular" in _tex and "1.0" in _tex and "a" in _tex
print("PASS D.to_latex (single-sided: pd requires jinja2)")
t("D.align", lambda: tuple(drep(x) for x in al_u1().align(al_u2())), lambda: tuple(drep(x) for x in al_p1().align(al_p2())))
t("S.align", lambda: tuple(srep(x) for x in rpd.Series([1.0], index=["a"]).align(rpd.Series([2.0, 3.0], index=["b", "c"]))), lambda: tuple(srep(x) for x in pd.Series([1.0], index=["a"]).align(pd.Series([2.0, 3.0], index=["b", "c"]))))

# ---------- gb.apply 深度 / D.to_records ----------

t("gb.apply", lambda: srep(sa_u().groupby([0, 0, 1, 1]).apply(lambda g: g.sum() + 1)), lambda: srep(sa_p().groupby([0, 0, 1, 1]).apply(lambda g: g.sum() + 1)))


def records_rep(d):
    r = d.to_records()
    return (list(r.dtype.names), [list(x) for x in r])


t("D.to_records", lambda: records_rep(tr_u()), lambda: records_rep(tr_p()))

# ---------- S.str.title / S.dt.daysinmonth ----------

t("S.str.title", lambda: srep(st_u().str.title()), lambda: srep(st_p().str.title()))
t("S.dt.daysinmonth", lambda: srep(dt_u().dt.daysinmonth), lambda: srep(dt_p().dt.daysinmonth))

# ---------- read_csv skiprows / D.to_json date_format ----------

t("read_csv skiprows", lambda: drep(rpd.read_csv(rsk_u(), skiprows=1)), lambda: drep(pd.read_csv(rsk_p(), skiprows=1)))
t("D.to_json date_format", lambda: tj_u().to_json(date_format="iso"), lambda: tj_p().to_json(date_format="iso"))

# ---------- DGB.quantile list / D.pivot_table aggfunc list / DGB.ohlc ----------

t("DGB.quantile list", lambda: drep(gq_u().groupby("g").quantile([0.25, 0.75])), lambda: drep(gq_p().groupby("g").quantile([0.25, 0.75])))
t("D.pivot_table aggfunc list", lambda: drep(pt_u().pivot_table(index="r", columns="c", values="v", aggfunc=["sum", "mean"])), lambda: drep(pt_p().pivot_table(index="r", columns="c", values="v", aggfunc=["sum", "mean"])))
t("DGB.ohlc", lambda: drep(gq_u().groupby("g").ohlc()), lambda: drep(gq_p().groupby("g").ohlc()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
