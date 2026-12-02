"""第二十一轮冒烟：签名 diff + 行为对照（直接运行，非 pytest）。

用法: .venv/bin/python testing/smoke_round21.py
"""
import inspect
import warnings

warnings.filterwarnings("ignore")
import pandas as pd
import veloxframe as rpd

# ---------- 1. 签名 diff ----------


def norm(sig, strict=True):
    out = []
    for p in sig.parameters.values():
        d = "" if p.default is inspect.Parameter.empty else repr(p.default)
        kind = (
            "po"
            if p.kind == inspect.Parameter.POSITIONAL_ONLY
            else "pk"
            if p.kind == inspect.Parameter.POSITIONAL_OR_KEYWORD
            else "*a"
            if p.kind == inspect.Parameter.VAR_POSITIONAL
            else "kw"
            if p.kind == inspect.Parameter.KEYWORD_ONLY
            else "**k"
        )
        out.append(f"{p.name}:{d}" if not strict else f"{p.name}:{kind}:{d}")
    return out


def sig_diff(cls_a, cls_b):
    strict, loose = [], []
    for name in dir(cls_a):
        if name.startswith("_"):
            continue
        ma, mb = getattr(cls_a, name, None), getattr(cls_b, name, None)
        if ma is None or mb is None or not callable(ma) or not callable(mb):
            continue
        try:
            sa, sb = inspect.signature(ma), inspect.signature(mb)
        except (TypeError, ValueError):
            continue
        if norm(sa, True) != norm(sb, True):
            strict.append(name)
        if norm(sa, False) != norm(sb, False):
            loose.append(name)
    return strict, loose


for label, (pa, pb) in {
    "Series": (pd.Series, rpd.Series),
    "DataFrame": (pd.DataFrame, rpd.DataFrame),
}.items():
    s, l = sig_diff(pa, pb)
    print(f"[{label}] strict={len(s)} loose={len(l)}")
    print(f"  loose(名称/默认值差异): {sorted(set(l))}")
    print(f"  strict_only(仅参数种类差异): {sorted(set(s) - set(l))}")
    print()

# ---------- 2. 行为对照 ----------

fails = []


def same(a, b):
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return False
        return all(same(x, y) for x, y in zip(a, b))
    if a is None or b is None:
        try:
            an = a is None or float(a) != a
            bn = b is None or float(b) != b
        except (TypeError, ValueError):
            return a is None and b is None
        return an and bn
    try:
        fa, fb = float(a), float(b)
        if fa != fa and fb != fb:
            return True
        if fa != fa or fb != fb:
            return False
        return abs(fa - fb) <= 1e-9 * max(1.0, abs(fa), abs(fb))
    except (TypeError, ValueError):
        return a == b


