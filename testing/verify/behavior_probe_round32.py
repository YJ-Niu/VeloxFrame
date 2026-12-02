"""第三十二轮行为对照探针：ffill/bfill axis / cumsum-cumprod-cummax skipna=False /
map na_action / where-mask / D.update / rename / IO roundtrip（to_csv-read_csv / to_json）/
to_numpy / stack / swapaxes / align / nsmallest / Index.map callable。

用法: .venv/bin/python testing/verify/behavior_probe_round32.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan → '<missing>'，int/float → float，bool 保留。
"""

import math
import os
import tempfile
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

def ff_u():
    return rpd.DataFrame({"a": [1.0, None, 3.0], "b": [None, 2.0, None]})


def ff_p():
    return pd.DataFrame({"a": [1.0, float("nan"), 3.0], "b": [float("nan"), 2.0, float("nan")]})


def sk_u():
    return rpd.Series([1.0, None, 2.0])


def sk_p():
    return pd.Series([1.0, float("nan"), 2.0])


def mna_u():
    return rpd.Series([1.0, None, 2.0])


def mna_p():
    return pd.Series([1.0, float("nan"), 2.0])


def mna_d_u():
    return rpd.DataFrame({"a": [1.0, None, 2.0]})


def mna_d_p():
    return pd.DataFrame({"a": [1.0, float("nan"), 2.0]})


def wm_u():
    return rpd.Series([1.0, 2.0, 3.0, 4.0])


def wm_p():
    return pd.Series([1.0, 2.0, 3.0, 4.0])


def wmd_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def wmd_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})


def upd_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": [3.0, None]})


def upd_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, float("nan")]})


def updo_u():
    return rpd.DataFrame({"a": [10.0, None], "b": [None, 40.0]})


def updo_p():
    return pd.DataFrame({"a": [10.0, float("nan")], "b": [float("nan"), 40.0]})


def ren_u():
    return rpd.Series([1, 2, 3])


def ren_p():
    return pd.Series([1, 2, 3])


def renc_u():
    return rpd.DataFrame({"a": [1], "b": [2]})


def renc_p():
    return pd.DataFrame({"a": [1], "b": [2]})


def io_u():
    return rpd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def io_p():
    return pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})


def st_u():
    return rpd.DataFrame({"a": [1, 2], "b": [3, 4]})


def st_p():
    return pd.DataFrame({"a": [1, 2], "b": [3, 4]})


def al1_u():
    return rpd.Series([1.0, 2.0], index=rpd.Index(["a", "b"]))


def al1_p():
    return pd.Series([1.0, 2.0], index=pd.Index(["a", "b"]))


def al2_u():
    return rpd.Series([3.0, 4.0], index=rpd.Index(["b", "c"]))


def al2_p():
    return pd.Series([3.0, 4.0], index=pd.Index(["b", "c"]))


# ---------- ffill / bfill axis ----------

t("D.ffill axis=1", lambda: drep(ff_u().ffill(axis=1)), lambda: drep(ff_p().ffill(axis=1)))
t("D.bfill axis=1", lambda: drep(ff_u().bfill(axis=1)), lambda: drep(ff_p().bfill(axis=1)))

# ---------- cumsum/cumprod/cummax skipna=False ----------

t("S.cumsum skipna=False", lambda: srep(sk_u().cumsum(skipna=False)), lambda: srep(sk_p().cumsum(skipna=False)))
t("S.cumprod skipna=False", lambda: srep(sk_u().cumprod(skipna=False)), lambda: srep(sk_p().cumprod(skipna=False)))
t("S.cummax skipna=False", lambda: srep(sk_u().cummax(skipna=False)), lambda: srep(sk_p().cummax(skipna=False)))

# ---------- map na_action ----------

t("S.map na_action", lambda: srep(mna_u().map({1.0: 10.0}, na_action="ignore")), lambda: srep(mna_p().map({1.0: 10.0}, na_action="ignore")))
t("D.map na_action", lambda: drep(mna_d_u().map({1.0: 10.0}, na_action="ignore")), lambda: drep(mna_d_p().map({1.0: 10.0}, na_action="ignore")))

