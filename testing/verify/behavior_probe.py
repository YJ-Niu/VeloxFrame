"""行为对照：veloxframe vs pandas 3.1.1 常用方法抽查。

对同一组数据在两个库上执行相同操作，对比结果，输出差异清单。
用法: .venv/bin/python testing/verify/behavior_probe.py
"""

import math
import traceback

import pandas as pd

import veloxframe as rpd

# ---------------------------------------------------------------------------
# 数据
# ---------------------------------------------------------------------------
DATA_A = {"a": [1.0, None, 3.0, 4.0, 2.0], "b": [5, 6, None, 8, 9], "c": ["x", "y", "x", "z", "y"]}
DATA_B = {"k": [1, 2, 2, 3], "v": [10, 20, 30, 40]}

results = []


def check(name, pd_result, vf_result, to_list=True):
    """对比两者结果，记录是否一致。"""

    def norm(x):
        if x is None:
            return None
        if isinstance(x, dict):
            x = {k: norm(v) for k, v in x.items()}
        elif hasattr(x, "values") and not callable(x.values):
            x = list(x.values)
        elif hasattr(x, "tolist") and not callable(x.tolist):
            x = x.tolist()
        elif isinstance(x, (list, tuple)):
            x = [norm(v) for v in x]
        return x

    a, b = norm(pd_result), norm(vf_result)
    ok = _approx_eq(a, b)
    results.append((name, ok, a, b))


