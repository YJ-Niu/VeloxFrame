"""第九十九轮行为对照探针：D.cov 3 列混合缺失 has_missing_global（98 轮后
3 列、风险项）/ D.cov 全缺失列 has_missing_global（98 轮后全缺失、风险项）/
S.cov 含 None 数值列 ddof=1（98 轮 guard 后数值、风险项）/ D.corr 全缺失列
kendall（97 轮后 kendall、风险项）/ DGB.transform list 3 函数（98 轮后 3
函数、风险项）/ D.stack MI 列 4 级 level=1（98 轮后 4 级、风险项）/
S.str.wrap width 负值（风险项）/ D.pivot_table margins aggfunc=str
margins_name 自定义（98 轮后组合、风险项）/ D.cov n=3 含缺失 ddof=2（98 轮后
ddof=2、风险项）/ S.resample 'W-MON' 跨年（98 轮后跨年、风险项）/ D.stack MI
行 3 级+MI 列 2 级 level=0（98 轮后确认、风险项）/ SGB.agg 2 lambda（98 轮后
2 lambda、风险项）/ S.str.strip 自定义字符集（风险项）/ D.nlargest 多列含
object 列（86 轮后确认、风险项）/ S.str.title 混合大小写（风险项）/
D.unstack MI 行 2 级+MI 列 3 级 level=2（98 轮后 level=2、风险项）/
S.resample 'W' 五点三周（98 轮后五点、风险项）/ D.cov 混合列 n=2（98 轮后
n=2 混合、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round99.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.cov 全缺失列保留（shape (2,2)、b 列全 nan）；
str.wrap width <= 0 → ValueError "invalid width {w} (must be > 0)"。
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

def dc3mix_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [1.0, 2.0, None], "c": [2.0, 4.0, 6.0]}
    )


def dc3mix_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [1.0, 2.0, None], "c": [2.0, 4.0, 6.0]}
    )


def dcally_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [None, None, None]})


def dcally_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [None, None, None]})


def scovnn_u():
    return rpd.Series([1.0, None, 3.0]), rpd.Series([2.0, 4.0, None])


def scovnn_p():
    return pd.Series([1.0, None, 3.0]), pd.Series([2.0, 4.0, None])


def dckendall_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [None, None, None], "c": [2.0, 4.0, 6.0]}
    )


def dckendall_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [None, None, None], "c": [2.0, 4.0, 6.0]}
    )


def dgbt3_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgbt3_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dst41_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p", "q"), ("c", "v", "p", "q")]
        ),
    )


def dst41_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p", "q"), ("c", "v", "p", "q")]
        ),
    )


def sswrneg_u():
    return rpd.Series(["hello world", "a-b c"])


def sswrneg_p():
    return pd.Series(["hello world", "a-b c"])


def dpivmn_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
        }
    )


def dpivmn_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
        }
    )


def dcmixd2_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [2.0, 4.0, None]})


def dcmixd2_p():
    return pd.DataFrame({"a": [1.0, None, 3.0], "b": [2.0, 4.0, None]})


def srwmony_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2023-12-25", "2023-12-29", "2024-01-01", "2024-01-08"]
        ),
    )


def srwmony_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2023-12-25", "2023-12-29", "2024-01-01", "2024-01-08"]
        ),
    )


def dst320_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("a", "x", "1"), ("b", "y", "2")]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst320_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("a", "x", "1"), ("b", "y", "2")]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgag2l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgag2l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ssscs_u():
    return rpd.Series(["  a  ", "b!!"])


def ssscs_p():
    return pd.Series(["  a  ", "b!!"])


def dcn4_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0], "b": [2.0, 4.0, 6.0, 8.0]}
    )


def dcn4_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 4.0], "b": [2.0, 4.0, 6.0, 8.0]}
    )


def sstmix_u():
    return rpd.Series(["hELLO wORLD", "aBc"])


def sstmix_p():
    return pd.Series(["hELLO wORLD", "aBc"])


def duns23l2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def duns23l2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def srw5wk_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-02", "2024-01-05",
                "2024-01-08", "2024-01-12", "2024-01-15",
            ]
        ),
    )


def srw5wk_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0],
        index=pd.DatetimeIndex(
            [
                "2024-01-02", "2024-01-05",
                "2024-01-08", "2024-01-12", "2024-01-15",
            ]
        ),
    )


def dcmixn2_u():
    return rpd.DataFrame({"a": [1.0, None], "b": [2.0, 3.0]})


def dcmixn2_p():
    return pd.DataFrame({"a": [1.0, None], "b": [2.0, 3.0]})


# ---------- D.cov 3列混合 / D.cov 全缺失列 ----------

t("D.cov 3列混合 ddof=0", lambda: drep_n(dc3mix_u().cov(ddof=0)), lambda: drep_n(dc3mix_p().cov(ddof=0)))
t("D.cov 全缺失列", lambda: drep_n(dcally_u().cov(ddof=0)), lambda: drep_n(dcally_p().cov(ddof=0)))

# ---------- S.cov 含None ddof=1 / D.corr 全缺失列 kendall ----------

t("S.cov 含None ddof=1", lambda: norm(scovnn_u()[0].cov(scovnn_u()[1], ddof=1)), lambda: norm(scovnn_p()[0].cov(scovnn_p()[1], ddof=1)))
t("D.corr 全缺失列 kendall", lambda: drep_n(dckendall_u().corr(method="kendall")), lambda: drep_n(dckendall_p().corr(method="kendall")))

# ---------- DGB.transform list 3函数 / D.stack MI列4级 level=1 ----------

t("DGB.transform list 3函数", lambda: drep_n(dgbt3_u().groupby("g").transform(["sum", "mean", "max"])), lambda: drep_n(dgbt3_p().groupby("g").transform(["sum", "mean", "max"])))
t("D.stack MI列4级 level=1", lambda: drep_n(dst41_u().stack(level=1)), lambda: drep_n(dst41_p().stack(level=1)))

# ---------- S.str.wrap width负值 / D.pivot_table margins str margins_name ----------

t("S.str.wrap width负值", lambda: srep(sswrneg_u().str.wrap(-1)), lambda: srep(sswrneg_p().str.wrap(-1)))
t("D.pivot_table margins str MN", lambda: drep_n(dpivmn_u().pivot_table(values="v1", index="A", columns="B", aggfunc="sum", margins=True, margins_name="Total")), lambda: drep_n(dpivmn_p().pivot_table(values="v1", index="A", columns="B", aggfunc="sum", margins=True, margins_name="Total")))

# ---------- D.cov n=3含缺失 ddof=2 / S.resample W-MON 跨年 ----------

t("D.cov n=3含缺失 ddof=2", lambda: drep_n(dcmixd2_u().cov(ddof=2)), lambda: drep_n(dcmixd2_p().cov(ddof=2)))
t("S.resample W-MON 跨年", lambda: srep_r(srwmony_u().resample("W-MON").mean()), lambda: srep_r(srwmony_p().resample("W-MON").mean()))

# ---------- D.stack MI行3级+MI列2级 level=0 / SGB.agg 2 lambda ----------

t("D.stack 3行+2列 level=0", lambda: drep_n(dst320_u().stack(level=0)), lambda: drep_n(dst320_p().stack(level=0)))
t("SGB.agg 2 lambda", lambda: drep_n(sgag2l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max()])), lambda: drep_n(sgag2l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max()])))

# ---------- S.str.strip 自定义字符集 / D.cov n=4 无缺失 ddof=3 ----------

t("S.str.strip 自定义字符集", lambda: srep(ssscs_u().str.strip(" !")), lambda: srep(ssscs_p().str.strip(" !")))
t("D.cov n=4 无缺失 ddof=3", lambda: drep_n(dcn4_u().cov(ddof=3)), lambda: drep_n(dcn4_p().cov(ddof=3)))

# ---------- S.str.title 混合大小写 / D.unstack 2行+3列 level=2 ----------

t("S.str.title 混合大小写", lambda: srep(sstmix_u().str.title()), lambda: srep(sstmix_p().str.title()))
t("D.unstack 2行+3列 level=2", lambda: drep_n(duns23l2_u().unstack(level=2)), lambda: drep_n(duns23l2_p().unstack(level=2)))

# ---------- S.resample W 五点三周 / D.cov 混合列 n=2 ----------

t("S.resample W 五点三周", lambda: srep_r(srw5wk_u().resample("W").mean()), lambda: srep_r(srw5wk_p().resample("W").mean()))
t("D.cov 混合列 n=2", lambda: drep_n(dcmixn2_u().cov(ddof=0)), lambda: drep_n(dcmixn2_p().cov(ddof=0)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
