"""第三十六轮行为对照探针：clip / round / pct_change / diff / rank / idxmax-idxmin /
value_counts / between / replace / nunique / duplicated / corr-cov / query 复合。

用法: .venv/bin/python testing/verify/behavior_probe_round36.py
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


# ---------- fixtures ----------

def cp_u():
    return rpd.Series([0.5, 1.5, 2.5, 4.5, 6.0])


def cp_p():
    return pd.Series([0.5, 1.5, 2.5, 4.5, 6.0])


def c2_u():
    return rpd.DataFrame({"a": [0.5, 1.5, 2.5, 4.5], "b": [1.0, 9.0, 3.0, 0.2]})


def c2_p():
    return pd.DataFrame({"a": [0.5, 1.5, 2.5, 4.5], "b": [1.0, 9.0, 3.0, 0.2]})


def pc_u():
    return rpd.Series([1.0, 2.0, 4.0, None, 8.0])


def pc_p():
    return pd.Series([1.0, 2.0, 4.0, float("nan"), 8.0])


def rk_u():
    return rpd.Series([2.0, 1.0, 2.0, 3.0, None])


def rk_p():
    return pd.Series([2.0, 1.0, 2.0, 3.0, float("nan")])


def rkd_u():
    return rpd.DataFrame({"a": [3.0, 1.0, 2.0], "b": [1.0, 3.0, 2.0]})


def rkd_p():
    return pd.DataFrame({"a": [3.0, 1.0, 2.0], "b": [1.0, 3.0, 2.0]})


def vc_u():
    return rpd.Series(["a", "b", "a", "c", "a", "b"])


def vc_p():
    return pd.Series(["a", "b", "a", "c", "a", "b"])


def rp_u():
    return rpd.Series([1.0, 2.0, 3.0, 2.0])


def rp_p():
    return pd.Series([1.0, 2.0, 3.0, 2.0])


def dpl_u():
    return rpd.DataFrame({"x": [1, 1, 2], "y": [5.0, 5.0, 6.0]})


def dpl_p():
    return pd.DataFrame({"x": [1, 1, 2], "y": [5.0, 5.0, 6.0]})


def nr_u():
    return rpd.Series([1.0, 2.0, None, 1.0])


def nr_p():
    return pd.Series([1.0, 2.0, float("nan"), 1.0])


def cq_u():
    return rpd.DataFrame({"A": [1.0, 2.0, 3.0, 4.0], "B": [2.0, 1.0, 4.0, 3.0]})


def cq_p():
    return pd.DataFrame({"A": [1.0, 2.0, 3.0, 4.0], "B": [2.0, 1.0, 4.0, 3.0]})


# ---------- clip ----------

t("S.clip", lambda: srep(cp_u().clip(1.5, 4.0)), lambda: srep(cp_p().clip(1.5, 4.0)))
t("D.clip lower", lambda: drep(c2_u().clip(lower=1.0)), lambda: drep(c2_p().clip(lower=1.0)))

# ---------- round ----------

t("S.round 2", lambda: srep(rpd.Series([1.005, 2.675, 3.125]).round(2)), lambda: srep(pd.Series([1.005, 2.675, 3.125]).round(2)))
t("D.round 1", lambda: drep(c2_u().round(1)), lambda: drep(c2_p().round(1)))

# ---------- pct_change ----------

t("S.pct_change", lambda: srep(pc_u().pct_change()), lambda: srep(pc_p().pct_change()))
t("S.pct_change fill_method", lambda: pc_u().pct_change(fill_method="pad"), lambda: pc_p().pct_change(fill_method="pad"))

# ---------- diff ----------

t("S.diff 2", lambda: srep(pc_u().diff(2)), lambda: srep(pc_p().diff(2)))

# ---------- rank ----------

t("S.rank first", lambda: srep(rk_u().rank(method="first")), lambda: srep(rk_p().rank(method="first")))
t("S.rank pct", lambda: srep(rk_u().rank(pct=True)), lambda: srep(rk_p().rank(pct=True)))
t("D.rank axis=1", lambda: drep(rkd_u().rank(axis=1)), lambda: drep(rkd_p().rank(axis=1)))

# ---------- idxmax / idxmin ----------

t("S.idxmax", lambda: pc_u().idxmax(), lambda: pc_p().idxmax())
t("S.idxmin", lambda: pc_u().idxmin(), lambda: pc_p().idxmin())

# ---------- value_counts ----------

t("S.value_counts normalize", lambda: srep(vc_u().value_counts(normalize=True)), lambda: srep(vc_p().value_counts(normalize=True)))
t("S.value_counts ascending", lambda: srep(vc_u().value_counts(ascending=True)), lambda: srep(vc_p().value_counts(ascending=True)))

# ---------- between ----------

t("S.between", lambda: srep(cp_u().between(1.5, 4.0)), lambda: srep(cp_p().between(1.5, 4.0)))

# ---------- replace ----------

t("S.replace scalar", lambda: srep(rp_u().replace(2.0, 99.0)), lambda: srep(rp_p().replace(2.0, 99.0)))
t("D.replace dict", lambda: drep(dpl_u().replace({1: 10, 5.0: 50.0})), lambda: drep(dpl_p().replace({1: 10, 5.0: 50.0})))

# ---------- nunique / duplicated ----------

t("S.nunique dropna=False", lambda: nr_u().nunique(dropna=False), lambda: nr_p().nunique(dropna=False))
t("D.duplicated subset", lambda: srep(dpl_u().duplicated(subset=["x"])), lambda: srep(dpl_p().duplicated(subset=["x"])))

# ---------- corr / cov ----------

# 注: method='spearman' 在 pandas 3.1.1 依赖 scipy（venv 无 scipy，pd 侧抛
# ModuleNotFoundError，暂缓）；改 pearson 对照 + spearman 手算单侧校验
t("S.corr spearman", lambda: cq_u()["A"].corr(cq_u()["B"]), lambda: cq_p()["A"].corr(cq_p()["B"]))

def _check_spearman():
    r = cq_u()["A"].corr(cq_u()["B"], method="spearman")
    assert abs(r - 0.6) < 1e-9, f"spearman 手算 0.6, got {r}"

t("S.cov", lambda: cq_u()["A"].cov(cq_u()["B"]), lambda: cq_p()["A"].cov(cq_p()["B"]))
_check_spearman()

# ---------- query 复合 ----------

t("D.query 复合", lambda: drep(cq_u().query("A > 1 and B < 4 or A == 4")), lambda: drep(cq_p().query("A > 1 and B < 4 or A == 4")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
