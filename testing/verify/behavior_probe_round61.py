"""第六十一轮行为对照探针：D.itertuples index=False / S.value_counts /
D.apply axis=1 行函数 / D.apply axis=0 列函数 / S.rolling min_periods /
D.ewm mean / SGB.apply callable / D.melt / D.to_numpy / S.idxmax /
D.to_json split / S.sort_values desc / D.fillna dict / S.reindex fill_value /
SGB.sem / D.rename_axis 列表 / S.between / D.where 布尔 DF。

用法: .venv/bin/python testing/verify/behavior_probe_round61.py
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

def it_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def it_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def vc_u():
    return rpd.Series([1.0, 2.0, 1.0, 3.0, 1.0])


def vc_p():
    return pd.Series([1.0, 2.0, 1.0, 3.0, 1.0])


def ap_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [10.0, 20.0, 30.0]})


def ap_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [10.0, 20.0, 30.0]})


def rr_u():
    return rpd.Series([1.0, 2.0, None, 4.0])


def rr_p():
    return pd.Series([1.0, 2.0, None, 4.0])


def ew_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0]})


def ew_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0]})


def ga_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def ga_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def me_u():
    return rpd.DataFrame(
        {"g": ["a", "b"], "a": [1.0, 2.0], "b": [3.0, 4.0]}
    )


def me_p():
    return pd.DataFrame(
        {"g": ["a", "b"], "a": [1.0, 2.0], "b": [3.0, 4.0]}
    )


def tn_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def tn_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def ix_u():
    return rpd.Series([1.0, 5.0, None, 3.0], index=["a", "b", "c", "d"])


def ix_p():
    return pd.Series([1.0, 5.0, None, 3.0], index=["a", "b", "c", "d"])


def tj_u():
    return rpd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def tj_p():
    return pd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def sv_u():
    return rpd.Series([3.0, 1.0, 2.0], index=["c", "a", "b"])


def sv_p():
    return pd.Series([3.0, 1.0, 2.0], index=["c", "a", "b"])


def ff_u():
    return rpd.DataFrame({"a": [1.0, None], "b": [None, 4.0]})


def ff_p():
    return pd.DataFrame({"a": [1.0, None], "b": [None, 4.0]})


def rf_u():
    return rpd.Series([1.0, 2.0], index=["a", "b"])


def rf_p():
    return pd.Series([1.0, 2.0], index=["a", "b"])


def sem_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def sem_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def ra_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def ra_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def bt_u():
    return rpd.Series([0.5, 1.5, 2.5, 3.5])


def bt_p():
    return pd.Series([0.5, 1.5, 2.5, 3.5])


def wh_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def wh_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


# ---------- D.itertuples / S.value_counts ----------

t("D.itertuples index=False", lambda: norm(list(it_u().itertuples(index=False))), lambda: norm(list(it_p().itertuples(index=False))))
t("S.value_counts", lambda: srep(vc_u().value_counts()), lambda: srep(vc_p().value_counts()))

# ---------- D.apply 行/列函数 ----------

t("D.apply axis=1", lambda: srep(ap_u().apply(lambda r: r["a"] + r["b"], axis=1)), lambda: srep(ap_p().apply(lambda r: r["a"] + r["b"], axis=1)))
t("D.apply axis=0", lambda: srep(ap_u().apply(lambda c: c.sum())), lambda: srep(ap_p().apply(lambda c: c.sum())))

# ---------- S.rolling min_periods / D.ewm mean ----------

t("S.rolling min_periods", lambda: srep(rr_u().rolling(3, min_periods=1).sum()), lambda: srep(rr_p().rolling(3, min_periods=1).sum()))
t("D.ewm mean", lambda: drep(ew_u().ewm(span=2).mean()), lambda: drep(ew_p().ewm(span=2).mean()))

# ---------- SGB.apply / D.melt ----------

t("SGB.apply", lambda: srep(ga_u().groupby([0, 0, 1, 1]).apply(lambda g: g.sum() - g.mean())), lambda: srep(ga_p().groupby([0, 0, 1, 1]).apply(lambda g: g.sum() - g.mean())))
t("D.melt", lambda: drep(me_u().melt(id_vars=["g"], value_vars=["a", "b"])), lambda: drep(me_p().melt(id_vars=["g"], value_vars=["a", "b"])))

# ---------- D.to_numpy / S.idxmax ----------

t("D.to_numpy", lambda: norm(tn_u().to_numpy().tolist()), lambda: norm(tn_p().to_numpy().tolist()))
t("S.idxmax", lambda: ix_u().idxmax(), lambda: ix_p().idxmax())

# ---------- D.to_json split / S.sort_values desc ----------

t("D.to_json split", lambda: tj_u().to_json(orient="split"), lambda: tj_p().to_json(orient="split"))
t("S.sort_values desc", lambda: srep(sv_u().sort_values(ascending=False)), lambda: srep(sv_p().sort_values(ascending=False)))

# ---------- D.fillna dict / S.reindex fill_value ----------

t("D.fillna dict", lambda: drep(ff_u().fillna({"a": 0.0, "b": 99.0})), lambda: drep(ff_p().fillna({"a": 0.0, "b": 99.0})))
t("S.reindex fill_value", lambda: srep(rf_u().reindex(["a", "c"], fill_value=0.0)), lambda: srep(rf_p().reindex(["a", "c"], fill_value=0.0)))

# ---------- SGB.sem / D.rename_axis 列表 ----------

t("SGB.sem", lambda: srep(sem_u().groupby([0, 0, 1, 1]).sem()), lambda: srep(sem_p().groupby([0, 0, 1, 1]).sem()))
t("D.rename_axis list", lambda: drep(ra_u().rename_axis(index=["r"])), lambda: drep(ra_p().rename_axis(index=["r"])))

# ---------- S.between / D.where 布尔 DF ----------

t("S.between", lambda: srep(bt_u().between(1.0, 3.0)), lambda: srep(bt_p().between(1.0, 3.0)))
t("D.where bool DF", lambda: drep(wh_u().where(wh_u() > 1.5)), lambda: drep(wh_p().where(wh_p() > 1.5)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
