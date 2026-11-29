"""第二十四轮行为对照探针：窗口族 (rolling/EWM) + asfreq + Index/MultiIndex + groupby.agg。

用法: .venv/bin/python testing/verify/behavior_probe_round24.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, lambda, lambda)，单行内括号天然平衡。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
"""

import math
import warnings

import pandas as pd
import veloxframe as rpd
from veloxframe.indexes import MultiIndex as MI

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
    """DataFrame 归一为 (index, columns, rows)；浮点取 10 位小数容差（加法顺序噪声）。"""
    idx = list(d.index)
    cols = list(d.columns)
    try:
        rows = d.to_numpy().tolist()
        rows = [[round(v, 10) if isinstance(v, float) else v for v in row] for row in rows]
    except Exception as e:
        rows = f"<to_numpy {type(e).__name__}: {e}>"
    return (idx, cols, rows)


def t(name, fa, fb):
    """行为对照: fa/fb 各自返回一侧结果，归一后比较；异常也作为值比较。"""
    def run(f):
        try:
            return f()
        except Exception as e:
            return f"<{type(e).__name__}: {e}>"

    # 约定: fa = 我方 (veloxframe), fb = pandas
    na, nb = norm(run(fa)), norm(run(fb))
    if na != nb:
        print(f"FAIL {name}:\n  us={na!r}\n  pd={nb!r}")
        FAILS.append(name)
    else:
        print(f"PASS {name}")


# ---------- fixtures ----------

def sn_u():
    return rpd.Series([1.0, 2, 3, 4, 5])


def sn_p():
    return pd.Series([1.0, 2, 3, 4, 5])


def s_nan_u():
    return rpd.Series([1.0, None, 3.0, 4.0, 5.0])


def s_nan_p():
    return pd.Series([1.0, float("nan"), 3.0, 4.0, 5.0])


_TS = [
    "2024-01-01 00:00",
    "2024-01-01 01:00",
    "2024-01-01 02:00",
    "2024-01-01 03:00",
    "2024-01-01 04:00",
    "2024-01-01 05:00",
]


def ts_u():
    return rpd.Series([1.0, 2, 3, 2, 4, 5], index=rpd.to_datetime(_TS))


def ts_p():
    return pd.Series([1.0, 2, 3, 2, 4, 5], index=pd.to_datetime(_TS))


def du():
    return rpd.DataFrame({"a": [1.0, 2, 3], "b": [4.0, 5, 6]})


def dp():
    return pd.DataFrame({"a": [1.0, 2, 3], "b": [4.0, 5, 6]})


def ix_u():
    return rpd.Index([3, 1, 2], name="x")


def ix_p():
    return pd.Index([3, 1, 2], name="x")


def mi_u():
    return MI.from_tuples([("a", 1), ("a", 2), ("b", 1)], names=["l0", "l1"])


def mi_p():
    return pd.MultiIndex.from_tuples([("a", 1), ("a", 2), ("b", 1)], names=["l0", "l1"])


def gu():
    return rpd.Series([1, 2, 3, 4], index=rpd.Index(["a", "b", "a", "b"], name="k"))


def gp():
    return pd.Series([1, 2, 3, 4], index=pd.Index(["a", "b", "a", "b"], name="k"))


# 注意: pd 3.1.1 对无名单级 index 的 groupby(level=0) + dict 多函数/named agg 有自身 bug
# (KeyError 'a_sum' / TypeError unexpected kwarg)，fixture 用命名 index 避开
def dgu():
    return rpd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]}, index=rpd.Index(["x", "y", "x"], name="k"))


def dgp():
    return pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]}, index=pd.Index(["x", "y", "x"], name="k"))


# ---------- rolling ----------

