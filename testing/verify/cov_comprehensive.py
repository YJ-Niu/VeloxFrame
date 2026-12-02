#!/usr/bin/env python3
"""D.cov 一次性综合验证（替代逐列增量）。

Pandas 3.1.1 D.cov 源码级语义（frame.py cov → np.cov / algos.nancorr）:
- 无缺失（notna(mat).all()）: np.cov(mat.T, ddof) → c/(N-ddof)；fact>0 正常，
  fact<=0 → inf(c>0)/-inf(c<0)/nan(c==0)；min_periods>N → 全 NaN。
- 有缺失: nancorr(cov=True) → divisor=nobs-1（ddof≡1）；nobs<minp→NaN；nobs=1→NaN；
  nobs=0(mp=0)→-0.0。
- 全缺失列: 保留（列标签）+ 全 NaN（nobs=0）。
- 字符串列: 非数值→ValueError（两侧一致）；数值字符串→已知差异（pd 计算、我方 ValueError）。
- Inf: 已知差异（pd 缺失分支 isfinite 视 inf 为缺失、我方视 inf 为有效）。

用法: .venv/bin/python testing/verify/cov_comprehensive.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT -> '<missing>'，inf/-inf 保留为字符串，int/float -> float，bool 保留。
"""
import math
import warnings

import pandas as pd
import veloxframe as rpd

warnings.simplefilter("ignore")

FAILS = []


def norm(v):
    """归一化为可比较值（inf/-inf 保留为字符串、None/nan→<missing>）。"""
    if v is None:
        return "<missing>"
    if v is pd.NaT:
        return "<missing>"
    if isinstance(v, bool):
        return v
    if isinstance(v, float):
        if math.isnan(v):
            return "<missing>"
        if v == float("inf"):
            return "inf"
        if v == float("-inf"):
            return "-inf"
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


def drep_n(d):
    """DataFrame 归一为 (index, columns[str], rows[10 位小数容差])。"""
    idx = list(d.index)
    cols = [str(c) for c in d.columns]
    rows = [
        [round(v, 10) if isinstance(v, float) and not math.isnan(v) else v for v in row]
        for row in d.to_numpy().tolist()
    ]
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


# ---------- 数据生成（列数无关，模拟生成器 col_dict） ----------

LETTERS = (
    list("abcdefghijklmnopqrstuvwxyz")
    + ["aa", "bb", "cc", "dd", "ee", "ff", "gg", "hh", "ii", "jj", "kk", "ll",
       "mm", "nn", "oo", "pp", "qq", "rr", "ss", "tt", "uu", "vv", "ww", "xx",
       "yy", "zz"]
    + ["aaa", "bbb", "ccc", "ddd", "eee", "fff", "ggg", "hhh"]
)
assert len(LETTERS) == 60, len(LETTERS)


def mkcol(i, n):
    """列 i（0-based）在 n 行的数据（None 缺失模式、列数无关）。"""
    if i == 0:
        return [float(x) for x in range(1, n + 1)]
    if i == 1:
        v = [float(x) for x in range(1, n + 1)]
        v[2] = None
        return v
    if i == 2:
        return [float(2 * x) for x in range(1, n + 1)]
    if i == 3:
        v = [float(x) for x in range(3, n + 3)]
        v[1] = None
        return v
    if i == 4:
        v = [float(x) for x in range(1, n + 1)]
        v[0] = None
        v[4] = None
        return v
    if i == 5:
        v = [float(x) for x in range(1, n + 1)]
        v[3] = None
        return v
    k = i - 5
    v = [None] * (k + 1) + [float(x) for x in range(k + 3, n + 3)]
    while len(v) < n:
        v.append(float(len(v) + 1))
    return v[:n]


def col_dict(n):
    return {LETTERS[i]: mkcol(i, n) for i in range(n)}


def make_df(mod, d):
    if mod == "pd":
        return pd.DataFrame(d)
    return rpd.DataFrame(d)


def make_df_nomissing(mod, n_cols, n_rows):
    """无缺失 DF（偶数列递增、奇数列递减 → cov 含正负相关，覆盖 inf/-inf）。

    值域取小（0~5 量级），避免大值下 np.dot(BLAS) 与 Python sum 加和次序差
    超过 10 位 round 容差（值越大末位绝对差越大）。
    """
    d = {}
    for i in range(n_cols):
        scale = (i % 5) + 1
        if i % 2 == 0:
            d[LETTERS[i]] = [float(k) / n_rows * scale for k in range(1, n_rows + 1)]
        else:
            d[LETTERS[i]] = [float(n_rows + 1 - k) / n_rows * scale for k in range(1, n_rows + 1)]
    return make_df(mod, d)


# ---------- 测试项 ----------

# 1. 大列数（60 列）混合缺失：has_missing_global → 全体 ddof=1
_d60m = col_dict(60)
t("cov 60列混合缺失 ddof=0",
  lambda: drep_n(make_df("rpd", _d60m).cov(ddof=0)),
  lambda: drep_n(make_df("pd", _d60m).cov(ddof=0)))
t("cov 60列混合缺失 ddof=1",
  lambda: drep_n(make_df("rpd", _d60m).cov(ddof=1)),
  lambda: drep_n(make_df("pd", _d60m).cov(ddof=1)))
