"""第三十一轮行为对照探针：cumcount（含 axis=1 已知 bug）/ explode ignore_index /
rename_axis-set_axis / nunique / drop_duplicates subset-keep / select_dtypes /
memory_usage deep-index / S.agg list / compare / convert_dtypes。

用法: .venv/bin/python testing/verify/behavior_probe_round31.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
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
        rows = [[round(v, 10) if isinstance(v, float) else v for v in row] for row in rows]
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


def g(name, fa, fb):
    """异常类型对照（pandas 3.1.1 守卫/移除行为）。"""

    def kind(f):
        try:
            f()
            return "no-err"
        except TypeError:
            return "TypeError"
        except AttributeError:
            return "AttributeError"
        except Exception as e:
            return f"other:{type(e).__name__}"

    ka, kb = kind(fa), kind(fb)
    if ka == kb:
        print(f"PASS {name}")
    else:
        print(f"FAIL {name}:\n  us={ka!r}\n  pd={kb!r}")
        FAILS.append(name)


# ---------- fixtures ----------

def cc_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, 3.0]})


def cc_p():
    return pd.DataFrame({"a": [1.0, float("nan"), 3.0], "b": [float("nan"), 2.0, 3.0]})


def ex2_u():
    return rpd.Series([[1, 2], [3], None], index=rpd.Index(["x", "y", "z"]))


def ex2_p():
    return pd.Series([[1, 2], [3], float("nan")], index=pd.Index(["x", "y", "z"]))


def dexp2_u():
    return rpd.DataFrame({"a": [[1, 2], [3], [4, 5]], "b": ["x", "y", "z"]})


def dexp2_p():
    return pd.DataFrame({"a": [[1, 2], [3], [4, 5]], "b": ["x", "y", "z"]})


def rax_u():
    return rpd.Series([1, 2], index=rpd.Index(["a", "b"]))


def rax_p():
    return pd.Series([1, 2], index=pd.Index(["a", "b"]))


def dd_u():
    return rpd.DataFrame({"a": [1, 1, 2], "b": [3, 4, 5]})


def dd_p():
    return pd.DataFrame({"a": [1, 1, 2], "b": [3, 4, 5]})


def sd_u():
    return rpd.DataFrame({"a": [1, 2], "b": ["x", "y"], "c": [1.0, 2.0]})


def sd_p():
    return pd.DataFrame({"a": [1, 2], "b": ["x", "y"], "c": [1.0, 2.0]})


def sagg_u():
    return rpd.Series([1.0, 2.0, 3.0])


def sagg_p():
    return pd.Series([1.0, 2.0, 3.0])


def cmp1_u():
    return rpd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})


def cmp1_p():
    return pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})


def cmp2_u():
    return rpd.DataFrame({"a": [1, 5, 3], "b": ["x", "w", "z"]})


def cmp2_p():
    return pd.DataFrame({"a": [1, 5, 3], "b": ["x", "w", "z"]})


# ---------- cumcount ----------

# pandas 3.1.1 已移除 DataFrame.cumcount（仅 GroupBy.cumcount 保留），我方对齐（7.38）
g("D.cumcount removed", lambda: cc_u().cumcount(), lambda: cc_p().cumcount())

# ---------- explode ignore_index ----------

t("S.explode ignore_index", lambda: srep(ex2_u().explode(ignore_index=True)), lambda: srep(ex2_p().explode(ignore_index=True)))
t("D.explode ignore_index", lambda: drep(dexp2_u().explode("a", ignore_index=True)), lambda: drep(dexp2_p().explode("a", ignore_index=True)))

# ---------- rename_axis / set_axis ----------

t("S.rename_axis", lambda: norm(rax_u().rename_axis("x").index.name), lambda: norm(rax_p().rename_axis("x").index.name))
t("D.rename_axis columns", lambda: list(dexp2_u().rename_axis(columns="X").columns), lambda: list(dexp2_p().rename_axis(columns="X").columns))
t("D.set_axis columns", lambda: list(sd_u().set_axis(["A", "B", "C"], axis=1).columns), lambda: list(sd_p().set_axis(["A", "B", "C"], axis=1).columns))

# ---------- nunique ----------

t("S.nunique", lambda: norm(rpd.Series([1, 1, 2, None]).nunique()), lambda: norm(pd.Series([1, 1, 2, float("nan")]).nunique()))
t("D.nunique", lambda: drep(cc_u().nunique()), lambda: drep(cc_p().nunique()))

# ---------- drop_duplicates ----------

t("D.drop_duplicates subset", lambda: drep(dd_u().drop_duplicates(subset=["a"])), lambda: drep(dd_p().drop_duplicates(subset=["a"])))
t("D.drop_duplicates keep=last", lambda: drep(dd_u().drop_duplicates(keep="last")), lambda: drep(dd_p().drop_duplicates(keep="last")))
t("S.drop_duplicates", lambda: srep(rpd.Series([1, 1, 2]).drop_duplicates()), lambda: srep(pd.Series([1, 1, 2]).drop_duplicates()))

# ---------- select_dtypes ----------

t("D.select_dtypes", lambda: drep(sd_u().select_dtypes(include=["int64"])), lambda: drep(sd_p().select_dtypes(include=["int64"])))

# ---------- memory_usage ----------

t("S.memory_usage deep", lambda: norm(sd_u()["a"].memory_usage(deep=True)), lambda: norm(sd_p()["a"].memory_usage(deep=True)))
t("D.memory_usage index", lambda: srep(dexp2_u().memory_usage(index=True)), lambda: srep(dexp2_p().memory_usage(index=True)))

# ---------- S.agg list ----------

t("S.agg list", lambda: srep(sagg_u().agg(["sum", "mean"])), lambda: srep(sagg_p().agg(["sum", "mean"])))

# ---------- compare ----------

t("S.compare", lambda: norm((list(rpd.Series([1, 2, 3]).compare(rpd.Series([1, 5, 3])).left), list(rpd.Series([1, 2, 3]).compare(rpd.Series([1, 5, 3])).right))), lambda: norm((list(pd.Series([1, 2, 3]).compare(pd.Series([1, 5, 3])).left), list(pd.Series([1, 2, 3]).compare(pd.Series([1, 5, 3])).right))))
t("D.compare", lambda: (list(cmp1_u().compare(cmp2_u()).left.index), list(cmp1_u().compare(cmp2_u()).right.index)), lambda: (list(cmp1_p().compare(cmp2_p()).left.index), list(cmp1_p().compare(cmp2_p()).right.index)))

# ---------- convert_dtypes ----------
# 架构性差异（7.38 记录，不修）: pandas 3.1.1 convert_dtypes 转为 nullable dtype
# (int→Int64, str→string, float→Float64, bool→boolean)，我方 dtype 体系
# (Rust i64/f64/str) 无 nullable 类型系统，结果保留 int64/float64/str。

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
