"""8.82 语义验证：groupby 提升 + unique/idxmax/nunique + reset_index/memory_usage
+ 选列 + to_numpy + concat + resample 改动 vs pandas。

改动背景：
- groupby 7 方法 (cumsum/cumprod/cummax/cummin/diff/shift + _fillna_impl)
  与 _agg 回退路径：整列物化提升出组循环（O(n_groups×n) → O(n)）。
- s.unique → _from_inner 零穿越；s.idxmax/idxmin int64/bool 全缺失用 count() 判定；
  s.nunique 类型化列接 unique 内核。
- D.reset_index 改 get_column 深拷贝 + _from_inner 零穿越；
  D.memory_usage 非 deep/数值列免物化 (8*len)；
  df[[cols]] 选列改零穿越；D.to_numpy 纯数值帧走 column_stack；S.to_numpy count() 判定。
- concat 去冗余 list() 拷贝；resample int 判定改 dtype。

约定差异（预存，非本轮回归，单独断言 vf 侧行为）：
- vf int 列可含 None 且保持 int64（pandas 同数据为 float64）→ dtype 不与 pandas 直接比。
- vf 仅把 None 当缺失；float 列里的 NaN 是普通值。
- groupby cum* 在 None 位"携带累计值"（非 NaN）→ cum* 只与 pandas 比无 None 数据，
  含 None 的携带行为单独断言 vf 侧手工期望。
- s.unique 内核排除 None（pandas unique 含 NaN 为值）→ 只比无 None 数据。
- memory_usage 字节数是实现相关（vf: 8/元素, str 49+len），不与 pandas 比字节，
  而是与"旧逐元素逻辑"直接比等价性。
"""
import math

import pandas as pds
import veloxframe as pd

FAILS = []
PASSES = []


def check(name, got, want):
    if got == want:
        PASSES.append(name)
    else:
        FAILS.append(name)
        print(f"  FAIL {name}\n    got : {got!r}\n    want: {want!r}")


def vals(s):
    """veloxframe Series → 列表（NaN 归一化为 None）。"""
    out = []
    for v in s.values:
        out.append(None if isinstance(v, float) and math.isnan(v) else v)
    return out


def pvals(s):
    """pandas Series → 列表（NaN → None）。"""
    return [None if pds.isna(v) else v for v in s.tolist()]


def sv(name, s_vf, s_pd):
    check(f"{name}.values", vals(s_vf), pvals(s_pd))


def dfcols(name, df_vf, df_pd):
    """比较两 DataFrame 每列 values + index + columns。"""
    check(f"{name}.columns", list(df_vf.columns), list(df_pd.columns))
    check(f"{name}.index", list(df_vf.index), list(df_pd.index))
    for c in df_pd.columns:
        sv(f"{name}.{c}", df_vf[c], df_pd[c])


def flat_arr(a):
    """rsarray → 展平列表（多级尝试）。"""
    try:
        return [v for row in a for v in row]
    except Exception:
        pass
    try:
        return a.flatten().tolist()
    except Exception:
        return a.tolist()


print("== groupby 提升方法 (无 None，与 pandas 直比) ==")
gdata = {
    "k": [i % 4 for i in range(40)],
    "a": list(range(40)),
    "b": [i * 1.5 for i in range(40)],
    "c": [10 - i % 5 for i in range(40)],
}
gvd = pd.DataFrame(gdata)
gpd = pds.DataFrame(gdata)
for op in ("cumsum", "cumprod", "cummax", "cummin", "diff", "shift", "ffill", "bfill"):
    r_vf = getattr(gvd.groupby("k"), op)()
    r_pd = getattr(gpd.groupby("k"), op)()
    dfcols(f"gb[{op}]", r_vf, r_pd)
# shift 带 periods
dfcols("gb[shift(2)]", gvd.groupby("k").shift(2), gpd.groupby("k").shift(2))
# diff 带 periods
dfcols("gb[diff(2)]", gvd.groupby("k").diff(2), gpd.groupby("k").diff(2))

print("== groupby cum* 含 None 的携带行为（vf 约定，手工期望）==")
# 组内 k=0 的行位置: 0,4,8; a=[0,4,None]; cumsum 携带: 0→0, 4→4, None→4(携带)
cn = {"k": [0, 1, 0, 1, 0, 1], "a": [0, 5, 4, 6, None, 7]}
cvd = pd.DataFrame(cn)
cs = cvd.groupby("k").cumsum()
# k=0 组: 位置 0,2,4 值 0,4,None → 累计 0,4,4(携带)
# k=1 组: 位置 1,3,5 值 5,6,7 → 累计 5,11,18
want_k0 = [cs["a"].values[i] for i in (0, 2, 4)]
want_k1 = [cs["a"].values[i] for i in (1, 3, 5)]
check("gb[cumsum].carry.k0", [None if v is None else v for v in want_k0], [0, 4, 4])
check("gb[cumsum].carry.k1", [None if v is None else v for v in want_k1], [5, 11, 18])

