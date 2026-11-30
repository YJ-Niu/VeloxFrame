#!/usr/bin/env python3
"""transform transformation_kernel（diff/shift/pct_change）一次性综合验证。

判据（用户 2026-11-30 澄清）：不要求与 pandas 逐类型 100% 相同（类型/内部表示可不同、
可做得更好），核心是保证 pandas 的用法在 veloxframe 也能用（API/用法兼容 + 值正确）。
因此用 norm 归一比较（None/nan→'<missing>'、int/float→float、inf 保留）。

覆盖：SGB/DGB × diff/shift/pct_change × (无参/位置参/关键字参/负 periods)
× (组内/含 NaN/多组/多列)。逻辑列数/组数无关，一次性证明任意组数正确。

用法: .venv/bin/python testing/verify/transform_comprehensive.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
"""
import math
import warnings

import pandas as pd
import veloxframe as rpd

warnings.simplefilter("ignore")

FAILS = []


def norm(v):
    """归一化为可比较值（inf/-inf 保留为字符串、None/nan→<missing>）。"""
    if v is None:
        return "<missing>"
    if v is pd.NaT:
        return "<missing>"
    if isinstance(v, bool):
        return v
    if isinstance(v, float):
        if math.isnan(v):
            return "<missing>"
        if v == float("inf"):
            return "inf"
        if v == float("-inf"):
            return "-inf"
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


def _normval(v):
    nv = norm(v)
    if isinstance(nv, float):
        nv = round(nv, 10)
    return nv


def srep(s):
    """Series 归一为 (index, [归一值])。"""
    return (list(s.index), [_normval(v) for v in list(s.values)])


def drep(d):
    """DataFrame 归一为 (index, [(col_str, [归一值])...])，按列取值（避免 to_numpy 类型干扰）。"""
    idx = list(d.index)
    cols = []
    for c in d.columns:
        cols.append((str(c), [_normval(v) for v in list(d[c].values)]))
    return (idx, cols)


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


# ---------- 数据 ----------
SV = [1, 2, 3, 10, 20, 30]
BY = ["a", "a", "a", "b", "b", "b"]
SV_NAN = [1, None, 3, 10, 20, None]
SV3 = [1, 2, 10, 20, 30, 40]
BY3 = ["a", "a", "b", "b", "c", "c"]


def sg(mod, vals=SV, by=BY):
    if mod == "pd":
        return pd.Series(vals, name="v"), pd.Series(by, name="by")
    return rpd.Series(vals, name="v", dtype="int64"), rpd.Series(by, name="by")


def dg(mod, vcol=SV):
    cols = {"k": BY, "v": vcol, "w": [5, 6, 7, 50, 60, 70]}
    if mod == "pd":
        return pd.DataFrame(cols)
    return rpd.DataFrame(cols)


# ---------- SGB diff/shift/pct_change（无参/位置参/关键字参/负 periods） ----------
t("SGB diff 无参",
  lambda: srep(sg("rpd")[0].groupby(sg("rpd")[1]).transform("diff")),
  lambda: srep(sg("pd")[0].groupby(sg("pd")[1]).transform("diff")))
t("SGB diff 位置参(2)",
  lambda: srep(sg("rpd")[0].groupby(sg("rpd")[1]).transform("diff", 2)),
  lambda: srep(sg("pd")[0].groupby(sg("pd")[1]).transform("diff", 2)))
t("SGB diff 关键字参(periods=2)",
  lambda: srep(sg("rpd")[0].groupby(sg("rpd")[1]).transform("diff", periods=2)),
  lambda: srep(sg("pd")[0].groupby(sg("pd")[1]).transform("diff", periods=2)))
t("SGB shift 无参",
  lambda: srep(sg("rpd")[0].groupby(sg("rpd")[1]).transform("shift")),
  lambda: srep(sg("pd")[0].groupby(sg("pd")[1]).transform("shift")))
t("SGB shift 位置参(2)",
  lambda: srep(sg("rpd")[0].groupby(sg("rpd")[1]).transform("shift", 2)),
  lambda: srep(sg("pd")[0].groupby(sg("pd")[1]).transform("shift", 2)))
t("SGB shift 负 periods(-1)",
  lambda: srep(sg("rpd")[0].groupby(sg("rpd")[1]).transform("shift", -1)),
  lambda: srep(sg("pd")[0].groupby(sg("pd")[1]).transform("shift", -1)))
