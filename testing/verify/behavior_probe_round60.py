"""第六十轮行为对照探针：D.set_index 深度 / S.to_frame name / D.to_records index=False /
S.reindex 缺失标签 / D.from_records index 参数 / DGB.nunique 深度 /
D.stack dropna=False / S.duplicated keep=False / D.reset_index drop /
D.reindex columns 缺失 / gb.get_group / D.set_index drop=False /
D.swaplevel / S.unstack fill_value / D.pivot_table margins / gb.size /
S.to_csv header / D.clip 标量边界。

用法: .venv/bin/python testing/verify/behavior_probe_round60.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
"""

import io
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
        rows = [
            [round(v, 10) if isinstance(v, float) else v for v in row] for row in rows
        ]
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

def si_u():
    return rpd.DataFrame({"a": ["x", "y", "z"], "v": [1.0, 2.0, 3.0]})


def si_p():
    return pd.DataFrame({"a": ["x", "y", "z"], "v": [1.0, 2.0, 3.0]})


def tf_u():
    return rpd.Series([1.0, 2.0], name="orig")


def tf_p():
    return pd.Series([1.0, 2.0], name="orig")


def tr_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def tr_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def rr_u():
    return rpd.Series([1.0, 2.0], index=["a", "b"])


def rr_p():
    return pd.Series([1.0, 2.0], index=["a", "b"])


def fr_u():
    return [{"id": 1, "a": 10.0}, {"id": 2, "a": 20.0}]


def fr_p():
    return [{"id": 1, "a": 10.0}, {"id": 2, "a": 20.0}]


def nun_u():
    return rpd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 1.0, 2.0], "w": [1.0, 2.0, 2.0]})


def nun_p():
    return pd.DataFrame({"g": ["a", "a", "b"], "v": [1.0, 1.0, 2.0], "w": [1.0, 2.0, 2.0]})


def stk_u():
    idx = rpd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")])
    return rpd.DataFrame({"v": [1.0, None, 3.0]}, index=idx)


def stk_p():
    idx = pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")])
    return pd.DataFrame({"v": [1.0, None, 3.0]}, index=idx)


def dup_u():
    return rpd.Series([1.0, 2.0, 1.0, 3.0])


def dup_p():
    return pd.Series([1.0, 2.0, 1.0, 3.0])


def ri_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=["b", "a", "c"])


def ri_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=["b", "a", "c"])


def rc_u():
    return rpd.DataFrame({"a": [1.0], "b": [2.0]})


def rc_p():
    return pd.DataFrame({"a": [1.0], "b": [2.0]})


def gg_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def gg_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def sg_u():
    return rpd.DataFrame({"a": ["x", "y"], "v": [1.0, 2.0]})


def sg_p():
    return pd.DataFrame({"a": ["x", "y"], "v": [1.0, 2.0]})


def swl_u():
    idx = rpd.MultiIndex.from_tuples([("a", "x"), ("b", "y")])
    return rpd.DataFrame({"v": [1.0, 2.0]}, index=idx)


def swl_p():
    idx = pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")])
    return pd.DataFrame({"v": [1.0, 2.0]}, index=idx)


def uns_u():
    idx = rpd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")])
    return rpd.Series([1.0, 2.0, 3.0], index=idx)


def uns_p():
    idx = pd.MultiIndex.from_tuples([("a", "x"), ("a", "y"), ("b", "x")])
    return pd.Series([1.0, 2.0, 3.0], index=idx)


def pt_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b"], "k": ["x", "y", "x"], "v": [1.0, 2.0, 3.0]}
    )


def pt_p():
    return pd.DataFrame(
        {"g": ["a", "a", "b"], "k": ["x", "y", "x"], "v": [1.0, 2.0, 3.0]}
    )


def sz_u():
    return rpd.Series([1.0, 1.0, 2.0, 2.0, 3.0])


def sz_p():
    return pd.Series([1.0, 1.0, 2.0, 2.0, 3.0])


def csv_u():
    return rpd.Series([1.0, 2.0], index=["a", "b"], name="c")


