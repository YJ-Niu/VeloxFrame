"""第九十轮行为对照探针：S.str.split 正则+空白组合（89 轮修复验证）/
S.str.split 正则 pat+expand 混合 / D.cov 单列全 None（85 轮修复验证）/
D.nlargest 多列 keep='all' / SGB.transform 返回 list len==组大小+乱序（88
轮组合）/ D.stack MI 行 3 级+1 级 tuple 列乱序 NA（风险项）/ S.resample
'W' 全缺失值 / D.unstack level 显式 1+MI 列 / D.bfill axis=1 limit_area
inside 头部缺口（84 轮修复验证）/ SGB.agg list 3 lambda 全 callable（风险
项）/ S.str.split 正则 pat 空串结果（风险项）/ D.cov 3 列字符串+数值混合
顺序（风险项）/ S.resample 'W' 跨年边界（风险项）/ D.stack MI 行乱序+MI
列乱序+NA 组合（风险项）/ SGB.sem ddof 显式 0+含缺失（风险项）/
D.nlargest 多列混合缺失 keep='last'（风险项）/ S.str.split 正则锚点
pat（风险项）/ D.unstack MI 行+MI 列乱序+level 0（风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round90.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: str.split(r'\\d+') 正则+空白 = re.split 行为
（'a 1 b' → ['a ', ' b']）；nlargest 多列 keep='all' = tie 全保留 [0,1]；
resample('W') 全缺失 = 1 桶 NaN（label 正常）；cov 单列全 None = 1x1 NaN。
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

def ssprw_u():
    return rpd.Series(["a 1 b", "c"])


def ssprw_p():
    return pd.Series(["a 1 b", "c"])


def ssprex_u():
    return rpd.Series(["a1b", None], dtype="object")


def ssprex_p():
    return pd.Series(["a1b", None], dtype="object")


def dcvna_u():
    return rpd.DataFrame({"a": [None, None]})


def dcvna_p():
    return pd.DataFrame({"a": [None, None]})


def dnka_u():
    return rpd.DataFrame({"a": [2.0, 2.0, 1.0], "b": [1.0, 1.0, 1.0]})


def dnka_p():
    return pd.DataFrame({"a": [2.0, 2.0, 1.0], "b": [1.0, 1.0, 1.0]})


def gtrlso_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrlso_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dst3so_u():
    return rpd.DataFrame(
        [[1.0, None], [None, 2.0]],
        index=pd.MultiIndex.from_tuples([("b", "y", "2"), ("a", "x", "1")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst3so_p():
    return pd.DataFrame(
        [[1.0, None], [None, 2.0]],
        index=pd.MultiIndex.from_tuples([("b", "y", "2"), ("a", "x", "1")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def srwna_u():
    return rpd.Series(
        [None, None], index=pd.DatetimeIndex(["2024-01-01", "2024-01-02"])
    )


def srwna_p():
    return pd.Series(
        [None, None], index=pd.DatetimeIndex(["2024-01-01", "2024-01-02"])
    )


def duns12_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def duns12_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("a", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dbfhed_u():
    return rpd.DataFrame([[None, 5.0], [None, 1.0]])


def dbfhed_p():
    return pd.DataFrame([[None, 5.0], [None, 1.0]])


def gag3l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gag3l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ssprer_u():
    return rpd.Series(["123"])


def ssprer_p():
    return pd.Series(["123"])


def dcv3_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "s": ["x", "y"], "b": [2.0, 3.0]})


def dcv3_p():
    return pd.DataFrame({"a": [1.0, 2.0], "s": ["x", "y"], "b": [2.0, 3.0]})


def srwyr_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2023-12-30", "2024-01-01"])
    )


def srwyr_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2023-12-30", "2024-01-01"])
    )


def dstna_u():
    return rpd.DataFrame(
        [[1.0, None], [None, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("g", "b"), ("g", "a")]),
    )


def dstna_p():
    return pd.DataFrame(
        [[1.0, None], [None, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("g", "b"), ("g", "a")]),
    )


def gsemd0_u():
    return rpd.Series([None, 1.0, 3.0])


def gsemd0_p():
    return pd.Series([None, 1.0, 3.0])


def dnml_u():
    return rpd.DataFrame({"a": [3.0, None, 3.0], "b": [1.0, 2.0, 1.0]})


def dnml_p():
    return pd.DataFrame({"a": [3.0, None, 3.0], "b": [1.0, 2.0, 1.0]})


def sspran_u():
    return rpd.Series(["a1b"])


def sspran_p():
    return pd.Series(["a1b"])


def duns0so_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("c", "v"), ("c", "u")]),
    )


def duns0so_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("c", "v"), ("c", "u")]),
    )


# ---------- S.str.split 正则+空白 / S.str.split 正则 expand 混合 ----------

t("S.str.split 正则+空白", lambda: drep_n(ssprw_u().str.split(r"\d+", expand=True)), lambda: drep_n(ssprw_p().str.split(r"\d+", expand=True)))
t("S.str.split 正则 expand 混合", lambda: drep_n(ssprex_u().str.split(r"\d", expand=True)), lambda: drep_n(ssprex_p().str.split(r"\d", expand=True)))

# ---------- D.cov 单列全 None / D.nlargest 多列 keep=all ----------

t("D.cov 单列全 None", lambda: drep_n(dcvna_u().cov()), lambda: drep_n(dcvna_p().cov()))
t("D.nlargest 多列 keep=all", lambda: drep_n(dnka_u().nlargest(2, ["a", "b"], keep="all")), lambda: drep_n(dnka_p().nlargest(2, ["a", "b"], keep="all")))

# ---------- SGB.transform list+乱序 / D.stack MI 行 3 级乱序 NA ----------

t("SGB.transform list+乱序", lambda: srep(gtrlso_u().groupby([1, 0, 1, 0]).transform(lambda g: g.tolist())), lambda: srep(gtrlso_p().groupby([1, 0, 1, 0]).transform(lambda g: g.tolist())))
t("D.stack MI行3级乱序 NA", lambda: srep(dst3so_u().stack()), lambda: srep(dst3so_p().stack()))

# ---------- S.resample 'W' 全缺失 / D.unstack level 1+MI 列 ----------

t("S.resample W 全缺失", lambda: srep_r(srwna_u().resample("W").mean()), lambda: srep_r(srwna_p().resample("W").mean()))
t("D.unstack level1+MI列", lambda: drep_n(duns12_u().unstack(level=1)), lambda: drep_n(duns12_p().unstack(level=1)))

# ---------- D.bfill axis=1 inside 头部 / SGB.agg 3 lambda ----------

t("D.bfill axis1 inside 头部", lambda: drep_n(dbfhed_u().bfill(axis=1, limit=1, limit_area="inside")), lambda: drep_n(dbfhed_p().bfill(axis=1, limit=1, limit_area="inside")))
t("SGB.agg 3 lambda", lambda: drep_n(gag3l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda y: y.min(), lambda z: z.max()])), lambda: drep_n(gag3l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda y: y.min(), lambda z: z.max()])))

# ---------- S.str.split 正则空串结果 / D.cov 3 列混合顺序 ----------

t("S.str.split 正则空串结果", lambda: drep_n(ssprer_u().str.split(r"\d", expand=True)), lambda: drep_n(ssprer_p().str.split(r"\d", expand=True)))
t("D.cov 3列混合顺序", lambda: dcv3_u().cov(), lambda: dcv3_p().cov())

# ---------- S.resample 'W' 跨年 / D.stack MI 乱序+NA 组合 ----------

t("S.resample W 跨年", lambda: srep_r(srwyr_u().resample("W").mean()), lambda: srep_r(srwyr_p().resample("W").mean()))
t("D.stack MI乱序+NA 组合", lambda: drep_n(dstna_u().stack()), lambda: drep_n(dstna_p().stack()))

# ---------- SGB.sem ddof=0 含缺失 / D.nlargest 混合缺失 keep=last ----------

t("SGB.sem ddof=0 含缺失", lambda: srep_r(gsemd0_u().groupby([0, 0, 0]).sem(ddof=0)), lambda: srep_r(gsemd0_p().groupby([0, 0, 0]).sem(ddof=0)))
t("D.nlargest 混合缺失 keep=last", lambda: drep_n(dnml_u().nlargest(1, ["a", "b"], keep="last")), lambda: drep_n(dnml_p().nlargest(1, ["a", "b"], keep="last")))

# ---------- S.str.split 正则锚点 / D.unstack 乱序+level 0 ----------

t("S.str.split 正则锚点", lambda: drep_n(sspran_u().str.split(r"^\d", expand=True)), lambda: drep_n(sspran_p().str.split(r"^\d", expand=True)))
t("D.unstack 乱序+level0", lambda: drep_n(duns0so_u().unstack(level=0)), lambda: drep_n(duns0so_p().unstack(level=0)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
