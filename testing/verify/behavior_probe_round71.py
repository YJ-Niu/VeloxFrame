"""第七十一轮行为对照探针：S.first（锁）/ D.first（锁）/ D.last（锁）/
D.pivot 深度 / gb.first 深度 / gb.last 深度 / D.where 标量 other /
S.clip 深度 / D.round decimals 负数 / S.reorder_levels MI /
D.reorder_levels MI / S.swaplevel MI index / gb.nth 深度 /
to_datetime format / D.memory_usage deep / S.is_unique /
D.duplicated subset / gb.cummax。

用法: .venv/bin/python testing/verify/behavior_probe_round71.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。

注: DataFrame 类无 first/last（3.x 已移除）；dataframe.py 中 first/last
定义属 Resample 类（resample 聚合，pandas 仍存在），锁项验证 NDFrame 层。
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


def srep_r(s, nd=10):
    """Series 归一 + 浮点容差（10 位小数）。"""
    vals = [
        round(v, nd) if isinstance(v, float) and not math.isnan(v) else v
        for v in s.values
    ]
    return (list(s.index), vals)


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


def drep_n(d):
    """drep + 列标签 str 归一（架构偏差 ⑥：我方列标签统一 str）。"""
    idx, cols, rows = drep(d)
    return (idx, [str(c) for c in cols], rows)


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

def sfirst_u():
    return rpd.Series([1.0, 2.0])


def sfirst_p():
    return pd.Series([1.0, 2.0])


def dfirst_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def dfirst_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def dlast_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def dlast_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def dpt_u():
    return rpd.DataFrame(
        {"g": ["x", "x", "y"], "k": ["a", "b", "a"], "v": [1.0, 2.0, 3.0]}
    )


def dpt_p():
    return pd.DataFrame(
        {"g": ["x", "x", "y"], "k": ["a", "b", "a"], "v": [1.0, 2.0, 3.0]}
    )


def gfl_u():
    return rpd.Series([1.0, 2.0, None, 4.0])


def gfl_p():
    return pd.Series([1.0, 2.0, None, 4.0])


def dwr_u():
    return rpd.DataFrame({"a": [1.0, 3.0], "b": [2.0, 4.0]})


def dwr_p():
    return pd.DataFrame({"a": [1.0, 3.0], "b": [2.0, 4.0]})


def scl_u():
    return rpd.Series([1.0, 2.0, 4.0])


def scl_p():
    return pd.Series([1.0, 2.0, 4.0])


def drnd_u():
    return rpd.DataFrame({"a": [12, 15, 23]})


def drnd_p():
    return pd.DataFrame({"a": [12, 15, 23]})


def srelv_u():
    idx = rpd.MultiIndex.from_tuples([("a", 1), ("b", 2)])
    return rpd.Series([10.0, 20.0], index=idx)


def srelv_p():
    idx = pd.MultiIndex.from_tuples([("a", 1), ("b", 2)])
    return pd.Series([10.0, 20.0], index=idx)


def drelv_u():
    idx = rpd.MultiIndex.from_tuples([("a", 1), ("b", 2)])
    return rpd.DataFrame({"v": [1.0, 2.0]}, index=idx)


def drelv_p():
    idx = pd.MultiIndex.from_tuples([("a", 1), ("b", 2)])
    return pd.DataFrame({"v": [1.0, 2.0]}, index=idx)


def sswl_u():
    idx = rpd.MultiIndex.from_tuples([("a", 1), ("a", 2)])
    return rpd.Series([10.0, 20.0], index=idx)


def sswl_p():
    idx = pd.MultiIndex.from_tuples([("a", 1), ("a", 2)])
    return pd.Series([10.0, 20.0], index=idx)


def gnth_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gnth_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dmem_u():
    return rpd.DataFrame({"a": [1, 2], "b": [1.5, 2.5]})


def dmem_p():
    return pd.DataFrame({"a": [1, 2], "b": [1.5, 2.5]})


def suis_u():
    return rpd.Series([1.0, 2.0, 3.0])


def suis_p():
    return pd.Series([1.0, 2.0, 3.0])


def ddup_u():
    return rpd.DataFrame({"a": [1, 1, 2], "b": [3, 4, 5]})


def ddup_p():
    return pd.DataFrame({"a": [1, 1, 2], "b": [3, 4, 5]})


def gcmx_u():
    return rpd.Series([1.0, 3.0, 2.0, 10.0])


def gcmx_p():
    return pd.Series([1.0, 3.0, 2.0, 10.0])


# ---------- S.first 锁 / D.first 锁 / D.last 锁 ----------

t("S.first removed", lambda: sfirst_u().first, lambda: sfirst_p().first)
t("D.first removed", lambda: dfirst_u().first, lambda: dfirst_p().first)
t("D.last removed", lambda: dlast_u().last, lambda: dlast_p().last)

# ---------- D.pivot 深度 / gb.first 深度 ----------

t("D.pivot depth", lambda: drep_n(dpt_u().pivot(index="g", columns="k", values="v")), lambda: drep_n(dpt_p().pivot(index="g", columns="k", values="v")))
t("gb.first depth", lambda: srep(gfl_u().groupby([0, 0, 1, 1]).first()), lambda: srep(gfl_p().groupby([0, 0, 1, 1]).first()))

# ---------- gb.last 深度 / D.where 标量 other ----------

t("gb.last depth", lambda: srep(gfl_u().groupby([0, 0, 1, 1]).last()), lambda: srep(gfl_p().groupby([0, 0, 1, 1]).last()))
t("D.where scalar other", lambda: drep(dwr_u().where(dwr_u() > 1.5, 0.0)), lambda: drep(dwr_p().where(dwr_p() > 1.5, 0.0)))

# ---------- S.clip 深度 / D.round 负数 ----------

t("S.clip depth", lambda: srep(scl_u().clip(1.5, 3.5)), lambda: srep(scl_p().clip(1.5, 3.5)))
t("D.round negative", lambda: drep_n(drnd_u().round(-1)), lambda: drep_n(drnd_p().round(-1)))

# ---------- S.reorder_levels MI / D.reorder_levels MI ----------

t("S.reorder_levels MI", lambda: srep(srelv_u().reorder_levels([1, 0])), lambda: srep(srelv_p().reorder_levels([1, 0])))
t("D.reorder_levels MI", lambda: drep(drelv_u().reorder_levels([1, 0])), lambda: drep(drelv_p().reorder_levels([1, 0])))

# ---------- S.swaplevel MI / gb.nth 深度 ----------

t("S.swaplevel MI", lambda: srep(sswl_u().swaplevel(0, 1)), lambda: srep(sswl_p().swaplevel(0, 1)))
t("gb.nth depth", lambda: srep(gnth_u().groupby([0, 0, 1, 1]).nth(0)), lambda: srep(gnth_p().groupby([0, 0, 1, 1]).nth(0)))

# ---------- to_datetime format / D.memory_usage deep ----------

t("to_datetime format", lambda: list(rpd.to_datetime(["2024-01-01", "2024-02-01"], format="%Y-%m-%d")), lambda: list(pd.to_datetime(["2024-01-01", "2024-02-01"], format="%Y-%m-%d")))
t("D.memory_usage deep", lambda: srep(dmem_u().memory_usage(deep=True)), lambda: srep(dmem_p().memory_usage(deep=True)))

# ---------- S.is_unique / D.duplicated subset ----------

t("S.is_unique", lambda: suis_u().is_unique, lambda: suis_p().is_unique)
t("D.duplicated subset", lambda: srep(ddup_u().duplicated(subset="a")), lambda: srep(ddup_p().duplicated(subset="a")))

# ---------- gb.cummax ----------

t("gb.cummax", lambda: srep(gcmx_u().groupby([0, 0, 1, 1]).cummax()), lambda: srep(gcmx_p().groupby([0, 0, 1, 1]).cummax()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
