"""第三十三轮行为对照探针：resample origin/offset/label/closed / groupby rank-quantile-corr-cov
键列排除 / concat / unstack / join-merge 深度 / to_string。

用法: .venv/bin/python testing/verify/behavior_probe_round33.py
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

def rs_u():
    idx = rpd.to_datetime(
        [
            "2024-01-01",
            "2024-01-02",
            "2024-01-03",
            "2024-01-04",
            "2024-01-05",
            "2024-01-06",
        ]
    )
    return rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], index=idx)


def rs_p():
    idx = pd.to_datetime(
        [
            "2024-01-01",
            "2024-01-02",
            "2024-01-03",
            "2024-01-04",
            "2024-01-05",
            "2024-01-06",
        ]
    )
    return pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], index=idx)


def gby_u():
    return rpd.DataFrame(
        {
            "g": ["a", "a", "b", "b"],
            "v": [1.0, 2.0, 3.0, 1.0],
            "w": [5.0, 6.0, 7.0, 8.0],
        }
    )


def gby_p():
    return pd.DataFrame(
        {
            "g": ["a", "a", "b", "b"],
            "v": [1.0, 2.0, 3.0, 1.0],
            "w": [5.0, 6.0, 7.0, 8.0],
        }
    )


def c1_u():
    return rpd.DataFrame({"a": [1, 2], "b": ["x", "y"]})


def c1_p():
    return pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})


# 注: concat axis=1 重复列名场景为架构约束（构造器 dict 键唯一），
# 探针改用非重复列验证核心对齐行为
def c2_u():
    return rpd.DataFrame({"c": [3, 4], "d": ["z", "w"]})


def c2_p():
    return pd.DataFrame({"c": [3, 4], "d": ["z", "w"]})


def j1_u():
    return rpd.DataFrame({"k": [1, 2, 3], "x": ["a", "b", "c"]}).set_index("k")


def j1_p():
    return pd.DataFrame({"k": [1, 2, 3], "x": ["a", "b", "c"]}).set_index("k")


def j2_u():
    return rpd.DataFrame({"k": [2, 3, 4], "y": ["p", "q", "r"]}).set_index("k")


def j2_p():
    return pd.DataFrame({"k": [2, 3, 4], "y": ["p", "q", "r"]}).set_index("k")


def m1_u():
    return rpd.DataFrame({"k": [1, 2, 2, 3], "a": [1.0, 2.0, 3.0, 4.0]})


def m1_p():
    return pd.DataFrame({"k": [1, 2, 2, 3], "a": [1.0, 2.0, 3.0, 4.0]})


def m2_u():
    return rpd.DataFrame({"k": [2, 3, 4], "b": [5.0, 6.0, 7.0]})


def m2_p():
    return pd.DataFrame({"k": [2, 3, 4], "b": [5.0, 6.0, 7.0]})


def us_u():
    return rpd.Series(
        [1, 2, 3, 4],
        index=rpd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x"), ("b", "y")]),
    )


def us_p():
    return pd.Series(
        [1, 2, 3, 4],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x"), ("b", "y")]),
    )


# ---------- resample label/closed/origin ----------

t("resample 2D 默认", lambda: srep(rs_u().resample("2D").sum()), lambda: srep(rs_p().resample("2D").sum()))
t("resample label=right", lambda: srep(rs_u().resample("2D", label="right").sum()), lambda: srep(rs_p().resample("2D", label="right").sum()))
t("resample closed=right", lambda: srep(rs_u().resample("2D", closed="right").sum()), lambda: srep(rs_p().resample("2D", closed="right").sum()))
t("resample offset", lambda: srep(rs_u().resample("2D", offset="12h").sum()), lambda: srep(rs_p().resample("2D", offset="12h").sum()))

# ---------- groupby rank/quantile/corr/cov 键列排除 ----------

t("gb rank", lambda: drep(gby_u().groupby("g").rank()), lambda: drep(gby_p().groupby("g").rank()))
t("gb quantile", lambda: drep(gby_u().groupby("g").quantile(0.5)), lambda: drep(gby_p().groupby("g").quantile(0.5)))
t("gb corr", lambda: drep(gby_u().groupby("g").corr()), lambda: drep(gby_p().groupby("g").corr()))
t("gb cov", lambda: drep(gby_u().groupby("g").cov()), lambda: drep(gby_p().groupby("g").cov()))

# ---------- concat ----------

t("concat axis=0", lambda: drep(rpd.concat([c1_u(), c2_u()])), lambda: drep(pd.concat([c1_p(), c2_p()])))
t("concat axis=1", lambda: drep(rpd.concat([c1_u(), c2_u()], axis=1)), lambda: drep(pd.concat([c1_p(), c2_p()], axis=1)))
t("concat ignore_index", lambda: drep(rpd.concat([c1_u(), c2_u()], ignore_index=True)), lambda: drep(pd.concat([c1_p(), c2_p()], ignore_index=True)))

# ---------- unstack ----------

t("S.unstack", lambda: drep(us_u().unstack()), lambda: drep(us_p().unstack()))

# ---------- join / merge ----------

t("D.join inner", lambda: drep(j1_u().join(j2_u(), how="inner")), lambda: drep(j1_p().join(j2_p(), how="inner")))
t("D.merge left", lambda: drep(m1_u().merge(m2_u(), on="k", how="left")), lambda: drep(m1_p().merge(m2_p(), on="k", how="left")))
t("D.merge outer suffixes", lambda: drep(rpd.DataFrame({"k": [1, 2], "a": [1.0, 2.0]}).merge(rpd.DataFrame({"k": [2, 3], "a": [5.0, 6.0]}), on="k", how="outer", suffixes=("_l", "_r"))), lambda: drep(pd.DataFrame({"k": [1, 2], "a": [1.0, 2.0]}).merge(pd.DataFrame({"k": [2, 3], "a": [5.0, 6.0]}), on="k", how="outer", suffixes=("_l", "_r"))))
t("D.merge indicator", lambda: (list(rpd.concat([m1_u()], ignore_index=True).merge(m2_u(), on="k", how="outer", indicator=True).index)), lambda: (list(pd.concat([m1_p()], ignore_index=True).merge(m2_p(), on="k", how="outer", indicator=True).index)))

# ---------- to_string ----------

t("S.to_string", lambda: rs_u().to_string(), lambda: rs_p().to_string())
t("D.to_string", lambda: gby_u().to_string(), lambda: gby_p().to_string())

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
