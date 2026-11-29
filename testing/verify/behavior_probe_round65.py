"""第六十五轮行为对照探针：S.dropna subset（双侧 TypeError 锁）/
gb.nunique dropna=False / gb.nunique 默认 / D.infer_objects / S.array 值序 /
D.to_dict orient='list' / D.to_dict orient='dict' / gb.filter / D.isna /
S.mask other / D.set_axis index 列表 / S.rolling 偏移窗 count /
D.reindex copy / S.rename callable / D.update / S.where scalar cond /
gb.nelem（双侧 AttributeError 锁）/ D.explode。

用法: .venv/bin/python testing/verify/behavior_probe_round65.py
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

def dna_u():
    return rpd.Series([1.0, None, 3.0])


def dna_p():
    return pd.Series([1.0, None, 3.0])


def nun_u():
    return rpd.Series([1.0, None, 3.0, 4.0])


def nun_p():
    return pd.Series([1.0, None, 3.0, 4.0])


def inf_u():
    return rpd.DataFrame({"a": [1, 2], "b": ["x", "y"]})


def inf_p():
    return pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})


def arr_u():
    return rpd.Series([1.0, 2.0, 3.0])


def arr_p():
    return pd.Series([1.0, 2.0, 3.0])


def td_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def td_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def gfil_u():
    return rpd.Series([1.0, 2.0, 10.0, 20.0])


def gfil_p():
    return pd.Series([1.0, 2.0, 10.0, 20.0])


def isn_u():
    return rpd.DataFrame({"a": [1.0, None], "b": [None, 4.0]})


def isn_p():
    return pd.DataFrame({"a": [1.0, None], "b": [None, 4.0]})


def msk_u():
    return rpd.Series([1.0, 2.0, 3.0])


def msk_p():
    return pd.Series([1.0, 2.0, 3.0])


def sax_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def sax_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def rroll_u():
    idx = ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
    return rpd.Series([1.0, 2.0, 4.0, 8.0], index=pd.DatetimeIndex(idx))


def rroll_p():
    idx = ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
    return pd.Series([1.0, 2.0, 4.0, 8.0], index=pd.DatetimeIndex(idx))


def rcpy_u():
    return rpd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def rcpy_p():
    return pd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def rnm_u():
    return rpd.Series([10.0, 20.0, 30.0], index=[1, 2, 3])


def rnm_p():
    return pd.Series([10.0, 20.0, 30.0], index=[1, 2, 3])


def upd_u():
    return (
        rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]}),
        rpd.DataFrame({"a": [9.0, None]}),
    )


def upd_p():
    return (
        pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]}),
        pd.DataFrame({"a": [9.0, None]}),
    )


def whs_u():
    return rpd.Series([1.0, 2.0, 3.0])


def whs_p():
    return pd.Series([1.0, 2.0, 3.0])


def elm_u():
    return rpd.Series([1.0, 2.0, 3.0])


def elm_p():
    return pd.Series([1.0, 2.0, 3.0])


def ex_u():
    return rpd.DataFrame({"a": [[1, 2], [3]], "b": [4.0, 5.0]})


def ex_p():
    return pd.DataFrame({"a": [[1, 2], [3]], "b": [4.0, 5.0]})


# ---------- S.dropna subset 锁 / gb.nunique dropna / gb.nunique 默认 ----------

t("S.dropna subset", lambda: dna_u().dropna(subset=["x"]), lambda: dna_p().dropna(subset=["x"]))
t("gb.nunique dropna=False", lambda: srep(nun_u().groupby([0, 0, 1, 1]).nunique(dropna=False)), lambda: srep(nun_p().groupby([0, 0, 1, 1]).nunique(dropna=False)))
t("gb.nunique default", lambda: srep(nun_u().groupby([0, 0, 1, 1]).nunique()), lambda: srep(nun_p().groupby([0, 0, 1, 1]).nunique()))

# ---------- D.infer_objects / S.array 值序 ----------

t("D.infer_objects", lambda: drep(inf_u().infer_objects()), lambda: drep(inf_p().infer_objects()))
t("S.array values", lambda: [float(x) for x in arr_u().array], lambda: [float(x) for x in arr_p().array])

# ---------- D.to_dict list / D.to_dict dict ----------

t("D.to_dict list", lambda: norm(td_u().to_dict(orient="list")), lambda: norm(td_p().to_dict(orient="list")))
t("D.to_dict dict", lambda: norm(td_u().to_dict(orient="dict")), lambda: norm(td_p().to_dict(orient="dict")))

# ---------- gb.filter / D.isna ----------

t("gb.filter", lambda: srep(gfil_u().groupby([0, 0, 1, 1]).filter(lambda g: g.mean() > 5)), lambda: srep(gfil_p().groupby([0, 0, 1, 1]).filter(lambda g: g.mean() > 5)))
t("D.isna", lambda: drep(isn_u().isna()), lambda: drep(isn_p().isna()))

# ---------- S.mask other / D.set_axis index 列表 ----------

t("S.mask other", lambda: srep(msk_u().mask(msk_u() > 2, 99.0)), lambda: srep(msk_p().mask(msk_p() > 2, 99.0)))
t("D.set_axis index", lambda: drep(sax_u().set_axis(["r0", "r1"])), lambda: drep(sax_p().set_axis(["r0", "r1"])))

# ---------- S.rolling 偏移窗 count / D.reindex copy ----------

t("S.rolling 2D count", lambda: list(rroll_u().rolling("2D").count().values), lambda: list(rroll_p().rolling("2D").count().values))
t("D.reindex copy", lambda: drep(rcpy_u().reindex(index=["y", "z"], copy=False)), lambda: drep(rcpy_p().reindex(index=["y", "z"], copy=False)))

# ---------- S.rename callable / D.update ----------

t("S.rename callable", lambda: srep(rnm_u().rename(lambda x: x * 10)), lambda: srep(rnm_p().rename(lambda x: x * 10)))
t("D.update", lambda: (lambda a, b: (a.update(b), drep(a))[1])(upd_u()[0], upd_u()[1]), lambda: (lambda a, b: (a.update(b), drep(a))[1])(upd_p()[0], upd_p()[1]))

# ---------- S.where scalar cond / gb.nelem 锁 ----------

t("S.where scalar cond", lambda: srep(whs_u().where(whs_u() > 1, 0.0)), lambda: srep(whs_p().where(whs_p() > 1, 0.0)))
t("gb.nelem", lambda: elm_u().groupby([0, 0, 1]).nelem, lambda: elm_p().groupby([0, 0, 1]).nelem)

# ---------- D.explode ----------

t("D.explode", lambda: drep(ex_u().explode("a")), lambda: drep(ex_p().explode("a")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
