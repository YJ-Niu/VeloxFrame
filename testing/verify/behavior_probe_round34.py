"""第三十四轮行为对照探针：MultiIndex 层级操作（droplevel/swaplevel/reorder_levels/
get_level_values）/ resample 聚合族（mean/min/max/count/size/std）/ groupby transform/agg
深度 / ffill-bfill limit-limit_area。

用法: .venv/bin/python testing/verify/behavior_probe_round34.py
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

def mi_u():
    return rpd.Series(
        [1, 2, 3, 4],
        index=rpd.MultiIndex.from_tuples([("a", "x", 1), ("a", "y", 1), ("b", "x", 2), ("b", "y", 2)]),
    )


def mi_p():
    return pd.Series(
        [1, 2, 3, 4],
        index=pd.MultiIndex.from_tuples([("a", "x", 1), ("a", "y", 1), ("b", "x", 2), ("b", "y", 2)]),
    )


def lim_u():
    return rpd.Series([1.0, None, None, None, 2.0, None, None, 3.0])


def lim_p():
    return pd.Series([1.0, float("nan"), float("nan"), float("nan"), 2.0, float("nan"), float("nan"), 3.0])


def gby_u():
    return rpd.DataFrame(
        {
            "g": ["a", "a", "a", "b", "b"],
            "v": [1.0, 2.0, 3.0, 10.0, 20.0],
            "w": [5.0, 6.0, 7.0, 50.0, 60.0],
        }
    )


def gby_p():
    return pd.DataFrame(
        {
            "g": ["a", "a", "a", "b", "b"],
            "v": [1.0, 2.0, 3.0, 10.0, 20.0],
            "w": [5.0, 6.0, 7.0, 50.0, 60.0],
        }
    )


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


def rsd_u():
    idx = rpd.to_datetime(
        ["2024-01-01", "2024-01-01", "2024-01-02", "2024-01-02"]
    )
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [5.0, 6.0, 7.0, 8.0]}, index=idx)


def rsd_p():
    idx = pd.to_datetime(
        ["2024-01-01", "2024-01-01", "2024-01-02", "2024-01-02"]
    )
    return pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [5.0, 6.0, 7.0, 8.0]}, index=idx)


# ---------- MultiIndex 层级操作 ----------

t("S.droplevel", lambda: srep(mi_u().droplevel(0)), lambda: srep(mi_p().droplevel(0)))
t("S.swaplevel", lambda: srep(mi_u().swaplevel(0, 1)), lambda: srep(mi_p().swaplevel(0, 1)))
t("S.reorder_levels", lambda: srep(mi_u().reorder_levels([1, 0, 2])), lambda: srep(mi_p().reorder_levels([1, 0, 2])))
t("S.get_level_values", lambda: list(mi_u().index.get_level_values(1)), lambda: list(mi_p().index.get_level_values(1)))

# ---------- resample 聚合族 ----------

t("resample mean", lambda: srep(rs_u().resample("2D").mean()), lambda: srep(rs_p().resample("2D").mean()))
t("resample min", lambda: srep(rs_u().resample("2D").min()), lambda: srep(rs_p().resample("2D").min()))
t("resample max", lambda: srep(rs_u().resample("2D").max()), lambda: srep(rs_p().resample("2D").max()))
t("resample count", lambda: srep(rs_u().resample("2D").count()), lambda: srep(rs_p().resample("2D").count()))
t("resample size", lambda: srep(rs_u().resample("2D").size()), lambda: srep(rs_p().resample("2D").size()))
t("resample std", lambda: srep(rs_u().resample("2D").std()), lambda: srep(rs_p().resample("2D").std()))
t("D.resample mean", lambda: drep(rsd_u().resample("2D").mean()), lambda: drep(rsd_p().resample("2D").mean()))

# ---------- groupby transform / agg 深度 ----------

t("gb transform sum", lambda: drep(gby_u().groupby("g").transform("sum")), lambda: drep(gby_p().groupby("g").transform("sum")))
t("gb agg list", lambda: drep(gby_u().groupby("g").agg(["sum", "mean"])), lambda: drep(gby_p().groupby("g").agg(["sum", "mean"])))
t("gb agg dict", lambda: drep(gby_u().groupby("g").agg({"v": "sum"})), lambda: drep(gby_p().groupby("g").agg({"v": "sum"})))
t("gb filter", lambda: drep(gby_u().groupby("g").filter(lambda x: x["v"].sum() > 5)), lambda: drep(gby_p().groupby("g").filter(lambda x: x["v"].sum() > 5)))
t("gb head", lambda: drep(gby_u().groupby("g").head(1)), lambda: drep(gby_p().groupby("g").head(1)))
t("gb nth", lambda: drep(gby_u().groupby("g").nth(1)), lambda: drep(gby_p().groupby("g").nth(1)))

# ---------- ffill/bfill limit / limit_area ----------

t("ffill limit", lambda: srep(lim_u().ffill(limit=2)), lambda: srep(lim_p().ffill(limit=2)))
t("bfill limit", lambda: srep(lim_u().bfill(limit=2)), lambda: srep(lim_p().bfill(limit=2)))
t("ffill limit_area=inside", lambda: srep(lim_u().ffill(limit_area="inside")), lambda: srep(lim_p().ffill(limit_area="inside")))
t("ffill limit_area=outside", lambda: srep(lim_u().ffill(limit_area="outside")), lambda: srep(lim_p().ffill(limit_area="outside")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
