"""第五十八轮行为对照探针：D.nlargest columns / D.nsmallest / S.reorder_levels /
D.reindex fill_value / S.reindex method bfill / gb.skew / gb.kurt / gb.cummax /
D.pct_change / S.rename 索引映射 / D.rename 列映射 / S.apply 深度 / D.map 深度 /
S.set_axis / D.drop 多列 / S.rename_axis 映射 / gb.agg callable / gb.transform 深度。

用法: .venv/bin/python testing/verify/behavior_probe_round58.py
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

def nl_u():
    return rpd.DataFrame({"a": [1.0, 5.0, 3.0], "b": [9.0, 2.0, 7.0]})


def nl_p():
    return pd.DataFrame({"a": [1.0, 5.0, 3.0], "b": [9.0, 2.0, 7.0]})


def rl_u():
    idx = rpd.MultiIndex.from_tuples([("a", "x"), ("b", "y")])
    return rpd.Series([1.0, 2.0], index=idx)


def rl_p():
    idx = pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")])
    return pd.Series([1.0, 2.0], index=idx)


def rfi_u():
    return rpd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def rfi_p():
    return pd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def rmb_u():
    return rpd.Series([1.0, 2.0], index=[0, 2])


def rmb_p():
    return pd.Series([1.0, 2.0], index=[0, 2])


def gsk_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gsk_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def pcm_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 4.0], "b": [2.0, 4.0, 8.0]})


def pcm_p():
    return pd.DataFrame({"a": [1.0, 2.0, 4.0], "b": [2.0, 4.0, 8.0]})


def rni_u():
    return rpd.Series([1.0, 2.0], index=["a", "b"])


def rni_p():
    return pd.Series([1.0, 2.0], index=["a", "b"])


def rnc_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]})


def rnc_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]})


def sap_u():
    return rpd.Series([1.0, 2.0, 3.0])


def sap_p():
    return pd.Series([1.0, 2.0, 3.0])


def dmp_u():
    return rpd.DataFrame({"a": ["x", "y"], "b": ["z", "x"]})


def dmp_p():
    return pd.DataFrame({"a": ["x", "y"], "b": ["z", "x"]})


def sa2_u():
    return rpd.Series([1.0, 2.0], name="c")


def sa2_p():
    return pd.Series([1.0, 2.0], name="c")


def drp_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0], "c": [3.0]})


def drp_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0], "c": [3.0]})


def rax_u():
    return rpd.Series([1.0], index=["a"])


def rax_p():
    return pd.Series([1.0], index=["a"])


def gagg_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gagg_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


# ---------- D.nlargest columns / D.nsmallest ----------

t("D.nlargest columns", lambda: drep(nl_u().nlargest(2, "a")), lambda: drep(nl_p().nlargest(2, "a")))
t("D.nsmallest", lambda: drep(nl_u().nsmallest(2, "b")), lambda: drep(nl_p().nsmallest(2, "b")))

# ---------- S.reorder_levels / D.reindex fill_value / S.reindex bfill ----------

t("S.reorder_levels", lambda: srep(rl_u().reorder_levels([1, 0])), lambda: srep(rl_p().reorder_levels([1, 0])))
t("D.reindex fill_value", lambda: drep(rfi_u().reindex(index=["x", "z"], fill_value=0.0)), lambda: drep(rfi_p().reindex(index=["x", "z"], fill_value=0.0)))
t("S.reindex bfill", lambda: srep(rmb_u().reindex([0, 1, 2], method="bfill")), lambda: srep(rmb_p().reindex([0, 1, 2], method="bfill")))

# ---------- gb.skew / gb.kurt / gb.cummax ----------

t("gb.skew", lambda: srep(gsk_u().groupby([0, 0, 1, 1]).skew()), lambda: srep(gsk_p().groupby([0, 0, 1, 1]).skew()))
t("gb.kurt", lambda: srep(gsk_u().groupby([0, 0, 1, 1]).kurt()), lambda: srep(gsk_p().groupby([0, 0, 1, 1]).kurt()))
t("gb.cummax", lambda: srep(gsk_u().groupby([0, 0, 1, 1]).cummax()), lambda: srep(gsk_p().groupby([0, 0, 1, 1]).cummax()))

# ---------- D.pct_change / S.rename 索引映射 ----------

t("D.pct_change", lambda: drep(pcm_u().pct_change()), lambda: drep(pcm_p().pct_change()))
t("S.rename index", lambda: srep(rni_u().rename({"a": "x"})), lambda: srep(rni_p().rename({"a": "x"})))

# ---------- D.rename 列映射 / S.apply 深度 ----------

t("D.rename columns", lambda: drep(rnc_u().rename(columns={"a": "x"})), lambda: drep(rnc_p().rename(columns={"a": "x"})))
t("S.apply", lambda: srep(sap_u().apply(lambda v: v + 1.0)), lambda: srep(sap_p().apply(lambda v: v + 1.0)))

# ---------- D.map 深度 / S.set_axis ----------

t("D.map dict", lambda: drep(dmp_u().map({"x": "X"})), lambda: drep(dmp_p().map({"x": "X"})))
t("S.set_axis", lambda: srep(sa2_u().set_axis(["x", "y"])), lambda: srep(sa2_p().set_axis(["x", "y"])))

# ---------- D.drop 多列 / S.rename_axis 映射 ----------

t("D.drop multi", lambda: drep(drp_u().drop(columns=["a", "c"])), lambda: drep(drp_p().drop(columns=["a", "c"])))
t("S.rename_axis", lambda: srep(rax_u().rename_axis({"a": "x"})), lambda: srep(rax_p().rename_axis({"a": "x"})))

# ---------- gb.agg callable / gb.transform 深度 ----------

t("gb.agg callable", lambda: srep(gagg_u().groupby([0, 0, 1, 1]).agg(lambda g: g.sum() - g.min())), lambda: srep(gagg_p().groupby([0, 0, 1, 1]).agg(lambda g: g.sum() - g.min())))
t("gb.transform", lambda: srep(gagg_u().groupby([0, 0, 1, 1]).transform(lambda g: g * 2.0)), lambda: srep(gagg_p().groupby([0, 0, 1, 1]).transform(lambda g: g * 2.0)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
