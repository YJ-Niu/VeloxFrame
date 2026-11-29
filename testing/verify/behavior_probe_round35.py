"""第三十五轮行为对照探针：describe / nlargest-keep / Index 集合操作与 join /
gb nunique-size-sem-median / S.groupby.agg / eval / expanding / cumsum initial /
reindex ffill / isin / duplicated。

用法: .venv/bin/python testing/verify/behavior_probe_round35.py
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

def desc_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def desc_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def desc2_u():
    return rpd.DataFrame(
        {
            "num": [1.0, 2.0, 3.0, 4.0],
            "str": ["a", "b", "c", "d"],
            "num2": [5.0, 6.0, 7.0, 8.0],
        }
    )


def desc2_p():
    return pd.DataFrame(
        {
            "num": [1.0, 2.0, 3.0, 4.0],
            "str": ["a", "b", "c", "d"],
            "num2": [5.0, 6.0, 7.0, 8.0],
        }
    )


def nl_u():
    return rpd.Series([3.0, 1.0, 3.0, 2.0, 3.0])


def nl_p():
    return pd.Series([3.0, 1.0, 3.0, 2.0, 3.0])


def nld_u():
    return rpd.DataFrame({"a": [1.0, 1.0, 2.0, 1.0], "b": [1, 2, 3, 4]})


def nld_p():
    return pd.DataFrame({"a": [1.0, 1.0, 2.0, 1.0], "b": [1, 2, 3, 4]})


def i1_u():
    return rpd.Index([3, 1, 2])


def i1_p():
    return pd.Index([3, 1, 2])


def i2_u():
    return rpd.Index([2, 3, 4])


def i2_p():
    return pd.Index([2, 3, 4])


def gby_u():
    return rpd.DataFrame(
        {
            "g": ["a", "a", "b", "b", "c"],
            "v": [1.0, 2.0, 3.0, 1.0, 5.0],
            "w": ["x", "y", "x", "x", "z"],
        }
    )


def gby_p():
    return pd.DataFrame(
        {
            "g": ["a", "a", "b", "b", "c"],
            "v": [1.0, 2.0, 3.0, 1.0, 5.0],
            "w": ["x", "y", "x", "x", "z"],
        }
    )


def sg_u():
    return rpd.Series([1.0, 2.0, 1.0, 3.0], name="v")


def sg_p():
    return pd.Series([1.0, 2.0, 1.0, 3.0], name="v")


def evd_u():
    return rpd.DataFrame({"A": [1.0, 2.0], "B": [3.0, 4.0]})


def evd_p():
    return pd.DataFrame({"A": [1.0, 2.0], "B": [3.0, 4.0]})


def ex_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def ex_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def rr_u():
    return rpd.Series([1.0, None, 3.0], index=[1, 2, 3])


def rr_p():
    return pd.Series([1.0, float("nan"), 3.0], index=[1, 2, 3])


def dup_u():
    return rpd.Series([1.0, 2.0, 1.0, 3.0])


def dup_p():
    return pd.Series([1.0, 2.0, 1.0, 3.0])


def isu_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def isu_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


# ---------- describe ----------

t("S.describe", lambda: srep(desc_u().describe()), lambda: srep(desc_p().describe()))
t("D.describe", lambda: drep(desc2_u().describe()), lambda: drep(desc2_p().describe()))

# ---------- nlargest / keep ----------

t("S.nlargest", lambda: srep(nl_u().nlargest(2)), lambda: srep(nl_p().nlargest(2)))
t("D.nlargest keep=all", lambda: drep(nld_u().nlargest(1, "a", keep="all")), lambda: drep(nld_p().nlargest(1, "a", keep="all")))

# ---------- Index 集合操作 / join ----------

t("Index.union", lambda: list(i1_u().union(i2_u())), lambda: list(i1_p().union(i2_p())))
t("Index.intersection", lambda: list(i1_u().intersection(i2_u())), lambda: list(i1_p().intersection(i2_p())))
t("Index.difference", lambda: list(i1_u().difference(i2_u())), lambda: list(i1_p().difference(i2_p())))
t("Index.join inner", lambda: list(i1_u().join(i2_u(), how="inner")), lambda: list(i1_p().join(i2_p(), how="inner")))

# ---------- groupby 深度 ----------

t("gb nunique", lambda: srep(gby_u().groupby("g")["w"].nunique()), lambda: srep(gby_p().groupby("g")["w"].nunique()))
t("gb size", lambda: srep(gby_u().groupby("g").size()), lambda: srep(gby_p().groupby("g").size()))
t("gb sem", lambda: srep(gby_u().groupby("g")["v"].sem()), lambda: srep(gby_p().groupby("g")["v"].sem()))
t("gb median", lambda: srep(gby_u().groupby("g")["v"].median()), lambda: srep(gby_p().groupby("g")["v"].median()))
# 注: 结果 DataFrame 用 drep（我方 D.values 为行 dict 列表，与 pd 2D ndarray 是架构差异）
t("S.groupby agg list", lambda: drep(sg_u().groupby([sg_u() > 1.5]).agg(["sum", "count"])), lambda: drep(sg_p().groupby([sg_p() > 1.5]).agg(["sum", "count"])))

# ---------- eval ----------

t("D.eval", lambda: srep(evd_u().eval("A + B * 2")), lambda: srep(evd_p().eval("A + B * 2")))
t("D.eval 复杂", lambda: srep(evd_u().eval("(A * B) / (A + B)")), lambda: srep(evd_p().eval("(A * B) / (A + B)")))

# ---------- expanding / cumsum initial ----------

t("S.expanding sum", lambda: srep(ex_u().expanding().sum()), lambda: srep(ex_p().expanding().sum()))
t("S.cumsum initial", lambda: srep(ex_u().cumsum(initial=10)), lambda: srep(ex_p().cumsum(initial=10)))

# ---------- reindex ffill ----------

t("S.reindex ffill", lambda: srep(rr_u().reindex([1, 2, 3, 4], method="ffill")), lambda: srep(rr_p().reindex([1, 2, 3, 4], method="ffill")))

# ---------- isin / duplicated ----------

t("S.isin", lambda: srep(isu_u().isin([1.0, 3.0])), lambda: srep(isu_p().isin([1.0, 3.0])))
t("D.isin", lambda: drep(evd_u().isin([1.0, 4.0])), lambda: drep(evd_p().isin([1.0, 4.0])))
t("S.duplicated", lambda: srep(dup_u().duplicated()), lambda: srep(dup_p().duplicated()))
t("S.drop_duplicates", lambda: srep(dup_u().drop_duplicates()), lambda: srep(dup_p().drop_duplicates()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
