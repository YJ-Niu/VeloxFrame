"""第五十六轮行为对照探针：D.insert loc / D.reorder_levels / D.duplicated /
S.duplicated keep / D.drop_duplicates subset / D.update / D.isin list / S.isin /
D.eval / S.mask 标量 / D.nunique / S.nunique / S.diff 负数 / gb.nunique /
gb.unique / D.select_dtypes / S.unstack / D.stack future_stack。

用法: .venv/bin/python testing/verify/behavior_probe_round56.py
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

def ins_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def ins_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def rl_u():
    idx = rpd.MultiIndex.from_tuples([("a", "x"), ("b", "y")])
    return rpd.DataFrame({"v": [1.0, 2.0]}, index=idx)


def rl_p():
    idx = pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")])
    return pd.DataFrame({"v": [1.0, 2.0]}, index=idx)


def dup_u():
    return rpd.DataFrame({"a": [1, 1, 2], "b": [3, 3, 4]})


def dup_p():
    return pd.DataFrame({"a": [1, 1, 2], "b": [3, 3, 4]})


def sdk_u():
    return rpd.Series([1, 1, 1])


def sdk_p():
    return pd.Series([1, 1, 1])


def dd_u():
    return rpd.DataFrame({"a": [1, 1, 2], "b": [3, 5, 4]})


def dd_p():
    return pd.DataFrame({"a": [1, 1, 2], "b": [3, 5, 4]})


def upd_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def upd_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def isin_u():
    return rpd.DataFrame({"a": [1, 2], "b": [3, 4]})


def isin_p():
    return pd.DataFrame({"a": [1, 2], "b": [3, 4]})


def sisk_u():
    return rpd.Series([1, 2, 3])


def sisk_p():
    return pd.Series([1, 2, 3])


def ev_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def ev_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def msk_u():
    return rpd.Series([1.0, 2.0, 3.0])


def msk_p():
    return pd.Series([1.0, 2.0, 3.0])


def nun_u():
    return rpd.DataFrame({"a": [1, 1, 2], "b": [3, 4, 4]})


def nun_p():
    return pd.DataFrame({"a": [1, 1, 2], "b": [3, 4, 4]})


def snu_u():
    return rpd.Series([1, 1, 2, None])


def snu_p():
    return pd.Series([1, 1, 2, float("nan")])


def dn_u():
    return rpd.Series([1.0, 2.0, 4.0, 7.0])


def dn_p():
    return pd.Series([1.0, 2.0, 4.0, 7.0])


def gnu_u():
    return rpd.Series([1, 1, 2, 3])


def gnu_p():
    return pd.Series([1, 1, 2, 3])


def gu_u():
    return rpd.Series([1, 1, 2, 3])


def gu_p():
    return pd.Series([1, 1, 2, 3])


def sdt_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def sdt_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def unst_u():
    idx = rpd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")])
    return rpd.Series([1.0, 2.0, 3.0], index=idx)


def unst_p():
    idx = pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")])
    return pd.Series([1.0, 2.0, 3.0], index=idx)


def stk_u():
    return rpd.DataFrame({"x": [1.0, 2.0], "y": [3.0, 4.0]})


def stk_p():
    return pd.DataFrame({"x": [1.0, 2.0], "y": [3.0, 4.0]})


# ---------- D.insert loc / D.reorder_levels / D.duplicated ----------

t("D.insert loc", lambda: (lambda d: (d.insert(1, "y", 99.0), drep(d))[1])(ins_u()), lambda: (lambda d: (d.insert(1, "y", 99.0), drep(d))[1])(ins_p()))
t("D.reorder_levels", lambda: drep(rl_u().reorder_levels([1, 0])), lambda: drep(rl_p().reorder_levels([1, 0])))
t("D.duplicated", lambda: srep(dup_u().duplicated()), lambda: srep(dup_p().duplicated()))

# ---------- S.duplicated keep / D.drop_duplicates subset ----------

t("S.duplicated keep", lambda: srep(sdk_u().duplicated(keep="last")), lambda: srep(sdk_p().duplicated(keep="last")))
t("D.drop_duplicates subset", lambda: drep(dd_u().drop_duplicates(subset=["a"])), lambda: drep(dd_p().drop_duplicates(subset=["a"])))

# ---------- D.update / D.isin list / S.isin ----------

def upd_run(d, other):
    d.update(other)
    return drep(d)


t("D.update", lambda: upd_run(upd_u(), rpd.DataFrame({"a": [9.0, 9.0], "b": [None, 8.0]})), lambda: upd_run(upd_p(), pd.DataFrame({"a": [9.0, 9.0], "b": [float("nan"), 8.0]})))
t("D.isin list", lambda: drep(isin_u().isin([1, 3])), lambda: drep(isin_p().isin([1, 3])))
t("S.isin", lambda: srep(sisk_u().isin([1, 3])), lambda: srep(sisk_p().isin([1, 3])))

# ---------- D.eval / S.mask 标量 / D.nunique ----------

t("D.eval", lambda: srep(ev_u().eval("a + b")), lambda: srep(ev_p().eval("a + b")))
t("S.mask other", lambda: srep(msk_u().mask(msk_u() > 1, 0.0)), lambda: srep(msk_p().mask(msk_p() > 1, 0.0)))
t("D.nunique", lambda: srep(nun_u().nunique()), lambda: srep(nun_p().nunique()))

# ---------- S.nunique / S.diff 负数 / gb.nunique ----------

t("S.nunique", lambda: snu_u().nunique(), lambda: snu_p().nunique())
t("S.diff negative", lambda: srep(dn_u().diff(-1)), lambda: srep(dn_p().diff(-1)))
t("gb.nunique", lambda: srep(gnu_u().groupby([0, 0, 1, 1]).nunique()), lambda: srep(gnu_p().groupby([0, 0, 1, 1]).nunique()))

# ---------- gb.unique / D.select_dtypes / S.unstack / D.stack ----------

t("gb.unique", lambda: srep(gu_u().groupby([0, 0, 1, 1]).unique()), lambda: srep(gu_p().groupby([0, 0, 1, 1]).unique()))
t("D.select_dtypes", lambda: drep(sdt_u().select_dtypes(include=["float64"])), lambda: drep(sdt_p().select_dtypes(include=["float64"])))
t("S.unstack", lambda: drep(unst_u().unstack()), lambda: drep(unst_p().unstack()))
t("D.stack future_stack", lambda: srep(stk_u().stack(future_stack=True)), lambda: srep(stk_p().stack(future_stack=True)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
