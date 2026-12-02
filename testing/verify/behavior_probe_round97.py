"""第九十七轮行为对照探针：S.rank na_option='top' 含缺失（96 轮 bottom 后
top、风险项）/ D.pivot_table values=list margins aggfunc='mean'（96 轮 sum 后
mean、风险项）/ DGB.transform list+callable 组合（96 轮后深度、风险项）/
D.stack MI 列 3 级 level=0（96 轮 2 级后 3 级、风险项）/ S.str.cat join 全缺失
（76 轮后边界、风险项）/ D.pivot_table margins_name 自定义（75 轮后深度）/
DGB.transform dict 多列（81 轮后深度、风险项）/ D.resample 'W' 跨年+缺失（95 轮
后组合、风险项）/ S.str.pad 宽度+side（风险项）/ D.corr 3 列含全缺失列（94 轮后
深度、风险项）/ S.resample '2W' 三点跨双周（95 轮单点后三点、风险项）/ D.stack
MI 行 3 级+MI 列 2 级 level=0（96 轮 2 级行后 3 级、风险项）/ SGB.quantile list
3 分位（76 轮后深度）/ S.str.count 正则 pat（风险项）/ D.nlargest 多列 NA+tie
keep='last' 重复值（95 轮 first 后 last、风险项）/ S.str.slice 负步长（风险项）/
D.unstack MI 行 2 级+MI 列 3 级 level=0（96 轮后组合、风险项）/ S.resample 'W'
四点三周（95 轮后深度）。

用法: .venv/bin/python testing/verify/behavior_probe_round97.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: rank(na_option='top') 含缺失 → 缺失占顶 rank（均值
(1+n_missing)/2）、有效值 rank 偏移 +n_missing（[1,None,2,None] → [3.0,1.5,
4.0,1.5]）；DGB.transform([lambda df: df.sum()]) → flat 列 (v1,v2)（callable
作用于 sub_df）；str.cat join 含 None → NaN；str.pad side 须 'left'/'right'
（'l' → ValueError "Invalid side"）。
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

def srankt_u():
    return rpd.Series([1.0, None, 2.0, None])


def srankt_p():
    return pd.Series([1.0, None, 2.0, None])


def dpivmm_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
        }
    )


def dpivmm_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
        }
    )


def dgblc_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgblc_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dst3l_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u", "p"), ("c", "v", "p")]),
    )


def dst3l_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u", "p"), ("c", "v", "p")]),
    )


def scaton_u():
    return rpd.Series([None, "b"]), rpd.Series(["x", "y"])


def scaton_p():
    return pd.Series([None, "b"]), pd.Series(["x", "y"])


def sgblt2_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def sgblt2_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def drswmn_u():
    return rpd.DataFrame(
        {"v": [1.0, None, 3.0]},
        index=pd.DatetimeIndex(
            ["2023-12-30", "2024-01-01", "2024-01-07"]
        ),
    )


def drswmn_p():
    return pd.DataFrame(
        {"v": [1.0, None, 3.0]},
        index=pd.DatetimeIndex(
            ["2023-12-30", "2024-01-01", "2024-01-07"]
        ),
    )


def sspad_u():
    return rpd.Series(["ab", "c"])


def sspad_p():
    return pd.Series(["ab", "c"])


def dcr3c_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [None, None, None], "c": [2.0, 4.0, 6.0]}
    )


def dcr3c_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [None, None, None], "c": [2.0, 4.0, 6.0]}
    )


def srw2w3_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-02", "2024-01-10", "2024-01-15"]
        ),
    )


def srw2w3_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-02", "2024-01-10", "2024-01-15"]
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


def sgql3_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgql3_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sscnt_u():
    return rpd.Series(["a1b2", "c3d", None])


def sscnt_p():
    return pd.Series(["a1b2", "c3d", None])


def dnmtld_u():
    return rpd.DataFrame(
        {"a": [2.0, None, 2.0, 2.0], "b": [1.0, 1.0, 2.0, 1.0]}
    )


def dnmtld_p():
    return pd.DataFrame(
        {"a": [2.0, None, 2.0, 2.0], "b": [1.0, 1.0, 2.0, 1.0]}
    )


def ssslice_u():
    return rpd.Series(["abcdef", "ghijkl"])


def ssslice_p():
    return pd.Series(["abcdef", "ghijkl"])


def duns23_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def duns23_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def srw3wk_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-05", "2024-01-08", "2024-01-12", "2024-01-15"]
        ),
    )


def srw3wk_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-05", "2024-01-08", "2024-01-12", "2024-01-15"]
        ),
    )


def dppivt_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
        }
    )


def dppivt_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
        }
    )


def _lam_sum(df):
    return df.sum()


# ---------- S.rank top 含缺失 / D.pivot_table margins mean ----------

t("S.rank top 含缺失", lambda: srep_r(srankt_u().rank(na_option="top")), lambda: srep_r(srankt_p().rank(na_option="top")))
t("D.pivot_table margins mean", lambda: drep_n(dpivmm_u().pivot_table(values=["v1", "v2"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)), lambda: drep_n(dpivmm_p().pivot_table(values=["v1", "v2"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)))

# ---------- DGB.transform list callable / D.stack MI 列 3 级 level=0 ----------

t("DGB.transform list callable", lambda: drep_n(dgblc_u().groupby("g").transform([_lam_sum])), lambda: drep_n(dgblc_p().groupby("g").transform([_lam_sum])))
t("D.stack MI列3级 level=0", lambda: drep_n(dst3l_u().stack(level=0)), lambda: drep_n(dst3l_p().stack(level=0)))

# ---------- S.str.cat join None / D.pivot_table margins_name ----------

t("S.str.cat join None", lambda: srep(scaton_u()[0].str.cat(scaton_u()[1], sep="-")), lambda: srep(scaton_p()[0].str.cat(scaton_p()[1], sep="-")))
t("D.pivot_table margins_name", lambda: drep_n(dppivt_u().pivot_table(values="v1", index="A", columns="B", margins=True, margins_name="Total")), lambda: drep_n(dppivt_p().pivot_table(values="v1", index="A", columns="B", margins=True, margins_name="Total")))

# ---------- DGB.transform dict 多列 / D.resample 'W' 跨年+缺失 ----------

t("DGB.transform dict 多列", lambda: drep_n(sgblt2_u().groupby("g").transform({"v1": "sum", "v2": "mean"})), lambda: drep_n(sgblt2_p().groupby("g").transform({"v1": "sum", "v2": "mean"})))
t("D.resample W 跨年+缺失", lambda: drep_n(drswmn_u().resample("W").mean()), lambda: drep_n(drswmn_p().resample("W").mean()))

# ---------- S.str.pad 宽度+side / D.corr 3 列含全缺失 ----------

t("S.str.pad 宽度+side", lambda: srep(sspad_u().str.pad(5, "left", "-")), lambda: srep(sspad_p().str.pad(5, "left", "-")))
t("D.corr 3列含全缺失", lambda: drep_n(dcr3c_u().corr()), lambda: drep_n(dcr3c_p().corr()))

# ---------- S.resample '2W' 三点跨双周 / D.stack MI 行 3 级 level=0 ----------

t("S.resample 2W 三点跨双周", lambda: srep_r(srw2w3_u().resample("2W").mean()), lambda: srep_r(srw2w3_p().resample("2W").mean()))
t("D.stack MI行3级 level=0", lambda: drep_n(dst320_u().stack(level=0)), lambda: drep_n(dst320_p().stack(level=0)))

# ---------- SGB.quantile list 3 分位 / S.str.count 正则 ----------

t("SGB.quantile list 3分位", lambda: srep_r(sgql3_u().groupby([0, 0, 1, 1]).quantile([0.25, 0.5, 0.75])), lambda: srep_r(sgql3_p().groupby([0, 0, 1, 1]).quantile([0.25, 0.5, 0.75])))
t("S.str.count 正则", lambda: srep(sscnt_u().str.count(r"\d")), lambda: srep(sscnt_p().str.count(r"\d")))

# ---------- D.nlargest NA+tie keep=last / S.str.slice 负步长 ----------

t("D.nlargest NA+tie keep=last", lambda: drep_n(dnmtld_u().nlargest(2, ["a", "b"], keep="last")), lambda: drep_n(dnmtld_p().nlargest(2, ["a", "b"], keep="last")))
t("S.str.slice 负步长", lambda: srep(ssslice_u().str.slice(1, -1, -2)), lambda: srep(ssslice_p().str.slice(1, -1, -2)))

# ---------- D.unstack MI 行 2 级+MI 列 3 级 / S.resample 'W' 四点三周 ----------

t("D.unstack 2级+3级 level=0", lambda: drep_n(duns23_u().unstack(level=0)), lambda: drep_n(duns23_p().unstack(level=0)))
t("S.resample W 四点三周", lambda: srep_r(srw3wk_u().resample("W").mean()), lambda: srep_r(srw3wk_p().resample("W").mean()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
