"""第四十九轮行为对照探针：D.to_dict orient index / D.from_records / D.unstack /
S.asfreq / D.swaplevel / D.reorder_levels / pd.crosstab / D.value_counts /
D.get_dtype_counts / D.memory_usage deep / S.array / D.to_records /
D/S.round 负数 / D.clip list / S.interpolate limit_direction /
D.reindex_like / S.align join inner。

用法: .venv/bin/python testing/verify/behavior_probe_round49.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
"""

import io
import math
import warnings
from datetime import datetime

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

def td_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]}, index=["r1", "r2"])


def td_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]}, index=["r1", "r2"])


def fr_u():
    return rpd.DataFrame.from_records([{"a": 1.0, "b": "x"}, {"a": 2.0, "b": "y"}])


def fr_p():
    return pd.DataFrame.from_records([{"a": 1.0, "b": "x"}, {"a": 2.0, "b": "y"}])


def us_u():
    return rpd.DataFrame(
        {"v": [1.0, 2.0, 3.0]}, index=[("a", "x"), ("a", "y"), ("b", "x")]
    )


def us_p():
    return pd.DataFrame(
        {"v": [1.0, 2.0, 3.0]}, index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")])
    )


def af_u():
    return rpd.Series([1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"]))


def af_p():
    return pd.Series([1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"]))


def sl_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0], index=[("a", 1), ("a", 2), ("b", 1), ("b", 2)]
    )


def sl_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.MultiIndex.from_tuples([("a", 1), ("a", 2), ("b", 1), ("b", 2)]),
    )


def ct_u():
    return rpd.DataFrame({"g": ["a", "a", "b"], "h": ["x", "y", "x"], "v": [1, 2, 3]})


def ct_p():
    return pd.DataFrame({"g": ["a", "a", "b"], "h": ["x", "y", "x"], "v": [1, 2, 3]})


def vc_u():
    return rpd.DataFrame({"g": ["a", "a", "b"], "h": ["x", "y", "x"]})


def vc_p():
    return pd.DataFrame({"g": ["a", "a", "b"], "h": ["x", "y", "x"]})


def dtc_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"], "c": [1, 2]})


def dtc_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"], "c": [1, 2]})


def mu_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["xy", "yz"]})


def mu_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["xy", "yz"]})


def rc_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]}, index=["r1", "r2"])


def rc_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]}, index=["r1", "r2"])


def rnd_u():
    return rpd.DataFrame({"a": [1234.5678, 8765.4321], "b": [1.0, 2.0]})


def rnd_p():
    return pd.DataFrame({"a": [1234.5678, 8765.4321], "b": [1.0, 2.0]})


def srnd_u():
    return rpd.Series([1234.5678, 8765.4321])


def srnd_p():
    return pd.Series([1234.5678, 8765.4321])


def cl_u():
    return rpd.DataFrame({"a": [1.0, 5.0, 10.0], "b": [2.0, 3.0, 4.0]})


def cl_p():
    return pd.DataFrame({"a": [1.0, 5.0, 10.0], "b": [2.0, 3.0, 4.0]})


def ip_u():
    return rpd.Series([1.0, None, None, 7.0], index=[0, 1, 2, 3])


def ip_p():
    return pd.Series([1.0, float("nan"), float("nan"), 7.0], index=[0, 1, 2, 3])


def rl_u():
    return rpd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def rl_p():
    return pd.DataFrame({"a": [1.0, 2.0]}, index=["x", "y"])


def ali_u():
    return rpd.Series([1.0, 2.0], index=["x", "y"])


def ali_p():
    return pd.Series([1.0, 2.0], index=["x", "y"])


def ali2_u():
    return rpd.Series([9.0, 8.0], index=["y", "z"])


def ali2_p():
    return pd.Series([9.0, 8.0], index=["y", "z"])


# ---------- D.to_dict orient index ----------

t("D.to_dict index", lambda: td_u().to_dict(orient="index"), lambda: td_p().to_dict(orient="index"))

# ---------- D.from_records ----------

t("D.from_records", lambda: drep(fr_u()), lambda: drep(fr_p()))

# ---------- D.unstack ----------

t("D.unstack", lambda: drep(us_u().unstack()), lambda: drep(us_p().unstack()))

# ---------- S.asfreq ----------

t("S.asfreq", lambda: srep(af_u().asfreq("D")), lambda: srep(af_p().asfreq("D")))

# ---------- D.swaplevel / reorder_levels ----------

t("D.swaplevel", lambda: drep(sl_u().to_frame("v").swaplevel()), lambda: drep(sl_p().to_frame("v").swaplevel()))
t("D.reorder_levels", lambda: drep(sl_u().to_frame("v").reorder_levels([1, 0])), lambda: drep(sl_p().to_frame("v").reorder_levels([1, 0])))

# ---------- pd.crosstab ----------

t("crosstab", lambda: drep(rpd.crosstab(ct_u()["g"], ct_u()["h"])), lambda: drep(pd.crosstab(ct_p()["g"], ct_p()["h"])))

# ---------- D.value_counts ----------

t("D.value_counts", lambda: srep(vc_u().value_counts()), lambda: srep(vc_p().value_counts()))

# ---------- D.get_dtype_counts ----------

t("D.get_dtype_counts", lambda: srep(dtc_u().get_dtype_counts()), lambda: srep(dtc_p().get_dtype_counts()))

# ---------- D.memory_usage deep ----------

t("D.memory_usage deep", lambda: srep(mu_u().memory_usage(deep=True)), lambda: srep(mu_p().memory_usage(deep=True)))

# ---------- S.array ----------

t("S.array", lambda: list(rpd.Series([1.0, 2.0]).array), lambda: list(pd.Series([1.0, 2.0]).array))

# ---------- D.to_records ----------

t("D.to_records", lambda: [tuple(r) for r in rc_u().to_records()], lambda: [tuple(r) for r in rc_p().to_records()])

# ---------- D/S.round 负数 ----------

t("D.round 负数", lambda: drep(rnd_u().round(-1)), lambda: drep(rnd_p().round(-1)))
t("S.round 负数", lambda: srep(srnd_u().round(-2)), lambda: srep(srnd_p().round(-2)))

# ---------- D.clip list ----------

t("D.clip list", lambda: drep(cl_u().clip(lower=[1.5, 2.5], upper=[6.0, 3.5])), lambda: drep(cl_p().clip(lower=[1.5, 2.5], upper=[6.0, 3.5])))

# ---------- S.interpolate limit_direction ----------

t("S.interpolate limit_direction", lambda: srep(ip_u().interpolate(limit_direction="forward")), lambda: srep(ip_p().interpolate(limit_direction="forward")))

# ---------- D.reindex_like ----------

t("D.reindex_like", lambda: drep(rl_u().reindex_like(rpd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=["x", "y", "z"]))), lambda: drep(rl_p().reindex_like(pd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=["x", "y", "z"]))))

# ---------- S.align join inner ----------

t("S.align join inner", lambda: [srep(x) for x in ali_u().align(ali2_u(), join="inner")], lambda: [srep(x) for x in ali_p().align(ali2_p(), join="inner")])

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
