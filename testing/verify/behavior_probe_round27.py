"""第二十七轮行为对照探针：query/eval / pivot_table / crosstab / D.apply axis=1
/ map / rename / D.nlargest/nsmallest / head-tail axis=1 / is_unique-is_monotonic
/ astype / searchsorted / Index.get_loc。

用法: .venv/bin/python testing/verify/behavior_probe_round27.py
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


def g(name, fa, fb):
    """异常类型对照（pandas 3.1.1 守卫行为，如 TypeError）。"""

    def kind(f):
        try:
            f()
            return "no-err"
        except TypeError:
            return "TypeError"
        except Exception as e:
            return f"other:{type(e).__name__}"

    ka, kb = kind(fa), kind(fb)
    if ka == kb:
        print(f"PASS {name}")
    else:
        print(f"FAIL {name}:\n  us={ka!r}\n  pd={kb!r}")
        FAILS.append(name)


# ---------- fixtures ----------

def qd_u():
    return rpd.DataFrame({"a": [3, 1, 2], "b": [4, 2, 5], "c": ["x", "y", "x"]})


def qd_p():
    return pd.DataFrame({"a": [3, 1, 2], "b": [4, 2, 5], "c": ["x", "y", "x"]})


def sm_u():
    return rpd.Series(["x", "y", "x"])


def sm_p():
    return pd.Series(["x", "y", "x"])


def _qk(df):
    k = 1
    return df.query("a > @k")


# ---------- query / eval ----------

t("query expr 空", lambda: drep(qd_u().query("a > b")), lambda: drep(qd_p().query("a > b")))
t("query expr 全真", lambda: drep(qd_u().query("b > a")), lambda: drep(qd_p().query("b > a")))
t("query @k 调用者 locals", lambda: drep(_qk(qd_u())), lambda: drep(_qk(qd_p())))
t("eval a+b", lambda: list(qd_u().eval("a + b")), lambda: list(qd_p().eval("a + b")))
t("eval 字符串比较", lambda: list(qd_u().query('c == "x"').index), lambda: list(qd_p().query('c == "x"').index))

# ---------- pivot_table ----------

t("pivot values list", lambda: drep(qd_u().pivot_table(index="c", values=["a", "b"], aggfunc="sum")), lambda: drep(qd_p().pivot_table(index="c", values=["a", "b"], aggfunc="sum")))
t("pivot values single", lambda: drep(qd_u().pivot_table(index="c", values="a", aggfunc="sum")), lambda: drep(qd_p().pivot_table(index="c", values="a", aggfunc="sum")))
t("pivot margins", lambda: drep(qd_u().pivot_table(index="c", values="a", aggfunc="sum", margins=True)), lambda: drep(qd_p().pivot_table(index="c", values="a", aggfunc="sum", margins=True)))
t("pivot aggfunc mean", lambda: drep(qd_u().pivot_table(index="c", values="a", aggfunc="mean")), lambda: drep(qd_p().pivot_table(index="c", values="a", aggfunc="mean")))

# ---------- crosstab ----------

t("crosstab", lambda: drep(rpd.crosstab(qd_u()["c"], qd_u()["a"])), lambda: drep(pd.crosstab(qd_p()["c"], qd_p()["a"])))
t("crosstab margins", lambda: drep(rpd.crosstab(qd_u()["c"], qd_u()["a"], margins=True)), lambda: drep(pd.crosstab(qd_p()["c"], qd_p()["a"], margins=True)))

# ---------- D.apply ----------

t("D.apply axis1", lambda: list(qd_u().apply(lambda r: r["a"] + r["b"], axis=1)), lambda: list(qd_p().apply(lambda r: r["a"] + r["b"], axis=1)))
t("D.apply axis0 str", lambda: list(qd_u().apply("sum")), lambda: list(qd_p().apply("sum")))

# ---------- map ----------

t("S.map dict", lambda: srep(sm_u().map({"x": 1})), lambda: srep(sm_p().map({"x": 1})))
t("S.map callable", lambda: srep(sm_u().map(lambda v: v.upper())), lambda: srep(sm_p().map(lambda v: v.upper())))
t("D.map", lambda: drep(qd_u().map(lambda v: v * 10 if isinstance(v, (int, float)) else v.upper())), lambda: drep(qd_p().map(lambda v: v * 10 if isinstance(v, (int, float)) else v.upper())))

# ---------- rename ----------

t("S.rename index", lambda: srep(rpd.Series([1, 2], index=rpd.Index(["a", "b"])).rename({"a": "x"})), lambda: srep(pd.Series([1, 2], index=pd.Index(["a", "b"])).rename({"a": "x"})))
t("D.rename cols", lambda: drep(qd_u().rename(columns={"a": "A"})), lambda: drep(qd_p().rename(columns={"a": "A"})))

# ---------- nlargest / nsmallest ----------

t("D.nlargest", lambda: drep(qd_u().nlargest(2, "a")), lambda: drep(qd_p().nlargest(2, "a")))
t("D.nsmallest", lambda: drep(qd_u().nsmallest(1, "b")), lambda: drep(qd_p().nsmallest(1, "b")))

# ---------- head / tail axis=1 ----------

# 注: pd 3.1.1 NDFrame.head/tail 已移除 axis 参数（两侧均应 TypeError）
g("D.head axis1", lambda: qd_u().head(1, axis=1), lambda: qd_p().head(1, axis=1))
g("D.tail axis1", lambda: qd_u().tail(1, axis=1), lambda: qd_p().tail(1, axis=1))

# ---------- is_unique / is_monotonic ----------

t("S.is_monotonic 升", lambda: norm((rpd.Series([1, 2, 3]).is_monotonic_increasing, rpd.Series([1, 2, 3]).is_unique)), lambda: norm((pd.Series([1, 2, 3]).is_monotonic_increasing, pd.Series([1, 2, 3]).is_unique)))
t("S.is_monotonic 降", lambda: norm((rpd.Series([3, 1, 2]).is_monotonic_increasing, rpd.Series([3, 1, 2]).is_monotonic_decreasing)), lambda: norm((pd.Series([3, 1, 2]).is_monotonic_increasing, pd.Series([3, 1, 2]).is_monotonic_decreasing)))

# ---------- astype ----------

t("S.astype int", lambda: list(rpd.Series([1.0, 2.5]).astype(int)), lambda: list(pd.Series([1.0, 2.5]).astype(int)))
t("S.astype str", lambda: list(rpd.Series([1, 2]).astype(str)), lambda: list(pd.Series([1, 2]).astype(str)))
t("D.astype", lambda: drep(qd_u().astype({"a": "str"})), lambda: drep(qd_p().astype({"a": "str"})))

# ---------- searchsorted / get_loc ----------

t("S.searchsorted", lambda: list(rpd.Series([1, 3, 5]).searchsorted([0, 2, 3, 6])), lambda: list(pd.Series([1, 3, 5]).searchsorted([0, 2, 3, 6])))
t("S.searchsorted right", lambda: list(rpd.Series([1, 3, 5]).searchsorted([0, 2, 3, 6], side="right")), lambda: list(pd.Series([1, 3, 5]).searchsorted([0, 2, 3, 6], side="right")))
t("Index.get_loc", lambda: norm(rpd.Index([10, 20, 30]).get_loc(20)), lambda: norm(pd.Index([10, 20, 30]).get_loc(20)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