t("rolling(2).sum", lambda: srep(sn_u().rolling(2).sum()), lambda: srep(sn_p().rolling(2).sum()))
t("rolling(2, min_periods=1).sum", lambda: srep(sn_u().rolling(2, min_periods=1).sum()), lambda: srep(sn_p().rolling(2, min_periods=1).sum()))
t("rolling(3, center=True).mean", lambda: srep(sn_u().rolling(3, center=True).mean()), lambda: srep(sn_p().rolling(3, center=True).mean()))
t("rolling(2, closed='left').sum", lambda: srep(sn_u().rolling(2, closed="left").sum()), lambda: srep(sn_p().rolling(2, closed="left").sum()))
t("rolling(3).median", lambda: srep(sn_u().rolling(3).median()), lambda: srep(sn_p().rolling(3).median()))
t("rolling(3).std", lambda: srep(sn_u().rolling(3).std()), lambda: srep(sn_p().rolling(3).std()))
t("rolling(3).var", lambda: srep(sn_u().rolling(3).var()), lambda: srep(sn_p().rolling(3).var()))
t("rolling(2).count", lambda: srep(sn_u().rolling(2).count()), lambda: srep(sn_p().rolling(2).count()))
t("rolling step=2", lambda: srep(sn_u().rolling(2, step=2).sum()), lambda: srep(sn_p().rolling(2, step=2).sum()))
t("rolling offset '3h'.sum", lambda: srep(ts_u().rolling("3h").sum()), lambda: srep(ts_p().rolling("3h").sum()))
t("rolling offset closed='left'", lambda: srep(ts_u().rolling("3h", closed="left").sum()), lambda: srep(ts_p().rolling("3h", closed="left").sum()))
t("rolling offset min_periods=2", lambda: srep(ts_u().rolling("2h", min_periods=2).sum()), lambda: srep(ts_p().rolling("2h", min_periods=2).sum()))
t("D.rolling(2).sum", lambda: drep(du().rolling(2).sum()), lambda: drep(dp().rolling(2).sum()))
t("D.rolling(2, min_periods=1).mean", lambda: drep(du().rolling(2, min_periods=1).mean()), lambda: drep(dp().rolling(2, min_periods=1).mean()))

# ---------- EWM ----------

t("ewm(span=3).mean", lambda: srep(sn_u().ewm(span=3).mean()), lambda: srep(sn_p().ewm(span=3).mean()))
t("ewm(span=3, adjust=False).mean", lambda: srep(sn_u().ewm(span=3, adjust=False).mean()), lambda: srep(sn_p().ewm(span=3, adjust=False).mean()))
t("ewm(com=2).mean", lambda: srep(sn_u().ewm(com=2).mean()), lambda: srep(sn_p().ewm(com=2).mean()))
t("ewm(halflife=2).mean", lambda: srep(sn_u().ewm(halflife=2).mean()), lambda: srep(sn_p().ewm(halflife=2).mean()))
t("ewm(alpha=0.5).mean", lambda: srep(sn_u().ewm(alpha=0.5).mean()), lambda: srep(sn_p().ewm(alpha=0.5).mean()))
t("ewm(span=3, ignore_na=True).mean", lambda: srep(s_nan_u().ewm(span=3, ignore_na=True).mean()), lambda: srep(s_nan_p().ewm(span=3, ignore_na=True).mean()))
t("ewm(span=3, ignore_na=False).mean", lambda: srep(s_nan_u().ewm(span=3, ignore_na=False).mean()), lambda: srep(s_nan_p().ewm(span=3, ignore_na=False).mean()))
t("ewm(span=3, min_periods=2).mean", lambda: srep(sn_u().ewm(span=3, min_periods=2).mean()), lambda: srep(sn_p().ewm(span=3, min_periods=2).mean()))
t("ewm(span=2).sum", lambda: srep(sn_u().ewm(span=2).sum()), lambda: srep(sn_p().ewm(span=2).sum()))
t("D.ewm(span=2).mean", lambda: drep(du().ewm(span=2).mean()), lambda: drep(dp().ewm(span=2).mean()))

