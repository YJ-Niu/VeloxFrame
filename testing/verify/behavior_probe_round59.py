"""第五十九轮行为对照探针：gb.idxmax / gb.idxmin / D.to_dict orient 变体 /
D/S.get_dtype_counts（pd 3.1.1 已移除，双侧 AttributeError 锁 API 面）/
S.to_frame / D.join left / D.merge on list / D.pivot 深度 / D.diff /
D.pct_change periods=2 / D.sort_index ascending=False / gb.agg dict 深度 /
S.to_json orient / D.to_csv index_label / read_csv nrows。

用法: .venv/bin/python testing/verify/behavior_probe_round59.py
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

def gix_u():
    return rpd.Series([1.0, 5.0, 3.0, 9.0])


def gix_p():
    return pd.Series([1.0, 5.0, 3.0, 9.0])


def td_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0], "b": [3.0, 4.0]}, index=["x", "y"]
    )


def td_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0], "b": [3.0, 4.0]}, index=["x", "y"]
    )


def gdc_u():
    return rpd.DataFrame({"a": [1.0], "b": ["x"]})


def gdc_p():
    return pd.DataFrame({"a": [1.0], "b": ["x"]})


def gdc_s_u():
    return rpd.Series([1.0])


def gdc_s_p():
    return pd.Series([1.0])


def tf_u():
    return rpd.Series([1.0, 2.0], name="c", index=["i", "j"])


def tf_p():
    return pd.Series([1.0, 2.0], name="c", index=["i", "j"])


def jn_u():
    return rpd.DataFrame({"v": [1.0, 2.0]}, index=["a", "b"])


def jn_o_u():
    return rpd.DataFrame({"w": [5.0, 6.0]}, index=["b", "c"])


def jn_p():
    return pd.DataFrame({"v": [1.0, 2.0]}, index=["a", "b"])


def jn_o_p():
    return pd.DataFrame({"w": [5.0, 6.0]}, index=["b", "c"])


def mg_u():
    return rpd.DataFrame({"a": ["x", "x", "y"], "b": [1.0, 2.0, 3.0], "c": [10.0, 20.0, 30.0]})


def mg_o_u():
    return rpd.DataFrame({"a": ["x", "y"], "b": [1.0, 3.0], "d": [100.0, 200.0]})


def mg_p():
    return pd.DataFrame({"a": ["x", "x", "y"], "b": [1.0, 2.0, 3.0], "c": [10.0, 20.0, 30.0]})


def mg_o_p():
    return pd.DataFrame({"a": ["x", "y"], "b": [1.0, 3.0], "d": [100.0, 200.0]})


def pv_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b"], "k": ["x", "y", "x"], "v": [1.0, 2.0, 3.0]}
    )


def pv_p():
    return pd.DataFrame(
        {"g": ["a", "a", "b"], "k": ["x", "y", "x"], "v": [1.0, 2.0, 3.0]}
    )


def df_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 4.0], "b": [1.0, 3.0, 5.0]})


def df_p():
    return pd.DataFrame({"a": [1.0, 2.0, 4.0], "b": [1.0, 3.0, 5.0]})


def pc_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 4.0]})


def pc_p():
    return pd.DataFrame({"a": [1.0, 2.0, 4.0]})


def si_u():
    return rpd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=["b", "a", "c"])


def si_p():
    return pd.DataFrame({"a": [1.0, 2.0, 3.0]}, index=["b", "a", "c"])


def gdict_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0], name="x")


def gdict_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0], name="x")


def tj_u():
    return rpd.Series([1.0, 2.0], index=["a", "b"])


def tj_p():
    return pd.Series([1.0, 2.0], index=["a", "b"])


def csv_u():
    return io.StringIO("a,b\n1,2\n3,4\n5,6")


def csv_p():
    return io.StringIO("a,b\n1,2\n3,4\n5,6")


# ---------- gb.idxmax / gb.idxmin ----------

t("gb.idxmax", lambda: srep(gix_u().groupby([0, 0, 1, 1]).idxmax()), lambda: srep(gix_p().groupby([0, 0, 1, 1]).idxmax()))
t("gb.idxmin", lambda: srep(gix_u().groupby([0, 0, 1, 1]).idxmin()), lambda: srep(gix_p().groupby([0, 0, 1, 1]).idxmin()))

# ---------- D.to_dict orient 变体 ----------

t("D.to_dict records", lambda: norm(td_u().to_dict("records")), lambda: norm(td_p().to_dict("records")))
t("D.to_dict split", lambda: norm(td_u().to_dict("split")), lambda: norm(td_p().to_dict("split")))
t("D.to_dict index", lambda: norm(td_u().to_dict("index")), lambda: norm(td_p().to_dict("index")))

# ---------- get_dtype_counts（pd 3.1.1 已移除） ----------

t("D.get_dtype_counts", lambda: gdc_u().get_dtype_counts(), lambda: gdc_p().get_dtype_counts())
t("S.get_dtype_counts", lambda: gdc_s_u().get_dtype_counts(), lambda: gdc_s_p().get_dtype_counts())

# ---------- S.to_frame / D.join left ----------

t("S.to_frame", lambda: drep(tf_u().to_frame()), lambda: drep(tf_p().to_frame()))
t("D.join left", lambda: drep(jn_u().join(jn_o_u(), how="left")), lambda: drep(jn_p().join(jn_o_p(), how="left")))

# ---------- D.merge on list / D.pivot 深度 ----------

t("D.merge on list", lambda: drep(mg_u().merge(mg_o_u(), on=["a", "b"])), lambda: drep(mg_p().merge(mg_o_p(), on=["a", "b"])))
t("D.pivot", lambda: drep(pv_u().pivot(index="g", columns="k", values="v")), lambda: drep(pv_p().pivot(index="g", columns="k", values="v")))

# ---------- D.diff / D.pct_change periods=2 ----------

t("D.diff", lambda: drep(df_u().diff()), lambda: drep(df_p().diff()))
t("D.pct_change periods=2", lambda: drep(pc_u().pct_change(periods=2)), lambda: drep(pc_p().pct_change(periods=2)))

# ---------- D.sort_index / gb.agg dict 深度 ----------

t("D.sort_index desc", lambda: drep(si_u().sort_index(ascending=False)), lambda: drep(si_p().sort_index(ascending=False)))
t("gb.agg dict", lambda: drep(gdict_u().groupby([0, 0, 1, 1]).agg({"x": "sum"})), lambda: drep(gdict_p().groupby([0, 0, 1, 1]).agg({"x": "sum"})))

# ---------- S.to_json orient / D.to_csv index_label ----------

t("S.to_json records", lambda: tj_u().to_json(orient="records"), lambda: tj_p().to_json(orient="records"))


def _csv_u():
    buf = io.StringIO()
    td_u().to_csv(buf, index_label="id")
    return buf.getvalue()


def _csv_p():
    buf = io.StringIO()
    td_p().to_csv(buf, index_label="id")
    return buf.getvalue()


t("D.to_csv index_label", _csv_u, _csv_p)

# ---------- read_csv nrows ----------

t("read_csv nrows", lambda: drep(rpd.read_csv(csv_u(), nrows=2)), lambda: drep(pd.read_csv(csv_p(), nrows=2)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
