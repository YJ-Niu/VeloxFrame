"""第五十七轮行为对照探针：gb.filter / gb.describe / D.to_html / S.to_html /
D.set_axis 列表 / gb.shift / D.groupby as_index=False / D.expanding /
gb.corrwith / D.cov numeric_only / S.align join / D.align join / gb.agg 列表 /
S.groupby level / D.groupby level 多键 / S.resample loffset / read_json /
S.to_markdown 单侧。

用法: .venv/bin/python testing/verify/behavior_probe_round57.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
"""

import io
import math
import warnings
from datetime import datetime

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

def gfl_u():
    return rpd.Series([1, 1, 2, 3])


def gfl_p():
    return pd.Series([1, 1, 2, 3])


def gds_u():
    return rpd.Series([1.0, 2.0, 3.0], index=["a", "a", "b"])


def gds_p():
    return pd.Series([1.0, 2.0, 3.0], index=["a", "a", "b"])


def html_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def html_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def sa_u():
    return rpd.DataFrame({"a": [1.0, 2.0]})


def sa_p():
    return pd.DataFrame({"a": [1.0, 2.0]})


def gsh_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def gsh_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def gai_u():
    return rpd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0]})


def gai_p():
    return pd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0]})


def exp_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0]})


def exp_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]})


def cw_u():
    return rpd.DataFrame({"g": ["a", "a", "b", "b"], "x": [1.0, 2.0, 3.0, 4.0]})


def cw_p():
    return pd.DataFrame({"g": ["a", "a", "b", "b"], "x": [1.0, 2.0, 3.0, 4.0]})


def cov_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0]})


def cov_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0]})


def alu1_u():
    return rpd.Series([1.0, 2.0], index=["a", "b"])


def alu2_u():
    return rpd.Series([3.0, 4.0], index=["b", "c"])


def alu1_p():
    return pd.Series([1.0, 2.0], index=["a", "b"])


def alu2_p():
    return pd.Series([3.0, 4.0], index=["b", "c"])


def dlu1_u():
    return rpd.DataFrame({"x": [1.0]}, index=["a"])


def dlu2_u():
    return rpd.DataFrame({"y": [3.0]}, index=["a"])


def dlu1_p():
    return pd.DataFrame({"x": [1.0]}, index=["a"])


def dlu2_p():
    return pd.DataFrame({"y": [3.0]}, index=["a"])


def gagg_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def gagg_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def slv_u():
    return rpd.Series([1.0, 2.0, 3.0], index=["a", "a", "b"])


def slv_p():
    return pd.Series([1.0, 2.0, 3.0], index=["a", "a", "b"])


def dlv_u():
    idx = rpd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")])
    return rpd.DataFrame({"v": [1.0, 2.0, 3.0]}, index=idx)


def dlv_p():
    idx = pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")])
    return pd.DataFrame({"v": [1.0, 2.0, 3.0]}, index=idx)


def rlo_u():
    return rpd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-02"])
    )


def rlo_p():
    return pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2024-01-01", "2024-01-02"])
    )


def rj_u():
    return io.StringIO('[{"a": 1, "b": 2}, {"a": 3, "b": 4}]')


def rj_p():
    return io.StringIO('[{"a": 1, "b": 2}, {"a": 3, "b": 4}]')


def md_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


# ---------- gb.filter / gb.describe ----------

t("gb.filter", lambda: srep(gfl_u().groupby([0, 0, 1, 1]).filter(lambda g: len(g) > 1)), lambda: srep(gfl_p().groupby([0, 0, 1, 1]).filter(lambda g: len(g) > 1)))
t("gb.describe", lambda: drep(gds_u().groupby(level=0).describe()), lambda: drep(gds_p().groupby(level=0).describe()))

# ---------- D.to_html / S.to_html / D.set_axis 列表 ----------

t("D.to_html", lambda: html_u().to_html(), lambda: html_p().to_html())
t("S.to_html", lambda: html_u()["a"].to_html(), lambda: html_p()["a"].to_html())
t("D.set_axis", lambda: drep(sa_u().set_axis(["x", "y"])), lambda: drep(sa_p().set_axis(["x", "y"])))

# ---------- gb.shift / D.groupby as_index=False ----------

t("gb.shift", lambda: srep(gsh_u().groupby([0, 0, 1, 1]).shift(1)), lambda: srep(gsh_p().groupby([0, 0, 1, 1]).shift(1)))
t("D.groupby as_index=False", lambda: drep(gai_u().groupby("g", as_index=False).sum()), lambda: drep(gai_p().groupby("g", as_index=False).sum()))

# ---------- D.expanding / gb.corrwith / D.cov ----------

t("D.expanding", lambda: drep(exp_u().expanding().sum()), lambda: drep(exp_p().expanding().sum()))
# pandas 3.1.1: DGB.corrwith 结果恒为 DataFrame（单列亦然）
t("gb.corrwith", lambda: drep(cw_u().groupby("g").corrwith(rpd.Series([2.0, 4.0, 6.0, 8.0]))), lambda: drep(cw_p().groupby("g").corrwith(pd.Series([2.0, 4.0, 6.0, 8.0]))))
t("D.cov numeric_only", lambda: drep(cov_u().cov(numeric_only=True)), lambda: drep(cov_p().cov(numeric_only=True)))

# ---------- S.align join / D.align join ----------

t("S.align inner", lambda: tuple(srep(x) for x in alu1_u().align(alu2_u(), join="inner")), lambda: tuple(srep(x) for x in alu1_p().align(alu2_p(), join="inner")))
t("D.align inner", lambda: tuple(drep(x) for x in dlu1_u().align(dlu2_u(), join="inner")), lambda: tuple(drep(x) for x in dlu1_p().align(dlu2_p(), join="inner")))

# ---------- gb.agg 列表 / S.groupby level ----------

t("gb.agg list", lambda: drep(gagg_u().groupby([0, 0, 1, 1]).agg(["sum", "mean"])), lambda: drep(gagg_p().groupby([0, 0, 1, 1]).agg(["sum", "mean"])))
t("S.groupby level", lambda: srep(slv_u().groupby(level=0).sum()), lambda: srep(slv_p().groupby(level=0).sum()))

# ---------- D.groupby level 多键 / S.resample loffset ----------

t("D.groupby level multi", lambda: drep(dlv_u().groupby(level=[0, 1]).sum()), lambda: drep(dlv_p().groupby(level=[0, 1]).sum()))
# pandas 3.1.1: loffset 已更名 offset（旧名两侧 TypeError，消息经 qualname 对齐）
t("S.resample offset", lambda: srep(rlo_u().resample("D", offset="1h").sum()), lambda: srep(rlo_p().resample("D", offset="1h").sum()))

# ---------- read_json / S.to_markdown ----------

t("read_json StringIO", lambda: drep(rpd.read_json(rj_u())), lambda: drep(pd.read_json(rj_p())))
# pd 3.1.1 to_markdown 需 tabulate（venv 缺失 → ImportError）；单侧验证
_md = md_u().to_markdown()
assert "a" in _md and "1.0" in _md
print("PASS S.to_markdown (single-sided: pd requires tabulate)")

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