# ---------- asfreq ----------

t("asfreq same freq", lambda: srep(ts_u().asfreq("1h")), lambda: srep(ts_p().asfreq("1h")))
t("asfreq upsample 30min", lambda: srep(ts_u().asfreq("30min")), lambda: srep(ts_p().asfreq("30min")))
t("asfreq downsample 2h", lambda: srep(ts_u().asfreq("2h")), lambda: srep(ts_p().asfreq("2h")))
t("asfreq 2h ffill", lambda: srep(ts_u().asfreq("2h", method="ffill")), lambda: srep(ts_p().asfreq("2h", method="ffill")))
t("asfreq 2h bfill", lambda: srep(ts_u().asfreq("2h", method="bfill")), lambda: srep(ts_p().asfreq("2h", method="bfill")))
t("asfreq upsample fill_value", lambda: srep(ts_u().asfreq("30min", fill_value=0)), lambda: srep(ts_p().asfreq("30min", fill_value=0)))
t("D.asfreq 2h", lambda: drep(rpd.DataFrame({"v": [1.0, 2, 3, 4]}, index=rpd.to_datetime(_TS[:4])).asfreq("2h")), lambda: drep(pd.DataFrame({"v": [1.0, 2, 3, 4]}, index=pd.to_datetime(_TS[:4])).asfreq("2h")))

# ---------- Index ----------

t("idx.isin", lambda: norm(ix_u().isin([1, 3])), lambda: norm(ix_p().isin([1, 3])))
t("idx.difference", lambda: list(ix_u().difference([1, 4])), lambda: list(ix_p().difference([1, 4])))
t("idx.intersection", lambda: list(ix_u().intersection([2, 4])), lambda: list(ix_p().intersection([2, 4])))
t("idx.union", lambda: list(ix_u().union([2, 4])), lambda: list(ix_p().union([2, 4])))
t("idx.symmetric_difference", lambda: list(ix_u().symmetric_difference([2, 4])), lambda: list(ix_p().symmetric_difference([2, 4])))
t("idx.drop", lambda: list(ix_u().drop([3])), lambda: list(ix_p().drop([3])))
t("idx.get_loc hit", lambda: norm(ix_u().get_loc(1)), lambda: norm(ix_p().get_loc(1)))
t("idx.get_loc miss", lambda: norm(ix_u().get_loc(9)), lambda: norm(ix_p().get_loc(9)))
t("idx.sort_values", lambda: list(ix_u().sort_values()), lambda: list(ix_p().sort_values()))
t("idx.astype", lambda: norm(rpd.Index([1.5, 2.5]).astype("int64")), lambda: norm(pd.Index([1.5, 2.5]).astype("int64")))
t("idx.rename", lambda: (list(ix_u().rename("y")), ix_u().rename("y").name), lambda: (list(ix_p().rename("y")), ix_p().rename("y").name))
t("idx.map callable", lambda: list(ix_u().map(lambda v: v * 10)), lambda: list(ix_p().map(lambda v: v * 10)))
t("idx.map dict", lambda: list(rpd.Index([1, 2, 3]).map({1: "a"})), lambda: list(pd.Index([1, 2, 3]).map({1: "a"})))
t("idx.where", lambda: list(ix_u().where([True, False, True])), lambda: list(ix_p().where([True, False, True])))
# 注: pd 3.1.1 已移除 Index.mask，我方保留（超集差异，记录于 OPTIMIZATION_LIST 7.31）
t("idx.insert", lambda: list(ix_u().insert(0, 9)), lambda: list(ix_p().insert(0, 9)))
t("idx.delete", lambda: list(ix_u().delete(1)), lambda: list(ix_p().delete(1)))
t("idx.searchsorted", lambda: norm(rpd.Index([1, 2, 3]).searchsorted(2)), lambda: norm(pd.Index([1, 2, 3]).searchsorted(2)))
t("idx.to_series", lambda: srep(ix_u().to_series()), lambda: srep(ix_p().to_series()))
t("idx.duplicated", lambda: norm(rpd.Index([1, 2, 1]).duplicated()), lambda: norm(pd.Index([1, 2, 1]).duplicated()))
t("idx.fillna", lambda: list(rpd.Index([1.0, None, 3.0]).fillna(0)), lambda: list(pd.Index([1.0, float("nan"), 3.0]).fillna(0)))
t("idx.to_frame", lambda: drep(rpd.Index([1, 2], name="c").to_frame()), lambda: drep(pd.Index([1, 2], name="c").to_frame()))
t("idx.any/all", lambda: (rpd.Index([0, 1]).any(), rpd.Index([0, 0]).all()), lambda: (pd.Index([0, 1]).any(), pd.Index([0, 0]).all()))
t("idx.min/max", lambda: (ix_u().min(), ix_u().max()), lambda: (ix_p().min(), ix_p().max()))
t("idx.argmin/argmax", lambda: (ix_u().argmin(), ix_u().argmax()), lambda: (ix_p().argmin(), ix_p().argmax()))

