"""第八十三轮行为对照探针：SGB.agg first/last skipna=False 精确行为
（82 轮顺延）/ D.stack 乱序行原序（82 轮顺延，乱序 fixture 破区分）/
D.unstack 乱序行 / D.stack MI cols 乱序行 / D.stack MI 三层列（风险项）/
gb.transform list 深度 / D.ffill limit_area='expanding' / gb.ohlc high/low
缺失 / S.str.split expand+n / D.cov 三列默认 mp / SGB.transform 单元素 list /
D.nlargest NA+keep='all' / SGB.std skipna=False+ddof 组合 / D.melt id_vars
列表 / S.rolling '1D' closed='left' / D.bfill limit+limit_area 组合 /
S.resample '3D' label='right'。

用法: .venv/bin/python testing/verify/behavior_probe_round83.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: agg('first', skipna=False) = 首个原始值（含缺失，
g [None,1] → NaN、[3,None] → 3.0）；agg('last', skipna=False) = 末个原始值
（含缺失，g [None,1] → 1.0、[3,None] → NaN）——first/last 不满足 82 轮
"含缺失组 → None" 守卫；D.stack 行序 = 行原序（idx [1,0] → (1,*) 在前）；
S.str.split('', expand=True) 空串 → [''] 单段（col1 NaN 填充）。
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

def gfl_u():
    return rpd.Series([None, 1.0, 3.0, None])


def gfl_p():
    return pd.Series([None, 1.0, 3.0, None])


def dsrs_u():
    return rpd.DataFrame({"a": [3.0, 1.0], "b": [4.0, 2.0]}, index=[1, 0])


def dsrs_p():
    return pd.DataFrame({"a": [3.0, 1.0], "b": [4.0, 2.0]}, index=[1, 0])


def dsrsmi_u():
    return rpd.DataFrame(
        [[3.0, 4.0], [1.0, 2.0]],
        index=[1, 0],
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def dsrsmi_p():
    return pd.DataFrame(
        [[3.0, 4.0], [1.0, 2.0]],
        index=[1, 0],
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def duns_u():
    return rpd.DataFrame({"x": [1.0, 5.0, 2.0], "y": [3.0, 6.0, 4.0]}, index=[2, 0, 1])


def duns_p():
    return pd.DataFrame({"x": [1.0, 5.0, 2.0], "y": [3.0, 6.0, 4.0]}, index=[2, 0, 1])


def dst3c_u():
    return rpd.DataFrame(
        [[1.0, 2.0]],
        columns=pd.MultiIndex.from_tuples([("a", "x", "1"), ("b", "x", "2")]),
    )


def dst3c_p():
    return pd.DataFrame(
        [[1.0, 2.0]],
        columns=pd.MultiIndex.from_tuples([("a", "x", "1"), ("b", "x", "2")]),
    )


def gtr4_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtr4_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dflae_u():
    return rpd.DataFrame({"a": [None, 1.0, None, None]})


def dflae_p():
    return pd.DataFrame({"a": [None, 1.0, None, None]})


def gohl6_u():
    return rpd.Series([1.0, None, 3.0, 10.0])


def gohl6_p():
    return pd.Series([1.0, None, 3.0, 10.0])


def sspn_u():
    return rpd.Series(["a b c"])


def sspn_p():
    return pd.Series(["a b c"])


def dcv3d_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0], "b": [3.0, 2.0, None], "c": [None, 5.0, 6.0]}
    )


def dcv3d_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0], "b": [3.0, 2.0, None], "c": [None, 5.0, 6.0]}
    )


def gtr1_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtr1_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dnlan_u():
    return rpd.DataFrame(
        {"a": [None, 3.0, 3.0, 2.0], "b": [5.0, 1.0, 1.0, 4.0]}
    )


def dnlan_p():
    return pd.DataFrame(
        {"a": [None, 3.0, 3.0, 2.0], "b": [5.0, 1.0, 1.0, 4.0]}
    )


def gstdf_u():
    return rpd.Series([1.0, None, 3.0, 10.0])


def gstdf_p():
    return pd.Series([1.0, None, 3.0, 10.0])


def dmiid_u():
    return rpd.DataFrame({"id": ["a", "b"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def dmiid_p():
    return pd.DataFrame({"id": ["a", "b"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def srcl2_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-01 00:00:00", "2024-01-01 01:00:00", "2024-01-01 02:00:00"]
        ),
    )


def srcl2_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-01 00:00:00", "2024-01-01 01:00:00", "2024-01-01 02:00:00"]
        ),
    )


def dbfl2_u():
    return rpd.DataFrame({"a": [1.0, None, None, 5.0]})


def dbfl2_p():
    return pd.DataFrame({"a": [1.0, None, None, 5.0]})


def sr3dl_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
        ),
    )


def sr3dl_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
        ),
    )


# ---------- SGB.agg first/last skipna=False ----------

t("SGB.agg first skipna=F", lambda: srep(gfl_u().groupby([0, 0, 1, 1]).agg("first", skipna=False)), lambda: srep(gfl_p().groupby([0, 0, 1, 1]).agg("first", skipna=False)))
t("SGB.agg last skipna=F", lambda: srep(gfl_u().groupby([0, 0, 1, 1]).agg("last", skipna=False)), lambda: srep(gfl_p().groupby([0, 0, 1, 1]).agg("last", skipna=False)))

# ---------- D.stack 乱序行 / D.unstack 乱序行 ----------

t("D.stack 乱序行", lambda: srep(dsrs_u().stack()), lambda: srep(dsrs_p().stack()))
t("D.unstack 乱序行", lambda: srep(duns_u().unstack()), lambda: srep(duns_p().unstack()))

# ---------- D.stack MI 乱序行 / D.stack MI 三层列 ----------

t("D.stack MI 乱序行", lambda: drep_n(dsrsmi_u().stack()), lambda: drep_n(dsrsmi_p().stack()))
t("D.stack MI 3级列", lambda: drep_n(dst3c_u().stack()), lambda: drep_n(dst3c_p().stack()))

# ---------- gb.transform list 深度 / D.ffill limit_area expanding ----------

t("SGB.transform list 4fn", lambda: drep_n(gtr4_u().groupby([0, 0, 1, 1]).transform(["count", "mean", "sum", "min"])), lambda: drep_n(gtr4_p().groupby([0, 0, 1, 1]).transform(["count", "mean", "sum", "min"])))
t("D.ffill limit_area expanding", lambda: drep_n(dflae_u().ffill(limit_area="expanding")), lambda: drep_n(dflae_p().ffill(limit_area="expanding")))

# ---------- gb.ohlc high/low 缺失 / S.str.split expand+n ----------

t("gb.ohlc high/low missing", lambda: drep_n(gohl6_u().groupby([0, 0, 1, 1]).ohlc()), lambda: drep_n(gohl6_p().groupby([0, 0, 1, 1]).ohlc()))
t("S.str.split expand+n", lambda: drep_n(sspn_u().str.split(" ", n=1, expand=True)), lambda: drep_n(sspn_p().str.split(" ", n=1, expand=True)))

# ---------- D.cov 三列默认 mp / SGB.transform 单元素 list ----------

t("D.cov 3col default mp", lambda: drep_n(dcv3d_u().cov()), lambda: drep_n(dcv3d_p().cov()))
t("SGB.transform list 1fn", lambda: drep_n(gtr1_u().groupby([0, 0, 1, 1]).transform(["sum"])), lambda: drep_n(gtr1_p().groupby([0, 0, 1, 1]).transform(["sum"])))

# ---------- D.nlargest NA keep=all / SGB.std skipnaF+ddof ----------

t("D.nlargest NA keep=all", lambda: drep_n(dnlan_u().nlargest(2, ["a", "b"], keep="all")), lambda: drep_n(dnlan_p().nlargest(2, ["a", "b"], keep="all")))
t("SGB.std skipnaF ddof0", lambda: srep_r(gstdf_u().groupby([0, 0, 1, 1]).std(ddof=0, skipna=False)), lambda: srep_r(gstdf_p().groupby([0, 0, 1, 1]).std(ddof=0, skipna=False)))

# ---------- D.melt id_vars list / S.rolling '1D' closed=left ----------

t("D.melt id_vars list", lambda: drep_n(dmiid_u().melt(id_vars=["id"])), lambda: drep_n(dmiid_p().melt(id_vars=["id"])))
t("S.rolling 1D closed left", lambda: srep(srcl2_u().rolling("1D", closed="left").sum()), lambda: srep(srcl2_p().rolling("1D", closed="left").sum()))

# ---------- D.bfill limit+area / S.resample '3D' label=right ----------

t("D.bfill limit+area", lambda: drep_n(dbfl2_u().bfill(limit=1, limit_area="inside")), lambda: drep_n(dbfl2_p().bfill(limit=1, limit_area="inside")))
t("S.resample 3D label=right", lambda: srep_r(sr3dl_u().resample("3D", label="right").mean()), lambda: srep_r(sr3dl_p().resample("3D", label="right").mean()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
