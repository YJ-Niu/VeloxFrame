"""第四十七轮行为对照探针：D.to_json table / D.update / D-S.xs / D.pop-insert-drop /
D.dropna how-subset / D.fillna method / D.filter regex-like / D.head 负数 /
D.items-T-to_numpy / S.to_frame name / D.rename_axis / S.set_index。

用法: .venv/bin/python testing/verify/behavior_probe_round47.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
"""

import io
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

def j_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]}, index=["r1", "r2"])


def j_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]}, index=["r1", "r2"])


def up_u():
    return rpd.DataFrame({"a": [1.0, 2.0, None], "b": ["x", "y", "z"]})


def up_p():
    return pd.DataFrame({"a": [1.0, 2.0, float("nan")], "b": ["x", "y", "z"]})


def xs_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0]}, index=["x1", "x2", "x3"]
    )


def xs_p():
    return pd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0]}, index=["x1", "x2", "x3"])


def sxs_u():
    return rpd.Series([1.0, 2.0, 3.0], index=["a", "b", "c"])


def sxs_p():
    return pd.Series([1.0, 2.0, 3.0], index=["a", "b", "c"])


def pop_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0], "c": ["x", "y"]})


def pop_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0], "c": ["x", "y"]})


def ins_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def ins_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def dr_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0], "c": ["x", "y"]}, index=["i0", "i1"])


def dr_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0], "c": ["x", "y"]}, index=["i0", "i1"])


def sna_u():
    return rpd.DataFrame(
        {"a": [1.0, None, None], "b": [None, 2.0, 3.0], "c": [4.0, 5.0, 6.0]}
    )


def sna_p():
    return pd.DataFrame(
        {"a": [1.0, float("nan"), float("nan")], "b": [float("nan"), 2.0, 3.0], "c": [4.0, 5.0, 6.0]}
    )


def ff_u():
    return rpd.DataFrame({"a": [1.0, None, None, 4.0], "b": [None, 2.0, 3.0, None]})


def ff_p():
    return pd.DataFrame({"a": [1.0, float("nan"), float("nan"), 4.0], "b": [float("nan"), 2.0, 3.0, float("nan")]})


def flt_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0]}, index=["foo_bar", "baz_qux", "foo_baz"]
    )


def flt_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=["foo_bar", "baz_qux", "foo_baz"])


def it_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def it_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


# ---------- D.to_json table ----------

t("D.to_json table", lambda: j_u().to_json(orient="table"), lambda: j_p().to_json(orient="table"))

# ---------- D.update ----------

def upd_u():
    d = up_u().copy()
    d.update(rpd.DataFrame({"a": [None, 9.0, 9.9]}))
    return drep(d)


def upd_p():
    d = up_p().copy()
    d.update(pd.DataFrame({"a": [float("nan"), 9.0, 9.9]}))
    return drep(d)


t("D.update", upd_u, upd_p)

# ---------- D.xs / S.xs ----------

t("D.xs", lambda: drep(xs_u().xs("x1")), lambda: drep(xs_p().xs("x1")))


def smi_u():
    return rpd.Series(
        [1.0, 2.0, 3.0], index=[("a", 1), ("a", 2), ("b", 1)]
    )


def smi_p():
    return pd.Series(
        [1.0, 2.0, 3.0], index=pd.MultiIndex.from_tuples([("a", 1), ("a", 2), ("b", 1)])
    )


t("S.xs level", lambda: srep(smi_u().xs("a", level=0)), lambda: srep(smi_p().xs("a", level=0)))
t("S.xs scalar", lambda: smi_u().xs(("a", 2)), lambda: smi_p().xs(("a", 2)))

# pandas 3.1.1: S.xs 非 MultiIndex 也支持（标量键单匹配 → 标量）
t("S.xs non-MI scalar", lambda: sxs_u().xs("b"), lambda: sxs_p().xs("b"))

# ---------- D.pop / insert / drop ----------

def popf_u():
    d = pop_u().copy()
    col = d.pop("b")
    return (srep(col), drep(d))


def popf_p():
    d = pop_p().copy()
    col = d.pop("b")
    return (srep(col), drep(d))


t("D.pop", popf_u, popf_p)


def insf_u():
    d = ins_u().copy()
    d.insert(1, "m", 9.0)
    return drep(d)


def insf_p():
    d = ins_p().copy()
    d.insert(1, "m", 9.0)
    return drep(d)


t("D.insert", insf_u, insf_p)

t("D.drop columns", lambda: drep(dr_u().drop(columns=["b"])), lambda: drep(dr_p().drop(columns=["b"])))
t("S.drop index", lambda: srep(rpd.Series([1.0, 2.0, 3.0], index=["a", "b", "c"]).drop("b")), lambda: srep(pd.Series([1.0, 2.0, 3.0], index=["a", "b", "c"]).drop("b")))

# ---------- D.dropna how/subset ----------

t("D.dropna how all", lambda: drep(sna_u().dropna(how="all")), lambda: drep(sna_p().dropna(how="all")))
t("D.dropna subset", lambda: drep(sna_u().dropna(subset=["a"])), lambda: drep(sna_p().dropna(subset=["a"])))

# ---------- D.fillna method ----------

t("D.fillna method", lambda: drep(ff_u().fillna(method="ffill")), lambda: drep(ff_p().fillna(method="ffill")))

# ---------- D.filter regex/like ----------
# 0 列 DF 的行表示存在架构差异（pd (3,0) vs us (0,0) to_numpy）→ 只比 (index, columns)

def drep_nc(d):
    return (list(d.index), list(d.columns))


t("D.filter regex", lambda: drep_nc(flt_u().filter(regex="^foo")), lambda: drep_nc(flt_p().filter(regex="^foo")))
t("D.filter like", lambda: drep_nc(flt_u().filter(like="_bar")), lambda: drep_nc(flt_p().filter(like="_bar")))

# ---------- D.head 负数 ----------

t("D.head n=-1", lambda: drep(it_u().head(n=-1)), lambda: drep(it_p().head(n=-1)))

# ---------- D.items / T / to_numpy ----------

t("D.items", lambda: [(k, list(v)) for k, v in it_u().items()], lambda: [(k, list(v)) for k, v in it_p().items()])
t("D.T", lambda: drep(it_u().T), lambda: drep(it_p().T))
t("D.to_numpy", lambda: it_u().to_numpy().tolist(), lambda: it_p().to_numpy().tolist())

# ---------- S.to_frame name ----------

t("S.to_frame name", lambda: drep(sxs_u().to_frame(name="v")), lambda: drep(sxs_p().to_frame(name="v")))

# ---------- D.rename_axis ----------

t("D.rename_axis", lambda: drep(it_u().rename_axis("row")), lambda: drep(it_p().rename_axis("row")))

# ---------- S.set_index ----------

t("S.set_index", lambda: srep(rpd.Series([1.0, 2.0, 3.0], index=["o0", "o1", "o2"]).set_index(rpd.Index([10, 20, 30]))), lambda: srep(pd.Series([1.0, 2.0, 3.0], index=["o0", "o1", "o2"]).set_index(pd.Index([10, 20, 30]))))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
