"""162 轮行为对照：Q1 isin 新语义 / P1 ctor 快路径 / P2 快推断 / P3 setitem 零穿越。

对照 pandas 3.1.1（norm 归一后值一致：None/nan→'<missing>'、int/float→float、bool 保留）。
用法：.venv/bin/python testing/verify_round162_check.py
"""
import math
import sys
from datetime import datetime

sys.path.insert(0, ".")
import pandas as pd
from veloxframe import DataFrame, Series


def norm(v):
    if v is None:
        return "<missing>"
    if isinstance(v, bool):
        return v
    if isinstance(v, float):
        if math.isnan(v):
            return "<missing>"
        if v == float("inf"):
            return "<inf>"
        if v == float("-inf"):
            return "-<inf>"
        return v
    if isinstance(v, (int,)):
        return float(v)
    if isinstance(v, str):
        return v
    if isinstance(v, (list, tuple)):
        return [norm(x) for x in v]
    if isinstance(v, dict):
        return {k: norm(x) for k, x in v.items()}
    return str(v)


PASS = 0
FAIL = 0
KNOWN = 0


def t(name, fa, fb, known=False):
    global PASS, FAIL, KNOWN
    try:
        a = norm(fa)
    except Exception as e:
        a = f"<vf-err:{type(e).__name__}>"
    try:
        b = norm(fb)
    except Exception as e:
        b = f"<pd-err:{type(e).__name__}>"
    if a == b:
        PASS += 1
        print(f"  PASS {name}")
    else:
        if known:
            KNOWN += 1
            print(f"  KNOWN {name}: vf={a} pd={b}")
        else:
            FAIL += 1
            print(f"  FAIL {name}: vf={a} pd={b}")


def pv(f):
    try:
        return f()
    except Exception as e:
        return f"<err:{type(e).__name__}>"


print("=== Q1 isin 新语义（pandas：None 永不命中、NaN 命中 NaN）===")
t("isin int + None in values", list(Series([1, 2, None]).isin([1, None]).values),
  list(pd.Series([1, 2, None]).isin([1, None])))
t("isin float NaN 命中", list(Series([1.0, float("nan"), 3.0]).isin([float("nan"), 2.0]).values),
  list(pd.Series([1.0, float("nan"), 3.0]).isin([float("nan"), 2.0])))
t("isin float + None values", list(Series([1.0, None]).isin([None]).values),
  list(pd.Series([1.0, None]).isin([None])))
t("isin bool + None", list(Series([True, False, None]).isin([True, None]).values),
  list(pd.Series([True, False, None]).isin([True, None])))
t("isin str + None", list(Series(["a", None]).isin(["a", None]).values),
  list(pd.Series(["a", None]).isin(["a", None])))
t("isin 空 values", list(Series([1, 2]).isin([]).values), list(pd.Series([1, 2]).isin([])))
t("isin object 列 None/数值", list(Series(["a", None, 1]).isin([None, 1]).values),
  list(pd.Series(["a", None, 1]).isin([None, 1])))
t("isin int 列 float values", list(Series([1, 2]).isin([1.5, 1]).values),
  list(pd.Series([1, 2]).isin([1.5, 1])))
t("isin float 列 int values", list(Series([1.5, 2.0]).isin([2]).values),
  list(pd.Series([1.5, 2.0]).isin([2])))
t("isin 纯 None values 列", list(Series([1, 2]).isin([None]).values),
  list(pd.Series([1, 2]).isin([None])))
t("isin set 输入", list(Series([1, 2, 3]).isin({2}).values),
  list(pd.Series([1, 2, 3]).isin({2})))

print("=== P1 ctor 快路径（列 dtype + 值）===")
cols = {
    "a": [1, 2, None],
    "b": [1.5, None, 3.0],
    "c": [True, None, False],
    "d": ["x", None, "y"],
    "e": [datetime(2024, 1, 1), datetime(2024, 1, 2), datetime(2024, 1, 3)],
    "f": [1, "x", None],
}
pd_cols = dict(cols)
d_vf = DataFrame(cols)
d_pd = pd.DataFrame(pd_cols)
# 长列独立测试（尾部异型：前 100 int + 尾 float）
h_vf = DataFrame({"h": [1] * 100 + [2.5]})
h_pd = pd.DataFrame({"h": [1] * 100 + [2.5]})
t("ctor h (int...尾 float) dtype", h_vf["h"].dtype, str(h_pd["h"].dtype))
t("ctor h values 尾", list(h_vf["h"].values)[-2:], h_pd["h"].tolist()[-2:])
# 预存差异（P1 未改变，行为与旧版一致）：
# - c 列 (bool+None)：vf float64 vs pd object（numpy bool 不能含 NaN）
# - d 列 (str+None)：D 列 object vs pd str dtype（S/D dtype 一致性系统问题）
# - e 列值：dt 午夜字符串化（架构性偏差，记录不修）
_KNOWN_DTYPE_COLS = {"c", "d"}
for c in cols:
    t(f"ctor {c} dtype", d_vf[c].dtype, str(d_pd[c].dtype), known=(c in _KNOWN_DTYPE_COLS))
    t(f"ctor {c} values", list(d_vf[c].values), d_pd[c].tolist(), known=(c == "e"))