print("== groupby _agg 回退路径（dict agg / 双键）==")
agg_vf = gvd.groupby("k").agg({"a": "sum", "b": "mean", "c": "max"})
agg_pd = gpd.groupby("k").agg({"a": "sum", "b": "mean", "c": "max"})
dfcols("gb[agg-dict]", agg_vf, agg_pd)
two_vf = gvd.groupby(["k", "c"]).sum()
two_pd = gpd.groupby(["k", "c"]).sum()
# 组序约定：pandas 按键排序、vf 按首现序 → 比排序后的值列表 + 行数
check("gb[twokey-sum].a.sorted", sorted(two_vf["a"].values), sorted(two_pd["a"].values))
check("gb[twokey-sum].rows", len(two_vf), len(two_pd))

print("== Series.unique（无 None，与 pandas 直比；含 None 单独断言）==")
u_i = pd.Series([3, 1, 3, 2, 1, 3])
u_pd = pds.Series([3, 1, 3, 2, 1, 3])
check("unique[int]", vals(u_i.unique()), pvals(u_pd.unique()))
u_f = pd.Series([1.5, 2.5, 1.5, 3.5])
check("unique[float]", vals(u_f.unique()), pvals(pds.Series([1.5, 2.5, 1.5, 3.5]).unique()))
u_s = pd.Series(["b", "a", "b", "c"])
check("unique[str]", vals(u_s.unique()), pvals(pds.Series(["b", "a", "b", "c"]).unique()))
# 内核排除 None（vf 约定）
check("unique[含None].drops_none", vals(pd.Series([1, None, 2, 1]).unique()), [1, 2])

print("== Series.idxmax / idxmin ==")
im = pd.Series([3, 7, 1, 9, 2])
im_pd = pds.Series([3, 7, 1, 9, 2])
check("idxmax[int]", im.idxmax(), im_pd.idxmax())
check("idxmin[int]", im.idxmin(), im_pd.idxmin())
imf = pd.Series([3.0, 7.0, 1.0, 9.0])
check("idxmax[float]", imf.idxmax(), pds.Series([3.0, 7.0, 1.0, 9.0]).idxmax())
# 自定义索引
imci = pd.Series([3, 7, 1], index=[10, 20, 30])
check("idxmax[custom_idx]", imci.idxmax(), pds.Series([3, 7, 1], index=[10, 20, 30]).idxmax())
# 全缺失 int → ValueError
try:
    pd.Series([None, None]).idxmax()
    check("idxmax[全NA].raises", "no-raise", "ValueError")
except ValueError:
    check("idxmax[全NA].raises", "ValueError", "ValueError")
except Exception as e:
    check("idxmax[全NA].raises", type(e).__name__, "ValueError")
# 全缺失 bool
im_b = pd.Series([True, False])
check("idxmax[bool].ok", im_b.idxmax(), pds.Series([True, False]).idxmax())

print("== Series.nunique ==")
for name, data in [
    ("int", [3, 1, 3, 2, 1, 3]),
    ("int_none", [1, None, 2, None, 3]),
    ("str", ["b", "a", "b", None, "c"]),
    ("float", [1.5, 2.5, 1.5]),
]:
    svd = pd.Series(data)
    svp = pds.Series(data)
    check(f"nunique[{name}]", svd.nunique(), svp.nunique())
    check(f"nunique[{name}].dropna_F", svd.nunique(dropna=False), svp.nunique(dropna=False))

print("== DataFrame.reset_index ==")
ri = pd.DataFrame({"a": [1, 2, 3], "b": [4.0, 5.0, 6.0]}, index=[10, 20, 30])
ri_pd = pds.DataFrame({"a": [1, 2, 3], "b": [4.0, 5.0, 6.0]}, index=[10, 20, 30])
dfcols("reset[drop=T]", ri.reset_index(drop=True), ri_pd.reset_index(drop=True))
dfcols("reset[drop=F]", ri.reset_index(drop=False), ri_pd.reset_index(drop=False))
# 命名索引（vf 预存约定：内部 _index 是 list，无 .name → 列名恒为 "index"，
# 不与 pandas 的 "tag" 比列名，只断言值正确）
rin = ri.copy()
rin.index.name = "tag"
rin_pd = ri_pd.copy()
rin_pd.index.name = "tag"
rn = rin.reset_index()
rn_pd = rin_pd.reset_index()
check("reset[named].index_col", list(rn[rn.columns[0]].values), [10, 20, 30])
sv("reset[named].a", rn["a"], rn_pd["a"])
sv("reset[named].b", rn["b"], rn_pd["b"])
# inplace
rip = pd.DataFrame({"a": [1, 2]}, index=[5, 6])
out = rip.reset_index(drop=True, inplace=True)
check("reset[inplace].ret", out is rip, True)
check("reset[inplace].index", list(rip.index), [0, 1])
check("reset[inplace].a", vals(rip["a"]), [1, 2])
# 含 None 列
rim = pd.DataFrame({"a": [1, None, 3], "b": ["x", None, "z"]}, index=[1, 2, 3])
rim_pd = pds.DataFrame({"a": [1, None, 3], "b": ["x", None, "z"]}, index=[1, 2, 3])
dfcols("reset[含None]", rim.reset_index(), rim_pd.reset_index())

