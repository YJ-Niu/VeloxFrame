"""第四十一轮行为对照探针：D.to_json 默认 orient / to_csv 参数化 / read_csv dtype 推断 /
tz_convert / info 输出 / S.shift freq / S.dt 边缘 / to_csv sep-index。

用法: .venv/bin/python testing/verify/behavior_probe_round41.py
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


def dtypes_u(d):
    """DataFrame 列 dtype 名称列表（架构差异: 我方 object → pd str）。"""
    return ["str" if d[c].dtype == "object" else d[c].dtype for c in d.columns]


def dtypes_p(d):
    return [str(d[c].dtype) for c in d.columns]


# ---------- fixtures ----------

def j_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def j_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def csv_u():
    return rpd.DataFrame({"a": [1.2345, 2.5], "b": ["x", None]})


def csv_p():
    return pd.DataFrame({"a": [1.2345, 2.5], "b": ["x", float("nan")]})


def tzs_u():
    base = datetime(2024, 1, 1, 12, 0)
    from datetime import timedelta as _td

    return rpd.Series([base, base + _td(hours=1)])


def tzs_p():
    base = datetime(2024, 1, 1, 12, 0)
    return pd.Series([base, base + pd.Timedelta(hours=1)])


def shf_u():
    base = datetime(2024, 1, 1)
    return rpd.Series([1.0, 2.0, 3.0], index=[base, base + pd.Timedelta(days=1), base + pd.Timedelta(days=2)])


def shf_p():
    base = datetime(2024, 1, 1)
    return pd.Series([1.0, 2.0, 3.0], index=[base, base + pd.Timedelta(days=1), base + pd.Timedelta(days=2)])


def dt_u():
    return rpd.Series([datetime(2024, 3, 15, 13, 30, 45)])


def dt_p():
    return pd.Series([datetime(2024, 3, 15, 13, 30, 45)])


# ---------- to_json 默认 orient ----------

t("D.to_json 默认", lambda: j_u().to_json(), lambda: j_p().to_json())

# ---------- to_csv 参数化 ----------

def csv_ff_u():
    buf = io.StringIO()
    csv_u().to_csv(buf, float_format="%.2f")
    return buf.getvalue()


def csv_ff_p():
    buf = io.StringIO()
    csv_p().to_csv(buf, float_format="%.2f")
    return buf.getvalue()


t("D.to_csv float_format", csv_ff_u, csv_ff_p)


def csv_na_u():
    buf = io.StringIO()
    csv_u().to_csv(buf, na_rep="NA")
    return buf.getvalue()


def csv_na_p():
    buf = io.StringIO()
    csv_p().to_csv(buf, na_rep="NA")
    return buf.getvalue()


t("D.to_csv na_rep", csv_na_u, csv_na_p)


def csv_idx_u():
    buf = io.StringIO()
    j_u().to_csv(buf, index=False)
    return buf.getvalue()


def csv_idx_p():
    buf = io.StringIO()
    j_p().to_csv(buf, index=False)
    return buf.getvalue()


t("D.to_csv index=False", csv_idx_u, csv_idx_p)


def csv_sep_u():
    buf = io.StringIO()
    j_u().to_csv(buf, sep=";")
    return buf.getvalue()


def csv_sep_p():
    buf = io.StringIO()
    j_p().to_csv(buf, sep=";")
    return buf.getvalue()


t("D.to_csv sep", csv_sep_u, csv_sep_p)

# ---------- read_csv dtype 推断 ----------

t(
    "read_csv dtype",
    lambda: dtypes_u(rpd.read_csv(io.StringIO("a,b\n1.5,x\n2,y\n"))),
    lambda: dtypes_p(pd.read_csv(io.StringIO("a,b\n1.5,x\n2,y\n"))),
)

# ---------- tz_convert ----------

# 迭代比对（.values 两侧表示不同：pd 侧 numpy datetime64 去 tz，迭代保留 tz）
t("S.tz_convert", lambda: [str(x) for x in tzs_u().dt.tz_localize("UTC").dt.tz_convert("Asia/Shanghai")], lambda: [str(x) for x in tzs_p().dt.tz_localize("UTC").dt.tz_convert("Asia/Shanghai")])

# ---------- info ----------

def _info_norm(s):
    """归一化 info 输出的类名差异（veloxframe vs pandas，产品名架构差异）。"""
    import re

    return re.sub(r"<class '[^']+'>", "<class X>", s)


def info_u():
    buf = io.StringIO()
    j_u().info(buf=buf)
    return _info_norm(buf.getvalue())


def info_p():
    buf = io.StringIO()
    j_p().info(buf=buf)
    return _info_norm(buf.getvalue())


t("D.info", info_u, info_p)


def sinfo_u():
    buf = io.StringIO()
    j_u()["a"].info(buf=buf)
    return _info_norm(buf.getvalue())


def sinfo_p():
    buf = io.StringIO()
    j_p()["a"].info(buf=buf)
    return _info_norm(buf.getvalue())


t("S.info", sinfo_u, sinfo_p)

# ---------- S.shift freq ----------

t("S.shift freq", lambda: srep(shf_u().shift(1, freq="D")), lambda: srep(shf_p().shift(1, freq="D")))

# ---------- dt 边缘 ----------

t("S.dt dayofweek", lambda: srep(dt_u().dt.dayofweek), lambda: srep(dt_p().dt.dayofweek))
t("S.dt strftime", lambda: srep(dt_u().dt.strftime("%Y-%m-%d %H:%M")), lambda: srep(dt_p().dt.strftime("%Y-%m-%d %H:%M")))
t("S.dt to_pydatetime", lambda: [str(x) for x in dt_u().dt.to_pydatetime()], lambda: [str(x) for x in dt_p().dt.to_pydatetime().tolist()])

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
