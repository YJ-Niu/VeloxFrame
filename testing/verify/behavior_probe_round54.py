"""第五十四轮行为对照探针：S.reindex method / D.reindex 双轴 / D.pivot index 列表 /
S.map na_action / D.apply result_type / gb.nlargest / gb.rank pct / gb.cumsum /
gb.expanding / crosstab margins / S.value_counts normalize / D.to_numpy dtype /
S.to_frame / D.from_dict orient / gb.idxmin / D.set_flags / S.flags / gb.get_group 多键。

用法: .venv/bin/python testing/verify/behavior_probe_round54.py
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

def rmi_u():
    return rpd.Series([1.0, 2.0], index=[0, 2])


def rmi_p():
    return pd.Series([1.0, 2.0], index=[0, 2])


def dri_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def dri_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def pv_u():
    return rpd.DataFrame(
        {
            "r": ["x", "x", "y", "y"],
            "c": ["a", "b", "a", "b"],
            "k": ["p", "p", "q", "q"],
            "v": [1.0, 2.0, 3.0, 4.0],
        }
    )


def pv_p():
    return pd.DataFrame(
        {
            "r": ["x", "x", "y", "y"],
            "c": ["a", "b", "a", "b"],
            "k": ["p", "p", "q", "q"],
            "v": [1.0, 2.0, 3.0, 4.0],
        }
    )


def mna_u():
    return rpd.Series(["a", None, "b"])


def mna_p():
    return pd.Series(["a", float("nan"), "b"])


def app_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0]})


def app_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0]})


def gnl_u():
    return rpd.Series(
        [3.0, 1.0, 2.0], index=["i0", "i1", "i2"]
    ).to_frame("v").assign(g=["a", "a", "b"])["v"]


def gnl_p():
    return pd.Series(
        [3.0, 1.0, 2.0], index=["i0", "i1", "i2"]
    ).to_frame("v").assign(g=["a", "a", "b"])["v"]


def grp_u():
    return rpd.DataFrame({"g": ["a", "a", "b", "b"], "v": [3.0, 1.0, 2.0, 4.0]})


def grp_p():
    return pd.DataFrame({"g": ["a", "a", "b", "b"], "v": [3.0, 1.0, 2.0, 4.0]})


def ct_u_a():
    return ["a", "a", "b", "c"]


def ct_u_b():
    return ["x", "y", "y", "x"]


def vc_u():
    return rpd.Series(["a", "b", "a", "a", None])


def vc_p():
    return pd.Series(["a", "b", "a", "a", float("nan")])


def tn_u():
    return rpd.DataFrame({"a": [1, 2], "b": [3, 4]})


def tn_p():
    return pd.DataFrame({"a": [1, 2], "b": [3, 4]})


def tf_u():
    return rpd.Series([1.0, 2.0], index=["x", "y"], name="col1")


def tf_p():
    return pd.Series([1.0, 2.0], index=["x", "y"], name="col1")


def fd_u():
    return {"x": [1.0, 2.0], "y": [3.0, 4.0]}


def fd_p():
    return {"x": [1.0, 2.0], "y": [3.0, 4.0]}


def imin_u():
    return rpd.Series([3.0, 1.0, 2.0, 4.0], index=["i0", "i1", "i2", "i3"]).rename_axis(
        None
    )


def imin_p():
    return pd.Series([3.0, 1.0, 2.0, 4.0], index=["i0", "i1", "i2", "i3"])


def sf_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def sf_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def gg_u():
    return rpd.DataFrame(
        {
            "g1": ["a", "a", "b"],
            "g2": ["x", "y", "x"],
            "v": [1.0, 2.0, 3.0],
        }
    )


def gg_p():
    return pd.DataFrame(
        {
            "g1": ["a", "a", "b"],
            "g2": ["x", "y", "x"],
            "v": [1.0, 2.0, 3.0],
        }
    )


# ---------- S.reindex method / D.reindex 双轴 ----------

t("S.reindex method", lambda: srep(rmi_u().reindex([0, 1, 2], method="ffill")), lambda: srep(rmi_p().reindex([0, 1, 2], method="ffill")))
t("D.reindex both", lambda: drep(dri_u().reindex(index=[1, 0], columns=["b", "a"])), lambda: drep(dri_p().reindex(index=[1, 0], columns=["b", "a"])))

# ---------- D.pivot index 列表 / S.map na_action / D.apply result_type ----------

t("D.pivot index list", lambda: drep(pv_u().pivot(index=["r", "c"], columns="k", values="v")), lambda: drep(pv_p().pivot(index=["r", "c"], columns="k", values="v")))
t("S.map na_action", lambda: srep(mna_u().map(str.upper, na_action="ignore")), lambda: srep(mna_p().map(str.upper, na_action="ignore")))
t("D.apply result_type", lambda: srep(app_u().apply(lambda c: c.max(), result_type="reduce")), lambda: srep(app_p().apply(lambda c: c.max(), result_type="reduce")))

# ---------- gb.nlargest / rank pct / cumsum / expanding ----------

t("gb.nlargest", lambda: srep(gnl_u().groupby(gnl_u().to_frame("v").assign(g=["a", "a", "b"])["g"]).nlargest(1)), lambda: srep(gnl_p().groupby(gnl_p().to_frame("v").assign(g=["a", "a", "b"])["g"]).nlargest(1)))
t("gb.rank pct", lambda: srep(grp_u().groupby("g")["v"].rank(pct=True)), lambda: srep(grp_p().groupby("g")["v"].rank(pct=True)))
t("gb.cumsum", lambda: srep(grp_u().groupby("g")["v"].cumsum()), lambda: srep(grp_p().groupby("g")["v"].cumsum()))
t("gb.expanding", lambda: srep(grp_u().groupby("g")["v"].expanding().sum()), lambda: srep(grp_p().groupby("g")["v"].expanding().sum()))

# ---------- crosstab margins / S.value_counts normalize ----------

t("crosstab margins", lambda: drep(rpd.crosstab(ct_u_a(), ct_u_b(), margins=True)), lambda: drep(pd.crosstab(ct_u_a(), ct_u_b(), margins=True)))
t("S.value_counts normalize", lambda: srep(vc_u().value_counts(normalize=True)), lambda: srep(vc_p().value_counts(normalize=True)))

# ---------- D.to_numpy dtype / S.to_frame / D.from_dict orient ----------

t("D.to_numpy dtype", lambda: tn_u().to_numpy(dtype="float64").tolist(), lambda: tn_p().to_numpy(dtype="float64").tolist())
t("S.to_frame", lambda: drep(tf_u().to_frame()), lambda: drep(tf_p().to_frame()))
t("D.from_dict orient", lambda: drep(rpd.DataFrame.from_dict({"x": [1.0, 2.0]}, orient="index")), lambda: drep(pd.DataFrame.from_dict({"x": [1.0, 2.0]}, orient="index")))

# ---------- gb.idxmin / D.set_flags / S.flags ----------

t("gb.idxmin", lambda: srep(imin_u().groupby([0, 0, 1, 1]).idxmin()), lambda: srep(imin_p().groupby([0, 0, 1, 1]).idxmin()))
t("D.set_flags", lambda: drep(sf_u().set_flags(allows_duplicate_labels=False)), lambda: drep(sf_p().set_flags(allows_duplicate_labels=False)))
t("S.flags", lambda: sf_u()[["a"]].squeeze().flags.allows_duplicate_labels, lambda: sf_p()[["a"]].squeeze().flags.allows_duplicate_labels)

# ---------- gb.get_group 多键 ----------

t("gb.get_group multi", lambda: drep(gg_u().groupby(["g1", "g2"]).get_group(("a", "x"))), lambda: drep(gg_p().groupby(["g1", "g2"]).get_group(("a", "x"))))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
