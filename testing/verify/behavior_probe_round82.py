"""第八十二轮行为对照探针：SGB.agg skipna 其他聚合名（81 轮顺延）/
D.stack MI l2 排序粒度（81 轮顺延）/ gb.transform list 深度 /
D.to_csv lineterminator+index / S.resample asfreq+loffset /
D.ffill limit_area / gb.ohlc open 缺失 / D.stack 多 l1 未排序 /
S.str.split expand / D.cov 三列 min_periods / SGB.transform 标量广播 /
D.nlargest 多列 keep='all' / SGB.std ddof+skipna 组合 /
D.melt ignore_index=True / S.rolling '1D' closed / D.bfill limit_area /
S.resample '3D' / S.bfill limit_area。

用法: .venv/bin/python testing/verify/behavior_probe_round82.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: SGB.agg('sum', skipna=False) 合法（skipna 参数被
sum 忽略、无缺失时正常）；D.to_csv(lineterminator='|', index=True) =
',a|0,1.0|1,2.0|'；S.rolling('1D', closed='both') = 双闭时间窗；
ffill(limit_area='inside') 仅填充内部缺口（边界缺失不填充）。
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

def gsk2_u():
    return rpd.Series([1.0, None, 3.0])


def gsk2_p():
    return pd.Series([1.0, None, 3.0])


def dstl2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("g", "b"), ("g", "a")]),
    )


def dstl2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("g", "b"), ("g", "a")]),
    )


def gtr2_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtr2_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dtlt_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def dtlt_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def srasl_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-02"])
    )


def srasl_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-02"])
    )


def dfla_u():
    return rpd.DataFrame({"a": [None, 1.0, 2.0]})


def dfla_p():
    return pd.DataFrame({"a": [None, 1.0, 2.0]})


def gohl5_u():
    return rpd.Series([None, 2.0, 3.0, 10.0])


def gohl5_p():
    return pd.Series([None, 2.0, 3.0, 10.0])


def dst3l_u():
    return rpd.DataFrame(
        [[1.0, 2.0, 3.0]],
        columns=pd.MultiIndex.from_tuples([("c", "x"), ("a", "x"), ("b", "x")]),
    )


def dst3l_p():
    return pd.DataFrame(
        [[1.0, 2.0, 3.0]],
        columns=pd.MultiIndex.from_tuples([("c", "x"), ("a", "x"), ("b", "x")]),
    )


def sspu_u():
    return rpd.Series(["a b", "c d"])


def sspu_p():
    return pd.Series(["a b", "c d"])


def dcv3_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0], "b": [3.0, 2.0, None], "c": [None, 5.0, 6.0]}
    )


def dcv3_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0], "b": [3.0, 2.0, None], "c": [None, 5.0, 6.0]}
    )


def gtrs_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrs_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dnla_u():
    return rpd.DataFrame({"a": [3.0, 3.0, 2.0], "b": [1.0, 1.0, 5.0]})


def dnla_p():
    return pd.DataFrame({"a": [3.0, 3.0, 2.0], "b": [1.0, 1.0, 5.0]})


def gstdc_u():
    return rpd.Series([1.0, None, 3.0, 10.0])


def gstdc_p():
    return pd.Series([1.0, None, 3.0, 10.0])


def dmit_u():
    return rpd.DataFrame({"id": ["a", "b"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def dmit_p():
    return pd.DataFrame({"id": ["a", "b"], "x": [1.0, 2.0], "y": [3.0, 4.0]})


def srcl_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-01 00:00:00", "2024-01-01 01:00:00", "2024-01-01 02:00:00"]
        ),
    )


def srcl_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-01 00:00:00", "2024-01-01 01:00:00", "2024-01-01 02:00:00"]
        ),
    )


def dbfla_u():
    return rpd.DataFrame({"a": [1.0, None, None]})


def dbfla_p():
    return pd.DataFrame({"a": [1.0, None, None]})


def sr3d_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
        ),
    )


def sr3d_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]
        ),
    )


def sbfla_u():
    return rpd.Series([1.0, None, None])


def sbfla_p():
    return pd.Series([1.0, None, None])


# ---------- SGB.agg skipna 其他聚合名 / D.stack MI l2 排序 ----------

t("SGB.agg sum skipna=F", lambda: srep(gsk2_u().groupby([0, 0, 1]).agg("sum", skipna=False)), lambda: srep(gsk2_p().groupby([0, 0, 1]).agg("sum", skipna=False)))
t("D.stack MI l2 unsorted", lambda: drep_n(dstl2_u().stack()), lambda: drep_n(dstl2_p().stack()))

# ---------- gb.transform list 深度 / D.to_csv lineterm+index ----------

t("SGB.transform list str keys", lambda: drep_n(gtr2_u().groupby(["x", "x", "y", "y"]).transform(["sum", "mean", "count"])), lambda: drep_n(gtr2_p().groupby(["x", "x", "y", "y"]).transform(["sum", "mean", "count"])))
t("D.to_csv lineterm idx", lambda: dtlt_u().to_csv(lineterminator="|", index=True), lambda: dtlt_p().to_csv(lineterminator="|", index=True))

# ---------- S.resample asfreq+loffset / D.ffill limit_area ----------

t("S.resample asfreq loffset", lambda: srep(srasl_u().resample("1D", loffset="12h").asfreq()), lambda: srep(srasl_p().resample("1D", loffset="12h").asfreq()))
t("D.ffill limit_area", lambda: drep_n(dfla_u().ffill(limit_area="inside")), lambda: drep_n(dfla_p().ffill(limit_area="inside")))

# ---------- gb.ohlc open 缺失 / D.stack 多 l1 未排序 ----------

t("gb.ohlc open missing", lambda: drep_n(gohl5_u().groupby([0, 0, 1, 1]).ohlc()), lambda: drep_n(gohl5_p().groupby([0, 0, 1, 1]).ohlc()))
t("D.stack 3-l1 unsorted", lambda: drep_n(dst3l_u().stack()), lambda: drep_n(dst3l_p().stack()))

# ---------- S.str.split expand / D.cov 三列 min_periods ----------

t("S.str.split expand", lambda: drep_n(sspu_u().str.split(" ", expand=True)), lambda: drep_n(sspu_p().str.split(" ", expand=True)))
t("D.cov 3col min_periods", lambda: drep_n(dcv3_u().cov(min_periods=2)), lambda: drep_n(dcv3_p().cov(min_periods=2)))

# ---------- SGB.transform 标量广播 / D.nlargest 多列 keep=all ----------

t("SGB.transform scalar", lambda: srep(gtrs_u().groupby([0, 0, 1, 1]).transform(lambda g: g.max())), lambda: srep(gtrs_p().groupby([0, 0, 1, 1]).transform(lambda g: g.max())))
t("D.nlargest multi keep=all", lambda: drep_n(dnla_u().nlargest(2, ["a", "b"], keep="all")), lambda: drep_n(dnla_p().nlargest(2, ["a", "b"], keep="all")))

# ---------- SGB.std ddof+skipna / D.melt ignore_index=True ----------

t("SGB.std ddof0 skipnaT", lambda: srep_r(gstdc_u().groupby([0, 0, 1, 1]).std(ddof=0, skipna=True)), lambda: srep_r(gstdc_p().groupby([0, 0, 1, 1]).std(ddof=0, skipna=True)))
t("D.melt ignore_index=T", lambda: drep_n(dmit_u().melt(id_vars="id", ignore_index=True)), lambda: drep_n(dmit_p().melt(id_vars="id", ignore_index=True)))

# ---------- S.rolling '1D' closed / D.bfill limit_area ----------

t("S.rolling 1D closed both", lambda: srep(srcl_u().rolling("1D", closed="both").sum()), lambda: srep(srcl_p().rolling("1D", closed="both").sum()))
t("D.bfill limit_area", lambda: drep_n(dbfla_u().bfill(limit_area="inside")), lambda: drep_n(dbfla_p().bfill(limit_area="inside")))

# ---------- S.resample '3D' / S.bfill limit_area ----------

t("S.resample 3D", lambda: srep_r(sr3d_u().resample("3D").mean()), lambda: srep_r(sr3d_p().resample("3D").mean()))
t("S.bfill limit_area", lambda: srep(sbfla_u().bfill(limit_area="inside")), lambda: srep(sbfla_p().bfill(limit_area="inside")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
