"""第八十七轮行为对照探针：SGB.agg dict 命名聚合（风险项）/ SGB.sem
skipna=False 含缺失组（86 轮顺延）/ S.resample 'W' 多周窗 / SGB.agg list
多 lambda 次序（86 轮修复验证）/ S.str.split expand 全空串 / D.cov 字符串
列排除 / D.stack 1 级 tuple MI 行（风险项）/ SGB.agg 命名函数 __name__
列名 / D.nlargest n>行数（风险项）/ S.resample 'W' origin（风险项）/
D.bfill axis=1+limit / SGB.transform 常量列表返回（风险项）/ D.unstack
2 级 MI cols+MI idx 组合（风险项）/ S.str.split expand n=2 边界 /
D.cov ddof 显式 / D.stack MI 行 3 级+MI 列 2 级（风险项）/ S.resample '2W'
（风险项）/ D.unstack fill_value 2 级 MI cols（风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round87.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: SGB.transform dict → AssertionError（消息不确定、
不可锁）；SGB.agg list 多 lambda 列名 = ['<lambda_0>', '<lambda_1>']；
D.nlargest 多列 object 混合 → TypeError（消息 dtype 名 str，⑨ 全局偏差、
不可锁）。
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

def gad_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gad_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def gsems_u():
    return rpd.Series([None, 1.0, 3.0])


def gsems_p():
    return pd.Series([None, 1.0, 3.0])


def srwm_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-03", "2024-01-08"]),
    )


def srwm_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-03", "2024-01-08"]),
    )


def gagml_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gagml_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sspes2_u():
    return rpd.Series(["", ""], dtype="object")


def sspes2_p():
    return pd.Series(["", ""], dtype="object")


def dcsv_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "s": ["x", "y"]})


def dcsv_p():
    return pd.DataFrame({"a": [1.0, 2.0], "s": ["x", "y"]})


def dst1mi_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("p", "x"), ("q", "y")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst1mi_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("p", "x"), ("q", "y")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def gaffn_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gaffn_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dnlg_u():
    return rpd.DataFrame({"a": [3.0, 1.0, 2.0]})


def dnlg_p():
    return pd.DataFrame({"a": [3.0, 1.0, 2.0]})


def srwo_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-02", "2024-01-03", "2024-01-09"]),
    )


def srwo_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-02", "2024-01-03", "2024-01-09"]),
    )


def dbfa1_u():
    return rpd.DataFrame([[None, 5.0, None], [1.0, None, 4.0]])


def dbfa1_p():
    return pd.DataFrame([[None, 5.0, None], [1.0, None, 4.0]])


def gtrcl_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrcl_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def duns2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def duns2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sspn2_u():
    return rpd.Series(["a b c d"])


def sspn2_p():
    return pd.Series(["a b c d"])


def dcvdd_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 6.0]})


def dcvdd_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 6.0]})


def dst32_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("a", "y", "2")]),
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def dst32_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("a", "y", "2")]),
        columns=pd.MultiIndex.from_tuples([("g", "a"), ("g", "b")]),
    )


def sr2w_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-08", "2024-01-15"]),
    )


def sr2w_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-08", "2024-01-15"]),
    )


def dunsfv2_u():
    return rpd.DataFrame(
        [[1.0, None], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dunsfv2_p():
    return pd.DataFrame(
        [[1.0, None], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def _ffn(x):
    return x.sum()


def _ffn_p(x):
    return x.sum()


# ---------- SGB.agg dict 命名聚合 / SGB.sem skipna=F 含缺失 ----------

t("SGB.agg dict 命名聚合", lambda: srep(gad_u().groupby([0, 0, 1, 1]).agg({"mysum": "sum"})), lambda: srep(gad_p().groupby([0, 0, 1, 1]).agg({"mysum": "sum"})))
t("SGB.sem skipna=F 含缺失", lambda: srep_r(gsems_u().groupby([0, 0, 1]).sem(skipna=False)), lambda: srep_r(gsems_p().groupby([0, 0, 1]).sem(skipna=False)))

# ---------- S.resample 'W' 多周窗 / SGB.agg 多 lambda 次序 ----------

t("S.resample W 多周窗", lambda: srep_r(srwm_u().resample("W").mean()), lambda: srep_r(srwm_p().resample("W").mean()))
t("SGB.agg 多 lambda 次序", lambda: drep_n(gagml_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda y: y.min()])), lambda: drep_n(gagml_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda y: y.min()])))

# ---------- S.str.split expand 全空串 / D.cov 字符串列排除 ----------

t("S.str.split expand 全空串", lambda: drep_n(sspes2_u().str.split(" ", expand=True)), lambda: drep_n(sspes2_p().str.split(" ", expand=True)))
t("D.cov 字符串列排除", lambda: drep_n(dcsv_u().cov()), lambda: drep_n(dcsv_p().cov()))

# ---------- D.stack 1 级 tuple MI 行 / SGB.agg 命名函数列名 ----------

t("D.stack 1级tuple MI 行", lambda: srep(dst1mi_u().stack()), lambda: srep(dst1mi_p().stack()))
t("SGB.agg 命名函数列名", lambda: drep_n(gaffn_u().groupby([0, 0, 1, 1]).agg(["sum", _ffn])), lambda: drep_n(gaffn_p().groupby([0, 0, 1, 1]).agg(["sum", _ffn])))

# ---------- D.nlargest n>行数 / S.resample 'W' origin ----------

t("D.nlargest n>行数", lambda: drep_n(dnlg_u().nlargest(10, "a")), lambda: drep_n(dnlg_p().nlargest(10, "a")))
t("S.resample W origin", lambda: srep_r(srwo_u().resample("W", origin="start").mean()), lambda: srep_r(srwo_p().resample("W", origin="start").mean()))

# ---------- D.bfill axis=1+limit / SGB.transform 常量列表 ----------

t("D.bfill axis=1+limit", lambda: drep_n(dbfa1_u().bfill(axis=1, limit=1)), lambda: drep_n(dbfa1_p().bfill(axis=1, limit=1)))
t("SGB.transform 常量列表", lambda: srep(gtrcl_u().groupby([0, 0, 1, 1]).transform(lambda g: [1.0, 2.0])), lambda: srep(gtrcl_p().groupby([0, 0, 1, 1]).transform(lambda g: [1.0, 2.0])))

# ---------- D.unstack 2 级 MI cols+MI idx / S.str.split expand n=2 ----------

t("D.unstack 2级cols+MI idx", lambda: drep_n(duns2_u().unstack()), lambda: drep_n(duns2_p().unstack()))
t("S.str.split expand n=2", lambda: drep_n(sspn2_u().str.split(" ", expand=True, n=2)), lambda: drep_n(sspn2_p().str.split(" ", expand=True, n=2)))

# ---------- D.cov ddof 显式 / D.stack MI 行 3 级+MI 列 2 级 ----------

t("D.cov ddof 显式", lambda: drep_n(dcvdd_u().cov(ddof=0)), lambda: drep_n(dcvdd_p().cov(ddof=0)))
t("D.stack MI 行3级+列2级", lambda: drep_n(dst32_u().stack()), lambda: drep_n(dst32_p().stack()))

# ---------- S.resample '2W' / D.unstack fill_value 2 级 MI cols ----------

t("S.resample 2W", lambda: srep_r(sr2w_u().resample("2W").mean()), lambda: srep_r(sr2w_p().resample("2W").mean()))
t("D.unstack fill_value 2级cols", lambda: drep_n(dunsfv2_u().unstack(fill_value=-1)), lambda: drep_n(dunsfv2_p().unstack(fill_value=-1)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
