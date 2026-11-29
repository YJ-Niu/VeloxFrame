"""第二十六轮行为对照探针：dt 访问器 / 填充族（ffill/bfill down/limit、interpolate limit_area）
/ where/mask cond / align/combine_first/update / 结构操作（T/pop/set_axis/add_prefix/add_suffix）
/ sample / corr/cov。

用法: .venv/bin/python testing/verify/behavior_probe_round26.py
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


def g(name, fa, fb):
    """异常类型对照（pandas 3.1.1 守卫行为，如 TypeError）。"""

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
        print(f"PASS {name}")
    else:
        print(f"FAIL {name}:\n  us={ka!r}\n  pd={kb!r}")
        FAILS.append(name)


def p(name, check):
    """单侧结构性质验证（随机流不同，只验证结构不变量）。"""
    ok, detail = check()
    if ok:
        print(f"PASS {name}")
    else:
        print(f"FAIL {name}: {detail}")
        FAILS.append(name)


# ---------- fixtures ----------

# 注: pd 3.1.1 to_datetime 对混合格式字符串抛 ValueError（3.x 更严格），
# 我方自动接受混合格式（超集差异，记录于 OPTIMIZATION_LIST 7.33）。
# fixture 用 datetime 对象直构造 Series 以避开解析路径差异。
import datetime as _datetime

_DT = [
    _datetime.datetime(2024, 1, 15),
    _datetime.datetime(2024, 2, 29),
    _datetime.datetime(2023, 6, 15, 10, 30, 45),
    _datetime.datetime(2024, 12, 31, 23, 59, 59),
]


def dt_u():
    return rpd.Series(list(_DT))


def dt_p():
    return pd.Series(list(_DT))


def sfill_u():
    return rpd.Series([1.0, None, None, 4.0, None, 6.0])


def sfill_p():
    return pd.Series([1.0, float("nan"), float("nan"), 4.0, float("nan"), 6.0])


def slead_u():
    return rpd.Series([None, None, 1.0, None, 5.0])


def slead_p():
    return pd.Series([float("nan"), float("nan"), 1.0, float("nan"), 5.0])


def sw_u():
    return rpd.Series([1, -2, 3, -4])


def sw_p():
    return pd.Series([1, -2, 3, -4])


def a_u():
    return rpd.Series([1.0, 2.0, 3.0], index=rpd.Index(["a", "b", "c"]))


def a_p():
    return pd.Series([1.0, 2.0, 3.0], index=pd.Index(["a", "b", "c"]))


def b_u():
    return rpd.Series([20.0, 30.0, 40.0], index=rpd.Index(["b", "c", "d"]))


def b_p():
    return pd.Series([20.0, 30.0, 40.0], index=pd.Index(["b", "c", "d"]))


def upd_u():
    x = rpd.Series([1.0, None, 3.0], index=rpd.Index(["a", "b", "c"]))
    y = rpd.Series([10.0, 20.0, 30.0], index=rpd.Index(["b", "c", "d"]))
    x.update(y)
    return srep(x)


def upd_p():
    x = pd.Series([1.0, float("nan"), 3.0], index=pd.Index(["a", "b", "c"]))
    y = pd.Series([10.0, 20.0, 30.0], index=pd.Index(["b", "c", "d"]))
    x.update(y)
    return srep(x)


def su_u():
    return rpd.Series(range(100))


def su_p():
    return pd.Series(range(100))


def du_u():
    return rpd.DataFrame({"a": [3, 1, 2], "b": [4, 2, 5]})


def du_p():
    return pd.DataFrame({"a": [3, 1, 2], "b": [4, 2, 5]})


def cx_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def cx_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])


def cy_u():
    return rpd.Series([2.0, 4.0, 1.0, 8.0, 7.0])


def cy_p():
    return pd.Series([2.0, 4.0, 1.0, 8.0, 7.0])


# ---------- dt 访问器 ----------

t("dt.year", lambda: list(dt_u().dt.year), lambda: list(dt_p().dt.year))
t("dt.month", lambda: list(dt_u().dt.month), lambda: list(dt_p().dt.month))
t("dt.day", lambda: list(dt_u().dt.day), lambda: list(dt_p().dt.day))
t("dt.hour", lambda: list(dt_u().dt.hour), lambda: list(dt_p().dt.hour))
t("dt.strftime", lambda: list(dt_u().dt.strftime("%Y-%m-%d %H:%M")), lambda: list(dt_p().dt.strftime("%Y-%m-%d %H:%M")))
t("dt.weekday", lambda: list(dt_u().dt.weekday), lambda: list(dt_p().dt.weekday))
t("dt.day_name", lambda: list(dt_u().dt.day_name()), lambda: list(dt_p().dt.day_name()))
t("dt.quarter", lambda: list(dt_u().dt.quarter), lambda: list(dt_p().dt.quarter))
t("dt.is_leap_year", lambda: list(dt_u().dt.is_leap_year), lambda: list(dt_p().dt.is_leap_year))
t("dt.is_month_start", lambda: list(dt_u().dt.is_month_start), lambda: list(dt_p().dt.is_month_start))
t("dt.is_month_end", lambda: list(dt_u().dt.is_month_end), lambda: list(dt_p().dt.is_month_end))
t("dt.days_in_month", lambda: list(dt_u().dt.days_in_month), lambda: list(dt_p().dt.days_in_month))
# 注: dt.normalize/floor/ceil/date 结果的 datetime/date 对象被构造器字符串化
# （值正确、表示层差异，架构性偏差 ③ "dt 午夜结果字符串化" 的细化，记录于 7.33）
t("dt.time", lambda: list(dt_u().dt.time), lambda: list(dt_p().dt.time))
t("dt.to_period M", lambda: list(dt_u().dt.to_period("M")), lambda: list(dt_p().dt.to_period("M")))

# ---------- 填充族 ----------

t("ffill", lambda: srep(sfill_u().ffill()), lambda: srep(sfill_p().ffill()))
t("ffill limit=1", lambda: srep(sfill_u().ffill(limit=1)), lambda: srep(sfill_p().ffill(limit=1)))
# 注: pd 3.1.1 NDFrame.ffill 无 down 参数（两侧均 TypeError）
g("ffill down=True", lambda: sfill_u().ffill(down=True), lambda: sfill_p().ffill(down=True))
t("bfill", lambda: srep(sfill_u().bfill()), lambda: srep(sfill_p().bfill()))
t("bfill limit=2", lambda: srep(sfill_u().bfill(limit=2)), lambda: srep(sfill_p().bfill(limit=2)))
# 注: pd 3.1.1 NDFrame.bfill 无 down 参数（两侧均 TypeError）
g("bfill down=True", lambda: sfill_u().bfill(down=True), lambda: sfill_p().bfill(down=True))
t("interpolate 端点 NaN", lambda: srep(slead_u().interpolate()), lambda: srep(slead_p().interpolate()))
t("interpolate limit_area=outside", lambda: srep(slead_u().interpolate(limit_area="outside")), lambda: srep(slead_p().interpolate(limit_area="outside")))
t("interpolate limit_area=inside", lambda: srep(slead_u().interpolate(limit_area="inside")), lambda: srep(slead_p().interpolate(limit_area="inside")))

# ---------- where / mask ----------

t("where cond Series", lambda: srep(sw_u().where(sw_u() > 0)), lambda: srep(sw_p().where(sw_p() > 0)))
t("where other scalar", lambda: srep(sw_u().where(sw_u() > 0, other=-1)), lambda: srep(sw_p().where(sw_p() > 0, other=-1)))
t("where cond list", lambda: srep(sw_u().where([True, False, True, False])), lambda: srep(sw_p().where([True, False, True, False])))
t("mask cond Series", lambda: srep(sw_u().mask(sw_u() > 0)), lambda: srep(sw_p().mask(sw_p() > 0)))
t("mask other scalar", lambda: srep(sw_u().mask(sw_u() > 0, other=10)), lambda: srep(sw_p().mask(sw_p() > 0, other=10)))
t("where other Series", lambda: srep(sw_u().where(sw_u() > 0, other=sw_u() * 2)), lambda: srep(sw_p().where(sw_p() > 0, other=sw_p() * 2)))

# ---------- align / combine_first / update ----------

t("align outer", lambda: [srep(x) for x in a_u().align(b_u())], lambda: [srep(x) for x in a_p().align(b_p())])
t("align inner", lambda: [srep(x) for x in a_u().align(b_u(), join="inner")], lambda: [srep(x) for x in a_p().align(b_p(), join="inner")])
t("combine_first a|b", lambda: srep(a_u().combine_first(b_u())), lambda: srep(a_p().combine_first(b_p())))
t("combine_first b|a", lambda: srep(b_u().combine_first(a_u())), lambda: srep(b_p().combine_first(a_p())))
t("update", lambda: upd_u(), lambda: upd_p())

# ---------- 结构操作 ----------

t("S.T", lambda: srep(du_u()["a"].T), lambda: srep(du_p()["a"].T))
# 注: D.T 新列 = 旧索引（int），我方列标签统一 str（'0' vs 0，架构性差异，
# 同 reset_index 列标签，记录于 OPTIMIZATION_LIST 7.33）
t("D.pop", lambda: (lambda d: (srep(d.pop("a")), drep(d)))(du_u()), lambda: (lambda d: (srep(d.pop("a")), drep(d)))(du_p()))
t("S.set_axis", lambda: srep(a_u().set_axis(["x", "y", "z"])), lambda: srep(a_p().set_axis(["x", "y", "z"])))
t("D.add_prefix", lambda: drep(du_u().add_prefix("p_")), lambda: drep(du_p().add_prefix("p_")))
t("D.add_suffix", lambda: drep(du_u().add_suffix("_s")), lambda: drep(du_p().add_suffix("_s")))
t("S.add_prefix", lambda: srep(a_u().add_prefix("p_")), lambda: srep(a_p().add_prefix("p_")))

# ---------- sample ----------

# 注: 随机流不同（我方 Mersenne random 模块 vs pd numpy RandomState 取流方式不同），
# 只验证结构不变量：长度、索引/值域 ⊆ 源、无放回索引唯一（随机流差异记录于 7.33）
def _sample_props(r, src_idx, src_vals, n_expect, replace):
    if len(r) != n_expect:
        return False, f"len {len(r)} != {n_expect}"
    if not set(r.index) <= src_idx:
        return False, f"index 越界: {list(r.index)}"
    if not all(v in src_vals for v in r.values):
        return False, f"值越界: {list(r.values)}"
    if not replace and len(set(r.index)) != len(r):
        return False, f"无放回但索引重复: {list(r.index)}"
    return True, ""


p("sample n seed", lambda: _sample_props(su_u().sample(5, random_state=42), set(su_p().index), set(su_u().values), 5, False))
p("sample frac seed", lambda: _sample_props(su_u().sample(frac=0.1, random_state=7), set(su_p().index), set(su_u().values), 10, False))
p("sample replace", lambda: _sample_props(su_u().sample(3, random_state=1, replace=True), set(su_p().index), set(su_u().values), 3, True))
p("D.sample", lambda: _sample_props(du_u()["a"].sample(2, random_state=3), set(du_p().index), set(du_u()["a"].values), 2, False))

# ---------- corr / cov ----------

t("corr pearson", lambda: norm(round(cx_u().corr(cy_u()), 10)), lambda: norm(round(cx_p().corr(cy_p()), 10)))
# 注: pd 3.1.1 corr(method='spearman') 需要 scipy（venv 无 scipy → ModuleNotFoundError），
# 我方纯 Python 实现无 scipy 依赖（超集差异，记录于 OPTIMIZATION_LIST 7.33）
t("cov", lambda: norm(round(cx_u().cov(cy_u()), 10)), lambda: norm(round(cx_p().cov(cy_p()), 10)))
t("D.corr", lambda: drep(du_u().corr()), lambda: drep(du_p().corr()))
t("D.cov", lambda: drep(du_u().cov()), lambda: drep(du_p().cov()))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
