"""第七十轮行为对照探针：S.fillna(method=)（TypeError 锁）/ S.ffill 深度 /
gb.count 深度 / S.diff None / S.fillna limit / gb.shift(1) /
S.apply(str) / D.apply axis=1 / S.unstack MI / D.explode list 列 /
S.rename dict / D.get 缺失 / S.to_list+to_numpy / gb.get_group 缺失锁 /
D.pivot_table fill_value / S.idxmax(skipna=False)（ValueError 锁）/
D.dropna how='all' / S.pct_change periods=2。

用法: .venv/bin/python testing/verify/behavior_probe_round70.py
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

def sfill_u():
    return rpd.Series([None, 1.0])


def sfill_p():
    return pd.Series([None, 1.0])


def sff_u():
    return rpd.Series([None, 1.0, None, 2.0])


def sff_p():
    return pd.Series([None, 1.0, None, 2.0])


def gcnt_u():
    return rpd.Series([1.0, None, 3.0, 4.0])


def gcnt_p():
    return pd.Series([1.0, None, 3.0, 4.0])


def sdiff_u():
    return rpd.Series([1.0, None, 3.0])


def sdiff_p():
    return pd.Series([1.0, None, 3.0])


def sfilllim_u():
    return rpd.Series([None, None, 3.0])


def sfilllim_p():
    return pd.Series([None, None, 3.0])


def gsh_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gsh_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sapp_u():
    return rpd.Series([1, 2])


def sapp_p():
    return pd.Series([1, 2])


def dapx_u():
    return rpd.DataFrame([[1.0, 2.0], [3.0, 4.0]])


def dapx_p():
    return pd.DataFrame([[1.0, 2.0], [3.0, 4.0]])


def sunst_u():
    idx = rpd.MultiIndex.from_tuples([("a", 1), ("a", 2), ("b", 1)])
    return rpd.Series([1.0, 2.0, 3.0], index=idx)


def sunst_p():
    idx = pd.MultiIndex.from_tuples([("a", 1), ("a", 2), ("b", 1)])
    return pd.Series([1.0, 2.0, 3.0], index=idx)


def dexpl_u():
    return rpd.DataFrame({"a": [[1, 2], [3]]})


def dexpl_p():
    return pd.DataFrame({"a": [[1, 2], [3]]})


def sren_u():
    return rpd.Series([1.0, 2.0])


def sren_p():
    return pd.Series([1.0, 2.0])


def dget_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def dget_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def stl_u():
    return rpd.Series([1.0, 2.0, 3.0])


def stl_p():
    return pd.Series([1.0, 2.0, 3.0])


def ggmiss_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def ggmiss_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dptfv_u():
    return rpd.DataFrame(
        {"g": ["x", "x", "y"], "k": ["a", "b", "a"], "v": [1.0, 2.0, None]}
    )


def dptfv_p():
    return pd.DataFrame(
        {"g": ["x", "x", "y"], "k": ["a", "b", "a"], "v": [1.0, 2.0, None]}
    )


def simax_u():
    return rpd.Series([1.0, None, 3.0])


def simax_p():
    return pd.Series([1.0, None, 3.0])


def ddna_u():
    return rpd.DataFrame({"a": [1.0, None], "b": [None, None]})


def ddna_p():
    return pd.DataFrame({"a": [1.0, None], "b": [None, None]})


def spct_u():
    return rpd.Series([1.0, 2.0, 4.0])


def spct_p():
    return pd.Series([1.0, 2.0, 4.0])


# ---------- S.fillna(method=) 锁 / S.ffill 深度 ----------

t("S.fillna method", lambda: sfill_u().fillna(method="ffill"), lambda: sfill_p().fillna(method="ffill"))
t("S.ffill full", lambda: srep(sff_u().ffill()), lambda: srep(sff_p().ffill()))

# ---------- gb.count 深度 / S.diff None ----------

t("gb.count depth", lambda: srep(gcnt_u().groupby([0, 0, 1, 1]).count()), lambda: srep(gcnt_p().groupby([0, 0, 1, 1]).count()))
t("S.diff None", lambda: srep(sdiff_u().diff()), lambda: srep(sdiff_p().diff()))

# ---------- S.fillna limit / gb.shift(1) ----------

t("S.fillna limit", lambda: srep(sfilllim_u().fillna(0, limit=1)), lambda: srep(sfilllim_p().fillna(0, limit=1)))
t("gb.shift(1)", lambda: srep(gsh_u().groupby([0, 0, 1, 1]).shift(1)), lambda: srep(gsh_p().groupby([0, 0, 1, 1]).shift(1)))

# ---------- S.apply(str) / D.apply axis=1 ----------

t("S.apply str", lambda: srep(sapp_u().apply(str)), lambda: srep(sapp_p().apply(str)))
t("D.apply axis=1", lambda: srep(dapx_u().apply(lambda r: r.sum(), axis=1)), lambda: srep(dapx_p().apply(lambda r: r.sum(), axis=1)))

# ---------- S.unstack MI / D.explode list 列 ----------

t("S.unstack MI", lambda: drep_n(sunst_u().unstack()), lambda: drep_n(sunst_p().unstack()))
t("D.explode list", lambda: drep_n(dexpl_u().explode("a")), lambda: drep_n(dexpl_p().explode("a")))

# ---------- S.rename dict / D.get 缺失 ----------

t("S.rename dict", lambda: srep(sren_u().rename(index={0: "a", 1: "b"})), lambda: srep(sren_p().rename(index={0: "a", 1: "b"})))
t("D.get missing", lambda: dget_u().get("b"), lambda: dget_p().get("b"))

# ---------- S.to_list+to_numpy / gb.get_group 缺失锁 ----------

t("S.to_list+to_numpy", lambda: (stl_u().to_list(), stl_u().to_numpy().tolist()), lambda: (stl_p().to_list(), stl_p().to_numpy().tolist()))
t("gb.get_group missing", lambda: ggmiss_u().groupby([0, 0, 1, 1]).get_group(99), lambda: ggmiss_p().groupby([0, 0, 1, 1]).get_group(99))

# ---------- D.pivot_table fill_value / S.idxmax(skipna=False) 锁 ----------

t("D.pivot_table fv", lambda: drep(dptfv_u().pivot_table(index="g", columns="k", values="v", fill_value=0)), lambda: drep(dptfv_p().pivot_table(index="g", columns="k", values="v", fill_value=0)))
t("S.idxmax skipna=False", lambda: simax_u().idxmax(skipna=False), lambda: simax_p().idxmax(skipna=False))

# ---------- D.dropna how='all' / S.pct_change periods=2 ----------

t("D.dropna how=all", lambda: drep(ddna_u().dropna(how="all")), lambda: drep(ddna_p().dropna(how="all")))
t("S.pct_change p2", lambda: srep_r(spct_u().pct_change(periods=2)), lambda: srep_r(spct_p().pct_change(periods=2)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