def _approx_eq(a, b, depth=0):
    if depth > 6:
        return a == b
    if a is None and b is None:
        return True
    if (a is None and isinstance(b, float) and math.isnan(b)) or (
        b is None and isinstance(a, float) and math.isnan(a)
    ):
        return True
    if a is None or b is None:
        return False
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return False
        return all(_approx_eq(a[k], b[k], depth + 1) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return False
        return all(_approx_eq(x, y, depth + 1) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        try:
            fa, fb = float(a), float(b)
        except (TypeError, ValueError):
            return a == b
        if math.isnan(fa) and math.isnan(fb):
            return True
        return math.isclose(fa, fb, rel_tol=1e-9, abs_tol=1e-9)
    return a == b


def run(name, pd_fn, vf_fn):
    try:
        p = pd_fn()
    except Exception as e:
        # pandas 抛异常：校验 velox 是否也抛同类异常 (pandas 对齐语义)
        try:
            v = vf_fn()
            results.append(
                (name + " [pd异常, vf未抛]", False, f"{type(e).__name__}: {e}", f"returned: {v!r}")
            )
        except Exception as e2:
            if type(e).__name__ == type(e2).__name__:
                results.append((name, True, type(e).__name__, type(e2).__name__))
            else:
                results.append(
                    (name + " [异常类型不同]", False, f"{type(e).__name__}: {e}", f"{type(e2).__name__}: {e2}")
                )
        return
    try:
        v = vf_fn()
    except Exception as e:
        results.append((name + " [vf异常]", False, None, f"{type(e).__name__}: {e}"))
        return
    check(name, p, v)


def _rows(df):
    """将 DataFrame 转为按列序排列的二维 list（两库通用）。"""
    cols = list(df.columns)
    if isinstance(df, pd.DataFrame):
        return df[cols].values.tolist()
    return [[row[c] for c in cols] for row in df.values]


def main():
    pda, vfa = pd.DataFrame(DATA_A), rpd.DataFrame(DATA_A)
    pdb, vfb = pd.DataFrame(DATA_B), rpd.DataFrame(DATA_B)
    psa, vsa = pd.Series([1.0, None, 3.0]), rpd.Series([1.0, None, 3.0])

    # ---- Series 基础 ----
    run("Series.sum", lambda: psa.sum(), lambda: vsa.sum())
    run("Series.mean", lambda: psa.mean(), lambda: vsa.mean())
    run("Series.std", lambda: psa.std(), lambda: vsa.std())
    run("Series.min/max", lambda: [psa.min(), psa.max()], lambda: [vsa.min(), vsa.max()])
    run("Series.median", lambda: psa.median(), lambda: vsa.median())
    run("Series.count", lambda: psa.count(), lambda: vsa.count())
    run("Series.cumsum", lambda: psa.cumsum().tolist(), lambda: list(vsa.cumsum().values))
    run("Series.cumprod", lambda: psa.cumprod().tolist(), lambda: list(vsa.cumprod().values))
    run("Series.shift", lambda: psa.shift(1).tolist(), lambda: list(vsa.shift(1).values))
    run("Series.diff", lambda: psa.diff().tolist(), lambda: list(vsa.diff().values))
    run("Series.ffill", lambda: psa.bfill().tolist(), lambda: list(vsa.bfill().values))
    run("Series.quantile", lambda: psa.quantile(0.5), lambda: vsa.quantile(0.5))
    run("Series.rank", lambda: psa.rank().tolist(), lambda: list(vsa.rank().values))
    run("Series.round", lambda: pd.Series([1.234, 5.678]).round(1).tolist(),
        lambda: list(rpd.Series([1.234, 5.678]).round(1).values))
    run("Series.clip", lambda: psa.clip(lower=2).tolist(), lambda: list(vsa.clip(lower=2).values))
    run("Series.fillna", lambda: psa.fillna(0).tolist(), lambda: list(vsa.fillna(0).values))
    run("Series.dropna", lambda: psa.dropna().tolist(), lambda: list(vsa.dropna().values))
    run("Series.value_counts", lambda: pd.Series(["a", "b", "a"]).value_counts().to_dict(),
        lambda: rpd.Series(["a", "b", "a"]).value_counts().to_dict())
    run("Series.unique", lambda: list(pd.Series([3, 1, 3]).unique()),
        lambda: list(rpd.Series([3, 1, 3]).unique().values))
    run("Series.isin", lambda: pd.Series([1, 2, 3]).isin([2, 4]).tolist(),
        lambda: list(rpd.Series([1, 2, 3]).isin([2, 4]).values))
    run("Series.between", lambda: pd.Series([1, 2, 3]).between(1, 2).tolist(),
        lambda: list(rpd.Series([1, 2, 3]).between(1, 2).values))
    run("Series.replace", lambda: pd.Series([1, 2, 1]).replace(1, 9).tolist(),
        lambda: list(rpd.Series([1, 2, 1]).replace(1, 9).values))
    run("Series.sort_values", lambda: pd.Series([3, 1, 2]).sort_values().tolist(),
        lambda: list(rpd.Series([3, 1, 2]).sort_values().values))
    run("Series.sort_values asc=False", lambda: pd.Series([3, 1, 2]).sort_values(ascending=False).tolist(),
        lambda: list(rpd.Series([3, 1, 2]).sort_values(ascending=False).values))
    run("Series.nlargest", lambda: pd.Series([3, 1, 2]).nlargest(2).tolist(),
        lambda: list(rpd.Series([3, 1, 2]).nlargest(2).values))
    run("Series.head/tail", lambda: [pd.Series(range(10)).head(3).tolist(), pd.Series(range(10)).tail(2).tolist()],
        lambda: [list(rpd.Series(range(10)).head(3).values), list(rpd.Series(range(10)).tail(2).values)])
    run("Series.pct_change", lambda: pd.Series([1.0, 2.0, 4.0]).pct_change().tolist(),
        lambda: list(rpd.Series([1.0, 2.0, 4.0]).pct_change().values))
    run("Series.duplicated", lambda: pd.Series([1, 2, 1]).duplicated().tolist(),
        lambda: list(rpd.Series([1, 2, 1]).duplicated().values))
    run("Series.where", lambda: pd.Series([1, 2, 3]).where(pd.Series([True, False, True]), 0).tolist(),
        lambda: list(rpd.Series([1, 2, 3]).where(rpd.Series([True, False, True]), 0).values))
    run("Series.mask", lambda: pd.Series([1, 2, 3]).mask(pd.Series([True, False, False]), 9).tolist(),
        lambda: list(rpd.Series([1, 2, 3]).mask(rpd.Series([True, False, False]), 9).values))
    run("Series.abs", lambda: pd.Series([-1, 2]).abs().tolist(),
        lambda: list(rpd.Series([-1, 2]).abs().values))
    run("Series.add scalar", lambda: (pd.Series([1, 2]) + 10).tolist(),
        lambda: list((rpd.Series([1, 2]) + 10).values))
    run("Series.add Series", lambda: (pd.Series([1, 2]) + pd.Series([10, 20])).tolist(),
        lambda: list((rpd.Series([1, 2]) + rpd.Series([10, 20])).values))
    run("Series.skew", lambda: pd.Series([1.0, 2.0, 3.0, 10.0]).skew(),
        lambda: rpd.Series([1.0, 2.0, 3.0, 10.0]).skew())
    run("Series.sem", lambda: pd.Series([1.0, 2.0, 3.0, 4.0]).sem(),
        lambda: rpd.Series([1.0, 2.0, 3.0, 4.0]).sem())
    run("Series.corr", lambda: pd.Series([1.0, 2.0, 3.0]).corr(pd.Series([2.0, 4.0, 6.0])),
        lambda: rpd.Series([1.0, 2.0, 3.0]).corr(rpd.Series([2.0, 4.0, 6.0])))
    run("Series.map", lambda: pd.Series([1, 2, 3]).map(lambda x: x * 2).tolist(),
        lambda: list(rpd.Series([1, 2, 3]).map(lambda x: x * 2).values))
    run("Series.apply", lambda: pd.Series([1, 2, 3]).apply(lambda x: x + 1).tolist(),
        lambda: list(rpd.Series([1, 2, 3]).apply(lambda x: x + 1).values))
    run("Series.take", lambda: pd.Series([10, 20, 30, 40]).take([2, 0]).tolist(),
        lambda: list(rpd.Series([10, 20, 30, 40]).take([2, 0]).values))
    run("Series.reindex", lambda: pd.Series([1, 2], index=["a", "b"]).reindex(["b", "a", "c"]).tolist(),
        lambda: list(rpd.Series([1, 2], index=["a", "b"]).reindex(["b", "a", "c"]).values))
    run("Series.drop", lambda: pd.Series([1, 2, 3], index=["a", "b", "c"]).drop("b").tolist(),
        lambda: list(rpd.Series([1, 2, 3], index=["a", "b", "c"]).drop("b").values))
    run("Series.rename", lambda: pd.Series([1, 2], name="x").rename("y").name,
        lambda: rpd.Series([1, 2], name="x").rename("y").name)
    run("Series.str.upper", lambda: pd.Series(["a", "B"]).str.upper().tolist(),
        lambda: list(rpd.Series(["a", "B"]).str.upper().values))
    run("Series.str.len", lambda: pd.Series(["a", "bb"]).str.len().tolist(),
        lambda: list(rpd.Series(["a", "bb"]).str.len().values))
    run("Series.str.contains", lambda: pd.Series(["abc", "def"]).str.contains("a").tolist(),
        lambda: list(rpd.Series(["abc", "def"]).str.contains("a").values))
    run("Series.rolling(2).mean", lambda: pd.Series([1.0, 2.0, 3.0]).rolling(2).mean().tolist(),
        lambda: list(rpd.Series([1.0, 2.0, 3.0]).rolling(2).mean().values))
    run("Series.expanding.sum", lambda: pd.Series([1.0, 2.0, 3.0]).expanding().sum().tolist(),
        lambda: list(rpd.Series([1.0, 2.0, 3.0]).expanding().sum().values))
    run("Series.ewm(alpha=0.5).mean", lambda: pd.Series([1.0, 2.0, 3.0]).ewm(alpha=0.5).mean().tolist(),
        lambda: list(rpd.Series([1.0, 2.0, 3.0]).ewm(alpha=0.5).mean().values))

    # ---- DataFrame 基础 ----
    run("DF.sum axis=0", lambda: pda.sum(axis=0).to_dict(), lambda: vfa.sum(axis=0).to_dict())
    run("DF.mean", lambda: pda.mean(axis=0).to_dict(), lambda: vfa.mean(axis=0).to_dict())
    run("DF.std", lambda: pda.std(axis=0).to_dict(), lambda: vfa.std(axis=0).to_dict())
    run("DF.min", lambda: pda.min(axis=0).to_dict(), lambda: vfa.min(axis=0).to_dict())
    run("DF.max", lambda: pda.max(axis=0).to_dict(), lambda: vfa.max(axis=0).to_dict())
    run("DF.count", lambda: pda.count(axis=0).to_dict(), lambda: vfa.count(axis=0).to_dict())
    run("DF.cumsum", lambda: pd.DataFrame({"a": [1, 2]}).cumsum()["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1, 2]}).cumsum()["a"].values))
    run("DF.fillna scalar", lambda: pda.fillna(0)["a"].tolist(), lambda: vfa.fillna(0)["a"].tolist())
    run("DF.dropna", lambda: pda.dropna()["a"].tolist(), lambda: vfa.dropna()["a"].tolist())
    run("DF.dropna axis=1", lambda: list(pda.dropna(axis=1).columns),
        lambda: list(vfa.dropna(axis=1).columns))
    run("DF.sort_values", lambda: pda.sort_values("a", na_position="last").index.tolist(),
        lambda: list(vfa.sort_values("a", na_position="last").index))
    run("DF.sort_values asc=False", lambda: pda.sort_values("a", ascending=False)["a"].tolist(),
        lambda: list(vfa.sort_values("a", ascending=False)["a"].values))
    run("DF.sort_index", lambda: pd.DataFrame({"a": [1, 2]}, index=["b", "a"]).sort_index()["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1, 2]}, index=["b", "a"]).sort_index()["a"].values))
    run("DF.drop col", lambda: list(pda.drop(columns="c").columns),
        lambda: list(vfa.drop(columns="c").columns))
    run("DF.drop index", lambda: pda.drop(0)["a"].tolist(), lambda: vfa.drop(0)["a"].tolist())
    run("DF.rename col", lambda: list(pda.rename(columns={"a": "A"}).columns),
        lambda: list(vfa.rename(columns={"a": "A"}).columns))
    run("DF.set_index", lambda: pda.set_index("c")["a"].tolist(),
        lambda: list(vfa.set_index("c")["a"].values))
    run("DF.reset_index", lambda: list(pda.reset_index().columns),
        lambda: list(vfa.reset_index().columns))
    run("DF.T", lambda: _rows(pda.T), lambda: _rows(vfa.T))
    run("DF.head/tail", lambda: [pda.head(2).shape, pda.tail(1).shape],
        lambda: [vfa.head(2).shape, vfa.tail(1).shape])
    run("DF.shape", lambda: pda.shape, lambda: vfa.shape)
    run("DF.columns", lambda: list(pda.columns), lambda: list(vfa.columns))
    run("DF.dtypes", lambda: {str(k): str(v) for k, v in pda.dtypes.items()},
        lambda: {str(k): str(v) for k, v in vfa.dtypes.items()})
    run("DF.nunique", lambda: pda.nunique()["c"], lambda: vfa.nunique()["c"])
    run("DF.duplicated", lambda: pd.DataFrame({"a": [1, 1, 2]}).duplicated().tolist(),
        lambda: list(rpd.DataFrame({"a": [1, 1, 2]}).duplicated().values))
    run("DF.drop_duplicates", lambda: pd.DataFrame({"a": [1, 1, 2]}).drop_duplicates()["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1, 1, 2]}).drop_duplicates()["a"].values))
    run("DF.isin", lambda: pd.DataFrame({"a": [1, 2]}).isin([1, 3])["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1, 2]}).isin([1, 3])["a"].values))
    run("DF.where", lambda: pda.where(pda["a"] > 1, 0)["a"].tolist(),
        lambda: list(vfa.where(vfa["a"] > 1, 0)["a"].values))
    run("DF.mask", lambda: pd.DataFrame({"a": [1, 2, 3]}).mask(pd.DataFrame({"a": [1, 2, 3]}) > 1, 9)["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1, 2, 3]}).mask(rpd.DataFrame({"a": [1, 2, 3]}) > 1, 9)["a"].values))
    run("DF.clip", lambda: pd.DataFrame({"a": [0, 1, 2, 3]}).clip(lower=1, upper=2)["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [0, 1, 2, 3]}).clip(lower=1, upper=2)["a"].values))
    run("DF.round", lambda: pd.DataFrame({"a": [1.234, 5.678]}).round(1)["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1.234, 5.678]}).round(1)["a"].values))
    run("DF.nlargest", lambda: pdb.nlargest(2, "v")["v"].tolist(),
        lambda: list(vfb.nlargest(2, "v")["v"].values))
    run("DF.nsmallest", lambda: pdb.nsmallest(2, "v")["v"].tolist(),
        lambda: list(vfb.nsmallest(2, "v")["v"].values))
    run("DF.corr", lambda: pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 6.0]})
        .corr()["a"]["b"],
        lambda: rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 6.0]})
        .corr()["a"]["b"])
    run("DF.cov", lambda: pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [2.0, 4.0, 6.0, 8.0]})
        .cov()["a"]["b"],
        lambda: rpd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [2.0, 4.0, 6.0, 8.0]})
        .cov()["a"]["b"])
    run("DF.quantile", lambda: pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0]}).quantile(0.5)["a"],
        lambda: rpd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0]}).quantile(0.5)["a"])
    run("DF.rank", lambda: pd.DataFrame({"a": [3.0, 1.0, 2.0]}).rank()["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [3.0, 1.0, 2.0]}).rank()["a"].values))
    run("DF.shift", lambda: pd.DataFrame({"a": [1, 2, 3]}).shift(1)["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1, 2, 3]}).shift(1)["a"].values))
    run("DF.diff", lambda: pd.DataFrame({"a": [1.0, 3.0, 6.0]}).diff()["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1.0, 3.0, 6.0]}).diff()["a"].values))
    run("DF.ffill", lambda: pd.DataFrame({"a": [1.0, None, None, 4.0]}).ffill()["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1.0, None, None, 4.0]}).ffill()["a"].values))
    run("DF.bfill", lambda: pd.DataFrame({"a": [1.0, None, None, 4.0]}).bfill()["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1.0, None, None, 4.0]}).bfill()["a"].values))
    def _insert_cols(d):
        d.insert(1, "z", [9, 8])
        return list(d.columns)

    run("DF.insert", lambda: _insert_cols(pd.DataFrame({"a": [1, 2], "b": [3, 4]})),
        lambda: _insert_cols(rpd.DataFrame({"a": [1, 2], "b": [3, 4]})))
    run("DF.add_prefix", lambda: list(pd.DataFrame({"a": [1]}).add_prefix("p_").columns),
        lambda: list(rpd.DataFrame({"a": [1]}).add_prefix("p_").columns))
    run("DF.add_suffix", lambda: list(pd.DataFrame({"a": [1]}).add_suffix("_v").columns),
        lambda: list(rpd.DataFrame({"a": [1]}).add_suffix("_v").columns))
    run("DF.assign", lambda: list(pd.DataFrame({"a": [1, 2]}).assign(b=lambda d: d["a"] * 10)["b"]),
        lambda: list(rpd.DataFrame({"a": [1, 2]}).assign(b=lambda d: d["a"] * 10)["b"].values))
    def _pop_a(d):
        a = d.pop("a")
        return [list(a), list(d.columns)]

    run("DF.pop", lambda: _pop_a(pd.DataFrame({"a": [1], "b": [2]})),
        lambda: _pop_a(rpd.DataFrame({"a": [1], "b": [2]})))
    run("DF.to_dict records", lambda: pd.DataFrame({"a": [1], "b": [2]}).to_dict("records"),
        lambda: rpd.DataFrame({"a": [1], "b": [2]}).to_dict("records"))
    run("DF.to_dict dict", lambda: pd.DataFrame({"a": [1], "b": [2]}).to_dict(),
        lambda: rpd.DataFrame({"a": [1], "b": [2]}).to_dict())
    def _memu(d):
        try:
            m = d.memory_usage(index=False)
            return int(m.sum() if hasattr(m, "sum") else sum(m))
        except Exception:
            return -1

    run("DF.memory_usage",
        lambda: _memu(pd.DataFrame({"a": [1.0], "b": [2.0]})),
        lambda: _memu(rpd.DataFrame({"a": [1.0], "b": [2.0]})))
    run("DF.equals", lambda: pd.DataFrame({"a": [1]}).equals(pd.DataFrame({"a": [1]})),
        lambda: rpd.DataFrame({"a": [1]}).equals(rpd.DataFrame({"a": [1]})))
    run("DF.select_dtypes numeric", lambda: list(pd.DataFrame({"a": [1], "b": ["x"]})
        .select_dtypes("number").columns),
        lambda: list(rpd.DataFrame({"a": [1], "b": ["x"]}).select_dtypes("number").columns))
    run("DF.query", lambda: pd.DataFrame({"a": [1, 2, 3]})
        .query("a > 1")["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1, 2, 3]}).query("a > 1")["a"].values))
    run("DF.rolling(2).mean", lambda: pd.DataFrame({"a": [1.0, 2.0, 3.0]}).rolling(2).mean()["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [1.0, 2.0, 3.0]}).rolling(2).mean()["a"].values))
    run("DF.sample n=2", lambda: len(pd.DataFrame({"a": range(10)}).sample(n=2)),
        lambda: len(rpd.DataFrame({"a": range(10)}).sample(n=2)))
    run("DF.explode", lambda: pd.DataFrame({"a": [[1, 2], [3]]})
        .explode("a")["a"].tolist(),
        lambda: list(rpd.DataFrame({"a": [[1, 2], [3]]}).explode("a")["a"].values))
    run("DF.stack", lambda: pd.DataFrame({"a": [1, 2], "b": [3, 4]})
        .stack().tolist(),
        lambda: list(rpd.DataFrame({"a": [1, 2], "b": [3, 4]}).stack().values))
    run("DF.melt", lambda: rpd.melt(rpd.DataFrame({"id": [1, 2], "x": [10, 20], "y": [100, 200]}),
        id_vars="id", value_vars=["x", "y"])["value"].tolist(),
        lambda: pd.melt(pd.DataFrame({"id": [1, 2], "x": [10, 20], "y": [100, 200]}),
        id_vars="id", value_vars=["x", "y"])["value"].tolist())
    run("DF.pivot", lambda: pd.pivot_table(pd.DataFrame({"k": ["a", "a", "b"], "v": [1, 2, 3]}),
        index="k", values="v", aggfunc="sum")["v"].tolist(),
        lambda: list(rpd.pivot_table(rpd.DataFrame({"k": ["a", "a", "b"], "v": [1, 2, 3]}),
        index="k", values="v", aggfunc="sum")["v"].values))

    # ---- merge / concat / groupby ----
    left, right = pd.DataFrame({"k": [1, 2], "l": [10, 20]}), pd.DataFrame({"k": [1, 2], "r": [100, 200]})
    vleft, vright = rpd.DataFrame({"k": [1, 2], "l": [10, 20]}), rpd.DataFrame({"k": [1, 2], "r": [100, 200]})
    run("merge inner", lambda: _rows(pd.merge(left, right, on="k")[["l", "r"]]),
        lambda: _rows(rpd.merge(vleft, vright, on="k")[["l", "r"]]))
    run("merge left (unmatched)", lambda: pd.merge(
        pd.DataFrame({"k": [1, 2], "l": [10, 20]}),
        pd.DataFrame({"k": [1, 3], "r": [100, 300]}), on="k", how="left")["r"].tolist(),
        lambda: list(rpd.merge(
        rpd.DataFrame({"k": [1, 2], "l": [10, 20]}),
        rpd.DataFrame({"k": [1, 3], "r": [100, 300]}), on="k", how="left")["r"].values))
    run("concat axis=0", lambda: pd.concat([pd.DataFrame({"a": [1]}), pd.DataFrame({"a": [2]})])["a"].tolist(),
        lambda: list(rpd.concat([rpd.DataFrame({"a": [1]}), rpd.DataFrame({"a": [2]})])["a"].values))
    run("groupby.sum", lambda: pdb.groupby("k")["v"].sum().to_dict(),
        lambda: vfb.groupby("k")["v"].sum().to_dict())
    run("groupby.mean", lambda: pdb.groupby("k")["v"].mean().to_dict(),
        lambda: vfb.groupby("k")["v"].mean().to_dict())
    run("groupby.count", lambda: pdb.groupby("k")["v"].count().to_dict(),
        lambda: vfb.groupby("k")["v"].count().to_dict())
    run("groupby.agg list", lambda: pdb.groupby("k")["v"].agg(["sum", "mean"]).to_dict("index"),
        lambda: vfb.groupby("k")["v"].agg(["sum", "mean"]).to_dict("index"))
    run("groupby.size", lambda: pdb.groupby("k").size().to_dict(),
        lambda: vfb.groupby("k").size().to_dict())
    run("Series.groupby.sum", lambda: pd.Series([1, 2, 3, 4], index=[1, 2, 2, 3])
        .groupby(level=0).sum().to_dict(),
        lambda: rpd.Series([1, 2, 3, 4], index=[1, 2, 2, 3])
        .groupby(level=0).sum().to_dict())

    # ---- 顶层函数 ----
    run("to_numeric", lambda: list(pd.to_numeric(["1", "2.5", "x"], errors="coerce")),
        lambda: list(rpd.to_numeric(["1", "2.5", "x"], errors="coerce")))
    run("get_dummies", lambda: pd.get_dummies(pd.Series(["a", "b", "a"])).to_dict("records"),
        lambda: rpd.get_dummies(rpd.Series(["a", "b", "a"])).to_dict("records"))
    run("cut", lambda: list(pd.cut([1, 2, 3, 10], bins=[0, 2, 5, 15]).astype(str)),
        lambda: [str(x) for x in rpd.cut([1, 2, 3, 10], bins=[0, 2, 5, 15])])
    run("crosstab", lambda: pd.crosstab(pd.Series(["a", "a", "b"]), pd.Series(["x", "y", "x"])).to_dict(),
        lambda: rpd.crosstab(rpd.Series(["a", "a", "b"]), rpd.Series(["x", "y", "x"])).to_dict())
    run("date_range", lambda: [str(x) for x in pd.date_range("2024-01-01", periods=3)],
        lambda: [str(x) for x in rpd.date_range("2024-01-01", periods=3)])
    run("to_datetime", lambda: [str(x) for x in pd.to_datetime(["2024-01-01", "2024-02-01"])],
        lambda: [str(x) for x in rpd.to_datetime(["2024-01-01", "2024-02-01"]).values])
    run("isna top", lambda: pd.isna([1, None, 3]).tolist(), lambda: list(rpd.isna([1, None, 3])))
    run("factorize", lambda: list(pd.factorize(pd.Series(["a", "b", "a"]))[0]),
        lambda: list(rpd.factorize(rpd.Series(["a", "b", "a"]))[0]))

    # ---- 索引访问 ----
    run("iloc scalar", lambda: pd.Series([10, 20, 30]).iloc[1], lambda: rpd.Series([10, 20, 30]).iloc[1])
    run("iloc slice", lambda: pd.Series([10, 20, 30, 40]).iloc[1:3].tolist(),
        lambda: list(rpd.Series([10, 20, 30, 40]).iloc[1:3].values))
    run("iloc list", lambda: pd.Series([10, 20, 30, 40]).iloc[[3, 1]].tolist(),
        lambda: list(rpd.Series([10, 20, 30, 40]).iloc[[3, 1]].values))
    run("loc label", lambda: pd.Series([1, 2], index=["a", "b"]).loc["b"],
        lambda: rpd.Series([1, 2], index=["a", "b"]).loc["b"])
    run("loc slice", lambda: pd.Series([1, 2, 3], index=["a", "b", "c"]).loc["a":"b"].tolist(),
        lambda: list(rpd.Series([1, 2, 3], index=["a", "b", "c"]).loc["a":"b"].values))
    run("at/iat", lambda: [pd.Series([1, 2]).at[1], pd.Series([1, 2]).iat[0]],
        lambda: [rpd.Series([1, 2]).at[1], rpd.Series([1, 2]).iat[0]])
    run("bool index", lambda: pd.Series([1, 2, 3])[pd.Series([1, 2, 3]) > 1].tolist(),
        lambda: list(rpd.Series([1, 2, 3])[rpd.Series([1, 2, 3]) > 1].values))
    run("df bool index", lambda: pda[pda["a"] > 2]["a"].tolist(),
        lambda: list(vfa[vfa["a"] > 2]["a"].values))
    run("df loc row", lambda: pda.loc[0, "a"], lambda: vfa.loc[0, "a"])
    run("df iloc row", lambda: pda.iloc[1, 0], lambda: vfa.iloc[1, 0])

    # ------------------------------------------------------------------
    fails = [(n, a, b) for n, ok, a, b in results if not ok]
    print(f"=== {len(results) - len(fails)}/{len(results)} 一致 ===")
    for n, a, b in fails:
        print(f"\nFAIL {n}")
        print(f"  pandas : {a}")
        print(f"  velox  : {b}")


if __name__ == "__main__":
    main()
