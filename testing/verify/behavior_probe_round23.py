"""第二十三轮行为对照探针：签名已一致的方法，逐项比对 pandas 3.1.1 行为。

用法: .venv/bin/python testing/verify/behavior_probe_round23.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, lambda, lambda)，单行内括号天然平衡，规避多行嵌套括号错误。
归一: None/nan 统一为 '<missing>'，int/float 统一为 float，np 标量走 tolist。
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


def drep(d):
    """DataFrame 归一为 (index, columns, rows)。"""
    idx = list(d.index)
    cols = list(d.columns)
    try:
        rows = d.to_numpy().tolist()
    except Exception as e:
        rows = f"<to_numpy {type(e).__name__}: {e}>"
    return (idx, cols, rows)


def t(name, fa, fb):
    """行为对照: fa/fb 各自返回一侧结果，归一后比较；异常也作为值比较。"""
    def run(f):
        try:
            return f()
        except Exception as e:
            return f"<{type(e).__name__}: {e}>"

    na, nb = norm(run(fa)), norm(run(fb))
    if na != nb:
        print(f"FAIL {name}:\n  pd={na!r}\n  us={nb!r}")
        FAILS.append(name)
    else:
        print(f"PASS {name}")


def g(name, fa, fb):
    """异常类型对照（kwarg 守卫等）。"""
    def kind(f):
        try:
            f()
            return "no-err"
        except TypeError:
            return "TypeError"
        except Exception as e:
            return f"other:{type(e).__name__}"

    ka, kb = kind(fa), kind(fb)
    if ka == kb:
        print(f"PASS {name} ({ka})")
    else:
        print(f"FAIL {name}: pd={ka} us={kb}")
        FAILS.append(name)


# ---------- 数据 ----------
s = lambda: rpd.Series([3.0, 1.0, 2.0], index=["b", "a", "c"])
sp = lambda: pd.Series([3.0, 1.0, 2.0], index=["b", "a", "c"])
d = lambda: rpd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]}, index=["x", "y", "z"])
dp = lambda: pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]}, index=["x", "y", "z"])

# ---------- filter ----------
t("S.filter arg-substring", lambda: list(sp().filter("a").index), lambda: list(s().filter("a").index))
t("S.filter like", lambda: list(sp().filter(like="b").index), lambda: list(s().filter(like="b").index))
t("S.filter regex", lambda: list(sp().filter(regex="^[ab]").index), lambda: list(s().filter(regex="^[ab]").index))
t("S.filter items", lambda: list(sp().filter(items=["a", "c"]).index), lambda: list(s().filter(items=["a", "c"]).index))
t("S.filter cond", lambda: list(sp().filter(cond=pd.Series([True, False, True])).index), lambda: list(s().filter(cond=rpd.Series([True, False, True])).index))
t("S.filter na=True", lambda: list(sp().filter(like="b", na=True).index), lambda: list(s().filter(like="b", na=True).index))
t("S.filter axis=0", lambda: list(sp().filter("a", axis=0).index), lambda: list(s().filter("a", axis=0).index))
ds = lambda: rpd.DataFrame({"a1": [1], "b2": [2], "a3": [3]}, index=["x", "y", "z"])
dsp = lambda: pd.DataFrame({"a1": [1], "b2": [2], "a3": [3]}, index=["x", "y", "z"])
t("D.filter items", lambda: list(dsp().filter(items=["a1", "a3"]).columns), lambda: list(ds().filter(items=["a1", "a3"]).columns))
t("D.filter regex", lambda: list(dsp().filter(regex="^b").columns), lambda: list(ds().filter(regex="^b").columns))
t("D.filter axis=0", lambda: list(dsp().filter(like="y", axis=0).index), lambda: list(ds().filter(like="y", axis=0).index))

# ---------- replace ----------
rs = lambda: rpd.Series([1, 2, 3])
rsp = lambda: pd.Series([1, 2, 3])
t("S.replace scalar", lambda: list(rsp().replace(2, 20).values), lambda: list(rs().replace(2, 20).values))
t("S.replace list", lambda: list(rsp().replace([1, 2], 9).values), lambda: list(rs().replace([1, 2], 9).values))
t("S.replace dict", lambda: list(rsp().replace({1: 10, 2: 20}).values), lambda: list(rs().replace({1: 10, 2: 20}).values))
t("S.replace regex", lambda: list(rsp().replace("1", "x", regex=True).values), lambda: list(rs().replace("1", "x", regex=True).values))
rds = lambda: rpd.DataFrame({"a": [1, 2], "b": [2, 3]})
rdsp = lambda: pd.DataFrame({"a": [1, 2], "b": [2, 3]})
t("D.replace scalar", lambda: drep(rdsp().replace(2, 20)), lambda: drep(rds().replace(2, 20)))
t("D.replace dict", lambda: drep(rdsp().replace({1: 10, 2: 20})), lambda: drep(rds().replace({1: 10, 2: 20})))

# ---------- where / mask ----------
ws = lambda: rpd.Series([1.0, -2.0, 3.0])
wsp = lambda: pd.Series([1.0, -2.0, 3.0])
t("S.where default", lambda: list(wsp().where(wsp() > 0).values), lambda: list(ws().where(ws() > 0).values))
t("S.where other", lambda: list(wsp().where(wsp() > 0, 0).values), lambda: list(ws().where(ws() > 0, 0).values))
t("S.mask other", lambda: list(wsp().mask(wsp() > 0, 9).values), lambda: list(ws().mask(ws() > 0, 9).values))
wds = lambda: rpd.DataFrame({"a": [1, -2], "b": [3, 4]})
wdsp = lambda: pd.DataFrame({"a": [1, -2], "b": [3, 4]})
t("D.where default", lambda: drep(wdsp().where(wdsp() > 0)), lambda: drep(wds().where(wds() > 0)))

# ---------- pivot ----------
pv = lambda: rpd.DataFrame({"foo": ["one", "one", "two", "two"], "bar": ["A", "B", "A", "B"], "baz": [1, 2, 3, 4]})
pvp = lambda: pd.DataFrame({"foo": ["one", "one", "two", "two"], "bar": ["A", "B", "A", "B"], "baz": [1, 2, 3, 4]})
t("D.pivot basic", lambda: drep(pvp().pivot(index="foo", columns="bar", values="baz")), lambda: drep(pv().pivot(index="foo", columns="bar", values="baz")))
t("D.pivot values=list", lambda: drep(pvp().pivot(index="foo", columns="bar", values=["baz"])), lambda: drep(pv().pivot(index="foo", columns="bar", values=["baz"])))

# ---------- merge / join ----------
m1 = lambda: rpd.DataFrame({"key": ["a", "b", "c"], "L": [1, 2, 3]})
m1p = lambda: pd.DataFrame({"key": ["a", "b", "c"], "L": [1, 2, 3]})
m2 = lambda: rpd.DataFrame({"key": ["b", "c", "d"], "R": [20, 30, 40]})
m2p = lambda: pd.DataFrame({"key": ["b", "c", "d"], "R": [20, 30, 40]})
t("D.merge inner", lambda: drep(m1p().merge(m2p(), on="key").sort_index()), lambda: drep(m1().merge(m2(), on="key").sort_index()))
t("D.merge outer", lambda: drep(m1p().merge(m2p(), on="key", how="outer").sort_index()), lambda: drep(m1().merge(m2(), on="key", how="outer").sort_index()))
t("D.join basic", lambda: drep(m1p().join(m2p().set_index("key"), on="key")), lambda: drep(m1().join(m2().set_index("key"), on="key")))

# ---------- reset_index / set_index ----------
ri = lambda: rpd.Series([1, 2, 3], index=["p", "q", "r"])
rip = lambda: pd.Series([1, 2, 3], index=["p", "q", "r"])
t("S.reset_index", lambda: drep(rip().reset_index()), lambda: drep(ri().reset_index()))
si = lambda: rpd.DataFrame({"a": [1, 2], "b": [3, 4]})
sip = lambda: pd.DataFrame({"a": [1, 2], "b": [3, 4]})
t("D.set_index single", lambda: drep(sip().set_index("a")), lambda: drep(si().set_index("a")))
t("D.set_index multi", lambda: drep(sip().set_index(["a", "b"])), lambda: drep(si().set_index(["a", "b"])))
t("D.reset_index drop=True", lambda: drep(sip().set_index("a").reset_index(drop=True)), lambda: drep(si().set_index("a").reset_index(drop=True)))

# ---------- stack ----------
st = lambda: rpd.DataFrame({"A": [1, 2], "B": [3, 4]}, index=["a", "b"])
stp = lambda: pd.DataFrame({"A": [1, 2], "B": [3, 4]}, index=["a", "b"])
t("D.stack", lambda: (list(stp().stack().index), list(stp().stack().values)), lambda: (list(st().stack().index), list(st().stack().values)))

# ---------- sort ----------
sv = lambda: rpd.DataFrame({"a": [2, 1, 3], "b": [9, 8, 7]})
svp = lambda: pd.DataFrame({"a": [2, 1, 3], "b": [9, 8, 7]})
t("D.sort_values multi", lambda: drep(svp().sort_values(["b", "a"])), lambda: drep(sv().sort_values(["b", "a"])))
t("D.sort_values ascending=list", lambda: drep(svp().sort_values(["a", "b"], ascending=[True, False])), lambda: drep(sv().sort_values(["a", "b"], ascending=[True, False])))

# ---------- rename ----------
rn = lambda: rpd.DataFrame({"a": [1], "b": [2]})
rnp = lambda: pd.DataFrame({"a": [1], "b": [2]})
t("D.rename columns", lambda: list(rnp().rename(columns={"a": "x"}).columns), lambda: list(rn().rename(columns={"a": "x"}).columns))
rns = lambda: rpd.Series([1, 2], index=["a", "b"])
rnsrp = lambda: pd.Series([1, 2], index=["a", "b"])
t("S.rename index dict", lambda: list(rnsrp().rename(index={"a": "x"}).index), lambda: list(rns().rename(index={"a": "x"}).index))
t("S.rename string", lambda: rnsrp().rename("nn").name, lambda: rns().rename("nn").name)
t("S.rename_axis string", lambda: rnsrp().rename_axis("lvl").index.name, lambda: rns().rename_axis("lvl").index.name)
t("D.rename_axis columns", lambda: rnp().rename_axis(columns="cols").columns.name, lambda: rn().rename_axis(columns="cols").columns.name)

# ---------- drop ----------
dr = lambda: rpd.Series([1, 2, 3], index=["a", "b", "c"])
drp = lambda: pd.Series([1, 2, 3], index=["a", "b", "c"])
t("S.drop single", lambda: list(drp().drop("a").index), lambda: list(dr().drop("a").index))
t("S.drop list+ignore", lambda: list(drp().drop(["a", "zz"], errors="ignore").index), lambda: list(dr().drop(["a", "zz"], errors="ignore").index))
dd = lambda: rpd.Series([1, 1, 2, 2, 2])
ddp = lambda: pd.Series([1, 1, 2, 2, 2])
t("S.drop_duplicates last", lambda: list(ddp().drop_duplicates(keep="last").values), lambda: list(dd().drop_duplicates(keep="last").values))
t("S.drop_duplicates idx", lambda: (list(ddp().drop_duplicates(ignore_index=True).index), list(ddp().drop_duplicates(ignore_index=True).values)), lambda: (list(dd().drop_duplicates(ignore_index=True).index), list(dd().drop_duplicates(ignore_index=True).values)))
dn = lambda: rpd.DataFrame({"a": [1, None, 3], "b": [None, 2, None]})
dnp = lambda: pd.DataFrame({"a": [1, None, 3], "b": [None, 2, None]})
t("D.dropna how=all", lambda: list(dnp().dropna(how="all").index), lambda: list(dn().dropna(how="all").index))
t("D.dropna subset", lambda: list(dnp().dropna(subset=["a"]).index), lambda: list(dn().dropna(subset=["a"]).index))
t("D.dropna thresh=2", lambda: list(dnp().dropna(thresh=2).index), lambda: list(dn().dropna(thresh=2).index))

# ---------- reindex / interpolate / shift ----------
rx = lambda: rpd.Series([1.0, 2.0], index=[0, 2])
rxp = lambda: pd.Series([1.0, 2.0], index=[0, 2])
t("S.reindex fill_value", lambda: list(rxp().reindex([0, 1, 2], fill_value=-1).values), lambda: list(rx().reindex([0, 1, 2], fill_value=-1).values))
t("S.reindex ffill", lambda: list(rxp().reindex([0, 1, 2, 3], method="ffill").values), lambda: list(rx().reindex([0, 1, 2, 3], method="ffill").values))
ip = lambda: rpd.Series([1.0, None, None, 4.0])
ipp = lambda: pd.Series([1.0, None, None, 4.0])
t("S.interpolate", lambda: list(ipp().interpolate().values), lambda: list(ip().interpolate().values))
sh = lambda: rpd.Series([1, 2, 3])
shp = lambda: pd.Series([1, 2, 3])
t("S.shift negative", lambda: list(shp().shift(-1).values), lambda: list(sh().shift(-1).values))
t("S.shift fill_value", lambda: list(shp().shift(1, fill_value=99).values), lambda: list(sh().shift(1, fill_value=99).values))

# ---------- kwarg 守卫 ----------
g("S.std ddof kw", lambda: pd.Series([1.0, 2, 3]).std(ddof=0), lambda: rpd.Series([1.0, 2, 3]).std(ddof=0))
g("S.kurt bias guard", lambda: pd.Series([1.0, 2, 3]).kurt(bias=1), lambda: rpd.Series([1.0, 2, 3]).kurt(bias=1))

# ---------- groupby ----------
gb = lambda: rpd.Series([1, 2, 3, 4], index=["a", "a", "b", "b"])
gbp = lambda: pd.Series([1, 2, 3, 4], index=["a", "a", "b", "b"])
t("S.groupby level sum", lambda: (list(gbp().groupby(level=0).sum().index), list(gbp().groupby(level=0).sum().values)), lambda: (list(gb().groupby(level=0).sum().index), list(gb().groupby(level=0).sum().values)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
if FAILS:
    print("FAIL 清单:", FAILS)
