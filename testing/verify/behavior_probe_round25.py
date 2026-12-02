"""第二十五轮行为对照探针：groupby 深度 (transform/filter/cum*/nunique/idx*/size/head/tail/get_group)
+ rank / clip / interpolate / shift/diff/pct_change / 排序族 / 序列导出 (to_dict/to_records/explode)。

用法: .venv/bin/python testing/verify/behavior_probe_round25.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, lambda, lambda)；约定 fa=我方(veloxframe)、fb=pandas。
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
    """异常类型对照（pandas 3.1.1 守卫行为，如 TypeError）。"""

    def kind(f):
        try:
            f()
            return "no-err"
        except TypeError:
            return "TypeError"
        except Exception as e:
            return f"other:{type(e).__name__}"

    ka, kb = kind(fa), kind(fb)
    if ka == kb:
        print(f"PASS {name}")
    else:
        print(f"FAIL {name}:\n  us={ka!r}\n  pd={kb!r}")
        FAILS.append(name)


# ---------- fixtures ----------

def gsu():
    return rpd.Series(
        [1, 2, 3, 4, 5, 6], index=rpd.Index(["a", "b", "a", "b", "a", "b"], name="k")
    ).groupby(level=0)


def gsp():
    return pd.Series(
        [1, 2, 3, 4, 5, 6], index=pd.Index(["a", "b", "a", "b", "a", "b"], name="k")
    ).groupby(level=0)


def dgu():
    return rpd.DataFrame(
        {"g": ["x", "y", "x", "y", "x", "y"], "a": [1, 2, 3, 4, 5, 6], "b": [10, 20, 30, 40, 50, 60]}
    ).groupby("g")


def dgp():
    return pd.DataFrame(
        {"g": ["x", "y", "x", "y", "x", "y"], "a": [1, 2, 3, 4, 5, 6], "b": [10, 20, 30, 40, 50, 60]}
    ).groupby("g")


def s_u():
    return rpd.Series([3, 1, 2, 4, 5])


def s_p():
    return pd.Series([3, 1, 2, 4, 5])


def sn_u():
    return rpd.Series([1.0, None, 3.0, None, 5.0])


def sn_p():
    return pd.Series([1.0, float("nan"), 3.0, float("nan"), 5.0])


def ts_nan_u():
    return rpd.Series(
        [1.0, None, 5.0],
        index=rpd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-04"]),
    )


def ts_nan_p():
    return pd.Series(
        [1.0, float("nan"), 5.0],
        index=pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-04"]),
    )


def s_shuf_u():
    return rpd.Series([3, 1, 2], index=rpd.Index([2, 0, 1]))


def s_shuf_p():
    return pd.Series([3, 1, 2], index=pd.Index([2, 0, 1]))


def du():
    return rpd.DataFrame({"a": [3, 1, 2], "b": [4, 2, 5]})


def dp():
    return pd.DataFrame({"a": [3, 1, 2], "b": [4, 2, 5]})


def slist_u():
    return rpd.Series([[1, 2], [3], None], index=rpd.Index([0, 1, 2]))


def slist_p():
    return pd.Series([[1, 2], [3], float("nan")], index=pd.Index([0, 1, 2]))


def dl_u():
    return rpd.DataFrame({"v": [1, 2], "lst": [[1, 2], [3]]})


def dl_p():
    return pd.DataFrame({"v": [1, 2], "lst": [[1, 2], [3]]})


# ---------- S groupby ----------

t("S.g.transform sum", lambda: srep(gsu().transform("sum")), lambda: srep(gsp().transform("sum")))
t("S.g.transform mean", lambda: srep(gsu().transform("mean")), lambda: srep(gsp().transform("mean")))
t("S.g.transform lambda", lambda: srep(gsu().transform(lambda x: x - x.mean())), lambda: srep(gsp().transform(lambda x: x - x.mean())))
t("S.g.filter", lambda: srep(gsu().filter(lambda x: x.mean() > 3)), lambda: srep(gsp().filter(lambda x: x.mean() > 3)))
t("S.g.cumsum", lambda: srep(gsu().cumsum()), lambda: srep(gsp().cumsum()))
t("S.g.cumprod", lambda: srep(gsu().cumprod()), lambda: srep(gsp().cumprod()))
t("S.g.cummax", lambda: srep(gsu().cummax()), lambda: srep(gsp().cummax()))
t("S.g.cummin", lambda: srep(gsu().cummin()), lambda: srep(gsp().cummin()))
t("S.g.nunique", lambda: srep(gsu().nunique()), lambda: srep(gsp().nunique()))
t("S.g.size", lambda: srep(gsu().size()), lambda: srep(gsp().size()))
t("S.g.idxmax", lambda: srep(gsu().idxmax()), lambda: srep(gsp().idxmax()))
t("S.g.idxmin", lambda: srep(gsu().idxmin()), lambda: srep(gsp().idxmin()))
t("S.g.shift 1", lambda: srep(gsu().shift(1)), lambda: srep(gsp().shift(1)))
t("S.g.shift -1", lambda: srep(gsu().shift(-1)), lambda: srep(gsp().shift(-1)))
t("S.g.diff", lambda: srep(gsu().diff()), lambda: srep(gsp().diff()))
t("S.g.head 1", lambda: srep(gsu().head(1)), lambda: srep(gsp().head(1)))
t("S.g.tail 1", lambda: srep(gsu().tail(1)), lambda: srep(gsp().tail(1)))
t("S.g.get_group", lambda: srep(gsu().get_group("a")), lambda: srep(gsp().get_group("a")))
t("S.g.count", lambda: srep(gsu().count()), lambda: srep(gsp().count()))
t("S.g.mean", lambda: srep(gsu().mean()), lambda: srep(gsp().mean()))

# ---------- D groupby ----------

t("D.g.transform sum", lambda: drep(dgu().transform("sum")), lambda: drep(dgp().transform("sum")))
t("D.g.transform mean", lambda: drep(dgu().transform("mean")), lambda: drep(dgp().transform("mean")))
t("D.g.filter", lambda: drep(dgu().filter(lambda d: d["a"].mean() > 3)), lambda: drep(dgp().filter(lambda d: d["a"].mean() > 3)))
t("D.g.cumsum", lambda: drep(dgu().cumsum()), lambda: drep(dgp().cumsum()))
t("D.g.size", lambda: srep(dgu().size()), lambda: srep(dgp().size()))
t("D.g.head 1", lambda: drep(dgu().head(1)), lambda: drep(dgp().head(1)))
t("D.g.tail 1", lambda: drep(dgu().tail(1)), lambda: drep(dgp().tail(1)))
t("D.g.get_group", lambda: drep(dgu().get_group("x")), lambda: drep(dgp().get_group("x")))
t("D.g.nunique", lambda: drep(dgu().nunique()), lambda: drep(dgp().nunique()))
# 注: pd 3.1.1 已移除 groupby 聚合的 as_index 参数（agg/sum 传 as_index → TypeError）
g("D.g.agg as_index=False", lambda: dgu().agg("sum", as_index=False), lambda: dgp().agg("sum", as_index=False))

# ---------- rank ----------

t("rank", lambda: srep(s_u().rank()), lambda: srep(s_p().rank()))
t("rank method=min", lambda: srep(s_u().rank(method="min")), lambda: srep(s_p().rank(method="min")))
t("rank method=max", lambda: srep(s_u().rank(method="max")), lambda: srep(s_p().rank(method="max")))
t("rank method=dense", lambda: srep(s_u().rank(method="dense")), lambda: srep(s_p().rank(method="dense")))
t("rank method=first", lambda: srep(s_u().rank(method="first")), lambda: srep(s_p().rank(method="first")))
t("rank pct", lambda: srep(s_u().rank(pct=True)), lambda: srep(s_p().rank(pct=True)))
t("rank na_option=top", lambda: srep(sn_u().rank(na_option="top")), lambda: srep(sn_p().rank(na_option="top")))
t("D.rank", lambda: drep(du().rank()), lambda: drep(dp().rank()))

# ---------- clip ----------

t("clip lower", lambda: srep(s_u().clip(lower=2)), lambda: srep(s_p().clip(lower=2)))
t("clip upper", lambda: srep(s_u().clip(upper=4)), lambda: srep(s_p().clip(upper=4)))
t("clip both", lambda: srep(s_u().clip(2, 4)), lambda: srep(s_p().clip(2, 4)))
t("clip NaN", lambda: srep(sn_u().clip(2, 4)), lambda: srep(sn_p().clip(2, 4)))

# ---------- interpolate ----------

t("interpolate", lambda: srep(sn_u().interpolate()), lambda: srep(sn_p().interpolate()))
t("interpolate limit=1", lambda: srep(sn_u().interpolate(limit=1)), lambda: srep(sn_p().interpolate(limit=1)))
t("interpolate backward", lambda: srep(sn_u().interpolate(limit=2, limit_direction="backward")), lambda: srep(sn_p().interpolate(limit=2, limit_direction="backward")))
# 注: pd interpolate(method='nearest') 需要 scipy（venv 无 scipy，ImportError），
# 我方 Python 层已实装 nearest（超集能力，记录于 OPTIMIZATION_LIST 7.32）
t("interpolate down", lambda: srep(sn_u().interpolate(down=True)), lambda: srep(sn_p().interpolate(down=True)))
t("interpolate time", lambda: srep(ts_nan_u().interpolate(method="time")), lambda: srep(ts_nan_p().interpolate(method="time")))

# ---------- shift / diff / pct_change ----------

t("shift 1", lambda: srep(s_u().shift(1)), lambda: srep(s_p().shift(1)))
t("shift 1 fill_value", lambda: srep(s_u().shift(1, fill_value=0)), lambda: srep(s_p().shift(1, fill_value=0)))
t("shift -1", lambda: srep(s_u().shift(-1)), lambda: srep(s_p().shift(-1)))
t("diff", lambda: srep(s_u().diff()), lambda: srep(s_p().diff()))
t("diff 2", lambda: srep(s_u().diff(2)), lambda: srep(s_p().diff(2)))
t("pct_change", lambda: srep(s_u().pct_change()), lambda: srep(s_p().pct_change()))
t("D.shift 1", lambda: drep(du().shift(1)), lambda: drep(dp().shift(1)))

# ---------- 排序族 ----------

t("S.sort_values", lambda: srep(s_u().sort_values()), lambda: srep(s_p().sort_values()))
t("S.sort_values desc", lambda: srep(s_u().sort_values(ascending=False)), lambda: srep(s_p().sort_values(ascending=False)))
t("S.sort_values na_position", lambda: srep(sn_u().sort_values(na_position="first")), lambda: srep(sn_p().sort_values(na_position="first")))
t("S.sort_values key", lambda: srep(s_u().sort_values(key=lambda x: x * -1)), lambda: srep(s_p().sort_values(key=lambda x: x * -1)))
t("S.nlargest", lambda: srep(s_u().nlargest(2)), lambda: srep(s_p().nlargest(2)))
t("S.nsmallest", lambda: srep(s_u().nsmallest(2)), lambda: srep(s_p().nsmallest(2)))
t("S.sort_index desc", lambda: srep(s_shuf_u().sort_index(ascending=False)), lambda: srep(s_shuf_p().sort_index(ascending=False)))
t("D.sort_values", lambda: drep(du().sort_values(by=["a", "b"], ascending=[True, False])), lambda: drep(dp().sort_values(by=["a", "b"], ascending=[True, False])))

# ---------- valid index / idx / mode / value_counts ----------

t("first_valid_index", lambda: norm(sn_u().first_valid_index()), lambda: norm(sn_p().first_valid_index()))
t("last_valid_index", lambda: norm(sn_u().last_valid_index()), lambda: norm(sn_p().last_valid_index()))
t("idxmin", lambda: norm(sn_u().idxmin()), lambda: norm(sn_p().idxmin()))
t("idxmax", lambda: norm(sn_u().idxmax()), lambda: norm(sn_p().idxmax()))
t("mode", lambda: list(rpd.Series([1, 2, 1, 3, 1]).mode()), lambda: list(pd.Series([1, 2, 1, 3, 1]).mode()))
t("value_counts", lambda: srep(rpd.Series([1, 2, 1, 3, 1]).value_counts()), lambda: srep(pd.Series([1, 2, 1, 3, 1]).value_counts()))
t("value_counts normalize", lambda: srep(rpd.Series([1, 2, 1, 3, 1]).value_counts(normalize=True)), lambda: srep(pd.Series([1, 2, 1, 3, 1]).value_counts(normalize=True)))

# ---------- to_dict / to_records / explode ----------

t("to_dict dict", lambda: norm(du().to_dict("dict")), lambda: norm(dp().to_dict("dict")))
t("to_dict list", lambda: norm(du().to_dict("list")), lambda: norm(dp().to_dict("list")))
t("to_dict records", lambda: norm(du().to_dict("records")), lambda: norm(dp().to_dict("records")))
t("to_records", lambda: norm(du().to_records()), lambda: norm(dp().to_records()))
t("S.explode", lambda: srep(slist_u().explode()), lambda: srep(slist_p().explode()))
t("D.explode", lambda: drep(dl_u().explode("lst")), lambda: drep(dl_p().explode("lst")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
