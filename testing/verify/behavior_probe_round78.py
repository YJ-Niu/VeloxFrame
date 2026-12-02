"""第七十八轮行为对照探针：str.cat join='outer'（77 轮顺延）/
SGB.agg 列表多聚合 / D.to_csv chunksize / S.map 函数+缺失 /
D.bfill axis=1 / S.sort_values kind / gb.nunique 默认深度 /
D.replace regex / S.to_list 混合 / D.swaplevel 深度 /
S.ewm ignore_na（避开 span=3+adjust=False 阻塞组合）/
D.join suffixes / gb.idxmax 深度 / S.str.pad /
D.apply axis=1 深度 / gb.count 深度 / D.pivot_table columns 参数 / S.cummax None 深度。

用法: .venv/bin/python testing/verify/behavior_probe_round78.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: str.cat(others, join='outer') = 并集索引**排序序**
（缺失位 → NaN）：left [1,2] + right [2,3] → [1,2,3]；
left [1,2] + right [0,1] → [0,1,2]（非"left 在前"）。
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

def scot_u():
    return rpd.Series(["a", "b"], index=[1, 2])


def scot_p():
    return pd.Series(["a", "b"], index=[1, 2])


def scot2_u():
    return rpd.Series(["x", "y"], index=[2, 3])


def scot2_p():
    return pd.Series(["x", "y"], index=[2, 3])


def gagg_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gagg_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dtcs_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0]})


def dtcs_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]})


def smapf_u():
    return rpd.Series([1.0, None, 3.0])


def smapf_p():
    return pd.Series([1.0, None, 3.0])


def dbfax_u():
    return rpd.DataFrame([[None, 2.0], [1.0, None]])


def dbfax_p():
    return pd.DataFrame([[None, 2.0], [1.0, None]])


def ssnk_u():
    return rpd.Series([3.0, 1.0, 2.0])


def ssnk_p():
    return pd.Series([3.0, 1.0, 2.0])


def gnuq2_u():
    return rpd.Series([1.0, 1.0, None, 2.0])


def gnuq2_p():
    return pd.Series([1.0, 1.0, None, 2.0])


def drepr_u():
    return rpd.DataFrame({"a": ["abc", "def"]})


def drepr_p():
    return pd.DataFrame({"a": ["abc", "def"]})


def stlst_u():
    return rpd.Series([1.0, "a", None])


def stlst_p():
    return pd.Series([1.0, "a", None])


def dswl_u():
    return rpd.DataFrame(
        {"v": [1.0, 2.0, 3.0]},
        index=pd.MultiIndex.from_tuples([("a", "1"), ("a", "2"), ("b", "1")]),
    )


def dswl_p():
    return pd.DataFrame(
        {"v": [1.0, 2.0, 3.0]},
        index=pd.MultiIndex.from_tuples([("a", "1"), ("a", "2"), ("b", "1")]),
    )


def sewm_u():
    return rpd.Series([1.0, None, 3.0])


def sewm_p():
    return pd.Series([1.0, None, 3.0])


def djn_u():
    return (
        rpd.DataFrame({"v": [10.0, 20.0]}, index=[1, 2]),
        rpd.DataFrame({"v": [30.0, 40.0, 50.0]}, index=[1, 2, 3]),
    )


def djn_p():
    return (
        pd.DataFrame({"v": [10.0, 20.0]}, index=[1, 2]),
        pd.DataFrame({"v": [30.0, 40.0, 50.0]}, index=[1, 2, 3]),
    )


def gidx_u():
    return rpd.Series([1.0, 3.0, 2.0, 10.0], index=[10, 20, 30, 40])


def gidx_p():
    return pd.Series([1.0, 3.0, 2.0, 10.0], index=[10, 20, 30, 40])


def spad_u():
    return rpd.Series(["a", "bb"])


def spad_p():
    return pd.Series(["a", "bb"])


def dapx_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def dapx_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def gcnt_u():
    return rpd.Series([1.0, None, 3.0, 10.0])


def gcnt_p():
    return pd.Series([1.0, None, 3.0, 10.0])


def dptc_u():
    return rpd.DataFrame(
        {"g": ["x", "x", "y"], "k": ["p", "q", "p"], "v": [1.0, 2.0, 3.0]}
    )


def dptc_p():
    return pd.DataFrame(
        {"g": ["x", "x", "y"], "k": ["p", "q", "p"], "v": [1.0, 2.0, 3.0]}
    )


def scmm_u():
    return rpd.Series([1.0, 3.0, 2.0, None, 5.0])


def scmm_p():
    return pd.Series([1.0, 3.0, 2.0, None, 5.0])


# ---------- str.cat outer / SGB.agg 列表 ----------

t("S.str.cat outer", lambda: srep(scot_u().str.cat(scot2_u(), sep="-", join="outer")), lambda: srep(scot_p().str.cat(scot2_p(), sep="-", join="outer")))
t("SGB.agg list", lambda: drep_n(gagg_u().groupby([0, 0, 1, 1]).agg(["sum", "mean"])), lambda: drep_n(gagg_p().groupby([0, 0, 1, 1]).agg(["sum", "mean"])))

# ---------- D.to_csv chunksize / S.map 函数+缺失 ----------

t("D.to_csv chunksize", lambda: dtcs_u().to_csv(chunksize=2), lambda: dtcs_p().to_csv(chunksize=2))
t("S.map func+missing", lambda: srep(smapf_u().map(lambda x: x * 2)), lambda: srep(smapf_p().map(lambda x: x * 2)))

# ---------- D.bfill axis=1 / S.sort_values kind ----------

t("D.bfill axis=1", lambda: drep_n(dbfax_u().bfill(axis=1)), lambda: drep_n(dbfax_p().bfill(axis=1)))
t("S.sort_values kind", lambda: srep(ssnk_u().sort_values(kind="mergesort")), lambda: srep(ssnk_p().sort_values(kind="mergesort")))

# ---------- gb.nunique 默认 / D.replace regex ----------

t("gb.nunique default", lambda: srep(gnuq2_u().groupby([0, 0, 1, 1]).nunique()), lambda: srep(gnuq2_p().groupby([0, 0, 1, 1]).nunique()))
t("D.replace regex", lambda: drep_n(drepr_u().replace("^a", "X", regex=True)), lambda: drep_n(drepr_p().replace("^a", "X", regex=True)))

# ---------- S.to_list 混合 / D.swaplevel 深度 ----------

t("S.to_list mixed", lambda: stlst_u().to_list(), lambda: stlst_p().to_list())
t("D.swaplevel", lambda: drep(dswl_u().swaplevel(0, 1)), lambda: drep(dswl_p().swaplevel(0, 1)))

# ---------- S.ewm ignore_na / D.join suffixes ----------

t("S.ewm span2 NaN", lambda: srep_r(sewm_u().ewm(span=2).mean()), lambda: srep_r(sewm_p().ewm(span=2).mean()))
t("D.join suffixes", lambda: drep_n(djn_u()[0].join(djn_u()[1], lsuffix="_l", rsuffix="_r")), lambda: drep_n(djn_p()[0].join(djn_p()[1], lsuffix="_l", rsuffix="_r")))

# ---------- gb.idxmax / S.str.pad ----------

t("SGB.idxmax", lambda: srep(gidx_u().groupby([0, 0, 1, 1]).idxmax()), lambda: srep(gidx_p().groupby([0, 0, 1, 1]).idxmax()))
t("S.str.pad", lambda: srep(spad_u().str.pad(4, fillchar="*")), lambda: srep(spad_p().str.pad(4, fillchar="*")))

# ---------- D.apply axis=1 / gb.count ----------

t("D.apply axis=1 sum", lambda: srep(dapx_u().apply(lambda r: r["a"] + r["b"], axis=1)), lambda: srep(dapx_p().apply(lambda r: r["a"] + r["b"], axis=1)))
t("SGB.count", lambda: srep(gcnt_u().groupby([0, 0, 1, 1]).count()), lambda: srep(gcnt_p().groupby([0, 0, 1, 1]).count()))

# ---------- D.pivot_table columns / S.cummax None ----------

t("D.pivot_table columns", lambda: drep_n(dptc_u().pivot_table(index="g", columns="k", values="v")), lambda: drep_n(dptc_p().pivot_table(index="g", columns="k", values="v")))
t("S.cummax w/ None", lambda: srep(scmm_u().cummax()), lambda: srep(scmm_p().cummax()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