# ---------- MultiIndex ----------

t("mi.get_level_values(0)", lambda: list(mi_u().get_level_values(0)), lambda: list(mi_p().get_level_values(0)))
t("mi.get_level_values('l1')", lambda: list(mi_u().get_level_values("l1")), lambda: list(mi_p().get_level_values("l1")))
t("mi.levels", lambda: norm(mi_u().levels), lambda: norm(mi_p().levels))
t("mi.codes", lambda: norm(mi_u().codes), lambda: norm(mi_p().codes))
t("mi.names", lambda: list(mi_u().names), lambda: list(mi_p().names))
t("mi.droplevel(0)", lambda: list(mi_u().droplevel(0)), lambda: list(mi_p().droplevel(0)))
t("mi.swaplevel", lambda: list(mi_u().swaplevel()), lambda: list(mi_p().swaplevel()))
t("mi.get_loc tuple", lambda: norm(mi_u().get_loc(("a", 2))), lambda: norm(mi_p().get_loc(("a", 2))))
t("mi.tolist", lambda: list(mi_u().tolist()), lambda: list(mi_p().tolist()))

# ---------- groupby.agg ----------

t("g.agg('sum')", lambda: srep(gu().groupby(level=0).agg("sum")), lambda: srep(gp().groupby(level=0).agg("sum")))
t("g.agg list funcs", lambda: drep(gu().groupby(level=0).agg(["sum", "mean"])), lambda: drep(gp().groupby(level=0).agg(["sum", "mean"])))
t("g.agg lambda", lambda: srep(gu().groupby(level=0).agg(lambda x: x.max() - x.min())), lambda: srep(gp().groupby(level=0).agg(lambda x: x.max() - x.min())))
t("D.g.agg dict", lambda: drep(dgu().groupby(level=0).agg({"a": "sum", "b": "mean"})), lambda: drep(dgp().groupby(level=0).agg({"a": "sum", "b": "mean"})))
t("D.g.agg dict multi", lambda: drep(dgu().groupby(level=0).agg({"a": ["sum", "min"], "b": "max"})), lambda: drep(dgp().groupby(level=0).agg({"a": ["sum", "min"], "b": "max"})))
t("g.agg named (NamedAgg)", lambda: drep(dgu().groupby(level=0).agg(total=("a", "sum"))), lambda: drep(dgp().groupby(level=0).agg(total=("a", "sum"))))
t("S.agg list", lambda: drep(gu().groupby(level=0).agg(["max"])), lambda: drep(gp().groupby(level=0).agg(["max"])))
# 注: pd 3.1.1 的 SeriesGroupBy.agg(dict) 已不支持（SpecificationError: nested renamer），
# 我方保留 dict 形式（超集差异，记录于 OPTIMIZATION_LIST 7.31）

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
