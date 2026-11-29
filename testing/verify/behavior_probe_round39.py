"""第三十九轮行为对照探针：drop / rename / idxmax / nsmallest / gb describe / corrwith /
join / reindex 双轴 / Index.append / query @var / to_frame / to_records /
rolling quantile / dropna subset / IO 往返。

用法: .venv/bin/python testing/verify/behavior_probe_round39.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
"""

import io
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

def dp_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0], "c": [7.0, 8.0, 9.0]}
    )


def dp_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0], "c": [7.0, 8.0, 9.0]}
    )


def sp_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0], index=[10, 20, 30, 40])


def sp_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0], index=[10, 20, 30, 40])


def gd_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b", "b"], "v": [1.0, 2.0, 3.0, 4.0], "w": [10.0, 20.0, 30.0, 40.0]}
    )


def gd_p():
    return pd.DataFrame(
        {"g": ["a", "a", "b", "b"], "v": [1.0, 2.0, 3.0, 4.0], "w": [10.0, 20.0, 30.0, 40.0]}
    )


def j1_u():
    return rpd.DataFrame({"k": [1, 2, 3], "v": [10.0, 20.0, 30.0]}, index=[1, 2, 3])


def j1_p():
    return pd.DataFrame({"k": [1, 2, 3], "v": [10.0, 20.0, 30.0]}, index=[1, 2, 3])


def j2_u():
    return rpd.DataFrame({"w": [100.0, 200.0, 300.0, 400.0]}, index=[1, 2, 3, 4])


def j2_p():
    return pd.DataFrame({"w": [100.0, 200.0, 300.0, 400.0]}, index=[1, 2, 3, 4])


def rq_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0, None])


def rq_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0, float("nan")])


def dn_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0], "b": [None, 2.0, None], "c": [7.0, 8.0, 9.0]}
    )


def dn_p():
    return pd.DataFrame(
        {"a": [1.0, float("nan"), 3.0], "b": [float("nan"), 2.0, float("nan")], "c": [7.0, 8.0, 9.0]}
    )


# ---------- drop ----------

t("D.drop 列列表", lambda: drep(dp_u().drop(columns=["a", "c"])), lambda: drep(dp_p().drop(columns=["a", "c"])))
t("D.drop errors", lambda: drep(dp_u().drop(columns=["a", "z"], errors="ignore")), lambda: drep(dp_p().drop(columns=["a", "z"], errors="ignore")))
t("S.drop", lambda: srep(sp_u().drop([10, 30])), lambda: srep(sp_p().drop([10, 30])))

# ---------- rename ----------

t("D.rename columns", lambda: drep(dp_u().rename(columns={"a": "x", "b": "y"})), lambda: drep(dp_p().rename(columns={"a": "x", "b": "y"})))

# ---------- idxmax / nsmallest ----------

t("D.idxmax", lambda: srep(dp_u().idxmax()), lambda: srep(dp_p().idxmax()))
t("D.idxmax axis=1", lambda: srep(dp_u().idxmax(axis=1)), lambda: srep(dp_p().idxmax(axis=1)))
t("D.nsmallest", lambda: drep(dp_u().nsmallest(2, "b")), lambda: drep(dp_p().nsmallest(2, "b")))
t("S.nsmallest", lambda: srep(sp_u().nsmallest(2)), lambda: srep(sp_p().nsmallest(2)))

# ---------- gb describe / corrwith ----------

t("gb.describe", lambda: drep(gd_u().groupby("g").describe()), lambda: drep(gd_p().groupby("g").describe()))
t("D.corrwith", lambda: srep(dp_u().corrwith(sp_u())), lambda: srep(dp_p().corrwith(sp_p())))

# ---------- join ----------

t("D.join", lambda: drep(j1_u().join(j2_u(), how="left")), lambda: drep(j1_p().join(j2_p(), how="left")))

# ---------- reindex 双轴 ----------

t("D.reindex 双轴", lambda: drep(dp_u().reindex(index=[0, 1], columns=["c", "a"])), lambda: drep(dp_p().reindex(index=[0, 1], columns=["c", "a"])))

# ---------- Index.append / query @var ----------

t("Index.append", lambda: list(rpd.Index([1, 2]).append(rpd.Index([3]))), lambda: list(pd.Index([1, 2]).append(pd.Index([3]))))
t("D.query @var", lambda: drep(dp_u().query("@x = 2; a > @x")), lambda: drep(dp_p().query("@x = 2; a > @x")))

# ---------- to_frame / to_records ----------

t("S.to_frame", lambda: drep(sp_u().to_frame(name="val")), lambda: drep(sp_p().to_frame(name="val")))
t("D.to_records", lambda: [list(r) for r in dp_u().to_records()], lambda: [list(r) for r in dp_p().to_records()])

# ---------- rolling quantile / dropna subset ----------

t("S.rolling quantile", lambda: srep(rq_u().rolling(3).quantile(0.5)), lambda: srep(rq_p().rolling(3).quantile(0.5)))
t("D.dropna subset", lambda: drep(dn_u().dropna(subset=["a"])), lambda: drep(dn_p().dropna(subset=["a"])))

# ---------- IO 往返 ----------

def io_rt_u():
    buf = io.StringIO()
    d = rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})
    d.to_csv(buf)
    buf.seek(0)
    back = rpd.read_csv(buf)
    return drep(back)


def io_rt_p():
    buf = io.StringIO()
    d = pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})
    d.to_csv(buf)
    buf.seek(0)
    back = pd.read_csv(buf)
    return drep(back)


t("IO csv 往返", io_rt_u, io_rt_p)

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
