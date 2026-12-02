"""第六十八轮行为对照探针：S.cumprod / D.cumprod axis=1 / gb.cumprod /
S.dot / D.dot 深度 / S.map lambda / D.applymap（双侧 AttributeError 锁）/
S.reindex 数值 nearest / D.isin dict / S.isin Series /
gb.apply 深度 / D.stack future_stack / S.repeat list / D.select_dtypes include /
S.is_monotonic（双侧 AttributeError 锁）/ D.sort_index level /
S.value_counts normalize / S.is_monotonic_increasing（property）。

用法: .venv/bin/python testing/verify/behavior_probe_round68.py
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

def cp_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def cp_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def cpa_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def cpa_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def gcp_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gcp_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sd_u():
    return rpd.Series([1.0, 2.0, 3.0])


def sd_p():
    return pd.Series([1.0, 2.0, 3.0])


def dd_u():
    return rpd.DataFrame([[1.0, 2.0], [3.0, 4.0]])


def dd_p():
    return pd.DataFrame([[1.0, 2.0], [3.0, 4.0]])


def sm_u():
    return rpd.Series([1.0, 2.0, 3.0])


def sm_p():
    return pd.Series([1.0, 2.0, 3.0])


def dam_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def dam_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def rnx_u():
    return rpd.Series([1.0, 2.0, 3.0], index=[1, 3, 5])


def rnx_p():
    return pd.Series([1.0, 2.0, 3.0], index=[1, 3, 5])


def di2_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def di2_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def si2_u():
    return rpd.Series([1.0, 2.0, 3.0])


def si2_p():
    return pd.Series([1.0, 2.0, 3.0])


def gap_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gap_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def stk_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def stk_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def rpl_u():
    return rpd.Series([1.0, 2.0, 3.0])


def rpl_p():
    return pd.Series([1.0, 2.0, 3.0])


def sdt_u():
    return rpd.DataFrame({"i": [1, 2], "f": [1.5, 2.5], "s": ["x", "y"]})


def sdt_p():
    return pd.DataFrame({"i": [1, 2], "f": [1.5, 2.5], "s": ["x", "y"]})


def ismo_u():
    return rpd.Series([1.0, 2.0, 3.0])


def ismo_p():
    return pd.Series([1.0, 2.0, 3.0])


def sil_u():
    idx = rpd.MultiIndex.from_tuples([("a", 1), ("a", 2), ("b", 1)])
    return rpd.DataFrame({"v": [1.0, 2.0, 3.0]}, index=idx)


def sil_p():
    idx = pd.MultiIndex.from_tuples([("a", 1), ("a", 2), ("b", 1)])
    return pd.DataFrame({"v": [1.0, 2.0, 3.0]}, index=idx)


def vcn_u():
    return rpd.Series(["a", "b", "a"])


def vcn_p():
    return pd.Series(["a", "b", "a"])


def imi_u():
    return rpd.Series([1.0, 2.0, 3.0])


def imi_p():
    return pd.Series([1.0, 2.0, 3.0])


# ---------- S.cumprod / D.cumprod axis=1 ----------

t("S.cumprod", lambda: srep(cp_u().cumprod()), lambda: srep(cp_p().cumprod()))
t("D.cumprod axis=1", lambda: drep(cpa_u().cumprod(axis=1)), lambda: drep(cpa_p().cumprod(axis=1)))

# ---------- gb.cumprod / S.dot ----------

t("gb.cumprod", lambda: srep(gcp_u().groupby([0, 0, 1, 1]).cumprod()), lambda: srep(gcp_p().groupby([0, 0, 1, 1]).cumprod()))
t("S.dot", lambda: sd_u().dot(sd_u()), lambda: sd_p().dot(sd_p()))

# ---------- D.dot 深度 / S.map lambda ----------

t("D.dot depth", lambda: drep_n(dd_u().dot(dd_u())), lambda: drep_n(dd_p().dot(dd_p())))
t("S.map lambda", lambda: srep(sm_u().map(lambda x: x * 2)), lambda: srep(sm_p().map(lambda x: x * 2)))

# ---------- D.applymap 锁 / S.reindex 数值 nearest ----------

t("D.applymap", lambda: dam_u().applymap, lambda: dam_p().applymap)
t("S.reindex nearest", lambda: srep(rnx_u().reindex([1, 2, 4, 5], method="nearest")), lambda: srep(rnx_p().reindex([1, 2, 4, 5], method="nearest")))

# ---------- D.isin dict / S.isin Series ----------

t("D.isin dict", lambda: drep(di2_u().isin({"a": [1.0, 4.0]})), lambda: drep(di2_p().isin({"a": [1.0, 4.0]})))
# 注: 探针不用 s[[1,2]]（S[list] label 索引为已知缺口，顺延后续轮）
t("S.isin Series", lambda: srep(si2_u().isin(rpd.Series([2.0, 3.0]))), lambda: srep(si2_p().isin(pd.Series([2.0, 3.0]))))

# ---------- gb.apply 深度 / D.stack future_stack ----------

t("gb.apply depth", lambda: srep(gap_u().groupby([0, 0, 1, 1]).apply(lambda g: g.sum() - g.mean())), lambda: srep(gap_p().groupby([0, 0, 1, 1]).apply(lambda g: g.sum() - g.mean())))
t("D.stack future_stack", lambda: srep(stk_u().stack(future_stack=True)), lambda: srep(stk_p().stack(future_stack=True)))

# ---------- S.repeat list / D.select_dtypes include ----------

t("S.repeat list", lambda: srep(rpl_u().repeat([1, 2, 3])), lambda: srep(rpl_p().repeat([1, 2, 3])))
t("D.select_dtypes include", lambda: drep(sdt_u().select_dtypes(include=["number"])), lambda: drep(sdt_p().select_dtypes(include=["number"])))

# ---------- S.is_monotonic 锁 / D.sort_index level ----------

t("S.is_monotonic", lambda: ismo_u().is_monotonic, lambda: ismo_p().is_monotonic)
t("D.sort_index level", lambda: drep(sil_u().sort_index(level=1)), lambda: drep(sil_p().sort_index(level=1)))

# ---------- S.value_counts normalize / S.is_monotonic_increasing ----------

t("S.value_counts normalize", lambda: srep_r(vcn_u().value_counts(normalize=True)), lambda: srep_r(vcn_p().value_counts(normalize=True)))
t("S.is_monotonic_increasing", lambda: imi_u().is_monotonic_increasing, lambda: imi_p().is_monotonic_increasing)

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
