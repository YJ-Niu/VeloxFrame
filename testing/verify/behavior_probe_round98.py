"""第九十八轮行为对照探针：D.cov 有缺失+无缺失混合列（97 轮统一 ddof 后
混合、风险项）/ D.cov ddof=2 无缺失 n=3（97 轮后边界）/ S.cov 字符串列
ValueError（94 轮后确认）/ D.corr kendall 有缺失 n_pairs=2（97 轮后深度、风险项）/
S.rank pct=True na_option='bottom'（96 轮后组合、风险项）/ DGB.transform list
2 函数 str+str（96 轮后 2 函数、风险项）/ D.stack MI 列 3 级 level=1（97 轮
level=0 后中间层、风险项）/ S.str.wrap width+break_on_hyphens（风险项）/
D.pivot_table margins+aggfunc=str（75 轮后 str aggfunc、风险项）/ D.cov n=2 无
缺失 ddof=1（97 轮后 n=2、风险项）/ S.resample 'W-MON' 周一周（风险项）/
D.stack MI 行 2 级+MI 列 3 级 level=-1（97 轮后 -1、风险项）/ SGB.agg
named+lambda 重复名（96 轮后深度、风险项）/ S.str.strip 多空白（风险项）/
D.nlargest 单列全 NA（95 轮后全缺失、风险项）/ S.str.title 大小写（风险项）/
D.unstack MI 行 3 级+MI 列 2 级 level=-1（97 轮后 -1、风险项）/ S.resample
'2W' 四点跨三双周（97 轮后四点、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round98.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT → '<missing>'，int/float → float，bool 保留。

实证（pandas 3.1.1）: D.cov 混合列（a 无缺失、b 有缺失）a,a = 1.0（ddof=0/2
均，has_missing_global → ddof 恒=1）；str.wrap break_on_hyphens=True 按连字符
断行（'hello-\\nworld foo'）、False 普通词边界（'hello-worl\\nd foo'）；
nlargest 全 NA → TypeError "Column 'a' has dtype object"。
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

def dcmix_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [1.0, 2.0, None]})


def dcmix_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [1.0, 2.0, None]})


def dcd2_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 6.0]})


def dcd2_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 6.0]})


def scovstr_u():
    return rpd.Series(["x", "y", "z"]), rpd.Series([1.0, 2.0, 3.0])


def scovstr_p():
    return pd.Series(["x", "y", "z"]), pd.Series([1.0, 2.0, 3.0])


def dckend_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [2.0, 4.0, None]})


def dckend_p():
    return pd.DataFrame({"a": [1.0, None, 3.0], "b": [2.0, 4.0, None]})


def srankpct_u():
    return rpd.Series([1.0, None, 2.0])


def srankpct_p():
    return pd.Series([1.0, None, 2.0])


def dgbt2_u():
    return rpd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dgbt2_p():
    return pd.DataFrame(
        {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    )


def dst31_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u", "p"), ("c", "v", "p")]),
    )


def dst31_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples([("c", "u", "p"), ("c", "v", "p")]),
    )


def sswrap_u():
    return rpd.Series(["hello-world foo", "a-b c"])


def sswrap_p():
    return pd.Series(["hello-world foo", "a-b c"])


def dpivstr_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
        }
    )


def dpivstr_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
        }
    )


def dcn2_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [2.0, 4.0]})


def dcn2_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [2.0, 4.0]})


def srwmon_u():
    return rpd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-05", "2024-01-08"]
        ),
    )


def srwmon_p():
    return pd.Series(
        [1.0, 2.0, 3.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-05", "2024-01-08"]
        ),
    )


def dst23n1_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def dst23n1_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples(
            [("c", "u", "p"), ("c", "v", "q")]
        ),
    )


def sgagdup_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgagdup_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def sssstrip_u():
    return rpd.Series(["  a  ", "b"])


def sssstrip_p():
    return pd.Series(["  a  ", "b"])


def dnallna_u():
    return rpd.DataFrame({"a": [None, None, None]})


def dnallna_p():
    return pd.DataFrame({"a": [None, None, None]})


def sstitle_u():
    return rpd.Series(["hello world", "foo"])


def sstitle_p():
    return pd.Series(["hello world", "foo"])


def duns32n1_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("a", "x", "1"), ("b", "y", "2")]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def duns32n1_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples(
            [("a", "x", "1"), ("b", "y", "2")]
        ),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def srw2w4_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-08", "2024-01-15", "2024-01-22"]
        ),
    )


def srw2w4_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0],
        index=pd.DatetimeIndex(
            ["2024-01-01", "2024-01-08", "2024-01-15", "2024-01-22"]
        ),
    )


def _ffs(x):
    return x.sum()


# ---------- D.cov 混合列 / D.cov ddof=2 无缺失 ----------

t("D.cov 混合列 ddof=0", lambda: drep_n(dcmix_u().cov(ddof=0)), lambda: drep_n(dcmix_p().cov(ddof=0)))
t("D.cov ddof=2 无缺失", lambda: drep_n(dcd2_u().cov(ddof=2)), lambda: drep_n(dcd2_p().cov(ddof=2)))

# ---------- S.cov 字符串 / D.corr kendall 有缺失 ----------

t("S.cov 字符串列", lambda: srep(scovstr_u()[0].cov(scovstr_u()[1])), lambda: srep(scovstr_p()[0].cov(scovstr_p()[1])))
t("D.corr kendall 有缺失", lambda: drep_n(dckend_u().corr(method="kendall")), lambda: drep_n(dckend_p().corr(method="kendall")))

# ---------- S.rank pct bottom / DGB.transform list 2 函数 ----------

t("S.rank pct bottom", lambda: srep_r(srankpct_u().rank(pct=True, na_option="bottom")), lambda: srep_r(srankpct_p().rank(pct=True, na_option="bottom")))
t("DGB.transform list 2函数", lambda: drep_n(dgbt2_u().groupby("g").transform(["sum", "mean"])), lambda: drep_n(dgbt2_p().groupby("g").transform(["sum", "mean"])))

# ---------- D.stack MI 列 3 级 level=1 / S.str.wrap break_on_hyphens ----------

t("D.stack MI列3级 level=1", lambda: drep_n(dst31_u().stack(level=1)), lambda: drep_n(dst31_p().stack(level=1)))
t("S.str.wrap break_on_hyphens", lambda: srep(sswrap_u().str.wrap(10, break_on_hyphens=True)), lambda: srep(sswrap_p().str.wrap(10, break_on_hyphens=True)))

# ---------- D.pivot_table margins str / D.cov n=2 无缺失 ----------

t("D.pivot_table margins str", lambda: drep_n(dpivstr_u().pivot_table(values="v1", index="A", columns="B", aggfunc="sum", margins=True)), lambda: drep_n(dpivstr_p().pivot_table(values="v1", index="A", columns="B", aggfunc="sum", margins=True)))
t("D.cov n=2 无缺失 ddof=1", lambda: drep_n(dcn2_u().cov(ddof=1)), lambda: drep_n(dcn2_p().cov(ddof=1)))

# ---------- S.resample W-MON / D.stack MI 行 2 级+MI 列 3 级 level=-1 ----------

t("S.resample W-MON", lambda: srep_r(srwmon_u().resample("W-MON").mean()), lambda: srep_r(srwmon_p().resample("W-MON").mean()))
t("D.stack 2行+3列 level=-1", lambda: drep_n(dst23n1_u().stack(level=-1)), lambda: drep_n(dst23n1_p().stack(level=-1)))

# ---------- SGB.agg named+lambda / S.str.strip 多空白 ----------

t("SGB.agg named+lambda", lambda: drep_n(sgagdup_u().groupby([0, 0, 1, 1]).agg([_ffs, lambda x: _ffs(x)])), lambda: drep_n(sgagdup_p().groupby([0, 0, 1, 1]).agg([_ffs, lambda x: _ffs(x)])))
t("S.str.strip 多空白", lambda: srep(sssstrip_u().str.strip()), lambda: srep(sssstrip_p().str.strip()))

# ---------- D.nlargest 全NA / S.str.title 大小写 ----------

t("D.nlargest 单列全NA", lambda: drep_n(dnallna_u().nlargest(2, "a")), lambda: drep_n(dnallna_p().nlargest(2, "a")))
t("S.str.title 大小写", lambda: srep(sstitle_u().str.title()), lambda: srep(sstitle_p().str.title()))

# ---------- D.unstack 3行+2列 level=-1 / S.resample 2W 四点跨三双周 ----------

t("D.unstack 3行+2列 level=-1", lambda: drep_n(duns32n1_u().unstack(level=-1)), lambda: drep_n(duns32n1_p().unstack(level=-1)))
t("S.resample 2W 四点跨三双周", lambda: srep_r(srw2w4_u().resample("2W").mean()), lambda: srep_r(srw2w4_p().resample("2W").mean()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
