"""8.81 语义验证：S.ffill/bfill/fillna/dropna/clip + D.copy/clip 改动 vs pandas。

改动背景：6 处快路径改为 Rust 内核 + 零穿越包装（_from_inner），
另修 Series.clip/D.clip int 列 + float 边界的 dtype 截断/崩溃问题
（现按主流库 3.x 提升 float64）。

约定差异（预存，非本轮回归，单独断言 vf 侧行为）：
- vf int 列可含 None 且保持 int64（pandas 同数据为 float64）→ dtype 只验证
  "保持输入 dtype" 或明确的 float64 提升，不与 pandas dtype 直接比。
- vf 仅把 None 当缺失；float 列里的 NaN 是普通值（ffill/bfill/dropna 不动它）。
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


# ---------- 数据（float 列用 None 表示缺失，与 vf 约定一致） ----------
raw_i = [None if i % 5 == 0 else i for i in range(50)]
raw_f = [None if i % 7 == 0 else i * 0.5 for i in range(50)]
raw_str = ["a", None, "c", "d", None, "f"]
pdsi = pds.Series(raw_i)
pdsf = pds.Series(raw_f)
pdsstr = pds.Series(raw_str)
svi = pd.Series(raw_i)
svf = pd.Series(raw_f)
svstr = pd.Series(raw_str)

print("== Series.fillna ==")
svv_cases = [
    ("int+int", svi, pdsi, 0),
    ("int+float(upcast)", svi, pdsi, 2.5),
    ("float+float", svf, pdsf, 0.0),
    ("无缺失 int", pd.Series(list(range(20))), pds.Series(list(range(20))), 3),
]
for name, vf, pp, val in svv_cases:
    r_vf = vf.fillna(val)
    r_pd = pp.fillna(val)
    sv(f"fillna[{name}]", r_vf, r_pd)
    if "upcast" in name:
        check(f"fillna[{name}].dtype", str(r_vf.dtype), "float64")
        check(f"fillna[{name}].pd_dtype", str(r_pd.dtype), "float64")
    else:
        # 保持输入 dtype（vf 约定：int 列含 None 仍 int64）
        check(f"fillna[{name}].dtype_kept", str(r_vf.dtype), str(vf.dtype))
    check(f"fillna[{name}].index", list(r_vf.index), list(r_pd.index))

print("== Series.ffill / bfill ==")
for name, vf, pp in [("int", svi, pdsi), ("float", svf, pdsf)]:
    for op in ("ffill", "bfill"):
        sv(f"{op}[{name}]", getattr(vf, op)(), getattr(pp, op)())
        sv(f"{op}[{name}].limit=2", getattr(vf, op)(limit=2), getattr(pp, op)(limit=2))
        check(f"{op}[{name}].dtype_kept", str(getattr(vf, op)().dtype), str(vf.dtype))
# limit_area → Python 回退路径
sv("ffill.limit_area=inside", svi.ffill(limit=2, limit_area="inside"),
   pdsi.ffill(limit=2, limit_area="inside"))
sv("bfill.limit_area=outside", svi.bfill(limit=2, limit_area="outside"),
   pdsi.bfill(limit=2, limit_area="outside"))
# NaN 约定: float 列里 NaN 是值，ffill/bfill/dropna 不动它（vf 预存约定）
snan = pd.Series([1.0, float("nan"), 3.0, None])
check("NaN约定.ffill", vals(snan.ffill()), [1.0, None, 3.0, 3.0])
check("NaN约定.bfill", vals(snan.bfill()), [1.0, None, 3.0, None])  # 末位 None 无后继有效值，bfill 不填
check("NaN约定.dropna", vals(snan.dropna()), [1.0, None, 3.0])

print("== Series.dropna ==")
for name, vf, pp in [("int", svi, pdsi), ("float", svf, pdsf)]:
    r_vf = vf.dropna()
    sv(f"dropna[{name}]", r_vf, pp.dropna())
    check(f"dropna[{name}].index", list(r_vf.index), list(pp.dropna().index))
    sv(f"dropna[{name}].ignore_index", vf.dropna(ignore_index=True),
       pp.dropna(ignore_index=True))
    check(f"dropna[{name}].dtype_kept", str(r_vf.dtype), str(vf.dtype))
# 无缺失：返回副本而非原对象
full = pd.Series(list(range(10)))
r = full.dropna()
check("dropna[无缺失].is_copy", r is not full and list(r.values) == list(full.values), True)
# inplace
si_in = pd.Series([1, None, 3, None, 5])
out = si_in.dropna(inplace=True)
check("dropna(inplace).ret", out, None)
check("dropna(inplace).values", vals(si_in), [1, 3, 5])
check("dropna(inplace).index", list(si_in.index), [0, 2, 4])
# 全缺失
sv("dropna[全缺失]", pd.Series([None, None]), pds.Series([None, None]))
# str 列（回退路径不变）
sv("dropna[str]", svstr.dropna(), pdsstr.dropna())

print("== Series.clip ==")
sc_i = pd.Series([1, 2, 3, 4, 5])
sc_pd = pds.Series([1, 2, 3, 4, 5])
for name, kw, exp_dtype in [
    ("int界", dict(lower=2, upper=4), "int64"),
    ("float界(upcast)", dict(lower=2.5, upper=4.5), "float64"),
    ("单侧下int", dict(lower=2), "int64"),
    ("单侧下float", dict(lower=2.5), "float64"),
    ("单侧上", dict(upper=4), "int64"),
    ("无界", dict(), "int64"),
]:
    r_vf = sc_i.clip(**kw)
    r_pd = sc_pd.clip(**kw)
    sv(f"Sclip[{name}]", r_vf, r_pd)
    check(f"Sclip[{name}].dtype", str(r_vf.dtype), exp_dtype)
    check(f"Sclip[{name}].pd_dtype", str(r_pd.dtype), exp_dtype)
# 含 None
scm = pd.Series([1, None, 3, 4, None])
scm_pd = pds.Series([1, None, 3, 4, None])
sv("Sclip[含None].float界", scm.clip(2.5, 3.5), scm_pd.clip(2.5, 3.5))
check("Sclip[含None].float界.dtype", str(scm.clip(2.5, 3.5).dtype), "float64")
sv("Sclip[含None].int界", scm.clip(2, 3), scm_pd.clip(2, 3))
# float 列 + int 界（内核 flag 路径）
scf = pd.Series([1.0, 2.0, 3.0, 4.0])
sv("Sclip[float列int界]", scf.clip(2, 3), pds.Series([1.0, 2.0, 3.0, 4.0]).clip(2, 3))
check("Sclip[float列int界].dtype", str(scf.clip(2, 3).dtype), "float64")
# inplace
sci_in = pd.Series([1, 5, 9])
out = sci_in.clip(2, 4, inplace=True)
check("Sclip(inplace).ret", out is sci_in, True)
check("Sclip(inplace).values", vals(sci_in), [2, 4, 4])

print("== DataFrame.copy ==")
raw_df = {
    "a": [1, None, 3, 4],
    "b": [1.5, 2.5, None, 4.5],
    "c": ["x", "y", None, "z"],
}
pddf = pds.DataFrame(raw_df)
vdf = pd.DataFrame(raw_df)

cd = vdf.copy()
check("copy(deep).shape", list(cd.shape), list(pddf.shape))
sv("copy(deep).a", cd["a"], pddf["a"])
sv("copy(deep).b", cd["b"], pddf["b"])
check("copy(deep).c", pvals(cd["c"]), pvals(pddf["c"]))
check("copy(deep).index", list(cd.index), list(pddf.index))
check("copy(deep).columns", list(cd.columns), list(pddf.columns))
# 深拷贝独立性：改副本不影响原件
cd["a"] = pd.Series([9, 9, 9, 9])
check("copy(deep).independent", vals(vdf["a"]), [1, None, 3, 4])
# 索引名独立
vi2 = vdf.copy()
vi2.index.name = "tag"
check("copy(deep).index_name_indep", vdf.index.name, None)
# 浅拷贝
cs = vdf.copy(deep=False)
check("copy(shallow).values", vals(cs["a"]), [1, None, 3, 4])
# 非默认索引
vdf_idx = pd.DataFrame({"a": [1, 2, 3]}, index=[10, 20, 30])
cd_idx = vdf_idx.copy()
check("copy(deep).custom_index", list(cd_idx.index), [10, 20, 30])

print("== DataFrame.clip ==")
raw_clip = {
    "x": list(range(20)),
    "y": [i * 0.5 for i in range(20)],
    "z": [None if i % 4 == 0 else i for i in range(20)],
}
pdc = pds.DataFrame(raw_clip)
vdc = pd.DataFrame(raw_clip)

for name, kw in [
    ("int界", dict(lower=3, upper=15)),
    ("float界(x列upcast)", dict(lower=2.5, upper=14.5)),
    ("单侧下", dict(lower=5)),
    ("单侧上", dict(upper=10)),
    ("无界", dict()),
]:
    r_vf = vdc.clip(**kw)
    r_pd = pdc.clip(**kw)
    for col in raw_clip:
        sv(f"Dclip[{name}].{col}", r_vf[col], r_pd[col])
    check(f"Dclip[{name}].index", list(r_vf.index), list(r_pd.index))
    if "upcast" in name:
        check(f"Dclip[{name}].x.dtype", str(r_vf["x"].dtype), "float64")
        check(f"Dclip[{name}].y.dtype_kept", str(r_vf["y"].dtype), "float64")

# list 边界 → Python 回退路径（按列广播，手工期望值）
lo = [1, 2, 3]
hi = [10, 12, 14]
r_vf_l = vdc.clip(lo, hi)
for i, col in enumerate(raw_clip):
    got = vals(r_vf_l[col])
    want = [
        None if v is None else min(max(v, lo[i]), hi[i])
        for v in pvals(pdc[col])
    ]
    check(f"Dclip[list界].{col}", got, want)

# inplace
vdc2 = pd.DataFrame(raw_clip)
out = vdc2.clip(3, 15, inplace=True)
check("Dclip(inplace).ret", out is vdc2, True)
sv("Dclip(inplace).x", vdc2["x"], pdc.clip(3, 15)["x"])
sv("Dclip(inplace).z", vdc2["z"], pdc.clip(3, 15)["z"])

print(f"\n{len(PASSES)} PASS / {len(FAILS)} FAIL")
if FAILS:
    print("FAILS:", FAILS)
    raise SystemExit(1)
print("ALL PASS")
