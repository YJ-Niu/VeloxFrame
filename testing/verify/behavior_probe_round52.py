"""第五十二轮行为对照探针：S.set_axis / D.rename_axis 双轴 / S.shift fill_value /
D.shift axis=1 / S.diff periods / D.diff axis=1 / S/D.cummax / S.cumsum skipna /
D.cumprod axis=1 / S/D.rank / S/D.take / S.drop / D.set_value / S.at / gb.ohlc。

用法: .venv/bin/python testing/verify/behavior_probe_round52.py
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
    if isinstance(v, datetime):
        return v.isoformat()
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
        rows = [
            [round(v, 10) if isinstance(v, float) else v for v in row] for row in rows
        ]
    except Exception as e:
        rows = f"<to_numpy {type(e).__name__}: {e}>"
    return (idx, cols, rows)


def ra_rep(d):
    """rename_axis 结果归一：(index.name, columns.name, index, columns)。"""
    return (
        getattr(d.index, "name", None),
        getattr(d.columns, "name", None),
        list(d.index),
        list(d.columns),
    )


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

def sa_u():
    return rpd.Series([1.0, 2.0, 3.0])


def sa_p():
    return pd.Series([1.0, 2.0, 3.0])


def ra_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]}, index=["i0"])


def ra_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]}, index=["i0"])


def sh_u():
    return rpd.Series([1.0, 2.0, 3.0])


def sh_p():
    return pd.Series([1.0, 2.0, 3.0])


def dsh_u():
    return rpd.DataFrame({"a": [1.0, 4.0], "b": [2.0, 5.0], "c": [3.0, 6.0]})


def dsh_p():
    return pd.DataFrame({"a": [1.0, 4.0], "b": [2.0, 5.0], "c": [3.0, 6.0]})


def di_u():
    return rpd.Series([1.0, 5.0, 9.0, 20.0])


def di_p():
    return pd.Series([1.0, 5.0, 9.0, 20.0])


def ddi_u():
    return rpd.DataFrame({"a": [1.0, 3.0], "b": [5.0, 6.0], "c": [2.0, 4.0]})


def ddi_p():
    return pd.DataFrame({"a": [1.0, 3.0], "b": [5.0, 6.0], "c": [2.0, 4.0]})


def cm_u():
    return rpd.Series([1.0, 3.0, 2.0, 5.0])


def cm_p():
    return pd.Series([1.0, 3.0, 2.0, 5.0])


def dcm_u():
    return rpd.DataFrame({"a": [1.0, 4.0], "b": [3.0, 2.0]})


def dcm_p():
    return pd.DataFrame({"a": [1.0, 4.0], "b": [3.0, 2.0]})


def cs_u():
    return rpd.Series([1.0, None, 3.0])


def cs_p():
    return pd.Series([1.0, float("nan"), 3.0])


def cp_u():
    return rpd.DataFrame({"a": [2.0, 3.0], "b": [3.0, None]})


def cp_p():
    return pd.DataFrame({"a": [2.0, 3.0], "b": [3.0, float("nan")]})


def rk_u():
    return rpd.Series([3.0, None, 1.0, 2.0])


def rk_p():
    return pd.Series([3.0, float("nan"), 1.0, 2.0])


def drk_u():
    return rpd.DataFrame({"a": [3.0, 1.0], "b": [1.0, 3.0]})


def drk_p():
    return pd.DataFrame({"a": [3.0, 1.0], "b": [1.0, 3.0]})


def tk_u():
    return rpd.Series([10.0, 20.0, 30.0, 40.0], index=["a", "b", "c", "d"])


def tk_p():
    return pd.Series([10.0, 20.0, 30.0, 40.0], index=["a", "b", "c", "d"])


def dtk_u():
    return rpd.DataFrame({"v": [1.0, 2.0, 3.0]}, index=["x", "y", "z"])


def dtk_p():
    return pd.DataFrame({"v": [1.0, 2.0, 3.0]}, index=["x", "y", "z"])


def dr_u():
    return rpd.Series([1.0, 2.0, 3.0], index=["a", "b", "c"])


def dr_p():
    return pd.Series([1.0, 2.0, 3.0], index=["a", "b", "c"])


def sv_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def sv_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def at_u():
    return rpd.Series([10.0, 20.0, 30.0])


def at_p():
    return pd.Series([10.0, 20.0, 30.0])


# gb.ohlc 数值 fixture（pd 3.1.1 ohlc 仅数值列）
def oh_u():
    return rpd.DataFrame({"g": ["a", "a", "b"], "t": [1.0, 3.0, 5.0]})


def oh_p():
    return pd.DataFrame({"g": ["a", "a", "b"], "t": [1.0, 3.0, 5.0]})


# gb.ohlc datetime fixture（pd 3.1.1 → DataError）
def ohd_u():
    return rpd.DataFrame(
        {
            "g": ["a", "a", "b"],
            "t": [
                datetime(2024, 1, 1),
                datetime(2024, 1, 3),
                datetime(2024, 1, 5),
            ],
        }
    )


def ohd_p():
    return pd.DataFrame(
        {
            "g": ["a", "a", "b"],
            "t": [
                pd.Timestamp(2024, 1, 1),
                pd.Timestamp(2024, 1, 3),
                pd.Timestamp(2024, 1, 5),
            ],
        }
    )


# ---------- S.set_axis / D.rename_axis ----------

t("S.set_axis", lambda: srep(sa_u().set_axis(["x", "y", "z"])), lambda: srep(sa_p().set_axis(["x", "y", "z"])))
t("D.rename_axis", lambda: ra_rep(ra_u().rename_axis(index="myidx", columns="mycols")), lambda: ra_rep(ra_p().rename_axis(index="myidx", columns="mycols")))

# ---------- S.shift fill_value / D.shift axis=1 ----------

t("S.shift fill_value", lambda: srep(sh_u().shift(1, fill_value=0.0)), lambda: srep(sh_p().shift(1, fill_value=0.0)))
t("D.shift axis=1", lambda: drep(dsh_u().shift(1, axis=1)), lambda: drep(dsh_p().shift(1, axis=1)))

# ---------- S.diff periods / D.diff axis=1 ----------

t("S.diff periods", lambda: srep(di_u().diff(2)), lambda: srep(di_p().diff(2)))
t("D.diff axis=1", lambda: drep(ddi_u().diff(axis=1)), lambda: drep(ddi_p().diff(axis=1)))

# ---------- S/D.cummax / S.cumsum skipna / D.cumprod axis=1 ----------

t("S.cummax", lambda: srep(cm_u().cummax()), lambda: srep(cm_p().cummax()))
# D.cummax(axis=1) 返回 DataFrame → 用 drep（srep 会触发 D.values 行 dict 架构差异）
t("D.cummax axis=1", lambda: drep(dcm_u().cummax(axis=1)), lambda: drep(dcm_p().cummax(axis=1)))
t("S.cumsum skipna", lambda: srep(cs_u().cumsum(skipna=False)), lambda: srep(cs_p().cumsum(skipna=False)))
t("D.cumprod axis=1", lambda: drep(cp_u().cumprod(axis=1)), lambda: drep(cp_p().cumprod(axis=1)))

# ---------- S/D.rank ----------

t("S.rank na_option", lambda: srep(rk_u().rank(na_option="bottom")), lambda: srep(rk_p().rank(na_option="bottom")))
t("D.rank axis=1", lambda: drep(drk_u().rank(axis=1)), lambda: drep(drk_p().rank(axis=1)))

# ---------- S/D.take / S.drop ----------

t("S.take", lambda: srep(tk_u().take([2, 0])), lambda: srep(tk_p().take([2, 0])))
t("D.take", lambda: drep(dtk_u().take([1, 0])), lambda: drep(dtk_p().take([1, 0])))
t("S.drop", lambda: srep(dr_u().drop(["b", "c"])), lambda: srep(dr_p().drop(["b", "c"])))

# ---------- D.set_value / S.at ----------

t("D.set_value", lambda: sv_u().set_value(0, "a", 99.0), lambda: sv_p().set_value(0, "a", 99.0))
t("S.at", lambda: at_u().at[1], lambda: at_p().at[1])

# ---------- gb.ohlc ----------

t("gb.ohlc", lambda: drep(oh_u().groupby("g")["t"].ohlc()), lambda: drep(oh_p().groupby("g")["t"].ohlc()))
# pd 3.1.1: ohlc 非数值列 → DataError（两侧异常串比对）
t("gb.ohlc datetime", lambda: ohd_u().groupby("g")["t"].ohlc(), lambda: ohd_p().groupby("g")["t"].ohlc())

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