t("cov 60列混合缺失 ddof=2",
  lambda: drep_n(make_df("rpd", _d60m).cov(ddof=2)),
  lambda: drep_n(make_df("pd", _d60m).cov(ddof=2)))

# 2. 大列数（60 列）无缺失：用 ddof 参数（含 fact=0/<0 边界）
t("cov 60列无缺失 ddof=0",
  lambda: drep_n(make_df_nomissing("rpd", 60, 60).cov(ddof=0)),
  lambda: drep_n(make_df_nomissing("pd", 60, 60).cov(ddof=0)))
t("cov 60列无缺失 ddof=1",
  lambda: drep_n(make_df_nomissing("rpd", 60, 60).cov(ddof=1)),
  lambda: drep_n(make_df_nomissing("pd", 60, 60).cov(ddof=1)))
t("cov 60列无缺失 ddof=2",
  lambda: drep_n(make_df_nomissing("rpd", 60, 60).cov(ddof=2)),
  lambda: drep_n(make_df_nomissing("pd", 60, 60).cov(ddof=2)))
t("cov 60列无缺失 ddof=60 (fact=0)",
  lambda: drep_n(make_df_nomissing("rpd", 60, 60).cov(ddof=60)),
  lambda: drep_n(make_df_nomissing("pd", 60, 60).cov(ddof=60)))
t("cov 60列无缺失 ddof=61 (fact<0)",
  lambda: drep_n(make_df_nomissing("rpd", 60, 60).cov(ddof=61)),
  lambda: drep_n(make_df_nomissing("pd", 60, 60).cov(ddof=61)))

# 3. 全缺失列 + 数值列：保留列 + 全 NaN
_am = {"a": [1.0, 2.0, 3.0, 4.0], "m": [None, None, None, None]}
t("cov 全缺失列+数值",
  lambda: drep_n(make_df("rpd", _am).cov()),
  lambda: drep_n(make_df("pd", _am).cov()))

# 4. N=1/N=2 ddof 边界
t("cov N=1 ddof=0",
  lambda: drep_n(make_df("rpd", {"a": [1.0], "b": [2.0]}).cov(ddof=0)),
  lambda: drep_n(make_df("pd", {"a": [1.0], "b": [2.0]}).cov(ddof=0)))
t("cov N=1 ddof=1",
  lambda: drep_n(make_df("rpd", {"a": [1.0], "b": [2.0]}).cov(ddof=1)),
  lambda: drep_n(make_df("pd", {"a": [1.0], "b": [2.0]}).cov(ddof=1)))
t("cov N=1 ddof=2",
  lambda: drep_n(make_df("rpd", {"a": [1.0], "b": [2.0]}).cov(ddof=2)),
  lambda: drep_n(make_df("pd", {"a": [1.0], "b": [2.0]}).cov(ddof=2)))
t("cov N=2 ddof=2 (fact=0)",
  lambda: drep_n(make_df("rpd", {"a": [1.0, 2.0], "b": [2.0, 4.0]}).cov(ddof=2)),
  lambda: drep_n(make_df("pd", {"a": [1.0, 2.0], "b": [2.0, 4.0]}).cov(ddof=2)))
t("cov N=2 ddof=3 (fact<0)",
  lambda: drep_n(make_df("rpd", {"a": [1.0, 2.0], "b": [2.0, 4.0]}).cov(ddof=3)),
  lambda: drep_n(make_df("pd", {"a": [1.0, 2.0], "b": [2.0, 4.0]}).cov(ddof=3)))
_nc = {"a": [2.0, 2.0], "b": [1.0, 2.0]}
t("cov N=2 常数列 ddof=2",
  lambda: drep_n(make_df("rpd", _nc).cov(ddof=2)),
  lambda: drep_n(make_df("pd", _nc).cov(ddof=2)))

# 5. min_periods
_mp = {"a": [1.0, 2.0, 3.0, 4.0], "b": [2.0, 4.0, 6.0, 8.0]}
t("cov 无缺失 min_periods=5>N",
  lambda: drep_n(make_df("rpd", _mp).cov(min_periods=5)),
  lambda: drep_n(make_df("pd", _mp).cov(min_periods=5)))
_mp2 = {"a": [1.0, None, 3.0, 4.0], "b": [2.0, 4.0, 6.0, None]}
t("cov 有缺失 min_periods=3",
  lambda: drep_n(make_df("rpd", _mp2).cov(min_periods=3)),
  lambda: drep_n(make_df("pd", _mp2).cov(min_periods=3)))
t("cov 全缺失对 min_periods=0",
  lambda: drep_n(make_df("rpd", {"a": [1.0, 2.0], "m": [None, None]}).cov(min_periods=0)),
  lambda: drep_n(make_df("pd", {"a": [1.0, 2.0], "m": [None, None]}).cov(min_periods=0)))

# 6. 字符串列（两侧一致项；数值字符串为已知差异、不入）
_sv = {"a": [1.0, 2.0, 3.0, 4.0], "s": ["abc", "def", "ghi", "jkl"]}
t("cov 非数值字符串列 ValueError",
  lambda: drep_n(make_df("rpd", _sv).cov()),
  lambda: drep_n(make_df("pd", _sv).cov()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
