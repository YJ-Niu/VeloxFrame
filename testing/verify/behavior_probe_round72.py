"""第七十二轮行为对照探针：DGB.nth 行选择语义（71 轮顺延）/ S.describe percentiles /
D.info buf / gb.cummin 深度 / S.rolling min_periods /
D.resample label 深度 / gb.fillna（双侧 AttributeError 锁）/ D.ffill limit 深度 /
S.align 深度 / D.combine_first / D.to_dict orient /
gb.ohlc 深度 / S.reindex tolerance / D.mask DataFrame other /
gb.filter 深度 / S.isin 数值 list / D.reindex 列 subset。

用法: .venv/bin/python testing/verify/behavior_probe_round72.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。

注: gb.fillna 在 pandas 3.1.1 双侧均无（AttributeError 锁）；
DGB.nth fixture 用字符串组键（避 pd 无名单级 index groupby 角 bug，71 轮记录）。
"""

import io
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

def dnth_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0, 10.0]}, index=[10, 20, 30, 40]
    )


def dnth_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0, 10.0]}, index=[10, 20, 30, 40])


def sdes_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def sdes_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def dinfo_u():
    return rpd.DataFrame({"a": [1, 2], "b": [1.5, 2.5]})


def dinfo_p():
    return pd.DataFrame({"a": [1, 2], "b": [1.5, 2.5]})


def gcmn_u():
    return rpd.Series([3.0, 1.0, 5.0, 2.0])


def gcmn_p():
    return pd.Series([3.0, 1.0, 5.0, 2.0])


def srl_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def srl_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def drs_u():
    idx = ["2024-01-01", "2024-01-01", "2024-01-02"]
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=pd.DatetimeIndex(idx))


def drs_p():
    idx = ["2024-01-01", "2024-01-01", "2024-01-02"]
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=pd.DatetimeIndex(idx))


def gfn_u():
    return rpd.Series([1.0, None])


def gfn_p():
    return pd.Series([1.0, None])


def dffl_u():
    return rpd.DataFrame({"a": [1.0, None, None, 4.0]})


def dffl_p():
    return pd.DataFrame({"a": [1.0, None, None, 4.0]})


def sal_u():
    return rpd.Series([1.0, 2.0], index=[0, 1])


def sal_p():
    return pd.Series([1.0, 2.0], index=[0, 1])


def dcf_u():
    return rpd.DataFrame({"a": [1.0, None], "b": [None, 2.0]})


def dcf_p():
    return pd.DataFrame({"a": [1.0, None], "b": [None, 2.0]})


def dtd_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def dtd_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def goh_u():
    return rpd.Series([1.0, None, 3.0, 4.0])


def goh_p():
    return pd.Series([1.0, None, 3.0, 4.0])


def strl_u():
    return rpd.Series([1.0, 2.0, 3.0], index=[1, 3, 5])


def strl_p():
    return pd.Series([1.0, 2.0, 3.0], index=[1, 3, 5])


def dmsk_u():
    return rpd.DataFrame({"a": [1.0, 3.0], "b": [2.0, 4.0]})


def dmsk_p():
    return pd.DataFrame({"a": [1.0, 3.0], "b": [2.0, 4.0]})


def gflt_u():
    return rpd.Series([1.0, 5.0, 2.0, 8.0])


def gflt_p():
    return pd.Series([1.0, 5.0, 2.0, 8.0])


def sisl_u():
    return rpd.Series([1.0, 2.0, 3.0])


def sisl_p():
    return pd.Series([1.0, 2.0, 3.0])


def drxi_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0], "c": [3.0]})


def drxi_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0], "c": [3.0]})


# ---------- DGB.nth 行选择语义 / S.describe percentiles ----------

t("DGB.nth row select", lambda: drep(dnth_u().groupby(["x", "x", "y", "y"]).nth(0)), lambda: drep(dnth_p().groupby(["x", "x", "y", "y"]).nth(0)))
t("S.describe pcts", lambda: srep_r(sdes_u().describe(percentiles=[0.25, 0.75])), lambda: srep_r(sdes_p().describe(percentiles=[0.25, 0.75])))

