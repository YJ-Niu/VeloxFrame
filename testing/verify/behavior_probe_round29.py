"""第二十九轮行为对照探针：rank（method/dense/na_option）/ value_counts（normalize/ascending）
/ str 访问器（contains/startswith/endswith/len/strip/cat）/ D.pivot / S.nlargest keep /
reindex method / corrwith / idxmax / items / itertuples / to_frame。

用法: .venv/bin/python testing/verify/behavior_probe_round29.py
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


# ---------- fixtures ----------

def sr_u():
    return rpd.Series([3.0, None, 2.0, 1.0, 3.0])


def sr_p():
    return pd.Series([3.0, float("nan"), 2.0, 1.0, 3.0])


def sc_u():
    return rpd.Series([3, 1, 2, 1, 3], index=rpd.Index(["e", "a", "c", "b", "d"]))


def sc_p():
    return pd.Series([3, 1, 2, 1, 3], index=pd.Index(["e", "a", "c", "b", "d"]))


def ss_u():
    return rpd.Series(["a b", " c ", None, "ab"])


def ss_p():
    return pd.Series(["a b", " c ", float("nan"), "ab"])


def pv_u():
    return rpd.DataFrame({"c": ["x", "y", "x", "y"], "d": [1, 2, 2, 1], "v": [10, 20, 30, 40]})


def pv_p():
    return pd.DataFrame({"c": ["x", "y", "x", "y"], "d": [1, 2, 2, 1], "v": [10, 20, 30, 40]})


def rx_u():
    return rpd.Series([10.0, 20.0, 30.0, 40.0])


def rx_p():
    return pd.Series([10.0, 20.0, 30.0, 40.0])


def cw1_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def cw1_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def cw2_u():
    return rpd.Series([2.0, 4.0, 1.0, 8.0])


def cw2_p():
    return pd.Series([2.0, 4.0, 1.0, 8.0])


# ---------- rank ----------

t("S.rank", lambda: srep(sr_u().rank()), lambda: srep(sr_p().rank()))
t("S.rank dense", lambda: srep(sr_u().rank(method="dense")), lambda: srep(sr_p().rank(method="dense")))
t("S.rank desc", lambda: srep(sc_u().rank(ascending=False)), lambda: srep(sc_p().rank(ascending=False)))
t("S.rank bottom", lambda: srep(sr_u().rank(na_option="bottom")), lambda: srep(sr_p().rank(na_option="bottom")))

# ---------- value_counts ----------

t("S.value_counts", lambda: srep(sc_u().value_counts()), lambda: srep(sc_p().value_counts()))
t("S.value_counts normalize", lambda: srep(sc_u().value_counts(normalize=True)), lambda: srep(sc_p().value_counts(normalize=True)))
t("S.value_counts ascending", lambda: srep(sc_u().value_counts(ascending=True)), lambda: srep(sc_p().value_counts(ascending=True)))

# ---------- str 访问器 ----------

t("str.contains", lambda: list(ss_u().str.contains("a")), lambda: list(ss_p().str.contains("a")))
t("str.startswith", lambda: list(ss_u().str.startswith("a")), lambda: list(ss_p().str.startswith("a")))
t("str.endswith", lambda: list(ss_u().str.endswith("b")), lambda: list(ss_p().str.endswith("b")))
t("str.len", lambda: list(ss_u().str.len()), lambda: list(ss_p().str.len()))
t("str.strip", lambda: list(ss_u().str.strip()), lambda: list(ss_p().str.strip()))
t("str.cat", lambda: norm(ss_u().str.cat(sep="-")), lambda: norm(ss_p().str.cat(sep="-")))

# ---------- D.pivot ----------

t("D.pivot", lambda: drep(pv_u().pivot(index="c", columns="d", values="v")), lambda: drep(pv_p().pivot(index="c", columns="d", values="v")))
t("D.pivot 无 values", lambda: drep(pv_u().pivot(index="c", columns="d")), lambda: drep(pv_p().pivot(index="c", columns="d")))

# ---------- nlargest keep ----------

t("S.nlargest", lambda: srep(sc_u().nlargest(2)), lambda: srep(sc_p().nlargest(2)))
t("S.nlargest last", lambda: srep(sc_u().nlargest(2, keep="last")), lambda: srep(sc_p().nlargest(2, keep="last")))

# ---------- reindex method ----------

t("S.reindex ffill", lambda: srep(rx_u().reindex([0, 1, 3], method="ffill")), lambda: srep(rx_p().reindex([0, 1, 3], method="ffill")))

# ---------- corrwith ----------

t("S.corrwith", lambda: norm(round(cw1_u().corrwith(cw2_u()), 10)), lambda: norm(round(cw1_p().corrwith(cw2_p()), 10)))

# ---------- idxmax ----------

t("S.idxmax", lambda: norm(sc_u().idxmax()), lambda: norm(sc_p().idxmax()))

# ---------- items / itertuples / to_frame ----------

t("S.items", lambda: list(sc_u().items()), lambda: list(sc_p().items()))
t("D.itertuples", lambda: list(pv_u().itertuples()), lambda: list(pv_p().itertuples()))
t("S.to_frame", lambda: drep(sc_u().to_frame(name="x")), lambda: drep(sc_p().to_frame(name="x")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
