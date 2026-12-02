"""第九十二轮行为对照探针：S.str.split 正则分组 pat（风险项）/ D.cov
min_periods=0 显式深度 / D.nlargest 多列 NA keep='first'（风险项）/
SGB.transform 返回 list 全组同大小+乱序（88/91 轮组合）/ D.stack 1 级
tuple 列+单层行乱序（风险项）/ S.resample 'W' 月末点（风险项）/
D.unstack MI 行 2 级+MI 列 level 0 乱序（风险项）/ D.bfill axis=1 limit=0
（81 轮 limit>0 校验后 axis=1）/ SGB.agg list 命名函数+lambda 混合 4 函数
（风险项）/ S.str.split 正则反向引用 pat（风险项）/ D.cov 2 列全
None（风险项）/ S.resample 'W' 月中点（风险项）/ D.stack MI 行 3 级+MI 列
2 级乱序 NA 组合（风险项）/ SGB.sem skipna=False 全缺失组（风险项）/
D.nlargest 单列 NA 全缺失 keep='last'（风险项）/ S.str.split 正则零宽
pat（风险项）/ D.unstack MI 行 3 级+MI 列 2 级 level 1（风险项）/
S.resample 'W' 周日点（风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round92.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: str.split(r'(\\d)') 正则分组 = re.split 原生（组保
留）；bfill(axis=1, limit=0) → ValueError "Limit must be greater than
0"；sem(skipna=False) 全缺失组 → nan；resample('W') 周日点 = 1 桶 01-07。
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

def sspg_u():
    return rpd.Series(["a1b2c"])


def sspg_p():
    return pd.Series(["a1b2c"])


def dcvmp0_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None], "c": [1.0, 2.0, 3.0]})


def dcvmp0_p():
    return pd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None], "c": [1.0, 2.0, 3.0]})


def dnnpf_u():
    return rpd.DataFrame({"a": [2.0, None, 2.0, 1.0], "b": [1.0, 1.0, 2.0, 1.0]})


def dnnpf_p():
    return pd.DataFrame({"a": [2.0, None, 2.0, 1.0], "b": [1.0, 1.0, 2.0, 1.0]})


def gtrsame_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrsame_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dst1sr_u():
    return rpd.DataFrame(
        [[3.0, 4.0], [1.0, 2.0]],
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst1sr_p():
    return pd.DataFrame(
        [[3.0, 4.0], [1.0, 2.0]],
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def srwend_u():
    return rpd.Series([1.0], index=pd.DatetimeIndex(["2024-01-31"]))


def srwend_p():
    return pd.Series([1.0], index=pd.DatetimeIndex(["2024-01-31"]))


def duns0so2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("c", "v"), ("c", "u")]),
    )


def duns0so2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("c", "v"), ("c", "u")]),
    )


def dbfl0_u():
    return rpd.DataFrame([[None, 5.0], [1.0, None]])


def dbfl0_p():
    return pd.DataFrame([[None, 5.0], [1.0, None]])


def gaffn4_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gaffn4_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sspbref_u():
    return rpd.Series(["abab"])


def sspbref_p():
    return pd.Series(["abab"])


def dcv2na_u():
    return rpd.DataFrame({"a": [None, None], "b": [None, None]})


def dcv2na_p():
    return pd.DataFrame({"a": [None, None], "b": [None, None]})


def srwmid2_u():
    return rpd.Series([1.0], index=pd.DatetimeIndex(["2024-01-15"]))


def srwmid2_p():
    return pd.Series([1.0], index=pd.DatetimeIndex(["2024-01-15"]))


def dst32so_u():
    return rpd.DataFrame(
        [[1.0, None], [None, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y", "2"), ("a", "x", "1")]),
        columns=pd.MultiIndex.from_tuples([("g", "b"), ("g", "a")]),
    )


def dst32so_p():
    return pd.DataFrame(
        [[1.0, None], [None, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y", "2"), ("a", "x", "1")]),
        columns=pd.MultiIndex.from_tuples([("g", "b"), ("g", "a")]),
    )


def gsemsf_u():
    return rpd.Series([None, None, 1.0])


def gsemsf_p():
    return pd.Series([None, None, 1.0])


def dnallna_u():
    return rpd.DataFrame({"a": [None, None]})


def dnallna_p():
    return pd.DataFrame({"a": [None, None]})


def sspzw_u():
    return rpd.Series(["a1b"])


def sspzw_p():
    return pd.Series(["a1b"])


def duns31_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("a", "y", "2"), ("b", "x", "1")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def duns31_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("a", "y", "2"), ("b", "x", "1")]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def srwsun_u():
    return rpd.Series([1.0], index=pd.DatetimeIndex(["2024-01-07"]))


def srwsun_p():
    return pd.Series([1.0], index=pd.DatetimeIndex(["2024-01-07"]))


def _ffs(x):
    return x.sum()


def _ffc(x):
    return x.count()


# ---------- S.str.split 正则分组 / D.cov min_periods=0 深度 ----------

t("S.str.split 正则分组", lambda: drep_n(sspg_u().str.split(r"(\d)", expand=True)), lambda: drep_n(sspg_p().str.split(r"(\d)", expand=True)))
t("D.cov min_periods=0 深度", lambda: drep_n(dcvmp0_u().cov(min_periods=0)), lambda: drep_n(dcvmp0_p().cov(min_periods=0)))

# ---------- D.nlargest 多列 NA keep=first / SGB.transform list 同大小乱序 ----------

t("D.nlargest 多列NA keep=first", lambda: drep_n(dnnpf_u().nlargest(2, ["a", "b"], keep="first")), lambda: drep_n(dnnpf_p().nlargest(2, ["a", "b"], keep="first")))
t("SGB.transform list同大小乱序", lambda: srep(gtrsame_u().groupby([1, 0, 1, 0]).transform(lambda g: [1.0, 2.0])), lambda: srep(gtrsame_p().groupby([1, 0, 1, 0]).transform(lambda g: [1.0, 2.0])))

# ---------- D.stack 1 级 tuple 单层行乱序 / S.resample 'W' 月末点 ----------

t("D.stack 1级tuple 行乱序", lambda: srep(dst1sr_u().stack()), lambda: srep(dst1sr_p().stack()))
t("S.resample W 月末点", lambda: srep_r(srwend_u().resample("W").mean()), lambda: srep_r(srwend_p().resample("W").mean()))

# ---------- D.unstack 2 级 level0 乱序 / D.bfill axis=1 limit=0 ----------

t("D.unstack 2级 level0 乱序", lambda: drep_n(duns0so2_u().unstack(level=0)), lambda: drep_n(duns0so2_p().unstack(level=0)))
t("D.bfill axis1 limit=0", lambda: dbfl0_u().bfill(axis=1, limit=0), lambda: dbfl0_p().bfill(axis=1, limit=0))

# ---------- SGB.agg 4 函数混合 / S.str.split 正则反向引用 ----------

t("SGB.agg 4函数混合", lambda: drep_n(gaffn4_u().groupby([0, 0, 1, 1]).agg([_ffs, lambda x: x.min(), _ffc, lambda y: y.max()])), lambda: drep_n(gaffn4_p().groupby([0, 0, 1, 1]).agg([_ffs, lambda x: x.min(), _ffc, lambda y: y.max()])))
t("S.str.split 正则反向引用", lambda: drep_n(sspbref_u().str.split(r"(ab)\1", expand=True)), lambda: drep_n(sspbref_p().str.split(r"(ab)\1", expand=True)))

# ---------- D.cov 2 列全 None / S.resample 'W' 月中点 ----------

t("D.cov 2列全None", lambda: drep_n(dcv2na_u().cov()), lambda: drep_n(dcv2na_p().cov()))
t("S.resample W 月中点", lambda: srep_r(srwmid2_u().resample("W").mean()), lambda: srep_r(srwmid2_p().resample("W").mean()))

# ---------- D.stack MI 行 3 级乱序 NA / SGB.sem skipna=F 全缺失组 ----------

t("D.stack MI行3级乱序NA", lambda: drep_n(dst32so_u().stack()), lambda: drep_n(dst32so_p().stack()))
t("SGB.sem skipnaF 全缺失组", lambda: srep_r(gsemsf_u().groupby([0, 0, 1]).sem(skipna=False)), lambda: srep_r(gsemsf_p().groupby([0, 0, 1]).sem(skipna=False)))

# ---------- D.nlargest 全缺失 keep=last / S.str.split 正则零宽 ----------

t("D.nlargest 全缺失 keep=last", lambda: drep_n(dnallna_u().nlargest(1, "a", keep="last")), lambda: drep_n(dnallna_p().nlargest(1, "a", keep="last")))
t("S.str.split 正则零宽", lambda: drep_n(sspzw_u().str.split(r"(?=\d)", expand=True)), lambda: drep_n(sspzw_p().str.split(r"(?=\d)", expand=True)))

# ---------- D.unstack 3 级 level 1 / S.resample 'W' 周日点 ----------

t("D.unstack 3级 level1", lambda: drep_n(duns31_u().unstack(level=1)), lambda: drep_n(duns31_p().unstack(level=1)))
t("S.resample W 周日点", lambda: srep_r(srwsun_u().resample("W").mean()), lambda: srep_r(srwsun_p().resample("W").mean()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
