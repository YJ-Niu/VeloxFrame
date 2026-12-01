"""163 轮行为对照：R2 dt 检测下沉（apply/构造 dt/td 语义）+ R1 filter 零穿越（dtype 继承）。

对照 pandas 3.1.1（norm 归一：None/nan→'<missing>'、int/float→float、bool 保留）。
用法：.venv/bin/python testing/verify_round163_check.py
"""
import math
import sys
from datetime import date, datetime, timedelta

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
        return v
    if isinstance(v, int):
        return float(v)
    if isinstance(v, str):
        return v
    if isinstance(v, (list, tuple)):
        return [norm(x) for x in v]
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


print("=== R2: 构造 dt/td/混合（Rust 检测后原路径）===")
# dt 列构造（Rust 检测 has_dt=True → 原全扫 → ISO 转换 + datetime64[us]）
t("ctor dt 列 dtype", Series([datetime(2024, 1, 1), datetime(2024, 1, 2)]).dtype,
  str(pd.Series([datetime(2024, 1, 1), datetime(2024, 1, 2)]).dtype), known=True)
t("ctor dt 列 values", list(Series([datetime(2024, 1, 1), datetime(2024, 1, 2)]).values),
  [str(x.date()) for x in pd.Series([datetime(2024, 1, 1), datetime(2024, 1, 2)])],
  known=True)
# date 元素（PyDate isinstance 命中 → 原路径 _to_iso）
t("ctor date 元素", list(Series([date(2024, 1, 1), date(2024, 1, 2)]).values),
  [str(x) for x in pd.Series([date(2024, 1, 1), date(2024, 1, 2)])], known=True)
# timedelta 元素（PyDelta 命中 → 原路径格式化）
t("ctor td 元素 values", list(Series([timedelta(days=1), timedelta(hours=2)]).values),
  [str(x) for x in pd.Series([timedelta(days=1), timedelta(hours=2)])], known=True)
# 纯 int 列（Rust 检测 False → 快路径原 list）
t("ctor int 列", list(Series([1, 2, None]).values), list(pd.Series([1, 2, None])))
t("ctor int 列 dtype", Series([1, 2, None]).dtype, str(pd.Series([1, 2, None]).dtype),
  known=True)
# int 子类/自定义类型（Rust 检测 False → 快路径返回原 list；旧行为=原全扫新 list）
class _MyInt(int):
    pass
t("ctor int 子类", list(Series([_MyInt(1), _MyInt(2)]).values),
  list(pd.Series([1, 2])))
# 混合 int+dt（Rust 检测 has_dt=True → 原路径）
t("ctor int+dt 混合 dtype", Series([1, datetime(2024, 1, 1), 3]).dtype,
  str(pd.Series([1, datetime(2024, 1, 1), 3]).dtype), known=True)
# 空 list / 全 None（快路径）
t("ctor 空 list", list(Series([]).values), list(pd.Series([])))
t("ctor 全 None", list(Series([None, None]).values), list(pd.Series([None, None])),
  known=True)

print("=== R2: apply 结果（dt/td 语义）===")
# apply 返回 int（快路径）
s_i = Series([1, 2, 3])
si_p = pd.Series([1, 2, 3])
t("apply int 结果", list(s_i.apply(lambda x: x * 2).values), list(si_p.apply(lambda x: x * 2)))
t("apply int 结果 dtype", s_i.apply(lambda x: x * 2).dtype, str(si_p.apply(lambda x: x * 2).dtype))
# apply 返回 float
t("apply float 结果", list(s_i.apply(lambda x: x * 1.5).values),
  list(si_p.apply(lambda x: x * 1.5)))
# apply 返回 datetime（Rust 检测 has_dt → 原路径 dt 处理）
t("apply dt 结果 dtype", s_i.apply(lambda x: datetime(2024, 1, x)).dtype,
  str(si_p.apply(lambda x: datetime(2024, 1, x)).dtype), known=True)
t("apply dt 结果 values", list(s_i.apply(lambda x: datetime(2024, 1, x)).values),
  [str(datetime(2024, 1, x).date()) for x in [1, 2, 3]], known=True)
# apply 返回 timedelta
t("apply td 结果 values", list(Series([1, 2]).apply(lambda x: timedelta(hours=x)).values),
  [str(timedelta(hours=x)) for x in [1, 2]], known=True)
