"""第五十轮行为对照探针：D.info show_counts / D.to_string max_cols / S.to_string header /
S.agg list / D.agg list / S.transform list / D.pipe / S.rename index mapper /
D.rename index+columns / D.set_index drop / gb.get_group-ngroups-groups /
gb.nsmallest-idxmax-shift-diff-sem。

用法: .venv/bin/python testing/verify/behavior_probe_round50.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留；info 类名归一化。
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


def inforep(f):
    """info 输出归一化（类名 veloxframe→pandas）。"""
    buf = io.StringIO()
    f(buf=buf)
    return buf.getvalue().replace("veloxframe", "pandas")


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

def inf_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, None],
            "b": ["x", "y", "z"],
            "c": [1, 2, 3],
        },
        index=["r1", "r2", "r3"],
    )


def inf_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, float("nan")],
            "b": ["x", "y", "z"],
            "c": [1, 2, 3],
        },
        index=["r1", "r2", "r3"],
    )


def ts_u():
    return rpd.DataFrame(
        {f"c{i}": [float(i) for _ in range(2)] for i in range(5)}
    )


def ts_p():
    return pd.DataFrame({f"c{i}": [float(i) for _ in range(2)] for i in range(5)})


def sts_u():
    return rpd.Series([1.0, 2.0], index=["x", "y"], name="myname")


def sts_p():
    return pd.Series([1.0, 2.0], index=["x", "y"], name="myname")


def agg_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def agg_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def dagg_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def dagg_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def tr_u():
    return rpd.Series([1.0, -2.0, 3.0])


def tr_p():
    return pd.Series([1.0, -2.0, 3.0])


def rn_u():
    return rpd.Series([1.0, 2.0], index=["x", "y"])


def rn_p():
    return pd.Series([1.0, 2.0], index=["x", "y"])


def drn_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]}, index=["i0"])


def drn_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]}, index=["i0"])


def si_u():
    return rpd.DataFrame({"a": ["k1", "k2"], "b": [1.0, 2.0], "c": [3.0, 4.0]})


def si_p():
    return pd.DataFrame({"a": ["k1", "k2"], "b": [1.0, 2.0], "c": [3.0, 4.0]})


def gb_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b", "b", "c"], "v": [1.0, 2.0, 10.0, 20.0, 30.0]}
    )


def gb_p():
    return pd.DataFrame({"g": ["a", "a", "b", "b", "c"], "v": [1.0, 2.0, 10.0, 20.0, 30.0]})


# ---------- D.info show_counts ----------

t("D.info show_counts", lambda: inforep(inf_u().info), lambda: inforep(inf_p().info))

# ---------- D.to_string max_cols ----------

t("D.to_string max_cols", lambda: ts_u().to_string(max_cols=3), lambda: ts_p().to_string(max_cols=3))

# ---------- S.to_string ----------

t("S.to_string", lambda: sts_u().to_string(), lambda: sts_p().to_string())

# ---------- S.agg list / D.agg list ----------

t("S.agg list", lambda: srep(agg_u().agg(["sum", "mean"])), lambda: srep(agg_p().agg(["sum", "mean"])))
t("D.agg list", lambda: drep(dagg_u().agg(["sum", "mean"])), lambda: drep(dagg_p().agg(["sum", "mean"])))

# ---------- S.transform list ----------

t("S.transform list", lambda: drep(tr_u().transform([abs, lambda x: x + 1])), lambda: drep(tr_p().transform([abs, lambda x: x + 1])))

# ---------- D.pipe ----------

t("D.pipe", lambda: drep(dagg_u().pipe(lambda d: d[["a"]])), lambda: drep(dagg_p().pipe(lambda d: d[["a"]])))

# ---------- S.rename index mapper / D.rename ----------

t("S.rename index mapper", lambda: srep(rn_u().rename({"x": "X"})), lambda: srep(rn_p().rename({"x": "X"})))
t("D.rename idx+cols", lambda: drep(drn_u().rename(index={"i0": "i1"}, columns={"a": "A"})), lambda: drep(drn_p().rename(index={"i0": "i1"}, columns={"a": "A"})))

# ---------- D.set_index drop ----------

t("D.set_index drop=False", lambda: drep(si_u().set_index("a", drop=False)), lambda: drep(si_p().set_index("a", drop=False)))

# ---------- gb.get_group / ngroups / groups ----------

t("gb.get_group", lambda: drep(gb_u().groupby("g").get_group("b")), lambda: drep(gb_p().groupby("g").get_group("b")))
t("gb.ngroups", lambda: gb_u().groupby("g").ngroups, lambda: gb_p().groupby("g").ngroups)
t("gb.groups", lambda: gb_u().groupby("g").groups, lambda: gb_p().groupby("g").groups)

# ---------- gb.nsmallest / idxmax / shift / diff / sem ----------

t("gb.nsmallest", lambda: srep(gb_u().groupby("g")["v"].nsmallest(1)), lambda: srep(gb_p().groupby("g")["v"].nsmallest(1)))
t("gb.idxmax", lambda: srep(gb_u().groupby("g")["v"].idxmax()), lambda: srep(gb_p().groupby("g")["v"].idxmax()))
t("gb.shift", lambda: srep(gb_u().groupby("g")["v"].shift(1)), lambda: srep(gb_p().groupby("g")["v"].shift(1)))
t("gb.diff", lambda: srep(gb_u().groupby("g")["v"].diff()), lambda: srep(gb_p().groupby("g")["v"].diff()))
t("gb.sem", lambda: srep(gb_u().groupby("g")["v"].sem()), lambda: srep(gb_p().groupby("g")["v"].sem()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
