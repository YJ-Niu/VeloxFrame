"""第五十一轮行为对照探针：to_csv float_format/line_terminator / read_csv usecols /
read_csv header=None / D.stack / S.stack / S.resample label / S.rolling center /
S.expanding min_periods / S.ewm alpha / S/D.dot / S/D.is_unique / S.hasnans /
D.itertuples / D.iterrows / D.keys / gb.indices。

用法: .venv/bin/python testing/verify/behavior_probe_round51.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
"""

import io
import math
import warnings
from datetime import datetime

import numpy as np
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

def csv_u():
    return rpd.DataFrame({"a": [1.23456, 2.56789], "b": [10.0, 20.0]})


def csv_p():
    return pd.DataFrame({"a": [1.23456, 2.56789], "b": [10.0, 20.0]})


def rd_u():
    return io.StringIO("a,b,c\n1,x,1.5\n2,y,2.5\n")


def rd_p():
    return io.StringIO("a,b,c\n1,x,1.5\n2,y,2.5\n")


def stk_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0], "b": [3.0, 4.0]}, index=["i0", "i1"]
    )


def stk_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]}, index=["i0", "i1"])


def sstk_u():
    return rpd.Series(
        [1.0, 2.0], index=[("a", "x"), ("a", "y")]
    )


def sstk_p():
    return pd.Series(
        [1.0, 2.0], index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y")])
    )


def rl_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


def rl_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-03"])
    )


def rc_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def rc_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def ex_u():
    return rpd.Series([1.0, 2.0, 3.0])


def ex_p():
    return pd.Series([1.0, 2.0, 3.0])


def ew_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def ew_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def dot_u():
    return rpd.Series([1.0, 2.0, 3.0])


def dot_p():
    return pd.Series([1.0, 2.0, 3.0])


def ddot_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def ddot_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def iu_u():
    return rpd.Series([1.0, 2.0, 2.0])


def iu_p():
    return pd.Series([1.0, 2.0, 2.0])


def diu_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [2.0, 3.0]})


def diu_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [2.0, 3.0]})


def hn_u():
    return rpd.Series([1.0, None, 3.0])


def hn_p():
    return pd.Series([1.0, float("nan"), 3.0])


def it_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]}, index=["r0", "r1"])


def it_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]}, index=["r0", "r1"])


def gi_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0]}, index=["r0", "r1", "r2"]
    )


def gi_p():
    return pd.DataFrame(
        {"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0]}, index=["r0", "r1", "r2"]
    )


# ---------- to_csv float_format / line_terminator ----------

t("to_csv float_format", lambda: csv_u().to_csv(float_format="%.2f"), lambda: csv_p().to_csv(float_format="%.2f"))
# pd 3.1.1 to_csv 参数名为 lineterminator（line_terminator 错误路径前缀经 NDFrame.to_csv qualname 对齐）
t("to_csv lineterminator", lambda: csv_u().to_csv(lineterminator=";"), lambda: csv_p().to_csv(lineterminator=";"))

# ---------- read_csv usecols / header=None ----------

t("read_csv usecols", lambda: drep(rpd.read_csv(rd_u(), usecols=["a", "c"])), lambda: drep(pd.read_csv(rd_p(), usecols=["a", "c"])))
t("read_csv header=None", lambda: drep(rpd.read_csv(rd_u(), header=None)), lambda: drep(pd.read_csv(rd_p(), header=None)))

# ---------- D.stack / S.stack ----------

t("D.stack", lambda: srep(stk_u().stack()), lambda: srep(stk_p().stack()))
t("S.stack", lambda: srep(sstk_u().stack()), lambda: srep(sstk_p().stack()))

# ---------- S.resample label / rolling center / expanding / ewm ----------

t("S.resample label", lambda: srep(rl_u().resample("D", label="right").sum()), lambda: srep(rl_p().resample("D", label="right").sum()))
t("S.rolling center", lambda: srep(rc_u().rolling(3, center=True).mean()), lambda: srep(rc_p().rolling(3, center=True).mean()))
t("S.expanding min_periods", lambda: srep(ex_u().expanding(min_periods=2).sum()), lambda: srep(ex_p().expanding(min_periods=2).sum()))
t("S.ewm alpha", lambda: srep(ew_u().ewm(alpha=0.5).mean()), lambda: srep(ew_p().ewm(alpha=0.5).mean()))

# ---------- S.dot / D.dot ----------

t("S.dot", lambda: dot_u().dot(rpd.Series([1.0, 2.0, 3.0])), lambda: dot_p().dot(pd.Series([1.0, 2.0, 3.0])))
t("D.dot", lambda: srep(ddot_u().dot(rpd.Series([1.0, 2.0], index=["a", "b"]))), lambda: srep(ddot_p().dot(pd.Series([1.0, 2.0], index=["a", "b"]))))

# ---------- S/D.is_unique / S.hasnans ----------

t("S.is_unique", lambda: iu_u().is_unique, lambda: iu_p().is_unique)
t("D.is_unique", lambda: diu_u().is_unique, lambda: diu_p().is_unique)
t("S.hasnans", lambda: hn_u().hasnans, lambda: hn_p().hasnans)

# ---------- D.itertuples / iterrows / keys ----------

t("D.itertuples", lambda: [tuple(x) for x in it_u().itertuples()], lambda: [tuple(x) for x in it_p().itertuples()])
t("D.iterrows", lambda: [(i, srep(s)) for i, s in it_u().iterrows()], lambda: [(i, srep(s)) for i, s in it_p().iterrows()])
t("D.keys", lambda: list(it_u().keys()), lambda: list(it_p().keys()))

# ---------- gb.indices ----------

t("gb.indices", lambda: gi_u().groupby("g").indices, lambda: gi_p().groupby("g").indices)

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