# apply 返回 str
t("apply str 结果", list(Series([1, 2]).apply(lambda x: f"v{x}").values),
  list(pd.Series([1, 2]).apply(lambda x: f"v{x}")))

print("=== R1: filter 零穿越（值/索引/dtype 继承）===")
dv = DataFrame({"a": [1, 2, 3, 4], "b": [1.5, 2.5, 3.5, 4.5]})
dp = pd.DataFrame({"a": [1, 2, 3, 4], "b": [1.5, 2.5, 3.5, 4.5]})
fv = dv[dv["a"] > 1]
fp = dp[dp["a"] > 1]
t("filter int 列 values", list(fv["a"].values), fp["a"].tolist())
t("filter float 列 values", list(fv["b"].values), fp["b"].tolist())
t("filter index", list(fv.index), list(fp.index))
t("filter shape", fv.shape, fp.shape)
t("filter dtype a", fv["a"].dtype, str(fp["a"].dtype), known=True)
# 全 False 掩码（空结果）
fv0 = dv[dv["a"] > 10]
fp0 = dp[dp["a"] > 10]
t("filter 空结果 shape", fv0.shape, fp0.shape)
t("filter 空结果 values", list(fv0["a"].values), fp0["a"].tolist())
# 全 True 掩码
fv1 = dv[dv["a"] > 0]
fp1 = dp[dp["a"] > 0]
t("filter 全保留 shape", fv1.shape, fp1.shape)
# 显式 index（_index_explicit=True 分支）
dv2 = DataFrame({"a": [1, 2, 3]}, index=["x", "y", "z"])
dp2 = pd.DataFrame({"a": [1, 2, 3]}, index=["x", "y", "z"])
fv2 = dv2[dv2["a"] > 1]
fp2 = dp2[dp2["a"] > 1]
t("filter 显式 index", list(fv2.index), list(fp2.index))
t("filter 显式 index values", list(fv2["a"].values), fp2["a"].tolist())
# dt 列过滤（R1 dtype 继承修复：datetime64[us] 保留）
ddv = DataFrame({"a": [1, 2, 3], "d": [datetime(2024, 1, 1), datetime(2024, 1, 2), datetime(2024, 1, 3)]})
ddp = pd.DataFrame({"a": [1, 2, 3], "d": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"])})
fddv = ddv[ddv["a"] > 1]
fddp = ddp[ddp["a"] > 1]
t("filter dt 列 dtype 继承", fddv["d"].dtype, str(fddp["d"].dtype))
t("filter dt 列 values", list(fddv["d"].values),
  [str(x.date()) for x in fddp["d"]], known=True)
# list mask（慢路径，非 Series）
fvl = dv[[True, False, True, False]]
fpl = dp[[True, False, True, False]]
t("filter list mask values", list(fvl["a"].values), fpl["a"].tolist())
# 混合 object 列过滤（_col_object_values 按 positions 继承）
mov = DataFrame({"a": [1, 2, 3], "m": [1, "x", None]})
mpp = pd.DataFrame({"a": [1, 2, 3], "m": [1, "x", None]})
fmov = mov[mov["a"] > 1]
fmpp = mpp[mpp["a"] > 1]
t("filter 混合列 dtype", fmov["m"].dtype, str(fmpp["m"].dtype))
t("filter 混合列 values", list(fmov["m"].values), list(fmpp["m"]), known=True)

print("=== R1: 1M 性能冒烟（filter + apply 路径健全性）===")
N = 1000000
big = DataFrame({"a": [i % 10 for i in range(N)], "b": [float(i % 7) for i in range(N)]})
bigp = pd.DataFrame({"a": [i % 10 for i in range(N)], "b": [float(i % 7) for i in range(N)]})
fb = big[big["a"] > 3]
fbp = bigp[bigp["a"] > 3]
print(f"  filter 1M shape: {fb.shape} (expect ({N * 0.6}, 2))")
ab = big["a"].apply(lambda x: x + 1)
print(f"  apply 1M dtype: {ab.dtype}, first: {ab.values[0]}")
t("filter 1M 首行", list(fb["a"].values[:3]), fbp["a"].tolist()[:3])
t("filter 1M shape", fb.shape, fbp.shape)

print(f"\nTOTAL: PASS={PASS} FAIL={FAIL} KNOWN={KNOWN}")
sys.exit(1 if FAIL else 0)
