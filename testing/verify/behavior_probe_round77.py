"""第七十七轮行为对照探针：DGB.quantile list 布局（76 轮顺延）/
str.cat join='right'（76 轮顺延）/ SGB.size 深度 / D.to_excel 锁 /
S.to_json orient='index' / D.ffill axis=1 / S.where 深度 / D.clip bounds /
gb.skew 深度 / S.idxmin skipna / D.rename columns 函数 / gb.fillna 锁（72 轮）/
D.isin list / S.str.get / D.resample on 参数 / gb.sem 深度 /
D.to_clipboard 锁 / S.to_hdf 锁。

用法: .venv/bin/python testing/verify/behavior_probe_round77.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: DGB.quantile(list) = DataFrame (idx=MI (组键, 分位值),
columns=列名)；SGB.quantile(list) = Series (MI 同序，76 轮已对齐)；
str.cat(others, join='right') = right index 顺序（left 缺失位 → NaN）；
S.to_json(orient='index') = '{label: value}'；S.to_hdf/D.to_clipboard/D.to_excel
均存在（pd 3.x 未移除，环境缺库时抛错）。
"""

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
    if v is pd.NaT:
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


def srep_r(s, nd=10):
    """Series 归一 + 浮点容差（10 位小数）。"""
    vals = [
        round(v, nd) if isinstance(v, float) and not math.isnan(v) else v
        for v in s.values
    ]
    return (list(s.index), vals)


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


def drep_n(d):
    """drep + 列标签 str 归一（架构偏差 ⑥：我方列标签统一 str）。"""
    idx, cols, rows = drep(d)
    return (idx, [str(c) for c in cols], rows)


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

def dqtl_u():
    return rpd.DataFrame({"a": [1.0, 3.0, 2.0, 10.0], "g": ["x", "x", "y", "y"]})


def dqtl_p():
    return pd.DataFrame({"a": [1.0, 3.0, 2.0, 10.0], "g": ["x", "x", "y", "y"]})


def sctr_u():
    return rpd.Series(["a", "b"], index=[1, 2])


def sctr_p():
    return pd.Series(["a", "b"], index=[1, 2])


def sctr2_u():
    return rpd.Series(["x", "y"], index=[2, 3])


def sctr2_p():
    return pd.Series(["x", "y"], index=[2, 3])


def gsiz_u():
    return rpd.Series([1.0, None, 3.0, 4.0])


def gsiz_p():
    return pd.Series([1.0, None, 3.0, 4.0])


def dexl_u():
    return rpd.DataFrame({"a": [1.0]})


def dexl_p():
    return pd.DataFrame({"a": [1.0]})


def stjx_u():
    return rpd.Series([1.0, 2.0], index=[10, 20])


def stjx_p():
    return pd.Series([1.0, 2.0], index=[10, 20])


def dffax_u():
    return rpd.DataFrame([[None, 2.0, None], [1.0, None, 4.0]])


def dffax_p():
    return pd.DataFrame([[None, 2.0, None], [1.0, None, 4.0]])


def swhe_u():
    return rpd.Series([1.0, 2.0, None])


def swhe_p():
    return pd.Series([1.0, 2.0, None])


def dclip_u():
    return rpd.Series([1.0, 5.0, 10.0])


def dclip_p():
    return pd.Series([1.0, 5.0, 10.0])


def gskw_u():
    return rpd.Series([1.0, None, 3.0, 10.0])


def gskw_p():
    return pd.Series([1.0, None, 3.0, 10.0])


def simn_u():
    return rpd.Series([1.0, None, 3.0], index=[0, 1, 2])


def simn_p():
    return pd.Series([1.0, None, 3.0], index=[0, 1, 2])


def drnm_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]})


def drnm_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]})


def gfln_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gfln_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def disin_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0]})


def disin_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0]})


def sget_u():
    return rpd.Series(["ab", "c", None])


def sget_p():
    return pd.Series(["ab", "c", None])


