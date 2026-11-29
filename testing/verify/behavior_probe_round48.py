"""第四十八轮行为对照探针：D/S.mode / D/S.compare / D/S.equals / D.isna/S.notna /
D.sum axis=1 / S.sum min_count / D.all axis / D.min axis=1 / D/S.sort_index /
D.reindex columns / D.combine_first / S.replace regex / D.assign。

用法: .venv/bin/python testing/verify/behavior_probe_round48.py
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

def mo_u():
    return rpd.DataFrame({"a": [1, 1, 2, 2, 2, 3], "b": ["x", "y", "x", "x", "z", "y"]})


def mo_p():
    return pd.DataFrame({"a": [1, 1, 2, 2, 2, 3], "b": ["x", "y", "x", "x", "z", "y"]})


def sm_u():
    return rpd.Series([2.0, 1.0, 2.0, 3.0, 2.0])


def sm_p():
    return pd.Series([2.0, 1.0, 2.0, 3.0, 2.0])


def cp_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": ["x", "y", "z"]})


def cp_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": ["x", "y", "z"]})


def cp2_u():
    return rpd.DataFrame({"a": [1.0, 9.0, 3.0], "b": ["x", "w", "z"]})


def cp2_p():
    return pd.DataFrame({"a": [1.0, 9.0, 3.0], "b": ["x", "w", "z"]})


def na_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, "y", "z"]})


def na_p():
    return pd.DataFrame({"a": [1.0, float("nan"), 3.0], "b": [float("nan"), "y", "z"]})


def agg_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0], "b": [4.0, 5.0, None], "c": [True, True, False]}
    )


def agg_p():
    return pd.DataFrame(
        {"a": [1.0, float("nan"), 3.0], "b": [4.0, 5.0, float("nan")], "c": [True, True, False]}
    )


def si_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0]}, index=["c", "a", "b"]
    )


def si_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=["c", "a", "b"])


def rix_u():
    return rpd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def rix_p():
    return pd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def cf_u():
    return rpd.DataFrame({"a": [1.0, None], "b": [None, 4.0]})


def cf_p():
    return pd.DataFrame({"a": [1.0, float("nan")], "b": [float("nan"), 4.0]})


def cf2_u():
    return rpd.DataFrame({"a": [None, 9.0]})


def cf2_p():
    return pd.DataFrame({"a": [float("nan"), 9.0]})


def rep_u():
    return rpd.Series(["abc123", "xyz", "abc456"])


def rep_p():
    return pd.Series(["abc123", "xyz", "abc456"])


# ---------- D.mode / S.mode ----------

t("D.mode", lambda: drep(mo_u().mode()), lambda: drep(mo_p().mode()))
t("S.mode", lambda: srep(sm_u().mode()), lambda: srep(sm_p().mode()))

# ---------- D.compare / S.compare ----------

t("D.compare", lambda: drep(cp_u().compare(cp2_u())), lambda: drep(cp_p().compare(cp2_p())))
# S.compare 返回 DataFrame（两列 self/other）→ 用 drep 而非 srep
t("S.compare", lambda: drep(rpd.Series([1.0, 2.0], name="s").compare(rpd.Series([1.0, 9.0], name="s"))), lambda: drep(pd.Series([1.0, 2.0], name="s").compare(pd.Series([1.0, 9.0], name="s"))))

# ---------- D.equals / S.equals ----------

t("D.equals", lambda: cp_u().equals(cp2_u()), lambda: cp_p().equals(cp2_p()))
t("S.equals", lambda: sm_u().equals(rpd.Series([2.0, 1.0, 2.0, 3.0, 2.0])), lambda: sm_p().equals(pd.Series([2.0, 1.0, 2.0, 3.0, 2.0])))

# ---------- D.isna / S.notna ----------

t("D.isna", lambda: drep(na_u().isna()), lambda: drep(na_p().isna()))
t("S.notna", lambda: srep(rpd.Series([1.0, None, 3.0]).notna()), lambda: srep(pd.Series([1.0, float("nan"), 3.0]).notna()))

# ---------- D.sum axis=1 / S.sum min_count / D.all axis / D.min axis=1 ----------

t("D.sum axis=1", lambda: srep(agg_u().sum(axis=1)), lambda: srep(agg_p().sum(axis=1)))
t("S.sum min_count", lambda: rpd.Series([1.0, None, 3.0]).sum(min_count=2), lambda: pd.Series([1.0, float("nan"), 3.0]).sum(min_count=2))
t("D.all axis=1", lambda: srep(rpd.DataFrame({"a": [True, False], "b": [True, True]}).all(axis=1)), lambda: srep(pd.DataFrame({"a": [True, False], "b": [True, True]}).all(axis=1)))
t("D.min axis=1", lambda: srep(agg_u().min(axis=1)), lambda: srep(agg_p().min(axis=1)))

# ---------- D.sort_index / S.sort_index ----------

t("D.sort_index", lambda: drep(si_u().sort_index()), lambda: drep(si_p().sort_index()))
t("S.sort_index", lambda: srep(rpd.Series([1.0, 2.0, 3.0], index=["c", "a", "b"]).sort_index(ascending=False)), lambda: srep(pd.Series([1.0, 2.0, 3.0], index=["c", "a", "b"]).sort_index(ascending=False)))

# ---------- D.reindex columns ----------

t("D.reindex columns", lambda: drep(rix_u().reindex(columns=["a", "b"])), lambda: drep(rix_p().reindex(columns=["a", "b"])))

# ---------- D.combine_first ----------

t("D.combine_first", lambda: drep(cf_u().combine_first(cf2_u())), lambda: drep(cf_p().combine_first(cf2_p())))

# ---------- S.replace regex ----------

t("S.replace regex", lambda: srep(rep_u().replace(r"\d+", "#", regex=True)), lambda: srep(rep_p().replace(r"\d+", "#", regex=True)))

# ---------- D.assign ----------

t("D.assign", lambda: drep(rix_u().assign(c=lambda d: d["a"] * 2)), lambda: drep(rix_p().assign(c=lambda d: d["a"] * 2)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
