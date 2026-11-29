"""第九十四轮行为对照探针：D.corr spearman 字符串列（93 轮守卫后 method
分支，风险项）/ D.corr kendall n=1（风险项）/ S.str.split 正则 pat 无效+
expand=True（93 轮回退后 expand，风险项）/ D.nlargest 多列 object 非首列
（93 轮守卫后定位，风险项）/ SGB.transform 返回 tuple 乱序组键（88 轮后
深度）/ S.resample 'W' 跨月+跨年组合（风险项）/ D.unstack MI 行 4 级+MI 列
2 级 level 0（风险项）/ D.bfill axis=1 limit=2 多缺口（84 轮后深度）/
SGB.agg list 字符串名+命名函数混合（93 轮后深度）/ S.str.split 正则 pat
无效+n（93 轮回退后 maxsplit，风险项）/ D.cov min_periods=0 + ddof=0 + n=0
（92 轮三分支后组合，风险项）/ S.resample '2W' 两点跨双周（风险项）/
D.stack 1 级 tuple 列+单层行全 NA（91 轮后深度）/ SGB.sem 混合缺失+全缺失
组（82 轮后组合）/ D.nlargest 单列 NA 混合 keep='all'（风险项）/
S.str.split 正则 pat 无效+空串（93 轮回退后边界，风险项）/ D.unstack MI 行
3 级+MI 列 3 级 level 1（风险项）/ S.resample 'W' 单点全缺失（90 轮后组合）。

用法: .venv/bin/python testing/verify/behavior_probe_round94.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: corr(method='spearman') 字符串列 → ValueError；
corr(method='kendall') n=1 对角 → 1.0（与 pearson 的 nan 不同）；
nlargest 多列 object 非首列 → TypeError 'Column 'a''；
str.split('[') 无效正则 expand=True → [['a','b'], ['c', nan]]。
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

def dcrsp_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "s": ["x", "y", "z"]})


def dcrsp_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "s": ["x", "y", "z"]})


def dcrkn_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None]})


def dcrkn_p():
    return pd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None]})


def sspeve_u():
    return rpd.Series(["a[b", "c"])


def sspeve_p():
    return pd.Series(["a[b", "c"])


def dnnonf_u():
    return rpd.DataFrame({"b": [1.0, 2.0], "a": [None, None]})


def dnnonf_p():
    return pd.DataFrame({"b": [1.0, 2.0], "a": [None, None]})


def gtrtu2_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrtu2_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def srwmy_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2023-12-30", "2024-01-01", "2024-01-07"]
        ),
    )


def srwmy_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2023-12-30", "2024-01-01", "2024-01-07"]
        ),
    )


def duns4so_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("b", "y", "2", "q"), ("a", "x", "1", "p")]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "v"), ("c", "u")]),
    )


def duns4so_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("b", "y", "2", "q"), ("a", "x", "1", "p")]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "v"), ("c", "u")]),
    )


def dbflg2_u():
    return rpd.DataFrame(
        [[None, None, 5.0, None, None], [1.0, None, 3.0, None, 7.0]]
    )


def dbflg2_p():
    return pd.DataFrame(
        [[None, None, 5.0, None, None], [1.0, None, 3.0, None, 7.0]]
    )


def gagmf_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gagmf_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sspevn_u():
    return rpd.Series(["a[b"])


def sspevn_p():
    return pd.Series(["a[b"])


def dcvmpd_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None]})


def dcvmpd_p():
    return pd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None]})


def srw2w_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-02", "2024-01-15"])
    )


def srw2w_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-02", "2024-01-15"])
    )


def dst1an_u():
    return rpd.DataFrame(
        [[None, None], [None, None]],
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst1an_p():
    return pd.DataFrame(
        [[None, None], [None, None]],
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def gsemx_u():
    return rpd.Series([1.0, None, None, None, 10.0])


def gsemx_p():
    return pd.Series([1.0, None, None, None, 10.0])


def dnnka_u():
    return rpd.DataFrame({"a": [2.0, None, 2.0, 1.0]})


def dnnka_p():
    return pd.DataFrame({"a": [2.0, None, 2.0, 1.0]})


def sspeves_u():
    return rpd.Series([""])


def sspeves_p():
    return pd.Series([""])


def duns33_u():
    return rpd.DataFrame(
        [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("b", "y", "2")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "v", "p"), ("c", "u", "q"), ("d", "v", "p")]
        ),
    )


def duns33_p():
    return pd.DataFrame(
        [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("b", "y", "2")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "v", "p"), ("c", "u", "q"), ("d", "v", "p")]
        ),
    )


def srwan_u():
    return rpd.Series([None], index=pd.DatetimeIndex(["2024-01-05"]))


def srwan_p():
    return pd.Series([None], index=pd.DatetimeIndex(["2024-01-05"]))


def _ffs(x):
    return x.sum()


# ---------- D.corr spearman 字符串列 / D.corr kendall n=1 ----------

t("D.corr spearman 字符串列", lambda: dcrsp_u().corr(method="spearman"), lambda: dcrsp_p().corr(method="spearman"))
t("D.corr kendall n=1", lambda: drep_n(dcrkn_u().corr(method="kendall")), lambda: drep_n(dcrkn_p().corr(method="kendall")))

# ---------- S.str.split 无效正则 expand / D.nlargest 非首列 object ----------

t("S.str.split 无效正则 expand", lambda: drep_n(sspeve_u().str.split("[", expand=True)), lambda: drep_n(sspeve_p().str.split("[", expand=True)))
t("D.nlargest 非首列object", lambda: dnnonf_u().nlargest(1, ["b", "a"]), lambda: dnnonf_p().nlargest(1, ["b", "a"]))

# ---------- SGB.transform tuple 乱序 / S.resample 'W' 跨月跨年 ----------

t("SGB.transform tuple 乱序", lambda: srep(gtrtu2_u().groupby([1, 0, 1, 0]).transform(lambda g: (1.0, 2.0))), lambda: srep(gtrtu2_p().groupby([1, 0, 1, 0]).transform(lambda g: (1.0, 2.0))))
t("S.resample W 跨月跨年", lambda: srep_r(srwmy_u().resample("W").mean()), lambda: srep_r(srwmy_p().resample("W").mean()))

# ---------- D.unstack MI 行 4 级 / D.bfill axis=1 limit=2 ----------

t("D.unstack MI行4级 level0", lambda: drep_n(duns4so_u().unstack(level=0)), lambda: drep_n(duns4so_p().unstack(level=0)))
t("D.bfill axis1 limit=2", lambda: drep_n(dbflg2_u().bfill(axis=1, limit=2)), lambda: drep_n(dbflg2_p().bfill(axis=1, limit=2)))

# ---------- SGB.agg 字符串+命名函数 / S.str.split 无效正则+n ----------

t("SGB.agg 字符串+命名函数", lambda: drep_n(gagmf_u().groupby([0, 0, 1, 1]).agg(["sum", _ffs])), lambda: drep_n(gagmf_p().groupby([0, 0, 1, 1]).agg(["sum", _ffs])))
t("S.str.split 无效正则 n", lambda: drep_n(sspevn_u().str.split("[", n=1, expand=True)), lambda: drep_n(sspevn_p().str.split("[", n=1, expand=True)))

# ---------- D.cov mp=0 ddof=0 n=0 / S.resample '2W' 两点跨双周 ----------

t("D.cov mp=0 ddof=0 n=0", lambda: drep_n(dcvmpd_u().cov(min_periods=0, ddof=0)), lambda: drep_n(dcvmpd_p().cov(min_periods=0, ddof=0)))
t("S.resample 2W 两点跨双周", lambda: srep_r(srw2w_u().resample("2W").mean()), lambda: srep_r(srw2w_p().resample("2W").mean()))

# ---------- D.stack 1 级 tuple 全 NA / SGB.sem 混合+全缺失组 ----------

t("D.stack 1级tuple 全NA", lambda: srep(dst1an_u().stack()), lambda: srep(dst1an_p().stack()))
t("SGB.sem 混合+全缺失组", lambda: srep_r(gsemx_u().groupby([0, 0, 1, 1, 2]).sem()), lambda: srep_r(gsemx_p().groupby([0, 0, 1, 1, 2]).sem()))

# ---------- D.nlargest 单列 NA keep=all / S.str.split 无效正则空串 ----------

t("D.nlargest 单列NA keep=all", lambda: drep_n(dnnka_u().nlargest(1, "a", keep="all")), lambda: drep_n(dnnka_p().nlargest(1, "a", keep="all")))
t("S.str.split 无效正则空串", lambda: drep_n(sspeves_u().str.split("[", expand=True)), lambda: drep_n(sspeves_p().str.split("[", expand=True)))

# ---------- D.unstack 3 级+3 级 level1 / S.resample 'W' 单点全缺失 ----------

t("D.unstack 3级+3级 level1", lambda: drep_n(duns33_u().unstack(level=1)), lambda: drep_n(duns33_p().unstack(level=1)))
t("S.resample W 单点全缺失", lambda: srep_r(srwan_u().resample("W").mean()), lambda: srep_r(srwan_p().resample("W").mean()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
