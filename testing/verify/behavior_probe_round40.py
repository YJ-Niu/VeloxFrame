"""第四十轮行为对照探针：gb.rank/nlargest/diff / gb.agg 字典与命名聚合 / expanding /
rolling 深度（center/apply）/ is_monotonic_increasing（S/D/Index）/ to_json /
sample random_state / Index.get_indexer / S.interpolate method='time'。

用法: .venv/bin/python testing/verify/behavior_probe_round40.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
"""

import math
import warnings
from datetime import datetime, timedelta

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

def gd_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b", "b", "c"], "v": [1.0, 2.0, 3.0, 1.0, 5.0], "w": [10.0, 20.0, 30.0, 40.0, 50.0]}
    )


def gd_p():
    return pd.DataFrame(
        {"g": ["a", "a", "b", "b", "c"], "v": [1.0, 2.0, 3.0, 1.0, 5.0], "w": [10.0, 20.0, 30.0, 40.0, 50.0]}
    )


def ex_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b", "b"], "v": [1.0, 2.0, 3.0, 4.0]}
    )


def ex_p():
    return pd.DataFrame({"g": ["a", "a", "b", "b"], "v": [1.0, 2.0, 3.0, 4.0]})


def ro_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def ro_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def mo_u():
    return rpd.Series([3.0, 1.0, 2.0])


def mo_p():
    return pd.Series([3.0, 1.0, 2.0])


def mo_d_u():
    return rpd.DataFrame({"a": [3, 1, 2], "b": [1, 2, 3]})


def mo_d_p():
    return pd.DataFrame({"a": [3, 1, 2], "b": [1, 2, 3]})


def sj_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def sj_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def sp_u():
    return rpd.Series([10.0, 20.0, 30.0, 40.0, 50.0])


def sp_p():
    return pd.Series([10.0, 20.0, 30.0, 40.0, 50.0])


def itp_u():
    base = datetime(2024, 1, 1)
    return rpd.Series([1.0, None, 3.0], index=[base, base + timedelta(hours=2), base + timedelta(hours=3)])


def itp_p():
    base = datetime(2024, 1, 1)
    return pd.Series([1.0, float("nan"), 3.0], index=[base, base + timedelta(hours=2), base + timedelta(hours=3)])


# ---------- gb 族 ----------

t("gb.rank", lambda: srep(gd_u().groupby("g")["v"].rank()), lambda: srep(gd_p().groupby("g")["v"].rank()))
t("gb.nlargest", lambda: srep(gd_u().groupby("g")["v"].nlargest(1)), lambda: srep(gd_p().groupby("g")["v"].nlargest(1)))
t("gb.diff", lambda: srep(gd_u().groupby("g")["v"].diff()), lambda: srep(gd_p().groupby("g")["v"].diff()))
t("D.gb.agg 字典", lambda: drep(gd_u().groupby("g").agg({"v": ["sum", "mean"]})), lambda: drep(gd_p().groupby("g").agg({"v": ["sum", "mean"]})))
t("D.gb.agg 命名", lambda: drep(gd_u().groupby("g").agg(total=("v", "sum"), avg=("w", "mean"))), lambda: drep(gd_p().groupby("g").agg(total=("v", "sum"), avg=("w", "mean"))))

# ---------- expanding / rolling 深度 ----------

t("D.expanding sum", lambda: drep(ex_u().expanding().sum()), lambda: drep(ex_p().expanding().sum()))
t("S.rolling center", lambda: srep(ro_u().rolling(3, center=True).mean()), lambda: srep(ro_p().rolling(3, center=True).mean()))
t("S.rolling apply", lambda: srep(ro_u().rolling(3).apply(lambda x: x.max() - x.min())), lambda: srep(ro_p().rolling(3).apply(lambda x: x.max() - x.min())))

# ---------- is_monotonic_increasing ----------

t("S.is_monotonic_increasing", lambda: mo_u().is_monotonic_increasing, lambda: mo_p().is_monotonic_increasing)
t("D.is_monotonic_increasing", lambda: mo_d_u().is_monotonic_increasing, lambda: mo_d_p().is_monotonic_increasing)
t("Index.is_monotonic_increasing", lambda: rpd.Index([1, 2, 3]).is_monotonic_increasing, lambda: pd.Index([1, 2, 3]).is_monotonic_increasing)

# ---------- to_json ----------

t("S.to_json", lambda: sp_u().to_json(), lambda: sp_p().to_json())
t("D.to_json", lambda: sj_u().to_json(orient="records"), lambda: sj_p().to_json(orient="records"))

# ---------- sample ----------

t("S.sample random_state", lambda: srep(sp_u().sample(3, random_state=42)), lambda: srep(sp_p().sample(3, random_state=42)))
t("D.sample frac", lambda: drep(sj_u().sample(frac=0.5, random_state=7)), lambda: drep(sj_p().sample(frac=0.5, random_state=7)))

# ---------- Index.get_indexer ----------

t("Index.get_indexer", lambda: list(rpd.Index([10, 20, 30]).get_indexer([30, 10, 50])), lambda: list(pd.Index([10, 20, 30]).get_indexer([30, 10, 50])))

# ---------- interpolate time ----------

t("S.interpolate time", lambda: srep(itp_u().interpolate(method="time")), lambda: srep(itp_p().interpolate(method="time")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