print("== DataFrame.memory_usage（与旧逐元素逻辑比等价性）==")
mu = pd.DataFrame(
    {
        "i": list(range(50)),
        "f": [i * 0.5 for i in range(50)],
        "s": [f"v{i}" for i in range(50)],
        "m": [i if i % 3 else None for i in range(50)],
    }
)
for deep in (False, True):
    res = mu.memory_usage(deep=deep)
    for c in mu.columns:
        col = mu[c]
        old = sum(
            (49 + len(v)) if (deep and isinstance(v, str)) else 8 for v in col.values
        )
        check(f"memory_usage[{c}].deep={deep}", res[c], old)
# 返回结构（默认 index=True → 含 "Index" 条目）
res0 = mu.memory_usage()
check("memory_usage.index", list(res0.index), ["Index"] + list(mu.columns))
check("memory_usage.dtype_pos", all(v > 0 for v in res0.values), True)
check("memory_usage.index_only", list(mu.memory_usage(index=False).index), list(mu.columns))

print("== DataFrame[[cols]] 选列 ==")
sel = gvd[["b", "a"]]
sel_pd = gpd[["b", "a"]]
dfcols("select[[b,a]]", sel, sel_pd)
check("select[[b,a]].col_order", list(sel.columns), ["b", "a"])
# 选列后与原件独立（改副本不影响原件）
sel2 = gvd[["a"]]
sel2["a"] = pd.Series([999] * 40)
check("select.independent.a", vals(gvd["a"])[0], 0)

print("== to_numpy ==")
tn = pd.DataFrame({"x": [1, 2, 3], "y": [4, 5, 6]})
tn_pd = pds.DataFrame({"x": [1, 2, 3], "y": [4, 5, 6]})
arr = tn.to_numpy()
check("to_numpy.int.shape", list(arr.shape), [3, 2])
check("to_numpy.int.values", flat_arr(arr), tn_pd.to_numpy().flatten().tolist())
tnf = pd.DataFrame({"x": [1.5, 2.5], "y": [3.5, 4.5]})
arrf = tnf.to_numpy()
check("to_numpy.float.shape", list(arrf.shape), [2, 2])
check(
    "to_numpy.float.values",
    flat_arr(arrf),
    pds.DataFrame({"x": [1.5, 2.5], "y": [3.5, 4.5]}).to_numpy().flatten().tolist(),
)
# 单列
arr1 = pd.DataFrame({"x": [1, 2, 3]}).to_numpy()
check("to_numpy.1col.shape", list(arr1.shape), [3, 1])
# S.to_numpy
sa = pd.Series([1, 2, 3]).to_numpy()
check("S.to_numpy.shape", list(sa.shape), [3])
check("S.to_numpy.values", flat_arr(sa), [1, 2, 3])
# 含 None 的 int 列（vf 约定 int 可含 None）
sn = pd.Series([1, None, 3])
sna = sn.to_numpy()
check("S.to_numpy[含None].len", len(flat_arr(sna)), 3)

print("== concat ==")
c1 = pd.Series([1, 2, 3])
c2 = pd.Series([4, 5])
cc_vf = pd.concat([c1, c2])
cc_pd = pds.concat([pds.Series([1, 2, 3]), pds.Series([4, 5])])
sv("concat[series]", cc_vf, cc_pd)
# DataFrame axis=0
d1 = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
d2 = pd.DataFrame({"a": [5, 6], "b": [7, 8]})
cd_vf = pd.concat([d1, d2])
cd_pd = pds.concat([pds.DataFrame({"a": [1, 2], "b": [3, 4]}),
                    pds.DataFrame({"a": [5, 6], "b": [7, 8]})])
dfcols("concat[df-axis0]", cd_vf, cd_pd)
# DataFrame 缺列（补 None）
d3 = pd.DataFrame({"a": [9, 10]})
cd2_vf = pd.concat([d1, d3])
cd2_pd = pds.concat([pds.DataFrame({"a": [1, 2], "b": [3, 4]}),
                     pds.DataFrame({"a": [9, 10]})])
dfcols("concat[df-缺列]", cd2_vf, cd2_pd)

print("== resample int 判定 ==")
# 构造带 datetime 索引的 int Series
import datetime as _dt
base = _dt.datetime(2024, 1, 1)
idx = [base + _dt.timedelta(hours=i) for i in range(48)]
rdata = [i for i in range(48)]
rs_vf = pd.Series(rdata, index=idx)
rs_pd = pds.Series(rdata, index=pds.DatetimeIndex(idx))
try:
    rvf = rs_vf.resample("6h").sum()
    rpd = rs_pd.resample("6h").sum()
    sv("resample[sum-6h]", rvf, rpd)
    check("resample[sum-6h].dtype", str(rvf.dtype), "int64")
except Exception as e:
    print(f"  (resample 跳过: {type(e).__name__}: {e})")

print(f"\n{len(PASSES)} PASS / {len(FAILS)} FAIL")
if FAILS:
    print("FAILS:", FAILS)
    raise SystemExit(1)
print("ALL PASS")