# ---------- where / mask ----------

t("S.where", lambda: srep(wm_u().where(wm_u() > 2, 0)), lambda: srep(wm_p().where(wm_p() > 2, 0)))
t("S.mask", lambda: srep(wm_u().mask(wm_u() > 2, 0)), lambda: srep(wm_p().mask(wm_p() > 2, 0)))
t("D.where", lambda: drep(wmd_u().where(wmd_u() > 2)), lambda: drep(wmd_p().where(wmd_p() > 2)))
t("D.mask", lambda: drep(wmd_u().mask(wmd_u() > 2)), lambda: drep(wmd_p().mask(wmd_p() > 2)))

# ---------- D.update ----------


def _upd_pair(f):
    base = upd_u() if f == "us" else upd_p()
    other = updo_u() if f == "us" else updo_p()
    base.update(other)
    return drep(base)


t("D.update", lambda: _upd_pair("us"), lambda: _upd_pair("pd"))

# ---------- rename ----------

t("S.rename index", lambda: srep(ren_u().rename(index={0: "x", 1: "y", 2: "z"})), lambda: srep(ren_p().rename(index={0: "x", 1: "y", 2: "z"})))
t("D.rename columns", lambda: list(renc_u().rename(columns={"a": "A"}).columns), lambda: list(renc_p().rename(columns={"a": "A"}).columns))

# ---------- IO roundtrip ----------

_io_dir = tempfile.mkdtemp(prefix="rspandas_probe32_")


def _us_csv_path():
    p = os.path.join(_io_dir, "us.csv")
    io_u().to_csv(p, index=False)
    return p


def _pd_csv_path():
    p = os.path.join(_io_dir, "pd.csv")
    io_p().to_csv(p, index=False)
    return p


t("to_csv → 互读", lambda: drep(rpd.read_csv(_us_csv_path())), lambda: drep(pd.read_csv(_pd_csv_path())))
t("read_csv 互读", lambda: drep(rpd.read_csv(_pd_csv_path())), lambda: drep(pd.read_csv(_us_csv_path())))


def _us_json_path():
    p = os.path.join(_io_dir, "us.json")
    io_u().to_json(p)
    return p


def _pd_json_path():
    p = os.path.join(_io_dir, "pd.json")
    io_p().to_json(p)
    return p


t("to_json 互读", lambda: drep(rpd.read_json(_us_json_path())), lambda: drep(pd.read_json(_pd_json_path())))

# ---------- to_numpy ----------

t("S.to_numpy", lambda: list(sk_u().to_numpy()), lambda: list(sk_p().to_numpy()))
t("D.to_numpy", lambda: drep(st_u()).__class__ and st_u().to_numpy().tolist(), lambda: st_p().to_numpy().tolist())

# ---------- stack / swapaxes ----------

t("D.stack", lambda: (list(st_u().stack().index), list(st_u().stack().values)), lambda: (list(st_p().stack().index), list(st_p().stack().values)))
# pandas 3.1.1 已移除 S/D.swapaxes（AttributeError），我方对齐（7.39）
t("D.swapaxes removed", lambda: st_u().swapaxes(0, 1), lambda: st_p().swapaxes(0, 1))
t("S.swapaxes removed", lambda: al1_u().swapaxes(0, 1), lambda: al1_p().swapaxes(0, 1))

# ---------- align ----------

t("S.align", lambda: (srep(al1_u().align(al2_u())[0]), srep(al1_u().align(al2_u())[1])), lambda: (srep(al1_p().align(al2_p())[0]), srep(al1_p().align(al2_p())[1])))

# ---------- nsmallest / Index.map ----------

t("S.nsmallest", lambda: srep(rpd.Series([3, 1, 2, 1]).nsmallest(2)), lambda: srep(pd.Series([3, 1, 2, 1]).nsmallest(2)))
t("Index.map callable", lambda: list(rpd.Index(["a", "b"]).map(str.upper)), lambda: list(pd.Index(["a", "b"]).map(str.upper)))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
