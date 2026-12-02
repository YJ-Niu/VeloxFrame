"""第四十二轮行为对照探针：mode / assign 引用 / pipe / sort_values key / gb.get_group/filter /
join suffixes / interpolate 其他方法 / S.resample / to_json 其他 orient /
read_csv skiprows-usecols / dt.days_in_month / drop_duplicates subset。

用法: .venv/bin/python testing/verify/behavior_probe_round42.py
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

def md_u():
    return rpd.Series([1, 1, 2, 3, 3, 3])


def md_p():
    return pd.Series([1, 1, 2, 3, 3, 3])


def md_d_u():
    return rpd.DataFrame(
        {"a": [1, 1, 2, 3], "b": [3, 3, 3, 3], "c": ["x", "y", "x", "y"]}
    )


def md_d_p():
    return pd.DataFrame(
        {"a": [1, 1, 2, 3], "b": [3, 3, 3, 3], "c": ["x", "y", "x", "y"]}
    )


def as_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def as_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def sv_u():
    return rpd.DataFrame({"a": [3.0, 1.0, 2.0], "b": ["x", "y", "z"]})


def sv_p():
    return pd.DataFrame({"a": [3.0, 1.0, 2.0], "b": ["x", "y", "z"]})


def gg_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0]}
    )


def gg_p():
    return pd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0]})


def j1_u():
    return rpd.DataFrame({"k": [1, 2], "a": [10.0, 20.0]}, index=[1, 2])


def j1_p():
    return pd.DataFrame({"k": [1, 2], "a": [10.0, 20.0]}, index=[1, 2])


def j2_u():
    return rpd.DataFrame({"k": [1, 2], "a": [100.0, 200.0]}, index=[1, 2])


def j2_p():
    return pd.DataFrame({"k": [1, 2], "a": [100.0, 200.0]}, index=[1, 2])


def ipn_u():
    return rpd.Series([1.0, None, None, 4.0, None])


def ipn_p():
    return pd.Series([1.0, float("nan"), float("nan"), 4.0, float("nan")])


def ipf_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0], "b": [None, 2.0, None]}
    )


def ipf_p():
    return pd.DataFrame({"a": [1.0, float("nan"), 3.0], "b": [float("nan"), 2.0, float("nan")]})


def rs_u():
    base = datetime(2024, 1, 1)
    from datetime import timedelta as _td

    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=[base, base + _td(hours=1), base + _td(hours=2), base + _td(hours=3)],
    )


def rs_p():
    base = datetime(2024, 1, 1)
    return pd.Series([1.0, 2.0, 3.0, 4.0], index=pd.date_range(base, periods=4, freq="h"))


def dj_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def dj_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def dti_u():
    base = datetime(2024, 2, 10)
    from datetime import timedelta as _td

    return rpd.Series([base, base + _td(days=40)])


def dti_p():
    base = datetime(2024, 2, 10)
    return pd.Series([base, base + pd.Timedelta(days=40)])


def dd_u():
    return rpd.DataFrame(
        {"a": [1, 1, 2, 2], "b": ["x", "x", "x", "y"], "c": [10.0, 10.0, 30.0, 40.0]}
    )


def dd_p():
    return pd.DataFrame({"a": [1, 1, 2, 2], "b": ["x", "x", "x", "y"], "c": [10.0, 10.0, 30.0, 40.0]})


# ---------- mode ----------

t("S.mode", lambda: srep(md_u().mode()), lambda: srep(md_p().mode()))
t("D.mode", lambda: drep(md_d_u().mode()), lambda: drep(md_d_p().mode()))

# ---------- assign ----------

t(
    "D.assign 引用",
    lambda: drep(as_u().assign(c=as_u()["a"] + 1, d=lambda d: d["c"] * 2)),
    lambda: drep(as_p().assign(c=as_p()["a"] + 1, d=lambda d: d["c"] * 2)),
)

# ---------- pipe ----------

t("S.pipe", lambda: srep(md_u().pipe(lambda s: s.head(3))), lambda: srep(md_p().pipe(lambda s: s.head(3))))
t("D.pipe", lambda: drep(as_u().pipe(lambda d: d.assign(z=d["a"] * 10))), lambda: drep(as_p().pipe(lambda d: d.assign(z=d["a"] * 10))))

# ---------- sort_values key ----------

t(
    "D.sort_values key",
    lambda: drep(sv_u().sort_values("a", key=lambda x: -x)),
    lambda: drep(sv_p().sort_values("a", key=lambda x: -x)),
)

# ---------- gb.get_group / filter ----------

t("gb.get_group", lambda: drep(gg_u().groupby("g").get_group("a")), lambda: drep(gg_p().groupby("g").get_group("a")))
t("gb.filter", lambda: drep(gg_u().groupby("g").filter(lambda g: len(g) > 1)), lambda: drep(gg_p().groupby("g").filter(lambda g: len(g) > 1)))

# ---------- join suffixes ----------

t("D.join suffixes", lambda: drep(j1_u().join(j2_u(), lsuffix="_l", rsuffix="_r")), lambda: drep(j1_p().join(j2_p(), lsuffix="_l", rsuffix="_r")))

# ---------- interpolate 其他方法 ----------

# nearest: pd 需 scipy（venv 无）→ 仅验证我方 nearest 语义（[1,nan,nan,4,nan] → [1,1,4,4,4]，平局取左）
_r_nearest = ipn_u().interpolate(method="nearest")
if list(_r_nearest.values) != [1.0, 1.0, 4.0, 4.0, 4.0]:
    print(f"FAIL S.interpolate nearest: {list(_r_nearest.values)}")
    FAILS.append("S.interpolate nearest")
else:
    print("PASS S.interpolate nearest")
t("D.interpolate ffill", lambda: drep(ipf_u().interpolate(method="ffill")), lambda: drep(ipf_p().interpolate(method="ffill")))

# ---------- S.resample ----------

t("S.resample mean", lambda: srep(rs_u().resample("h").mean()), lambda: srep(rs_p().resample("h").mean()))

# ---------- to_json 其他 orient ----------

t("D.to_json split", lambda: dj_u().to_json(orient="split"), lambda: dj_p().to_json(orient="split"))
t("S.to_json values", lambda: md_u().to_json(orient="values"), lambda: md_p().to_json(orient="values"))

# ---------- read_csv 参数 ----------

t(
    "read_csv skiprows",
    lambda: drep(rpd.read_csv(io.StringIO("a,b\n1,x\n2,y\n3,z\n"), skiprows=1)),
    lambda: drep(pd.read_csv(io.StringIO("a,b\n1,x\n2,y\n3,z\n"), skiprows=1)),
)
t(
    "read_csv usecols",
    lambda: drep(rpd.read_csv(io.StringIO("a,b,c\n1,x,10\n2,y,20\n"), usecols=["a", "c"])),
    lambda: drep(pd.read_csv(io.StringIO("a,b,c\n1,x,10\n2,y,20\n"), usecols=["a", "c"])),
)

# ---------- dt.days_in_month ----------

t("S.dt.days_in_month", lambda: srep(dti_u().dt.days_in_month), lambda: srep(dti_p().dt.days_in_month))

# ---------- drop_duplicates subset ----------

t("D.drop_duplicates subset", lambda: drep(dd_u().drop_duplicates(subset=["a", "b"])), lambda: drep(dd_p().drop_duplicates(subset=["a", "b"])))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