def chk(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


def df_cols(df):
    return [list(df[c].values) for c in df.columns]


d1 = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
d2 = rpd.DataFrame({"a": [1, 2], "b": [3, 4]})
s1 = pd.Series({"a": 10.0, "b": 100.0})
s2 = rpd.Series({"a": 10.0, "b": 100.0})

# DF 算术：Series 输入恒按列对齐
chk("DF / Series 列对齐", same(df_cols(d1 / s1), df_cols(d2 / s2)))
chk("DF * Series 列对齐", same(df_cols(d1 * s1), df_cols(d2 * s2)))
# DF 算术：list 输入
chk("DF / list 列对齐", same(df_cols(d1 / [10.0, 100.0]), df_cols(d2 / [10.0, 100.0])))
chk("DF + list", same(df_cols(d1 + [10, 100]), df_cols(d2 + [10, 100])))

# S 比较运算
q1, q2 = pd.Series([1.0, 2.0, 3.0]), rpd.Series([1.0, 2.0, 3.0])
chk("S.eq", same(list(q1.eq(2)), list(q2.eq(2))))
chk("S.lt", same(list(q1.lt(2)), list(q2.lt(2))))

# groupby squeeze 已移除
def _gb(m):
    try:
        m.DataFrame({"a": ["x", "y"], "b": [1, 2]}).groupby("a", squeeze=True)
        return "ok"
    except TypeError:
        return "TypeError"


chk("groupby squeeze→TypeError", _gb(pd) == _gb(rpd))

# rank pct / na_option
r1 = d1.rank(pct=True)
r2 = d2.rank(pct=True)
chk("DF.rank pct", same(df_cols(r1), df_cols(r2)))
da1 = pd.DataFrame({"a": [1.0, None, 3.0]})
da2 = rpd.DataFrame({"a": [1.0, None, 3.0]})
chk("DF.rank na_option=top", same(list(da1.rank(na_option="top")["a"]), list(da2.rank(na_option="top")["a"])))
chk("DF.rank na_option=bottom", same(list(da1.rank(na_option="bottom")["a"]), list(da2.rank(na_option="bottom")["a"])))

# nlargest columns 必需
def _nl(m):
    try:
        m.DataFrame({"a": [1, 2, 3]}).nlargest(2)
        return "ok"
    except TypeError:
        return "TypeError"


chk("nlargest columns 必需", _nl(pd) == _nl(rpd))

# replace method/limit 已移除
def _rep(m):
    try:
        m.DataFrame({"a": [1, 2]}).replace(1, 9, method="pad")
        return "ok"
    except TypeError:
        return "TypeError"


chk("DF.replace method→TypeError", _rep(pd) == _rep(rpd))


def _reps(m):
    try:
        m.Series([1, 2]).replace(1, 9, limit=1)
        return "ok"
    except TypeError:
        return "TypeError"


chk("S.replace limit→TypeError", _reps(pd) == _reps(rpd))

# isetitem loc
def _ii(m):
    df = m.DataFrame({"a": [1, 2], "b": [3, 4]})
    df.isetitem(1, [9, 8])
    return list(df["a"].values)


chk("isetitem loc 位置", _ii(pd) == _ii(rpd))


def _iikw(m):
    try:
        m.DataFrame({"a": [1]}).isetitem(index=0, value=[9])
        return "ok"
    except TypeError:
        return "TypeError"


chk("isetitem index=→TypeError", _iikw(pd) == _iikw(rpd))

# to_html na_rep
h1 = pd.DataFrame({"a": [1.0, None]}).to_html(na_rep="MISS")
h2 = rpd.DataFrame({"a": [1.0, None]}).to_html(na_rep="MISS")
chk("DF.to_html na_rep", h2.count("MISS") == h1.count("MISS") > 0)

# S.to_html: pandas 3.1.1 已移除，veloxframe 同步对齐（双侧 AttributeError）
_gone_p = _gone_u = False
try:
    pd.Series([1.0]).to_html()
except AttributeError:
    _gone_p = True
try:
    rpd.Series([1.0]).to_html()
except AttributeError:
    _gone_u = True
chk("S.to_html 已移除 (对齐 pd 3.1.1)", _gone_p and _gone_u)

# between_time inclusive
ts = ["2024-01-01 09:00", "2024-01-01 09:30", "2024-01-01 10:00"]
t1 = pd.DataFrame({"a": [1, 2, 3]}, index=pd.to_datetime(ts))
t2 = rpd.DataFrame({"a": [1, 2, 3]}, index=rpd.to_datetime(ts))
chk(
    "between_time inclusive=left",
    len(t1.between_time("09:00", "10:00", inclusive="left"))
    == len(t2.between_time("09:00", "10:00", inclusive="left")),
)
chk(
    "between_time inclusive=right",
    len(t1.between_time("09:00", "10:00", inclusive="right"))
    == len(t2.between_time("09:00", "10:00", inclusive="right")),
)

# sample ignore_index
sm1 = pd.DataFrame({"a": list(range(10))}).sample(3, random_state=42, ignore_index=True)
sm2 = rpd.DataFrame({"a": list(range(10))}).sample(3, random_state=42, ignore_index=True)
chk("DF.sample ignore_index", list(sm1.index) == list(sm2.index))
ss1 = pd.Series(list(range(10))).sample(3, random_state=42, ignore_index=True)
ss2 = rpd.Series(list(range(10))).sample(3, random_state=42, ignore_index=True)
chk("S.sample ignore_index", list(ss1.index) == list(ss2.index))

# S.reset_index name
r1x = pd.Series([1, 2], name="v").reset_index(name="orig")
r2x = rpd.Series([1, 2], name="v").reset_index(name="orig")
chk("S.reset_index name", list(r1x.columns) == list(r2x.columns))

# to_sql / from_arrow 参数名
p1 = inspect.signature(pd.DataFrame.to_sql).parameters
p2 = inspect.signature(rpd.DataFrame.to_sql).parameters
chk("DF.to_sql con/index", "con" in p2 and p2["index"].default == p1["index"].default)
q1 = inspect.signature(pd.DataFrame.from_arrow).parameters
q2 = inspect.signature(rpd.DataFrame.from_arrow).parameters
chk("DF.from_arrow data", "data" in q2)

# numeric_only
dn1 = pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "s": ["x", "y", "z", "w"]})
dn2 = rpd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "s": ["x", "y", "z", "w"]})
chk(
    "DF.skew numeric_only",
    list(dn1.skew(numeric_only=True).index) == list(dn2.skew(numeric_only=True).index),
)
chk(
    "DF.idxmax numeric_only",
    list(dn1.idxmax(numeric_only=True).index) == list(dn2.idxmax(numeric_only=True).index),
)
chk(
    "DF.mode numeric_only",
    list(dn1.mode(numeric_only=True).columns) == list(dn2.mode(numeric_only=True).columns),
)
q1s = pd.Series([1.0, 2.0, 3.0, 4.0])
q2s = rpd.Series([1.0, 2.0, 3.0, 4.0])
chk(
    "S.kurt/median/skew kw 调用",
    same(
        [q1s.kurt(numeric_only=True), q1s.median(), q1s.skew()],
        [q2s.kurt(numeric_only=True), q2s.median(), q2s.skew()],
    ),
)

# corrwith
chk(
    "DF.corrwith pearson",
    same(list(d1.corrwith(d1 * 2)), list(d2.corrwith(d2 * 2))),
)

print(f"\nTOTAL FAILS: {len(fails)}")
for f in fails:
    print("  -", f)