t("SGB pct_change 无参",
  lambda: srep(sg("rpd")[0].groupby(sg("rpd")[1]).transform("pct_change")),
  lambda: srep(sg("pd")[0].groupby(sg("pd")[1]).transform("pct_change")))
t("SGB pct_change 位置参(2)",
  lambda: srep(sg("rpd")[0].groupby(sg("rpd")[1]).transform("pct_change", 2)),
  lambda: srep(sg("pd")[0].groupby(sg("pd")[1]).transform("pct_change", 2)))

# ---------- SGB 含 NaN ----------
t("SGB diff 含 NaN",
  lambda: srep(sg("rpd", SV_NAN)[0].groupby(sg("rpd", SV_NAN)[1]).transform("diff")),
  lambda: srep(sg("pd", SV_NAN)[0].groupby(sg("pd", SV_NAN)[1]).transform("diff")))
t("SGB shift 含 NaN",
  lambda: srep(sg("rpd", SV_NAN)[0].groupby(sg("rpd", SV_NAN)[1]).transform("shift")),
  lambda: srep(sg("pd", SV_NAN)[0].groupby(sg("pd", SV_NAN)[1]).transform("shift")))
t("SGB pct_change 含 NaN",
  lambda: srep(sg("rpd", SV_NAN)[0].groupby(sg("rpd", SV_NAN)[1]).transform("pct_change")),
  lambda: srep(sg("pd", SV_NAN)[0].groupby(sg("pd", SV_NAN)[1]).transform("pct_change")))

# ---------- SGB 多组（3 组） ----------
t("SGB diff 3组",
  lambda: srep(sg("rpd", SV3, BY3)[0].groupby(sg("rpd", SV3, BY3)[1]).transform("diff")),
  lambda: srep(sg("pd", SV3, BY3)[0].groupby(sg("pd", SV3, BY3)[1]).transform("diff")))
t("SGB shift 3组",
  lambda: srep(sg("rpd", SV3, BY3)[0].groupby(sg("rpd", SV3, BY3)[1]).transform("shift")),
  lambda: srep(sg("pd", SV3, BY3)[0].groupby(sg("pd", SV3, BY3)[1]).transform("shift")))
t("SGB pct_change 3组",
  lambda: srep(sg("rpd", SV3, BY3)[0].groupby(sg("rpd", SV3, BY3)[1]).transform("pct_change")),
  lambda: srep(sg("pd", SV3, BY3)[0].groupby(sg("pd", SV3, BY3)[1]).transform("pct_change")))

# ---------- DGB diff/shift/pct_change（多列） ----------
t("DGB diff 无参 多列",
  lambda: drep(dg("rpd").groupby("k").transform("diff")),
  lambda: drep(dg("pd").groupby("k").transform("diff")))
t("DGB diff 位置参(2) 多列",
  lambda: drep(dg("rpd").groupby("k").transform("diff", 2)),
  lambda: drep(dg("pd").groupby("k").transform("diff", 2)))
t("DGB shift 无参 多列",
  lambda: drep(dg("rpd").groupby("k").transform("shift")),
  lambda: drep(dg("pd").groupby("k").transform("shift")))
t("DGB pct_change 无参 多列",
  lambda: drep(dg("rpd").groupby("k").transform("pct_change")),
  lambda: drep(dg("pd").groupby("k").transform("pct_change")))
t("DGB shift 负 periods(-1) 多列",
  lambda: drep(dg("rpd").groupby("k").transform("shift", -1)),
  lambda: drep(dg("pd").groupby("k").transform("shift", -1)))

# ---------- DGB 含 NaN ----------
t("DGB diff 含 NaN",
  lambda: drep(dg("rpd", SV_NAN).groupby("k").transform("diff")),
  lambda: drep(dg("pd", SV_NAN).groupby("k").transform("diff")))
t("DGB shift 含 NaN",
  lambda: drep(dg("rpd", SV_NAN).groupby("k").transform("shift")),
  lambda: drep(dg("pd", SV_NAN).groupby("k").transform("shift")))
t("DGB pct_change 含 NaN",
  lambda: drep(dg("rpd", SV_NAN).groupby("k").transform("pct_change")),
  lambda: drep(dg("pd", SV_NAN).groupby("k").transform("pct_change")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
