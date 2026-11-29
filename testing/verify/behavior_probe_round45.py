"""第四十五轮行为对照探针：rolling min_periods 边缘 / nlargest-subset / Index 集合运算 /
dt month-quarter-year / duplicated keep 深度 / gb.size-nunique / S.item / to_markdown。

用法: .venv/bin/python testing/verify/behavior_probe_round45.py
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

def rp_u():
    return rpd.Series([1.0, None, 3.0, None, 5.0])


def rp_p():
    return pd.Series([1.0, float("nan"), 3.0, float("nan"), 5.0])


def np_u():
    return rpd.DataFrame(
        {"a": [10.0, 5.0, 8.0, 1.0], "b": [1.0, 2.0, 3.0, 4.0]}
    )


def np_p():
    return pd.DataFrame({"a": [10.0, 5.0, 8.0, 1.0], "b": [1.0, 2.0, 3.0, 4.0]})


def idx_u():
    return rpd.Index([1, 2, 3, 4, 5])


def idx_p():
    return pd.Index([1, 2, 3, 4, 5])


def idx2_u():
    return rpd.Index([4, 5, 6, 7])


def idx2_p():
    return pd.Index([4, 5, 6, 7])


def dt_u():
    return rpd.Series([datetime(2024, 2, 29, 1, 0), datetime(2024, 8, 15, 12, 0)])


def dt_p():
    return pd.Series([datetime(2024, 2, 29, 1, 0), datetime(2024, 8, 15, 12, 0)])


def dup_u():
    return rpd.DataFrame(
        {"a": [1, 1, 2, 2, 2], "b": ["x", "x", "y", "y", "z"], "c": [10.0, 20.0, 30.0, 40.0, 50.0]}
    )


def dup_p():
    return pd.DataFrame(
        {"a": [1, 1, 2, 2, 2], "b": ["x", "x", "y", "y", "z"], "c": [10.0, 20.0, 30.0, 40.0, 50.0]}
    )


def gbs_u():
    return rpd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 1.0, 2.0]})


def gbs_p():
    return pd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 1.0, 2.0]})


def it_u():
    return rpd.Series([42.0])


def it_p():
    return pd.Series([42.0])


def md_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def md_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


# ---------- rolling min_periods 边缘 ----------

t("S.rolling min_periods", lambda: srep(rp_u().rolling(window=3, min_periods=1).mean()), lambda: srep(rp_p().rolling(window=3, min_periods=1).mean()))
t("D.rolling min_periods", lambda: drep(np_u().rolling(window=2, min_periods=1).mean()), lambda: drep(np_p().rolling(window=2, min_periods=1).mean()))

# ---------- nlargest / nsmallest ----------

t("S.nlargest", lambda: srep(rpd.Series([3.0, 1.0, 2.0]).nlargest(2)), lambda: srep(pd.Series([3.0, 1.0, 2.0]).nlargest(2)))
t("S.nsmallest", lambda: srep(rpd.Series([3.0, 1.0, 2.0]).nsmallest(2)), lambda: srep(pd.Series([3.0, 1.0, 2.0]).nsmallest(2)))
t("D.nlargest subset", lambda: drep(np_u().nlargest(2, subset="a")), lambda: drep(np_p().nlargest(2, subset="a")))

# ---------- Index 集合运算 ----------

t("Index.difference", lambda: list(idx_u().difference(idx2_u())), lambda: list(idx_p().difference(idx2_p())))
t("Index.intersection", lambda: list(idx_u().intersection(idx2_u())), lambda: list(idx_p().intersection(idx2_p())))
t("Index.symmetric_difference", lambda: list(idx_u().symmetric_difference(idx2_u())), lambda: list(idx_p().symmetric_difference(idx2_p())))

# ---------- dt month/quarter/year ----------

t("S.dt.month", lambda: srep(dt_u().dt.month), lambda: srep(dt_p().dt.month))
t("S.dt.quarter", lambda: srep(dt_u().dt.quarter), lambda: srep(dt_p().dt.quarter))
t("S.dt.year", lambda: srep(dt_u().dt.year), lambda: srep(dt_p().dt.year))

# ---------- duplicated keep 深度 ----------

t("S.duplicated keep", lambda: srep(rpd.Series([1, 2, 1, 3, 2]).duplicated(keep="first")), lambda: srep(pd.Series([1, 2, 1, 3, 2]).duplicated(keep="first")))
t("D.duplicated subset keep", lambda: drep(dup_u().duplicated(subset=["a", "b"], keep="last")), lambda: drep(dup_p().duplicated(subset=["a", "b"], keep="last")))

# ---------- gb.size / nunique ----------

t("gb.size", lambda: srep(gbs_u().groupby("g").size()), lambda: srep(gbs_p().groupby("g").size()))
t("gb.nunique", lambda: srep(gbs_u().groupby("g")["v"].nunique()), lambda: srep(gbs_p().groupby("g")["v"].nunique()))

# ---------- S.item ----------

t("S.item", lambda: it_u().item(), lambda: it_p().item())

# ---------- to_markdown ----------

# to_markdown: pd 需 tabulate（venv 无 → ImportError）→ 仅验证我方输出正常 markdown 表
_md = md_u().to_markdown()
if not (isinstance(_md, str) and _md.startswith("|") and "| a | b |" in _md and "1.0" in _md and "2.0" in _md):
    print(f"FAIL D.to_markdown: {repr(_md)}")
    FAILS.append("D.to_markdown")
else:
    print("PASS D.to_markdown")

_smd = rpd.Series([1.0, 2.0], name="v").to_markdown()
if not (isinstance(_smd, str) and _smd.startswith("|") and "1.0" in _smd and "2.0" in _smd):
    print(f"FAIL S.to_markdown: {repr(_smd)}")
    FAILS.append("S.to_markdown")
else:
    print("PASS S.to_markdown")

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
