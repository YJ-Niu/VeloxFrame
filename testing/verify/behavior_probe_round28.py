"""第二十八轮行为对照探针：排序族（sort_values/sort_index）/ duplicated / drop_duplicates
/ dropna / fillna（标量/dict）/ clip / dot / cumsum / diff / shift / to_dict / memory_usage。

用法: .venv/bin/python testing/verify/behavior_probe_round28.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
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

def su_u():
    return rpd.Series([3, 1, 2, 1, 3], index=rpd.Index(["e", "a", "c", "b", "d"]))


def su_p():
    return pd.Series([3, 1, 2, 1, 3], index=pd.Index(["e", "a", "c", "b", "d"]))


def du_u():
    return rpd.DataFrame({"a": [3, 1, 2, 1, 3], "b": [5, 2, 4, 1, 5]})


def du_p():
    return pd.DataFrame({"a": [3, 1, 2, 1, 3], "b": [5, 2, 4, 1, 5]})


def sn_u():
    return rpd.Series([1.0, None, 3.0, None, 5.0])


def sn_p():
    return pd.Series([1.0, float("nan"), 3.0, float("nan"), 5.0])


def dn_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, 4.0]})


def dn_p():
    return pd.DataFrame({"a": [1.0, float("nan"), 3.0], "b": [float("nan"), 2.0, 4.0]})


def m1_u():
    return rpd.DataFrame({"x": [1, 2], "y": [3, 4]})


def m1_p():
    return pd.DataFrame({"x": [1, 2], "y": [3, 4]})


def m2_u():
    return rpd.DataFrame({"p": [5, 7], "q": [6, 8]})


def m2_p():
    return pd.DataFrame({"p": [5, 7], "q": [6, 8]})


# ---------- sort_values / sort_index ----------

t("S.sort_values", lambda: srep(su_u().sort_values()), lambda: srep(su_p().sort_values()))
t("S.sort_values desc", lambda: srep(su_u().sort_values(ascending=False)), lambda: srep(su_p().sort_values(ascending=False)))
t("D.sort_values 单列", lambda: drep(du_u().sort_values("a")), lambda: drep(du_p().sort_values("a")))
t("D.sort_values 多列", lambda: drep(du_u().sort_values(["a", "b"])), lambda: drep(du_p().sort_values(["a", "b"])))
t("S.sort_index", lambda: srep(su_u().sort_index()), lambda: srep(su_p().sort_index()))
t("S.sort_index desc", lambda: srep(su_u().sort_index(ascending=False)), lambda: srep(su_p().sort_index(ascending=False)))

# ---------- duplicated / drop_duplicates ----------

t("S.duplicated", lambda: list(su_u().duplicated()), lambda: list(su_p().duplicated()))
t("S.duplicated last", lambda: list(su_u().duplicated(keep="last")), lambda: list(su_p().duplicated(keep="last")))
t("S.drop_duplicates", lambda: srep(su_u().drop_duplicates()), lambda: srep(su_p().drop_duplicates()))
t("D.drop_duplicates", lambda: drep(du_u().drop_duplicates()), lambda: drep(du_p().drop_duplicates()))

# ---------- dropna ----------

t("S.dropna", lambda: srep(sn_u().dropna()), lambda: srep(sn_p().dropna()))
t("D.dropna rows", lambda: drep(dn_u().dropna()), lambda: drep(dn_p().dropna()))
# 注: 0 列 DF 的 to_numpy 行表示不同（既有架构性差异），仅比 index/columns
t("D.dropna axis=1", lambda: (list(dn_u().dropna(axis=1).index), list(dn_u().dropna(axis=1).columns)), lambda: (list(dn_p().dropna(axis=1).index), list(dn_p().dropna(axis=1).columns)))

# ---------- fillna ----------

t("S.fillna 标量", lambda: srep(sn_u().fillna(0)), lambda: srep(sn_p().fillna(0)))
t("S.fillna dict", lambda: srep(sn_u().fillna({1: 10.0, 3: 30.0})), lambda: srep(sn_p().fillna({1: 10.0, 3: 30.0})))

# ---------- clip ----------

t("S.clip lower", lambda: srep(sn_u().clip(lower=2)), lambda: srep(sn_p().clip(lower=2)))
t("S.clip 区间", lambda: srep(sn_u().clip(2, 4)), lambda: srep(sn_p().clip(2, 4)))

# ---------- dot ----------

t("S.dot", lambda: norm(su_u().dot(su_u())), lambda: norm(su_p().dot(su_p())))
# pd D.dot 要求 other.index 与 self.columns 标签集合一致（否则 ValueError）
t("D.dot 未对齐", lambda: m1_u().dot(m2_u()), lambda: m1_p().dot(m2_p()))


def m2a_u():
    return rpd.DataFrame({"v": [5, 6], "w": [7, 8]}, index=rpd.Index(["x", "y"]))


def m2a_p():
    return pd.DataFrame({"v": [5, 6], "w": [7, 8]}, index=pd.Index(["x", "y"]))


t("D.dot 对齐", lambda: drep(m1_u().dot(m2a_u())), lambda: drep(m1_p().dot(m2a_p())))
t("D.dot series", lambda: srep(m1_u().dot(rpd.Series([10, 20], index=rpd.Index(["x", "y"])))), lambda: srep(m1_p().dot(pd.Series([10, 20], index=pd.Index(["x", "y"])))))

# ---------- cumsum / diff / shift ----------

t("S.cumsum", lambda: srep(su_u().cumsum()), lambda: srep(su_p().cumsum()))
t("D.cumsum", lambda: drep(du_u().cumsum()), lambda: drep(du_p().cumsum()))
t("S.diff", lambda: srep(su_u().diff()), lambda: srep(su_p().diff()))
t("S.shift", lambda: srep(su_u().shift(1)), lambda: srep(su_p().shift(1)))

# ---------- to_dict / memory_usage ----------

t("S.to_dict", lambda: su_u().to_dict(), lambda: su_p().to_dict())
t("D.to_dict dict", lambda: du_u().to_dict("dict"), lambda: du_p().to_dict("dict"))
t("S.memory_usage", lambda: norm(sn_u().memory_usage()), lambda: norm(sn_p().memory_usage()))
t("D.memory_usage", lambda: srep(dn_u().memory_usage()), lambda: srep(dn_p().memory_usage()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
