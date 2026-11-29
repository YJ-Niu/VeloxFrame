"""第八十八轮行为对照探针：SGB.transform list/tuple len≠组大小（87 轮顺延、
ValueError 锁）/ SGB.agg dict 命名聚合 callable 值 / D.cov 多字符串列首个
报错值定位 / S.str.split 全 None expand n 组合 / D.nlargest 多列混合缺失+
keep / SGB.sem ddof 边界（n=ddof）/ S.resample 'W' 跨月边界 / D.stack MI 行
3 级+1 级 tuple 列（87 轮修复验证）/ D.unstack MI 列 3 级（风险项）/
SGB.transform 组键乱序 / D.cov 全 None+字符串混合列 / S.str.split n 负值
非 -1（风险项）/ D.nlargest 单列 float 精度边界（风险项）/ S.resample
'W-SUN' 显式周尾（风险项）/ D.bfill axis=0 limit+area inside 深度 /
SGB.agg list 3 函数+lambda 混合 / D.stack MI 行乱序+MI 列乱序组合 /
S.resample '90D'（风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round88.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: transform 返回 list len≠组大小 → ValueError
"Length of values (1) does not match length of index (2)"；resample('W')
跨月 = 1 桶（周跨月不切分）；stack MI 行 3 级+1 级 tuple 列 → Series idx
4 级展平 (a,x,1,g)。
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

def gtrls_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrls_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def gadc_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gadc_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dcmul_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "s1": ["x", "y"], "s2": ["p", "q"]})


def dcmul_p():
    return pd.DataFrame({"a": [1.0, 2.0], "s1": ["x", "y"], "s2": ["p", "q"]})


def sspnnn_u():
    return rpd.Series([None, None], dtype="object")


def sspnnn_p():
    return pd.Series([None, None], dtype="object")


def dnmm_u():
    return rpd.DataFrame({"a": [3.0, None, 3.0], "b": [1.0, 1.0, 1.0]})


def dnmm_p():
    return pd.DataFrame({"a": [3.0, None, 3.0], "b": [1.0, 1.0, 1.0]})


def gsemd_u():
    return rpd.Series([1.0])


def gsemd_p():
    return pd.Series([1.0])


def srwm2_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-30", "2024-02-01"])
    )


def srwm2_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-30", "2024-02-01"])
    )


def dst31_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("b", "y", "2")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def dst31_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x", "1"), ("b", "y", "2")]),
        columns=pd.MultiIndex.from_tuples([("g",), ("h",)]),
    )


def duns3_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("c", "u", "1"), ("c", "v", "2")]),
    )


def duns3_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        columns=pd.MultiIndex.from_tuples([("c", "u", "1"), ("c", "v", "2")]),
    )


def gtrun_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gtrun_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dcmix_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0], "b": [None, None], "s": ["x", "y"]}
    )


def dcmix_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0], "b": [None, None], "s": ["x", "y"]}
    )


def sspn2v_u():
    return rpd.Series(["a b c"])


def sspn2v_p():
    return pd.Series(["a b c"])


def dnfp_u():
    return rpd.DataFrame({"a": [1.0 + 1e-15, 1.0]})


def dnfp_p():
    return pd.DataFrame({"a": [1.0 + 1e-15, 1.0]})


def srws_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-02", "2024-01-09"])
    )


def srws_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-02", "2024-01-09"])
    )


def dbfins_u():
    return rpd.DataFrame({"a": [None, 5.0, None, None]})


def dbfins_p():
    return pd.DataFrame({"a": [None, 5.0, None, None]})


def gag3_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def gag3_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def dstso_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("g", "b"), ("g", "a")]),
    )


def dstso_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("b", "y"), ("a", "x")]),
        columns=pd.MultiIndex.from_tuples([("g", "b"), ("g", "a")]),
    )


def sr90_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-04-01", "2024-06-01"]),
    )


def sr90_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-04-01", "2024-06-01"]),
    )


# ---------- SGB.transform len≠组大小 / SGB.agg dict callable 值 ----------

t("SGB.transform len≠组大小", lambda: gtrls_u().groupby([0, 0, 1, 1]).transform(lambda g: [1.0]), lambda: gtrls_p().groupby([0, 0, 1, 1]).transform(lambda g: [1.0]))
t("SGB.agg dict callable 值", lambda: srep(gadc_u().groupby([0, 0, 1, 1]).agg({"f": lambda x: x.sum()})), lambda: srep(gadc_p().groupby([0, 0, 1, 1]).agg({"f": lambda x: x.sum()})))

# ---------- D.cov 多字符串列 / S.str.split 全 None expand n ----------

t("D.cov 多字符串列首错值", lambda: dcmul_u().cov(), lambda: dcmul_p().cov())
t("S.str.split 全None expand n", lambda: drep_n(sspnnn_u().str.split(" ", n=1, expand=True)), lambda: drep_n(sspnnn_p().str.split(" ", n=1, expand=True)))

# ---------- D.nlargest 多列混合缺失 / SGB.sem ddof 边界 ----------

t("D.nlargest 多列混合缺失", lambda: drep_n(dnmm_u().nlargest(2, ["a", "b"], keep="first")), lambda: drep_n(dnmm_p().nlargest(2, ["a", "b"], keep="first")))
t("SGB.sem ddof 边界", lambda: srep_r(gsemd_u().groupby([0]).sem(ddof=1)), lambda: srep_r(gsemd_p().groupby([0]).sem(ddof=1)))

# ---------- S.resample 'W' 跨月 / D.stack MI 行 3 级+1 级列 ----------

t("S.resample W 跨月", lambda: srep_r(srwm2_u().resample("W").mean()), lambda: srep_r(srwm2_p().resample("W").mean()))
t("D.stack MI行3级+1级列", lambda: srep(dst31_u().stack()), lambda: srep(dst31_p().stack()))

# ---------- D.unstack MI 列 3 级 / SGB.transform 组键乱序 ----------

t("D.unstack MI 列 3 级", lambda: drep_n(duns3_u().unstack()), lambda: drep_n(duns3_p().unstack()))
t("SGB.transform 组键乱序", lambda: srep(gtrun_u().groupby([1, 0, 1, 0]).transform(lambda g: g * 2)), lambda: srep(gtrun_p().groupby([1, 0, 1, 0]).transform(lambda g: g * 2)))

# ---------- D.cov 全None+字符串混合 / S.str.split n=-2 ----------

t("D.cov 全None+字符串混合", lambda: dcmix_u().cov(), lambda: dcmix_p().cov())
t("S.str.split n=-2", lambda: srep(sspn2v_u().str.split(" ", n=-2)), lambda: srep(sspn2v_p().str.split(" ", n=-2)))

# ---------- D.nlargest float 精度 / S.resample 'W-SUN' ----------

t("D.nlargest float 精度", lambda: drep_n(dnfp_u().nlargest(1, "a")), lambda: drep_n(dnfp_p().nlargest(1, "a")))
t("S.resample W-SUN", lambda: srep_r(srws_u().resample("W-SUN").mean()), lambda: srep_r(srws_p().resample("W-SUN").mean()))

# ---------- D.bfill limit+area inside / SGB.agg list 3 函数混合 ----------

t("D.bfill limit+area inside", lambda: drep_n(dbfins_u().bfill(limit=1, limit_area="inside")), lambda: drep_n(dbfins_p().bfill(limit=1, limit_area="inside")))
t("SGB.agg list 3函数混合", lambda: drep_n(gag3_u().groupby([0, 0, 1, 1]).agg(["sum", "count", lambda x: x.max()])), lambda: drep_n(gag3_p().groupby([0, 0, 1, 1]).agg(["sum", "count", lambda x: x.max()])))

# ---------- D.stack MI 乱序组合 / S.resample '90D' ----------

t("D.stack MI 乱序组合", lambda: drep_n(dstso_u().stack()), lambda: drep_n(dstso_p().stack()))
t("S.resample 90D", lambda: srep_r(sr90_u().resample("90D").mean()), lambda: srep_r(sr90_p().resample("90D").mean()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
