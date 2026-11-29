"""第六十七轮行为对照探针：S.interpolate linear / D.interpolate limit /
gb.sem ddof=0 / D.idxmin axis=1 / S.resample 2D / D.resample closed/label /
gb.ohlc SGB / S.set_axis / gb.rank pct / D.rename index /
S.sort_index key / D.mask 深度 / gb.idxmax 全缺失（ValueError 锁）/
D.swaplevel axis=1 / S.duplicated keep='last' / D.drop columns /
gb.idxmin 全缺失（ValueError 锁）/ D.idxmax axis=1。

用法: .venv/bin/python testing/verify/behavior_probe_round67.py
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

def ipol_u():
    return rpd.Series([1.0, None, None, 4.0])


def ipol_p():
    return pd.Series([1.0, None, None, 4.0])


def dipol_u():
    return rpd.DataFrame({"a": [1.0, None, None, 4.0]})


def dipol_p():
    return pd.DataFrame({"a": [1.0, None, None, 4.0]})


def gsem_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gsem_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dimx_u():
    return rpd.DataFrame({"a": [3.0, 1.0], "b": [1.0, 2.0]})


def dimx_p():
    return pd.DataFrame({"a": [3.0, 1.0], "b": [1.0, 2.0]})


def rs2_u():
    idx = ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
    return rpd.Series([1.0, 2.0, 3.0, 4.0], index=pd.DatetimeIndex(idx))


def rs2_p():
    idx = ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
    return pd.Series([1.0, 2.0, 3.0, 4.0], index=pd.DatetimeIndex(idx))


def rscl_u():
    idx = ["2024-01-01", "2024-01-01", "2024-01-02"]
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=pd.DatetimeIndex(idx))


def rscl_p():
    idx = ["2024-01-01", "2024-01-01", "2024-01-02"]
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=pd.DatetimeIndex(idx))


def gohlc_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gohlc_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sset_u():
    return rpd.Series([1.0, 2.0])


def sset_p():
    return pd.Series([1.0, 2.0])


def grk_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def grk_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def drnm_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def drnm_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def skey_u():
    return rpd.Series([10.0, 20.0, 30.0], index=[3, 1, 2])


def skey_p():
    return pd.Series([10.0, 20.0, 30.0], index=[3, 1, 2])


def dmsk_u():
    return rpd.DataFrame({"a": [1.0, 3.0], "b": [2.0, 4.0]})


def dmsk_p():
    return pd.DataFrame({"a": [1.0, 3.0], "b": [2.0, 4.0]})


def gimax_u():
    return rpd.Series([None, None, 3.0, 4.0])


def gimax_p():
    return pd.Series([None, None, 3.0, 4.0])


def dswax_u():
    # 构造器路径 MI 列被字符串化（已知架构偏差 ⑥）；
    # 用 pivot_table(aggfunc=list) 机制生成 2 级 MI 列
    df = rpd.DataFrame(
        {"g": ["x", "x", "y"], "v": [1.0, 2.0, 3.0], "x": [5.0, 6.0, 7.0]}
    )
    return df.pivot_table(index="v", columns="g", values="x", aggfunc=["sum", "mean"])


def dswax_p():
    df = pd.DataFrame(
        {"g": ["x", "x", "y"], "v": [1.0, 2.0, 3.0], "x": [5.0, 6.0, 7.0]}
    )
    return df.pivot_table(index="v", columns="g", values="x", aggfunc=["sum", "mean"])


def sdup_u():
    return rpd.Series([1.0, 2.0, 1.0, 2.0])


def sdup_p():
    return pd.Series([1.0, 2.0, 1.0, 2.0])


def ddrop_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0], "c": [5.0, 6.0]})


def ddrop_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0], "c": [5.0, 6.0]})


def gimin_u():
    return rpd.Series([None, None, 3.0, 4.0])


def gimin_p():
    return pd.Series([None, None, 3.0, 4.0])


def dmxax_u():
    return rpd.DataFrame({"a": [3.0, 1.0], "b": [1.0, 2.0]})


def dmxax_p():
    return pd.DataFrame({"a": [3.0, 1.0], "b": [1.0, 2.0]})


# ---------- S.interpolate linear / D.interpolate limit ----------

t("S.interpolate linear", lambda: srep(ipol_u().interpolate()), lambda: srep(ipol_p().interpolate()))
t("D.interpolate limit", lambda: drep(dipol_u().interpolate(limit=1)), lambda: drep(dipol_p().interpolate(limit=1)))

# ---------- gb.sem ddof=0 / D.idxmin axis=1 ----------

t("gb.sem ddof=0", lambda: srep(gsem_u().groupby([0, 0, 1, 1]).sem(ddof=0)), lambda: srep(gsem_p().groupby([0, 0, 1, 1]).sem(ddof=0)))
t("D.idxmin axis=1", lambda: srep(dimx_u().idxmin(axis=1)), lambda: srep(dimx_p().idxmin(axis=1)))

# ---------- S.resample 2D / D.resample closed/label ----------

t("S.resample 2D", lambda: srep(rs2_u().resample("2D").sum()), lambda: srep(rs2_p().resample("2D").sum()))
t("D.resample closed right", lambda: drep(rscl_u().resample("1D", closed="right", label="right").sum()), lambda: drep(rscl_p().resample("1D", closed="right", label="right").sum()))

# ---------- gb.ohlc SGB / S.set_axis ----------

t("gb.ohlc SGB", lambda: drep(gohlc_u().groupby([0, 0, 1, 1]).ohlc()), lambda: drep(gohlc_p().groupby([0, 0, 1, 1]).ohlc()))
t("S.set_axis", lambda: srep(sset_u().set_axis(["a", "b"])), lambda: srep(sset_p().set_axis(["a", "b"])))

# ---------- gb.rank pct / D.rename index ----------

t("gb.rank pct", lambda: srep(grk_u().groupby([0, 0, 1, 1]).rank(pct=True)), lambda: srep(grk_p().groupby([0, 0, 1, 1]).rank(pct=True)))
t("D.rename index", lambda: drep(drnm_u().rename(index={0: "r0", 1: "r1"})), lambda: drep(drnm_p().rename(index={0: "r0", 1: "r1"})))

# ---------- S.sort_index key / D.mask 深度 ----------

t("S.sort_index key", lambda: srep(skey_u().sort_index(key=lambda x: x * 2)), lambda: srep(skey_p().sort_index(key=lambda x: x * 2)))
t("D.mask depth", lambda: drep(dmsk_u().mask(dmsk_u() > 2, 0.0)), lambda: drep(dmsk_p().mask(dmsk_p() > 2, 0.0)))

# ---------- gb.idxmax 全缺失锁 / D.swaplevel axis=1 ----------

t("gb.idxmax all-missing", lambda: gimax_u().groupby([0, 0, 1, 1]).idxmax(), lambda: gimax_p().groupby([0, 0, 1, 1]).idxmax())
t("D.swaplevel axis=1", lambda: drep(dswax_u().swaplevel(axis=1)), lambda: drep(dswax_p().swaplevel(axis=1)))

# ---------- S.duplicated keep / D.drop columns ----------

t("S.duplicated last", lambda: srep(sdup_u().duplicated(keep="last")), lambda: srep(sdup_p().duplicated(keep="last")))
t("D.drop columns", lambda: drep(ddrop_u().drop(columns="a")), lambda: drep(ddrop_p().drop(columns="a")))

# ---------- gb.idxmin 全缺失锁 / D.idxmax axis=1 ----------

t("gb.idxmin all-missing", lambda: gimin_u().groupby([0, 0, 1, 1]).idxmin(), lambda: gimin_p().groupby([0, 0, 1, 1]).idxmin())
t("D.idxmax axis=1", lambda: srep(dmxax_u().idxmax(axis=1)), lambda: srep(dmxax_p().idxmax(axis=1)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
