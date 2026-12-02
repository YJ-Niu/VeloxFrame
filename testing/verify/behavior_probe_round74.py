"""第七十四轮行为对照探针：DGB 键数组 __getitem__（73 轮顺延）/ DGB.size 列模式 /
S.to_dict int 键 / D.to_dict orient='records' / SGB.first as_index（TypeError 锁）/
D.resample asfreq / D.reindex method='ffill' / D.query and 深度 /
S.str.len / D.eval 赋值 / S.duplicated keep='last' / gb.transform('sum') /
S.map None 值 / D.merge inner / S.reindex str 索引 / D.fillna dict+limit /
gb.nunique(dropna=False) 数值 / D.to_csv float_format。

用法: .venv/bin/python testing/verify/behavior_probe_round74.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: SGB.first(as_index=) 抛 TypeError
"GroupBy.first() got an unexpected keyword argument 'as_index'"；
Resample.asfreq 要求唯一 datetime 索引（缺失桶补 NaN 行，重复 label 抛
ValueError "cannot reindex on an axis with duplicate labels"）。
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

def dgk2_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 10.0], "b": [1.0, 1.0, 2.0, 2.0]},
        index=[10, 20, 30, 40],
    )


def dgk2_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 10.0], "b": [1.0, 1.0, 2.0, 2.0]},
        index=[10, 20, 30, 40],
    )


def dgsz_u():
    return rpd.DataFrame({"g": ["x", "x", "y"], "v": [1.0, 2.0, 3.0]})


def dgsz_p():
    return pd.DataFrame({"g": ["x", "x", "y"], "v": [1.0, 2.0, 3.0]})


def std2_u():
    return rpd.Series([1.0, 2.0], index=[10, 20])


def std2_p():
    return pd.Series([1.0, 2.0], index=[10, 20])


def dtd2_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def dtd2_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def gfai_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gfai_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def drsf_u():
    return rpd.DataFrame(
        {"a": [1.0, 3.0]},
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"]),
    )


def drsf_p():
    return pd.DataFrame(
        {"a": [1.0, 3.0]},
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"]),
    )


def drxm_u():
    return rpd.DataFrame([[1.0, 2.0], [3.0, 4.0]], index=[1, 3])


def drxm_p():
    return pd.DataFrame([[1.0, 2.0], [3.0, 4.0]], index=[1, 3])


def dqry_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [3.0, 2.0, 1.0]})


def dqry_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [3.0, 2.0, 1.0]})


def ssln_u():
    return rpd.Series(["ab", "c"])


def ssln_p():
    return pd.Series(["ab", "c"])


def devl_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def devl_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def sddp_u():
    return rpd.Series([1.0, 2.0, 1.0, 3.0])


def sddp_p():
    return pd.Series([1.0, 2.0, 1.0, 3.0])


def gtrf_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrf_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def smap_u():
    return rpd.Series([1.0, 2.0])


def smap_p():
    return pd.Series([1.0, 2.0])


def dmrge_u():
    return (
        rpd.DataFrame({"k": [1, 2], "a": [10.0, 20.0]}),
        rpd.DataFrame({"k": [2, 3], "b": [200.0, 300.0]}),
    )


def dmrge_p():
    return (
        pd.DataFrame({"k": [1, 2], "a": [10.0, 20.0]}),
        pd.DataFrame({"k": [2, 3], "b": [200.0, 300.0]}),
    )


def srxs_u():
    return rpd.Series([1.0, 3.0], index=["a", "c"])


def srxs_p():
    return pd.Series([1.0, 3.0], index=["a", "c"])


def dflal_u():
    return rpd.DataFrame({"a": [None, None, 3.0], "b": [None, 1.0, 2.0]})


def dflal_p():
    return pd.DataFrame({"a": [None, None, 3.0], "b": [None, 1.0, 2.0]})


def gnuq_u():
    return rpd.Series([1.0, 1.0, None, 2.0])


def gnuq_p():
    return pd.Series([1.0, 1.0, None, 2.0])


def dtcf_u():
    return rpd.DataFrame({"a": [1.234, 2.345]})


def dtcf_p():
    return pd.DataFrame({"a": [1.234, 2.345]})


# ---------- DGB 键数组 __getitem__（73 轮顺延）/ DGB.size 列模式 ----------

t("DGB key-array getitem", lambda: srep(dgk2_u().groupby(["x", "x", "y", "y"])["a"].sum()), lambda: srep(dgk2_p().groupby(["x", "x", "y", "y"])["a"].sum()))
t("DGB.size col", lambda: srep(dgsz_u().groupby("g").size()), lambda: srep(dgsz_p().groupby("g").size()))

# ---------- S.to_dict int 键 / D.to_dict orient='records' ----------

t("S.to_dict int keys", lambda: std2_u().to_dict(), lambda: std2_p().to_dict())
t("D.to_dict records", lambda: dtd2_u().to_dict(orient="records"), lambda: dtd2_p().to_dict(orient="records"))

# ---------- SGB.first as_index 锁 / D.resample asfreq ----------

t("SGB.first as_index", lambda: gfai_u().groupby([0, 0, 1, 1]).first(as_index=1), lambda: gfai_p().groupby([0, 0, 1, 1]).first(as_index=1))
t("D.resample asfreq", lambda: drep(drsf_u().resample("1D").asfreq()), lambda: drep(drsf_p().resample("1D").asfreq()))

# ---------- D.reindex method='ffill' / D.query and 深度 ----------

t("D.reindex ffill", lambda: drep_n(drxm_u().reindex([1, 2, 3, 5], method="ffill")), lambda: drep_n(drxm_p().reindex([1, 2, 3, 5], method="ffill")))
t("D.query and", lambda: drep(dqry_u().query("a > 1 and b < 4")), lambda: drep(dqry_p().query("a > 1 and b < 4")))

# ---------- S.str.len / D.eval 赋值 ----------

t("S.str.len", lambda: srep(ssln_u().str.len()), lambda: srep(ssln_p().str.len()))
t("D.eval assign", lambda: (lambda d: (d.eval("c = a + b"), drep(d))[1])(devl_u()), lambda: (lambda d: (d.eval("c = a + b"), drep(d))[1])(devl_p()))

# ---------- S.duplicated keep='last' / gb.transform('sum') ----------

t("S.duplicated keep=last", lambda: srep(sddp_u().duplicated(keep="last")), lambda: srep(sddp_p().duplicated(keep="last")))
t("gb.transform sum", lambda: srep(gtrf_u().groupby([0, 0, 1, 1]).transform("sum")), lambda: srep(gtrf_p().groupby([0, 0, 1, 1]).transform("sum")))

# ---------- S.map None 值 / D.merge inner ----------

t("S.map None value", lambda: srep(smap_u().map({1: 2, 2: None})), lambda: srep(smap_p().map({1: 2, 2: None})))
t("D.merge inner", lambda: drep_n(dmrge_u()[0].merge(dmrge_u()[1], on="k")), lambda: drep_n(dmrge_p()[0].merge(dmrge_p()[1], on="k")))

# ---------- S.reindex str 索引 / D.fillna dict+limit ----------

t("S.reindex str", lambda: srep(srxs_u().reindex(["a", "b", "c"])), lambda: srep(srxs_p().reindex(["a", "b", "c"])))
t("D.fillna dict+limit", lambda: drep(dflal_u().fillna({"a": 0}, limit=1)), lambda: drep(dflal_p().fillna({"a": 0}, limit=1)))

# ---------- gb.nunique(dropna=False) / D.to_csv float_format ----------

t("gb.nunique dropna=False", lambda: srep(gnuq_u().groupby([0, 0, 1, 1]).nunique(dropna=False)), lambda: srep(gnuq_p().groupby([0, 0, 1, 1]).nunique(dropna=False)))
t("D.to_csv float_format", lambda: dtcf_u().to_csv(float_format="%.1f"), lambda: dtcf_p().to_csv(float_format="%.1f"))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
