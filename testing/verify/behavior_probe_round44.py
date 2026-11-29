"""第四十四轮行为对照探针：mask / gb.fillna-bfill-rank-idxmin / gb.agg 自定义函数 /
S.align-update / D.eval / D.pivot_table / D.melt 参数 / reindex fill_value /
to_dict orient / add_prefix-suffix / S.to_list。

用法: .venv/bin/python testing/verify/behavior_probe_round44.py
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
        rows = [[round(v, 10) if isinstance(v, float) else v for v in row] for row in rows]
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

def m_u():
    return rpd.Series([1.0, 5.0, 10.0, 3.0])


def m_p():
    return pd.Series([1.0, 5.0, 10.0, 3.0])


def md_u():
    return rpd.DataFrame({"a": [1.0, 5.0, 10.0], "b": [2.0, 6.0, 1.0]})


def md_p():
    return pd.DataFrame({"a": [1.0, 5.0, 10.0], "b": [2.0, 6.0, 1.0]})


def gb_u():
    return rpd.DataFrame(
        {
            "g": ["a", "a", "b", "b", "b"],
            "v": [1.0, None, 10.0, None, 30.0],
        }
    )


def gb_p():
    return pd.DataFrame(
        {"g": ["a", "a", "b", "b", "b"], "v": [1.0, float("nan"), 10.0, float("nan"), 30.0]}
    )


def al_u():
    return rpd.Series([1.0, 2.0, 3.0], index=["a", "b", "c"])


def al_p():
    return pd.Series([1.0, 2.0, 3.0], index=["a", "b", "c"])


def al2_u():
    return rpd.Series([4.0, 5.0], index=["b", "d"])


def al2_p():
    return pd.Series([4.0, 5.0], index=["b", "d"])


def pv_u():
    return rpd.DataFrame(
        {
            "g": ["a", "a", "b", "b"],
            "x": ["p", "q", "p", "q"],
            "v": [1.0, 2.0, 3.0, 4.0],
        }
    )


def pv_p():
    return pd.DataFrame({"g": ["a", "a", "b", "b"], "x": ["p", "q", "p", "q"], "v": [1.0, 2.0, 3.0, 4.0]})


def rr_u():
    return rpd.Series([1.0, 2.0], index=["a", "b"])


def rr_p():
    return pd.Series([1.0, 2.0], index=["a", "b"])


# ---------- mask ----------

t("S.mask", lambda: srep(m_u().mask(m_u() > 4, 0.0)), lambda: srep(m_p().mask(m_p() > 4, 0.0)))
t("D.mask", lambda: drep(md_u().mask(md_u() > 3, 0.0)), lambda: drep(md_p().mask(md_p() > 3, 0.0)))

# ---------- gb.fillna / bfill / rank / idxmin ----------

t("gb.fillna", lambda: srep(gb_u().groupby("g")["v"].fillna(99.0)), lambda: srep(gb_p().groupby("g")["v"].fillna(99.0)))
t("gb.bfill", lambda: srep(gb_u().groupby("g")["v"].bfill()), lambda: srep(gb_p().groupby("g")["v"].bfill()))
t("gb.rank", lambda: srep(gb_u().groupby("g")["v"].rank()), lambda: srep(gb_p().groupby("g")["v"].rank()))
t("gb.idxmin", lambda: srep(gb_u().groupby("g")["v"].idxmin()), lambda: srep(gb_p().groupby("g")["v"].idxmin()))

# ---------- gb.agg 自定义函数 ----------

t(
    "gb.agg 自定义函数",
    lambda: srep(gb_u().groupby("g")["v"].agg(lambda x: x.max() - x.min())),
    lambda: srep(gb_p().groupby("g")["v"].agg(lambda x: x.max() - x.min())),
)

# ---------- S.align / update ----------

t("S.align", lambda: [srep(x) for x in al_u().align(al2_u())], lambda: [srep(x) for x in al_p().align(al2_p())])


def upd_u():
    s = rr_u().copy()
    s.update(al2_u())
    return srep(s)


def upd_p():
    s = rr_p().copy()
    s.update(al2_p())
    return srep(s)


t("S.update", upd_u, upd_p)

# ---------- D.eval ----------

t("D.eval", lambda: drep(md_u().eval("a + b")), lambda: drep(md_p().eval("a + b")))

# ---------- D.pivot_table ----------

t("D.pivot_table", lambda: drep(pv_u().pivot_table(values="v", index="g", columns="x", aggfunc="sum")), lambda: drep(pv_p().pivot_table(values="v", index="g", columns="x", aggfunc="sum")))

# ---------- D.melt 参数 ----------

t(
    "D.melt var_name/value_name",
    lambda: drep(md_u().melt(var_name="var", value_name="val")),
    lambda: drep(md_p().melt(var_name="var", value_name="val")),
)

# ---------- reindex fill_value ----------

t("S.reindex fill_value", lambda: srep(rr_u().reindex(["a", "c"], fill_value=9.0)), lambda: srep(rr_p().reindex(["a", "c"], fill_value=9.0)))
t("D.reindex fill_value", lambda: drep(md_u().reindex([0, 3], fill_value=0.0)), lambda: drep(md_p().reindex([0, 3], fill_value=0.0)))

# ---------- to_dict orient ----------

t("D.to_dict list", lambda: md_u().to_dict(orient="list"), lambda: md_p().to_dict(orient="list"))

# ---------- add_prefix / add_suffix ----------

t("S.add_prefix", lambda: srep(m_u().add_prefix("s_")), lambda: srep(m_p().add_prefix("s_")))
t("D.add_suffix", lambda: drep(md_u().add_suffix("_x")), lambda: drep(md_p().add_suffix("_x")))

# ---------- S.to_list ----------

t("S.to_list", lambda: m_u().to_list(), lambda: m_p().to_list())

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