def csv_p():
    return pd.Series([1.0, 2.0], index=["a", "b"], name="c")


def cp_u():
    return rpd.DataFrame({"a": [0.5, 1.5, 2.5, 4.0]})


def cp_p():
    return pd.DataFrame({"a": [0.5, 1.5, 2.5, 4.0]})


# ---------- D.set_index 深度 / S.to_frame name ----------

t("D.set_index", lambda: drep(si_u().set_index("a")), lambda: drep(si_p().set_index("a")))
t("D.set_index drop=False", lambda: drep(si_u().set_index("a", drop=False)), lambda: drep(si_p().set_index("a", drop=False)))
t("S.to_frame name", lambda: drep(tf_u().to_frame(name="x")), lambda: drep(tf_p().to_frame(name="x")))

# ---------- D.to_records index=False / S.reindex 缺失标签 ----------

t("D.to_records index=False", lambda: norm(tr_u().to_records(index=False)), lambda: norm(tr_p().to_records(index=False)))
t("S.reindex missing", lambda: srep(rr_u().reindex(["a", "b", "c"])), lambda: srep(rr_p().reindex(["a", "b", "c"])))

# ---------- D.from_records index / DGB.nunique 深度 ----------

t("D.from_records index", lambda: drep(rpd.DataFrame.from_records(fr_u(), index="id")), lambda: drep(pd.DataFrame.from_records(fr_p(), index="id")))
t("DGB.nunique", lambda: drep(nun_u().groupby("g").nunique()), lambda: drep(nun_p().groupby("g").nunique()))

# ---------- D.stack dropna=False / S.duplicated keep=False ----------

t("D.stack dropna=False", lambda: drep(stk_u().stack(dropna=False)), lambda: drep(stk_p().stack(dropna=False)))
t("S.duplicated keep=False", lambda: srep(dup_u().duplicated(keep=False)), lambda: srep(dup_p().duplicated(keep=False)))

# ---------- D.reset_index drop / D.reindex columns 缺失 ----------

t("D.reset_index drop", lambda: drep(ri_u().reset_index(drop=True)), lambda: drep(ri_p().reset_index(drop=True)))
t("D.reindex columns missing", lambda: drep(rc_u().reindex(columns=["a", "c"])), lambda: drep(rc_p().reindex(columns=["a", "c"])))

# ---------- gb.get_group / D.swaplevel ----------

t("SGB.get_group", lambda: srep(gg_u().groupby([0, 0, 1, 1]).get_group(0)), lambda: srep(gg_p().groupby([0, 0, 1, 1]).get_group(0)))
t("DGB.get_group", lambda: drep(sg_u().groupby("a").get_group("x")), lambda: drep(sg_p().groupby("a").get_group("x")))
t("D.swaplevel", lambda: drep(swl_u().swaplevel(0, 1)), lambda: drep(swl_p().swaplevel(0, 1)))

# ---------- S.unstack fill_value / D.pivot_table margins ----------

t("S.unstack fill_value", lambda: drep(uns_u().unstack(fill_value=0.0)), lambda: drep(uns_p().unstack(fill_value=0.0)))
t("D.pivot_table margins", lambda: drep(pt_u().pivot_table(index="g", columns="k", values="v", margins=True)), lambda: drep(pt_p().pivot_table(index="g", columns="k", values="v", margins=True)))

# ---------- gb.size / S.to_csv header ----------

t("SGB.size", lambda: srep(sz_u().groupby(level=0).size()), lambda: srep(sz_p().groupby(level=0).size()))


def _csv_u():
    buf = io.StringIO()
    csv_u().to_csv(buf, header=False)
    return buf.getvalue()


def _csv_p():
    buf = io.StringIO()
    csv_p().to_csv(buf, header=False)
    return buf.getvalue()


t("S.to_csv header=False", _csv_u, _csv_p)

# ---------- D.clip 标量边界 ----------

t("D.clip scalar", lambda: drep(cp_u().clip(1.0, 3.0)), lambda: drep(cp_p().clip(1.0, 3.0)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