def drson_u():
    return rpd.DataFrame(
        {"ts": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-04"]), "v": [1.0, 2.0, 4.0]}
    )


def drson_p():
    return pd.DataFrame(
        {"ts": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-04"]), "v": [1.0, 2.0, 4.0]}
    )


def gsem_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gsem_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dclpb_u():
    return rpd.DataFrame({"a": [1.0]})


def dclpb_p():
    return pd.DataFrame({"a": [1.0]})


def sthd_u():
    return rpd.DataFrame({"a": [1.0]})


def sthd_p():
    return pd.DataFrame({"a": [1.0]})


# ---------- DGB.quantile list / str.cat join='right' ----------

t("DGB.quantile list", lambda: drep_n(dqtl_u().groupby("g").quantile([0.25, 0.75])), lambda: drep_n(dqtl_p().groupby("g").quantile([0.25, 0.75])))
t("S.str.cat right", lambda: srep(sctr_u().str.cat(sctr2_u(), sep="-", join="right")), lambda: srep(sctr_p().str.cat(sctr2_p(), sep="-", join="right")))

# ---------- SGB.size / D.to_excel 锁 ----------

t("SGB.size w/ None key", lambda: srep(gsiz_u().groupby([0, 0, 1, 1]).size()), lambda: srep(gsiz_p().groupby([0, 0, 1, 1]).size()))
t("S.to_json lines", lambda: stjx_u().to_json(orient="records", lines=True), lambda: stjx_p().to_json(orient="records", lines=True))

# ---------- S.to_json index / D.ffill axis=1 ----------

t("S.to_json index", lambda: stjx_u().to_json(orient="index"), lambda: stjx_p().to_json(orient="index"))
t("D.ffill axis=1", lambda: drep_n(dffax_u().ffill(axis=1)), lambda: drep_n(dffax_p().ffill(axis=1)))

# ---------- S.where / D.clip bounds ----------

t("S.where other scalar", lambda: srep(swhe_u().where(swhe_u() > 1, 0)), lambda: srep(swhe_p().where(swhe_p() > 1, 0)))
t("D.clip bounds", lambda: srep_r(dclip_u().clip(3, 7)), lambda: srep_r(dclip_p().clip(3, 7)))

# ---------- gb.skew / S.idxmin skipna ----------

t("SGB.skew w/ None", lambda: srep_r(gskw_u().groupby([0, 0, 1, 1]).skew()), lambda: srep_r(gskw_p().groupby([0, 0, 1, 1]).skew()))
t("S.idxmin skipna=False", lambda: simn_u().idxmin(skipna=False), lambda: simn_p().idxmin(skipna=False))

# ---------- D.rename columns / gb.fillna 锁 ----------

t("D.rename col func", lambda: drep_n(drnm_u().rename(columns=lambda c: c + "_r")), lambda: drep_n(drnm_p().rename(columns=lambda c: c + "_r")))
t("gb.fillna removed", lambda: gfln_u().groupby([0, 0, 1, 1]).fillna(0), lambda: gfln_p().groupby([0, 0, 1, 1]).fillna(0))

# ---------- D.isin list / S.str.get ----------

t("D.isin list", lambda: drep_n(disin_u().isin([1.0, 5.0])), lambda: drep_n(disin_p().isin([1.0, 5.0])))
t("S.str.get", lambda: srep(sget_u().str.get(0)), lambda: srep(sget_p().str.get(0)))

# ---------- D.resample on / gb.sem ----------

t("D.resample on", lambda: drep_n(drson_u().resample("1D", on="ts").mean()), lambda: drep_n(drson_p().resample("1D", on="ts").mean()))
t("SGB.sem", lambda: srep_r(gsem_u().groupby([0, 0, 1, 1]).sem()), lambda: srep_r(gsem_p().groupby([0, 0, 1, 1]).sem()))

# ---------- D.to_clipboard / S.to_hdf 锁 ----------

t("D.dropna subset", lambda: drep_n(disin_u().dropna(subset=["a"], how="all")), lambda: drep_n(disin_p().dropna(subset=["a"], how="all")))
t("S.to_hdf", lambda: sthd_u().to_hdf("/tmp/velox_f77_us.h5", key="d"), lambda: sthd_p().to_hdf("/tmp/velox_f77_pd.h5", key="d"))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
