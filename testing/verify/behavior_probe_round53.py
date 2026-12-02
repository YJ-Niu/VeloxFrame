"""第五十三轮行为对照探针：S.iat / D.loc 切片 / D.at / S.iloc step / D.iloc 2D /
D.where axis=1 / D.mask DataFrame cond / S.bfill limit / D.ffill limit /
S.replace dict / D.replace to_value / read_csv na_values / read_csv thousands /
to_csv index_label / D.join right / D.merge sort / gb.indices label / S.reindex_like。

用法: .venv/bin/python testing/verify/behavior_probe_round53.py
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

def iat_u():
    return rpd.Series([10.0, 20.0, 30.0])


def iat_p():
    return pd.Series([10.0, 20.0, 30.0])


def loc_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0]}, index=["a", "b", "c"]
    )


def loc_p():
    return pd.DataFrame(
        {"a": [1.0, 2.0, 3.0], "b": [4.0, 5.0, 6.0]}, index=["a", "b", "c"]
    )


def at_u():
    return rpd.DataFrame(
        {"a": [1.0, 2.0], "b": [3.0, 4.0]}, index=["x", "y"]
    )


def at_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]}, index=["x", "y"])


def iloc_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def iloc_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def diloc_u():
    return rpd.DataFrame(
        {"a": [1.0, 5.0, 9.0], "b": [2.0, 6.0, 10.0], "c": [3.0, 7.0, 11.0]}
    )


def diloc_p():
    return pd.DataFrame(
        {"a": [1.0, 5.0, 9.0], "b": [2.0, 6.0, 10.0], "c": [3.0, 7.0, 11.0]}
    )


def dwh_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [4.0, 5.0]})


def dwh_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [4.0, 5.0]})


def bfl_u():
    return rpd.Series([None, 1.0, None, None, 2.0])


def bfl_p():
    return pd.Series([float("nan"), 1.0, float("nan"), float("nan"), 2.0])


def ffl_u():
    return rpd.DataFrame({"a": [1.0, None, None, 2.0], "b": [None, 3.0, None, None]})


def ffl_p():
    return pd.DataFrame({"a": [1.0, float("nan"), float("nan"), 2.0], "b": [float("nan"), 3.0, float("nan"), float("nan")]})


def rep_u():
    return rpd.Series(["a", "b", "a", "c"])


def rep_p():
    return pd.Series(["a", "b", "a", "c"])


def drep2_u():
    return rpd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})


def drep2_p():
    return pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})


def rdn_u():
    return io.StringIO("a\n1\nNA\n2\n")


def rdn_p():
    return io.StringIO("a\n1\nNA\n2\n")


# thousands=',' 与 sep=',' 冲突时 pd 行为晦涩（拆分+自动索引），
# 用 sep=';' + 引号数字的无歧义用例
def rdt_u():
    return io.StringIO('a;b\n"1,000";2\n"2,000";3\n')


def rdt_p():
    return io.StringIO('a;b\n"1,000";2\n"2,000";3\n')


def ti_u():
    return rpd.DataFrame({"a": [1.0, 2.0]}, index=["r0", "r1"])


def ti_p():
    return pd.DataFrame({"a": [1.0, 2.0]}, index=["r0", "r1"])


def jn_u1():
    return rpd.DataFrame({"v": [1.0, 2.0]}, index=["a", "b"])


def jn_u2():
    return rpd.DataFrame({"w": [7.0, 8.0]}, index=["b", "c"])


def jn_p1():
    return pd.DataFrame({"v": [1.0, 2.0]}, index=["a", "b"])


def jn_p2():
    return pd.DataFrame({"w": [7.0, 8.0]}, index=["b", "c"])


def mg_u1():
    return rpd.DataFrame({"k": ["b", "a"], "x": [1.0, 2.0]})


def mg_u2():
    return rpd.DataFrame({"k": ["a", "b"], "y": [3.0, 4.0]})


def mg_p1():
    return pd.DataFrame({"k": ["b", "a"], "x": [1.0, 2.0]})


def mg_p2():
    return pd.DataFrame({"k": ["a", "b"], "y": [3.0, 4.0]})


def gi_u():
    return rpd.DataFrame(
        {"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0]}, index=["r0", "r1", "r2"]
    )


def gi_p():
    return pd.DataFrame(
        {"g": ["a", "a", "b"], "v": [1.0, 2.0, 3.0]}, index=["r0", "r1", "r2"]
    )


def rlx_u():
    return rpd.Series([1.0, 2.0], index=["a", "b"])


def rlx_p():
    return pd.Series([1.0, 2.0], index=["a", "b"])


# ---------- S.iat / D.loc / D.at ----------

t("S.iat", lambda: iat_u().iat[1], lambda: iat_p().iat[1])
t("D.loc slice", lambda: drep(loc_u().loc["a":"b"]), lambda: drep(loc_p().loc["a":"b"]))
t("D.at", lambda: at_u().at["y", "b"], lambda: at_p().at["y", "b"])

# ---------- S.iloc step / D.iloc 2D ----------

t("S.iloc step", lambda: srep(iloc_u().iloc[::2]), lambda: srep(iloc_p().iloc[::2]))
t("D.iloc 2D", lambda: drep(diloc_u().iloc[0:2, 0:2]), lambda: drep(diloc_p().iloc[0:2, 0:2]))

# ---------- D.where axis=1 / D.mask DataFrame cond ----------

t("D.where axis=1", lambda: drep(dwh_u().where(rpd.Series([True, False], index=["a", "b"]), axis=1)), lambda: drep(dwh_p().where(pd.Series([True, False], index=["a", "b"]), axis=1)))
t("D.mask cond", lambda: drep(dwh_u().mask(dwh_u() > 2)), lambda: drep(dwh_p().mask(dwh_p() > 2)))

# ---------- S.bfill limit / D.ffill limit ----------

t("S.bfill limit", lambda: srep(bfl_u().bfill(limit=1)), lambda: srep(bfl_p().bfill(limit=1)))
t("D.ffill limit", lambda: drep(ffl_u().ffill(limit=1)), lambda: drep(ffl_p().ffill(limit=1)))

# ---------- S.replace dict / D.replace to_value ----------

t("S.replace dict", lambda: srep(rep_u().replace({"a": "x", "b": "y"})), lambda: srep(rep_p().replace({"a": "x", "b": "y"})))
t("D.replace to_value", lambda: drep(drep2_u().replace([1, 2], [10, 20])), lambda: drep(drep2_p().replace([1, 2], [10, 20])))

# ---------- read_csv na_values / thousands / to_csv index_label ----------

t("read_csv na_values", lambda: drep(rpd.read_csv(rdn_u(), na_values=["NA"])), lambda: drep(pd.read_csv(rdn_p(), na_values=["NA"])))
t("read_csv thousands", lambda: drep(rpd.read_csv(rdt_u(), sep=";", thousands=",")), lambda: drep(pd.read_csv(rdt_p(), sep=";", thousands=",")))
t("to_csv index_label", lambda: ti_u().to_csv(index_label="id"), lambda: ti_p().to_csv(index_label="id"))

# ---------- D.join right / D.merge sort ----------

t("D.join right", lambda: drep(jn_u1().join(jn_u2(), how="right")), lambda: drep(jn_p1().join(jn_p2(), how="right")))
t("D.merge sort", lambda: drep(mg_u1().merge(mg_u2(), on="k", sort=True)), lambda: drep(mg_p1().merge(mg_p2(), on="k", sort=True)))

# ---------- gb.indices label / S.reindex_like ----------

t("gb.indices label", lambda: gi_u().groupby("g").indices, lambda: gi_p().groupby("g").indices)
t("S.reindex_like", lambda: srep(rlx_u().reindex_like(rpd.Series([9.0, 8.0, 7.0], index=["b", "a", "c"]))), lambda: srep(rlx_p().reindex_like(pd.Series([9.0, 8.0, 7.0], index=["b", "a", "c"]))))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
