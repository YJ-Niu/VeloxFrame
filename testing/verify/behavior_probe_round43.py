"""第四十三轮行为对照探针：to_json 剩余 orient / read_csv dtype-na_values-nrows / to_csv quoting /
where-clip-between / gb.cumsum-shift-idxmax / S.cov / to_pickle 往返 / S.to_string。

用法: .venv/bin/python testing/verify/behavior_probe_round43.py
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

def j_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def j_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def w_u():
    return rpd.Series([1.0, 5.0, 10.0, 3.0])


def w_p():
    return pd.Series([1.0, 5.0, 10.0, 3.0])


def wd_u():
    return rpd.DataFrame({"a": [1.0, 5.0, 10.0], "b": [2.0, 6.0, 1.0]})


def wd_p():
    return pd.DataFrame({"a": [1.0, 5.0, 10.0], "b": [2.0, 6.0, 1.0]})


def gb_u():
    return rpd.DataFrame({"g": ["a", "a", "b", "b"], "v": [1.0, 2.0, 10.0, 20.0]})


def gb_p():
    return pd.DataFrame({"g": ["a", "a", "b", "b"], "v": [1.0, 2.0, 10.0, 20.0]})


def cov_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def cov_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


# ---------- to_json 剩余 orient ----------

t("D.to_json values", lambda: j_u().to_json(orient="values"), lambda: j_p().to_json(orient="values"))
t("S.to_json lines", lambda: w_u().to_json(orient="records", lines=True), lambda: w_p().to_json(orient="records", lines=True))

# ---------- read_csv 深度参数 ----------

t(
    "read_csv dtype",
    lambda: drep(rpd.read_csv(io.StringIO("a\n1.5\n2.5\n"), dtype={"a": "int64"})),
    lambda: drep(pd.read_csv(io.StringIO("a\n1.5\n2.5\n"), dtype={"a": "int64"})),
)
t(
    "read_csv na_values",
    lambda: drep(rpd.read_csv(io.StringIO("a\n1\nNA\n3\n"), na_values=["NA"])),
    lambda: drep(pd.read_csv(io.StringIO("a\n1\nNA\n3\n"), na_values=["NA"])),
)
t(
    "read_csv nrows",
    lambda: drep(rpd.read_csv(io.StringIO("a\n1\n2\n3\n4\n"), nrows=2)),
    lambda: drep(pd.read_csv(io.StringIO("a\n1\n2\n3\n4\n"), nrows=2)),
)

# ---------- to_csv quoting ----------

def csv_q_u():
    buf = io.StringIO()
    j_u().to_csv(buf, quoting=1)
    return buf.getvalue()


def csv_q_p():
    buf = io.StringIO()
    j_p().to_csv(buf, quoting=1)
    return buf.getvalue()


t("D.to_csv quoting", csv_q_u, csv_q_p)

# ---------- where / clip / between ----------

t("S.where", lambda: srep(w_u().where(w_u() > 4, 0.0)), lambda: srep(w_p().where(w_p() > 4, 0.0)))
t("D.where", lambda: drep(wd_u().where(wd_u() > 3, 0.0)), lambda: drep(wd_p().where(wd_p() > 3, 0.0)))
t("S.clip", lambda: srep(w_u().clip(lower=2.0, upper=9.0)), lambda: srep(w_p().clip(lower=2.0, upper=9.0)))
t("D.clip", lambda: drep(wd_u().clip(lower=2.0, upper=9.0)), lambda: drep(wd_p().clip(lower=2.0, upper=9.0)))
t("S.between", lambda: srep(w_u().between(2.0, 9.0)), lambda: srep(w_p().between(2.0, 9.0)))

# ---------- gb.cumsum / shift / idxmax ----------

t("gb.cumsum", lambda: srep(gb_u().groupby("g")["v"].cumsum()), lambda: srep(gb_p().groupby("g")["v"].cumsum()))
t("gb.shift", lambda: srep(gb_u().groupby("g")["v"].shift(1)), lambda: srep(gb_p().groupby("g")["v"].shift(1)))
t("gb.idxmax", lambda: srep(gb_u().groupby("g")["v"].idxmax()), lambda: srep(gb_p().groupby("g")["v"].idxmax()))

# ---------- S.cov ----------

# cov 公式求和顺序浮点第 16 位差 → round(12) 容差
t("S.cov", lambda: round(cov_u().cov(cov_u() * 2 + 1.0), 12), lambda: round(cov_p().cov(cov_p() * 2 + 1.0), 12))

# ---------- to_pickle 往返 ----------

def pick_u():
    buf = io.BytesIO()
    j_u().to_pickle(buf)
    buf.seek(0)
    return drep(rpd.read_pickle(buf))


def pick_p():
    buf = io.BytesIO()
    j_p().to_pickle(buf)
    buf.seek(0)
    return drep(pd.read_pickle(buf))


t("D.to_pickle 往返", pick_u, pick_p)

# ---------- S.to_string ----------

t("S.to_string", lambda: w_u().to_string(), lambda: w_p().to_string())

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