# ---------- D.info buf / gb.cummin 深度 ----------

def _info_body(df):
    """info 输出去首行（类名行 = 产品身份差异 ⑤ 类：veloxframe vs pandas，记录不改）。"""
    b = io.StringIO()
    df.info(buf=b)
    return "\n".join(b.getvalue().splitlines()[1:])


t("D.info buf", lambda: _info_body(dinfo_u()), lambda: _info_body(dinfo_p()))
t("gb.cummin", lambda: srep(gcmn_u().groupby([0, 0, 1, 1]).cummin()), lambda: srep(gcmn_p().groupby([0, 0, 1, 1]).cummin()))

# ---------- S.rolling min_periods / D.resample label ----------

t("S.rolling min_periods", lambda: srep(srl_u().rolling(3, min_periods=1).mean()), lambda: srep(srl_p().rolling(3, min_periods=1).mean()))
t("D.resample label", lambda: drep_n(drs_u().resample("1D", label="left").sum()), lambda: drep_n(drs_p().resample("1D", label="left").sum()))

# ---------- gb.fillna 锁 / D.ffill limit ----------

t("gb.fillna removed", lambda: gfn_u().groupby([0, 0]).fillna(0), lambda: gfn_p().groupby([0, 0]).fillna(0))
t("D.ffill limit", lambda: drep(dffl_u().ffill(limit=1)), lambda: drep(dffl_p().ffill(limit=1)))

# ---------- S.align 深度 / D.combine_first ----------

t("S.align depth", lambda: srep(sal_u().align(rpd.Series([9.0, 8.0], index=[1, 2]))), lambda: srep(sal_p().align(pd.Series([9.0, 8.0], index=[1, 2]))))
t("D.combine_first", lambda: drep(dcf_u().combine_first(rpd.DataFrame({"a": [9.0, 9.0], "c": [5.0, 6.0]}))), lambda: drep(dcf_p().combine_first(pd.DataFrame({"a": [9.0, 9.0], "c": [5.0, 6.0]}))))

# ---------- D.to_dict orient / gb.ohlc 深度 ----------

t("D.to_dict orient", lambda: dtd_u().to_dict(orient="index"), lambda: dtd_p().to_dict(orient="index"))
t("gb.ohlc None", lambda: drep(goh_u().groupby([0, 0, 1, 1]).ohlc()), lambda: drep(goh_p().groupby([0, 0, 1, 1]).ohlc()))

# ---------- S.reindex tolerance / D.mask DataFrame other ----------

t("S.reindex tolerance", lambda: srep(strl_u().reindex([2, 4], method="nearest", tolerance=1.5)), lambda: srep(strl_p().reindex([2, 4], method="nearest", tolerance=1.5)))
t("D.mask df other", lambda: drep(dmsk_u().mask(dmsk_u() > 2, rpd.DataFrame({"a": [9.0, 9.0], "b": [8.0, 8.0]}))), lambda: drep(dmsk_p().mask(dmsk_p() > 2, pd.DataFrame({"a": [9.0, 9.0], "b": [8.0, 8.0]}))))

# ---------- gb.filter 深度 / S.isin 数值 list ----------

t("gb.filter depth", lambda: srep(gflt_u().groupby([0, 0, 1, 1]).filter(lambda g: g.sum() > 4)), lambda: srep(gflt_p().groupby([0, 0, 1, 1]).filter(lambda g: g.sum() > 4)))
t("S.isin list", lambda: srep(sisl_u().isin([2.0, 4.0])), lambda: srep(sisl_p().isin([2.0, 4.0])))

# ---------- D.reindex 列 subset ----------

t("D.reindex cols", lambda: drep_n(drxi_u().reindex(columns=["c", "a"])), lambda: drep_n(drxi_p().reindex(columns=["c", "a"])))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
