"""第三十七轮行为对照探针：gb transform 深度 / gb 聚合族（std/cumsum/shift/apply）/
S-D shift / asof / is_unique / reindex / Index 名称操作 / set_axis / add_prefix。

用法: .venv/bin/python testing/verify/behavior_probe_round37.py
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

def sg_u():
    return rpd.Series([1.0, 2.0, 1.0, 3.0, 2.0], name="v")


def sg_p():
    return pd.Series([1.0, 2.0, 1.0, 3.0, 2.0], name="v")


def gby_u():
    return rpd.DataFrame(
        {
            "g": ["a", "a", "b", "b", "c"],
            "v": [1.0, 2.0, 3.0, 1.0, 5.0],
            "w": [10.0, 20.0, 30.0, 40.0, 50.0],
        }
    )


def gby_p():
    return pd.DataFrame(
        {
            "g": ["a", "a", "b", "b", "c"],
            "v": [1.0, 2.0, 3.0, 1.0, 5.0],
            "w": [10.0, 20.0, 30.0, 40.0, 50.0],
        }
    )


def sh_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def sh_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def shd_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def shd_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def as_u():
    return rpd.Series([1.0, 2.0, 3.0], index=[1, 3, 7])


def as_p():
    return pd.Series([1.0, 2.0, 3.0], index=[1, 3, 7])


def ri_u():
    return rpd.Series([1.0, 2.0], index=[1, 2])


def ri_p():
    return pd.Series([1.0, 2.0], index=[1, 2])


def rid_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]}, index=["x", "y"])


def rid_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]}, index=["x", "y"])


def idx_u():
    return rpd.Index([1, 2, 3])


def idx_p():
    return pd.Index([1, 2, 3])


# ---------- gb transform / 聚合族 ----------

t("S.gb transform list", lambda: drep(sg_u().groupby([sg_u() > 1.5]).transform(["sum", "mean"])), lambda: drep(sg_p().groupby([sg_p() > 1.5]).transform(["sum", "mean"])))
t("D.gb transform dict", lambda: drep(gby_u().groupby("g").transform({"v": "sum"})), lambda: drep(gby_p().groupby("g").transform({"v": "sum"})))
t("S.gb std", lambda: srep(gby_u().groupby("g")["v"].std()), lambda: srep(gby_p().groupby("g")["v"].std()))
t("D.gb sum", lambda: drep(gby_u().groupby("g").sum()), lambda: drep(gby_p().groupby("g").sum()))
t("S.gb cumsum", lambda: srep(gby_u().groupby("g")["v"].cumsum()), lambda: srep(gby_p().groupby("g")["v"].cumsum()))
t("S.gb shift", lambda: srep(gby_u().groupby("g")["v"].shift(1)), lambda: srep(gby_p().groupby("g")["v"].shift(1)))
t("D.gb apply", lambda: drep(gby_u().groupby("g").apply(lambda x: x * 2)), lambda: drep(gby_p().groupby("g").apply(lambda x: x * 2)))

# ---------- shift / asof ----------

t("S.shift fill_value", lambda: srep(sh_u().shift(-2, fill_value=0.0)), lambda: srep(sh_p().shift(-2, fill_value=0.0)))
t("D.shift axis=1", lambda: drep(shd_u().shift(1, axis=1)), lambda: drep(shd_p().shift(1, axis=1)))
t("S.asof", lambda: srep(as_u().asof([0, 2, 3, 5, 10])), lambda: srep(as_p().asof([0, 2, 3, 5, 10])))

# ---------- is_unique ----------

t("S.is_unique", lambda: sh_u().is_unique(), lambda: sh_p().is_unique())
t("Index.is_unique", lambda: idx_u().is_unique(), lambda: idx_p().is_unique())

# ---------- reindex ----------

t("S.reindex fill_value", lambda: srep(ri_u().reindex([0, 1, 2, 3], fill_value=99.0)), lambda: srep(ri_p().reindex([0, 1, 2, 3], fill_value=99.0)))
t("D.reindex columns", lambda: drep(rid_u().reindex(columns=["b", "a"])), lambda: drep(rid_p().reindex(columns=["b", "a"])))

# ---------- Index 名称 / set_axis / add_prefix ----------

t("Index.rename", lambda: list(idx_u().rename("year")), lambda: list(idx_p().rename("year")))
t("Index.names", lambda: idx_u().names, lambda: idx_p().names)
t("D.set_axis", lambda: drep(rid_u().set_axis(["p", "q"], axis=0)), lambda: drep(rid_p().set_axis(["p", "q"], axis=0)))
t("D.add_prefix/suffix", lambda: drep(shd_u().add_prefix("x_").add_suffix("_y")), lambda: drep(shd_p().add_prefix("x_").add_suffix("_y")))
t("S.rename name", lambda: (sg_u().rename("vals").name, list(sg_u().rename("vals").values)), lambda: (sg_p().rename("vals").name, list(sg_p().rename("vals").values)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
