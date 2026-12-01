"""161 轮行为对照：比较/isin/filter/arith/列访问/构造（B 快路径风险点）。

对照策略：vf vs pandas，norm 归一（None/nan→'<missing>'、int/float→float）。
预存差异（非本轮回归）单独标注；重构语义保持由重构前基线实证保证。
"""
import datetime as dtm

import pandas as pd
import veloxframe as rpd

fails = []
known = []  # 预存差异（记录不修）


def norm(v):
    if isinstance(v, (list, tuple)):
        return [norm(x) for x in v]
    if isinstance(v, dict):
        return {k: norm(x) for k, x in v.items()}
    if v is None:
        return "<missing>"
    if isinstance(v, float) and v != v:
        return "<missing>"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    return v


def _as_list(x):
    if type(x).__name__ == "Series":
        return list(x.values)
    if hasattr(x, "tolist") and not isinstance(x, (list, tuple, dict, str)):
        return x.tolist()
    return x


def t(name, fv, pv):
    fv, pv = _as_list(fv), _as_list(pv)
    fv, pv = norm(fv), norm(pv)
    if fv == pv:
        print("PASS", name)
    else:
        print("DIFF", name)
        print("  vf:", str(fv)[:130])
        print("  pd:", str(pv)[:130])
        fails.append(name)


def t_known(name, fv, pv, why):
    if type(fv).__name__ == "Series":
        fv = list(fv.values)
    if type(pv).__name__ == "Series":
        pv = list(pv.values)
    fv, pv = norm(fv), norm(pv)
    if fv == pv:
        print("PASS", name, "(差异已消失)")
    else:
        print("KNOWN", name, f"[{why}]")
        known.append(name)


def exc_same(name, ff, pf):
    ef = ep = None
    try:
        ff()
    except Exception as e:
        ef = type(e).__name__
    try:
        pf()
    except Exception as e:
        ep = type(e).__name__
    if ef == ep:
        print("PASS", name, "(both", (ef or "ok") + ")")
    else:
        print("DIFF", name, "vf:", ef, "pd:", ep)
        fails.append(name)


# ---------- 3. filter ----------
t(
    "df[bool s 无NA]",
    rpd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})[rpd.Series([True, False, True])].to_dict("list"),
    pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})[pd.Series([True, False, True])].to_dict("list"),
)
t(
    "s[list mask]",
    rpd.Series([1, 2, 3, 4])[[True, False, True, False]],
    pd.Series([1, 2, 3, 4])[[True, False, True, False]],
)
t(
    "s[gt mask 零穿越]",
    rpd.Series([1, 2, 3, 4, 5])[rpd.Series([1, 2, 3, 4, 5]) > 2],
    pd.Series([1, 2, 3, 4, 5])[pd.Series([1, 2, 3, 4, 5]) > 2],
)
ef = ep = None
try:
    rpd.Series([1, 2, 3, 4])[rpd.Series([True, False, None, True])]
except Exception as e:
    ef = type(e).__name__
try:
    pd.Series([1, 2, 3, 4])[pd.Series([True, False, None, True])]
except Exception as e:
    ep = type(e).__name__
if ef != ep:
    print("KNOWN s[bool s 含NA] [预存宽松：vf None→False；pd 抛 ValueError] vf:", ef, "pd:", ep)
    known.append("s[bool s 含NA]")
else:
    print("PASS s[bool s 含NA] (both", (ef or "ok") + ")")

# ---------- 4. arith ----------
t("s+1", rpd.Series([1, 2, None, 3], name="n") + 1, pd.Series([1, 2, None, 3], name="n") + 1)
t("s*2.5", rpd.Series([1, 2, None]) * 2.5, pd.Series([1, 2, None]) * 2.5)
dfa = rpd.DataFrame({"a": [1, 2], "b": [10, 20]})
dfb = pd.DataFrame({"a": [1, 2], "b": [10, 20]})
t("df a+b", dfa["a"] + dfa["b"], dfb["a"] + dfb["b"])
t("s/2", rpd.Series([1, 2, None]) / 2, pd.Series([1, 2, None]) / 2)
t("s-1", rpd.Series([1, 2, None]) - 1, pd.Series([1, 2, None]) - 1)
t("s//2", rpd.Series([1, 2, None]) // 2, pd.Series([1, 2, None]) // 2)
t("s%3", rpd.Series([1, 2, None]) % 3, pd.Series([1, 2, None]) % 3)

# ---------- 5. 列访问 ----------
dfv = rpd.DataFrame({"a": [1, 2, None], "b": ["x", "y", None], "c": [1.5, 2.5, 3.5], "d": [True, False, None]})
dfp = pd.DataFrame({"a": [1, 2, None], "b": ["x", "y", None], "c": [1.5, 2.5, 3.5], "d": [True, False, None]})
for c in "abcd":
    t(f"col {c}", dfv[c].values, dfp[c].values)
print("vf dtypes:", {c: dfv[c].dtype for c in "abcd"})

# ---------- 6. 构造（B 快路径风险点：dt/td/混合/None/tz/tuple/空） ----------
tz = dtm.timezone(dtm.timedelta(hours=8))
cases = [
    ("纯int", [1, 2, None, 3]),
    ("纯float", [1.0, 2.5, None]),
    ("纯str", ["a", "b", None]),
    ("纯bool", [True, False, None]),
    ("int+float混合", [1, 2.5, 3]),
    ("str+int混合", ["a", 1, None]),
    ("datetime", [dtm.datetime(2024, 1, 1), dtm.datetime(2024, 6, 15, 12, 30), None]),
    ("timedelta", [dtm.timedelta(days=1), dtm.timedelta(hours=2, minutes=30), None]),
    ("tz-aware dt", [dtm.datetime(2024, 1, 1, tzinfo=tz), None]),
    ("date", [dtm.date(2024, 1, 1), None]),
    ("tuple输入", (1, 2, None, 3)),
    ("空list", []),
    ("单元素", [42]),
    ("全None", [None, None]),
    ("int子类", [1, True, None]),
]
for name, data in cases:
    s = rpd.Series(data)
    try:
        pv = list(pd.Series(data).values)
    except Exception:
        pv = "EXC"
    t(f"ctor {name}", list(s.values), pv)
    if "datetime" in name or "tz" in name or "date" in name:
        print(f"  {name}: dtype={s.dtype} dt_values={'yes' if s._dt_values is not None else 'no'}")
    if name == "timedelta":
        print(f"  {name}: dtype={s.dtype} td_values={'yes' if s._td_values is not None else 'no'}")

print()
print("TOTAL DIFFS:", len(fails), fails)
print("KNOWN(预存):", len(known), known)