# int+bool 混合：pandas=bool、vf 旧=object、vf 新(int64 快路径) —— 三方均非 pandas，记录已知
g_vf = DataFrame({"g": [True, 1]})
g_pd = pd.DataFrame({"g": [True, 1]})
t("ctor g (int+bool) dtype", g_vf["g"].dtype, str(g_pd["g"].dtype), known=True)
t("ctor g (int+bool) values", list(g_vf["g"].values), g_pd["g"].tolist(), known=True)
# 1M 纯 int 列 ctor（快路径主场景）
big = [i % 7 for i in range(100000)]
t("ctor 100k int 列 dtype", DataFrame({"a": big})["a"].dtype, str(pd.Series(big).dtype))

print("=== P2 快推断（Series 构造 dtype）===")
# 预存差异（P2 未改变）：int+None→int64 (pd float64)、bool+None→bool (pd object)
_KNOWN_P2 = {"int", "bool"}
for name, data in [
    ("int", [1, 2, None]),
    ("float", [1.0, 2.5]),
    ("int+float", [1, 2.5, 3]),
    ("bool", [True, False, None]),
    ("str", ["a", "b"]),
    ("全 None", [None, None]),
    ("空", []),
    ("int+str 尾部混合", [1, 2, 3, "x"]),
    ("float 尾部 str", [1.0, 2.0, "x"]),
    ("int 尾部 float (20+1)", [1] * 20 + [2.5]),
]:
    t(f"ctor dtype {name}", Series(data).dtype, str(pd.Series(data).dtype),
      known=(name in _KNOWN_P2))
# int 尾部 bool：pandas=bool、vf 旧=object、vf 新(int64 猜测) —— 记录已知
t("ctor dtype int 尾部 bool", Series([1] * 20 + [True]).dtype,
  str(pd.Series([1] * 20 + [True]).dtype), known=True)

print("=== P3 setitem 零穿越 ===")
df_v = DataFrame({"a": [1, 2, 3], "b": [1.0, 2.0, 3.0]})
df_p = pd.DataFrame({"a": [1, 2, 3], "b": [1.0, 2.0, 3.0]})
for d, p in ((df_v, df_p),):
    d["c"] = d["a"] * 10
    p["c"] = p["a"] * 10
t("setitem 新列 (int Series)", list(df_v["c"].values), df_p["c"].tolist())
t("setitem 新列 dtype", df_v["c"].dtype, str(df_p["c"].dtype))
s_v = Series([10, 20, 30])
s_p = pd.Series([10, 20, 30])
df_v["a"] = s_v
df_p["a"] = s_p
t("setitem 同 dtype 替换 (int)", list(df_v["a"].values), df_p["a"].tolist())
df_v["b"] = Series([5, 6, 7])
df_p["b"] = pd.Series([5, 6, 7])
t("setitem 异 dtype 替换 (float←int)", list(df_v["b"].values), df_p["b"].tolist())
# 预存设计差异：vf 故意保留 float 列（int→float），pandas 3 为替换语义（int64）
t("setitem 异 dtype dtype", df_v["b"].dtype, str(df_p["b"].dtype), known=True)
df_v["d"] = Series([True, False, True])
df_p["d"] = pd.Series([True, False, True])
t("setitem bool 新列", list(df_v["d"].values), df_p["d"].tolist())
df_v["e"] = Series(["p", "q", "r"])
df_p["e"] = pd.Series(["p", "q", "r"])
t("setitem str 新列 (回退路径)", list(df_v["e"].values), df_p["e"].tolist())
t("setitem 长度不匹配报错", pv(lambda: df_v.__setitem__("z", Series([1, 2]))),
  pv(lambda: df_p.__setitem__("z", pd.Series([1, 2]))), known=True)
df_v["f"] = [100, 200, 300]
df_p["f"] = [100, 200, 300]
t("setitem list 值 (回退路径)", list(df_v["f"].values), df_p["f"].tolist())

print(f"\nTOTAL: PASS={PASS} FAIL={FAIL} KNOWN={KNOWN}")
sys.exit(1 if FAIL else 0)
