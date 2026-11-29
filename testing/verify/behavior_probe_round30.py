"""第三十轮行为对照探针：explode / isin / between inclusive / all-any axis / cumsum axis
/ fillna method 守卫 / first-last 移除核查 / describe / S.map Series / set_index drop-append
/ Index 方法族（isin/map/drop/insert/take）。

用法: .venv/bin/python testing/verify/behavior_probe_round30.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；g(name, fa, fb) 异常类型对照。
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
    """异常类型对照（pandas 3.1.1 守卫/移除行为）。"""

    def kind(f):
        try:
            f()
            return "no-err"
        except TypeError:
            return "TypeError"
        except AttributeError:
            return "AttributeError"
        except Exception as e:
            return f"other:{type(e).__name__}"

    ka, kb = kind(fa), kind(fb)
    if ka == kb:
        print(f"PASS {name}")
    else:
        print(f"FAIL {name}:\n  us={ka!r}\n  pd={kb!r}")
        FAILS.append(name)


# ---------- fixtures ----------

def ex_u():
    return rpd.Series([[1, 2], [3], [4, 5]])


def ex_p():
    return pd.Series([[1, 2], [3], [4, 5]])


def dexp_u():
    return rpd.DataFrame({"a": [[1, 2], [3], [4, 5]], "b": ["x", "y", "z"]})


def dexp_p():
    return pd.DataFrame({"a": [[1, 2], [3], [4, 5]], "b": ["x", "y", "z"]})


def si_u():
    return rpd.Series([1, 2, 3, 1])


def si_p():
    return pd.Series([1, 2, 3, 1])


def dib_u():
    return rpd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})


def dib_p():
    return pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})


def bt_u():
    return rpd.Series([0.0, 1.0, 2.0, 3.0, 4.0])


def bt_p():
    return pd.Series([0.0, 1.0, 2.0, 3.0, 4.0])


def ab_u():
    return rpd.DataFrame({"a": [True, False, True], "b": [True, True, False]})


def ab_p():
    return pd.DataFrame({"a": [True, False, True], "b": [True, True, False]})


def ca_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [1.0, 3.0, 2.0]})


def ca_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [1.0, 3.0, 2.0]})


def sn_u():
    return rpd.Series([1.0, None, 3.0])


def sn_p():
    return pd.Series([1.0, float("nan"), 3.0])


def ds_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def ds_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def mp1_u():
    return rpd.Series([10, 20], index=rpd.Index(["a", "b"]))


def mp1_p():
    return pd.Series([10, 20], index=pd.Index(["a", "b"]))


def mp2_u():
    return rpd.Series([1, 2, 3], index=rpd.Index(["a", "b", "c"]))


def mp2_p():
    return pd.Series([1, 2, 3], index=pd.Index(["a", "b", "c"]))


def seti_u():
    return rpd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6], "v": [7.0, 8.0, 9.0]})


def seti_p():
    return pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6], "v": [7.0, 8.0, 9.0]})


# ---------- explode ----------

t("S.explode", lambda: srep(ex_u().explode()), lambda: srep(ex_p().explode()))
t("D.explode", lambda: drep(dexp_u().explode("a")), lambda: drep(dexp_p().explode("a")))

# ---------- isin ----------

t("S.isin", lambda: list(si_u().isin([1, 3])), lambda: list(si_p().isin([1, 3])))
t("D.isin", lambda: drep(dib_u().isin([1, 5])), lambda: drep(dib_p().isin([1, 5])))

# ---------- between ----------

t("S.between", lambda: list(bt_u().between(1, 3)), lambda: list(bt_p().between(1, 3)))
t("S.between neither", lambda: list(bt_u().between(1, 3, inclusive="neither")), lambda: list(bt_p().between(1, 3, inclusive="neither")))
t("S.between left", lambda: list(bt_u().between(1, 3, inclusive="left")), lambda: list(bt_p().between(1, 3, inclusive="left")))

# ---------- all / any axis ----------

t("D.all", lambda: list(ab_u().all()), lambda: list(ab_p().all()))
t("D.all axis=1", lambda: list(ab_u().all(axis=1)), lambda: list(ab_p().all(axis=1)))
t("D.any axis=1", lambda: list(ab_u().any(axis=1)), lambda: list(ab_p().any(axis=1)))

# ---------- cumsum axis ----------

t("D.cumsum", lambda: drep(ca_u().cumsum()), lambda: drep(ca_p().cumsum()))
t("D.cumsum axis=1", lambda: drep(ca_u().cumsum(axis=1)), lambda: drep(ca_p().cumsum(axis=1)))
t("D.cumprod axis=1", lambda: drep(ca_u().cumprod(axis=1)), lambda: drep(ca_p().cumprod(axis=1)))
t("D.diff axis=1", lambda: drep(ca_u().diff(axis=1)), lambda: drep(ca_p().diff(axis=1)))

# ---------- fillna method 守卫 / first-last 移除核查 ----------

# pd 3.x fillna(method=...) 已移除（TypeError）；first/last 3.x 移除状态以实证为准
g("S.fillna method", lambda: sn_u().fillna(method="ffill"), lambda: sn_p().fillna(method="ffill"))
t("S.first", lambda: norm(ds_u().first("2D")), lambda: norm(ds_p().first("2D")))
t("S.last", lambda: norm(ds_u().last("2D")), lambda: norm(ds_p().last("2D")))

# ---------- describe ----------

t("S.describe", lambda: srep(ds_u().describe()), lambda: srep(ds_p().describe()))
t("D.describe", lambda: drep(ca_u().describe()), lambda: drep(ca_p().describe()))

# ---------- S.map Series ----------

t("S.map series", lambda: srep(mp2_u().map(mp1_u())), lambda: srep(mp2_p().map(mp1_p())))

# ---------- set_index ----------

t("D.set_index", lambda: drep(seti_u().set_index("a")), lambda: drep(seti_p().set_index("a")))
t("D.set_index drop=False", lambda: drep(seti_u().set_index("a", drop=False)), lambda: drep(seti_p().set_index("a", drop=False)))
t("D.set_index 多列", lambda: (list(seti_u().set_index(["a", "b"]).index), list(seti_u().set_index(["a", "b"]).columns)), lambda: (list(seti_p().set_index(["a", "b"]).index), list(seti_p().set_index(["a", "b"]).columns)))

# ---------- Index 方法族 ----------

t("Index.isin", lambda: list(rpd.Index([1, 2, 3]).isin([1, 3])), lambda: list(pd.Index([1, 2, 3]).isin([1, 3])))
t("Index.map dict", lambda: list(rpd.Index(["a", "b", "c"]).map({"a": 1})), lambda: list(pd.Index(["a", "b", "c"]).map({"a": 1})))
t("Index.drop", lambda: list(rpd.Index([1, 2, 3]).drop([2])), lambda: list(pd.Index([1, 2, 3]).drop([2])))
t("Index.insert", lambda: list(rpd.Index([1, 3]).insert(1, 2)), lambda: list(pd.Index([1, 3]).insert(1, 2)))
t("Index.take", lambda: list(rpd.Index([10, 20, 30]).take([2, 0])), lambda: list(pd.Index([10, 20, 30]).take([2, 0])))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
