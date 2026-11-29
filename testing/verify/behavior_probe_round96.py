"""第九十六轮行为对照探针：S.str.cat join+sep='-' 组合（76 轮后深度、风险项）/
S.str.cat join+sep=None 组合（76 轮后深度、风险项）/ S.rank na_option='bottom'
全缺失（风险项）/ D.pivot_table aggfunc=list+margins（75 轮后组合、风险项）/
DGB.transform list 函数（风险项）/ D.resample 'W' 跨年组合（95 轮后深度、风险项）/
S.str.zfill 宽度边界（风险项）/ D.melt id_vars+value_vars 组合（风险项）/
SGB.agg 命名函数+lambda 混合 3 函数（92 轮后深度）/ S.str.wrap 宽度边界（风险项）/
D.corr min_periods=2 含缺失（94 轮后深度、风险项）/ S.resample 'W' 周首点+周中点
（风险项）/ D.stack MI 行 2 级+MI 列 2 级 level 显式 0（90 轮后确认、风险项）/
SGB.quantile 单标量（76 轮 list 后标量、风险项）/ S.str.get item 负索引（风险项）/
D.nlargest 单列 NA 混合 keep='first'（95 轮 keep=all 后 first、风险项）/
S.str.ljust 宽度+填充字符（风险项）/ D.unstack MI 行 3 级+MI 列 2 级 level 显式 2
（风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round96.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: rank(na_option='bottom') 全缺失 → 缺失 rank =
(n_valid+1+n)/2（n=3 → 2.0、n=2 → 1.5、1 有效 2 缺失 → 2.5）；
DGB.transform(['sum','mean']) → DF 列 var 外层 func 内层（v1_sum, v1_mean,
v2_sum, v2_mean）；str.cat join sep=None → 无分隔符拼接。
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

def scatj1_u():
    return rpd.Series(["a", "b"]), rpd.Series(["x", "y"])


def scatj1_p():
    return pd.Series(["a", "b"]), pd.Series(["x", "y"])


def srankb_u():
    return rpd.Series([None, None, None])


def srankb_p():
    return pd.Series([None, None, None])


def srankb2_u():
    return rpd.Series([1.0, None, None])


def srankb2_p():
    return pd.Series([1.0, None, None])


def dpivml_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
        }
    )


def dpivml_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
        }
    )


def dgblt_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgblt_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def drswy_u():
    return rpd.DataFrame(
        {"v": [1.0, 2.0, 3.0]},
        index=pd.DatetimeIndex(
            ["2023-12-30", "2024-01-01", "2024-01-07"]
        ),
    )


def drswy_p():
    return pd.DataFrame(
        {"v": [1.0, 2.0, 3.0]},
        index=pd.DatetimeIndex(
            ["2023-12-30", "2024-01-01", "2024-01-07"]
        ),
    )


def sszfl_u():
    return rpd.Series(["-12", "+5", "0", None])


def sszfl_p():
    return pd.Series(["-12", "+5", "0", None])


def dmelt_u():
    return rpd.DataFrame({"id": [1, 2], "a": [3, 4], "b": [5, 6]})


def dmelt_p():
    return pd.DataFrame({"id": [1, 2], "a": [3, 4], "b": [5, 6]})


def gagml_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gagml_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sswrp_u():
    return rpd.Series(["hello world foo", "a b"])


def sswrp_p():
    return pd.Series(["hello world foo", "a b"])


def dcrmp2_u():
    return rpd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0], "b": [None, 2.0, 3.0, None]}
    )


def dcrmp2_p():
    return pd.DataFrame(
        {"a": [1.0, None, 3.0, 4.0], "b": [None, 2.0, 3.0, None]}
    )


def srwfw_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-05"])
    )


def srwfw_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-05"])
    )


def dst220_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst220_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgqsc_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgqsc_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ssgneg_u():
    return rpd.Series(["abc", "de"])


def ssgneg_p():
    return pd.Series(["abc", "de"])


def dnnsfk_u():
    return rpd.DataFrame({"a": [2.0, None, 2.0, 1.0]})


def dnnsfk_p():
    return pd.DataFrame({"a": [2.0, None, 2.0, 1.0]})


def ssljst_u():
    return rpd.Series(["ab", "c"])


def ssljst_p():
    return pd.Series(["ab", "c"])


def duns32_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("b", "y", "2")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def duns32_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("b", "y", "2")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def _ffs(x):
    return x.sum()


def _ffm(x):
    return x.mean()


# ---------- S.str.cat join sep='-' / S.str.cat join sep=None ----------

t("S.str.cat join sep='-'", lambda: srep(scatj1_u()[0].str.cat(scatj1_u()[1], sep="-")), lambda: srep(scatj1_p()[0].str.cat(scatj1_p()[1], sep="-")))
t("S.str.cat join sep=None", lambda: srep(scatj1_u()[0].str.cat(scatj1_u()[1], sep=None)), lambda: srep(scatj1_p()[0].str.cat(scatj1_p()[1], sep=None)))

# ---------- S.rank bottom 全缺失 / D.pivot_table aggfunc=list margins ----------

t("S.rank bottom 全缺失", lambda: srep_r(srankb_u().rank(na_option="bottom")), lambda: srep_r(srankb_p().rank(na_option="bottom")))
t("D.pivot_table aggfunc=list margins", lambda: drep_n(dpivml_u().pivot_table(values=["v1", "v2"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)), lambda: drep_n(dpivml_p().pivot_table(values=["v1", "v2"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)))

# ---------- DGB.transform list / D.resample 'W' 跨年 ----------

t("DGB.transform list", lambda: drep_n(dgblt_u().groupby("g").transform(["sum", "mean"])), lambda: drep_n(dgblt_p().groupby("g").transform(["sum", "mean"])))
t("D.resample W 跨年", lambda: drep_n(drswy_u().resample("W").mean()), lambda: drep_n(drswy_p().resample("W").mean()))

# ---------- S.str.zfill 边界 / D.melt id+value 组合 ----------

t("S.str.zfill 宽度边界", lambda: srep(sszfl_u().str.zfill(4)), lambda: srep(sszfl_p().str.zfill(4)))
t("D.melt id+value 组合", lambda: drep_n(dmelt_u().melt(id_vars=["id"], value_vars=["a", "b"])), lambda: drep_n(dmelt_p().melt(id_vars=["id"], value_vars=["a", "b"])))

# ---------- SGB.agg 命名+lambda 3 函数 / S.str.wrap 边界 ----------

t("SGB.agg 命名+lambda 3函数", lambda: drep_n(gagml_u().groupby([0, 0, 1, 1]).agg([_ffs, lambda x: x.max(), _ffm])), lambda: drep_n(gagml_p().groupby([0, 0, 1, 1]).agg([_ffs, lambda x: x.max(), _ffm])))
t("S.str.wrap 宽度边界", lambda: srep(sswrp_u().str.wrap(5)), lambda: srep(sswrp_p().str.wrap(5)))

# ---------- D.corr mp=2 含缺失 / S.resample 'W' 周首+周中 ----------

t("D.corr mp=2 含缺失", lambda: drep_n(dcrmp2_u().corr(min_periods=2)), lambda: drep_n(dcrmp2_p().corr(min_periods=2)))
t("S.resample W 周首+周中", lambda: srep_r(srwfw_u().resample("W").mean()), lambda: srep_r(srwfw_p().resample("W").mean()))

# ---------- D.stack MI 行 2 级 level 0 / SGB.quantile 单标量 ----------

t("D.stack MI行2级 level=0", lambda: drep_n(dst220_u().stack(level=0)), lambda: drep_n(dst220_p().stack(level=0)))
t("SGB.quantile 单标量", lambda: srep_r(sgqsc_u().groupby([0, 0, 1, 1]).quantile(0.5)), lambda: srep_r(sgqsc_p().groupby([0, 0, 1, 1]).quantile(0.5)))

# ---------- S.str.get 负索引 / D.nlargest 单列 NA keep=first ----------

t("S.str.get 负索引", lambda: srep(ssgneg_u().str.get(-1)), lambda: srep(ssgneg_p().str.get(-1)))
t("D.nlargest 单列NA keep=first", lambda: drep_n(dnnsfk_u().nlargest(1, "a", keep="first")), lambda: drep_n(dnnsfk_p().nlargest(1, "a", keep="first")))

# ---------- S.str.ljust 填充 / D.unstack MI 行 3 级 level 2 ----------

t("S.str.ljust 填充字符", lambda: srep(ssljst_u().str.ljust(5, "-")), lambda: srep(ssljst_p().str.ljust(5, "-")))
t("D.unstack 3级+2级 level=2", lambda: drep_n(duns32_u().unstack(level=2)), lambda: drep_n(duns32_p().unstack(level=2)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
