"""比较算子跨 dtype 语义验证（8.77，23 项对齐）。

覆盖：列 dtype（int/float/bool/str，含缺失）× 标量 dtype（int/float/bool/str）
× 算子（==/!=/</>/<=/>=），与主流库逐例对照（值级 + 异常类型级）。
覆盖 8.72 记录的 5 类根因：
① int 列 + float 标量（提升 float 比较，非截断）
② float 列 ==/!= int/bool 标量
③ bool 列 == True/1
④ str 列 + 数值（排序 TypeError / == 全 False）
⑤ bool 列 < /<=/>=/> 数值（0/1 提升比较）
"""

import veloxframe as rpd

import pandas as pd

PASS = 0
FAIL = 0


def norm(x):
    """归一值（None/nan → '<missing>'，int/float → float，bool 保留）。"""
    out = []
    for v in x:
        if v is None:
            out.append("<missing>")
        elif isinstance(v, float) and v != v:  # nan
            out.append("<missing>")
        elif isinstance(v, bool):
            out.append(v)
        else:
            try:
                out.append(float(v))
            except (TypeError, ValueError):
                out.append(v)
    return out


def t(name, fa, fb):
    """对照 vf / 主流库：同异常类型或同归一值 = PASS。"""
    global PASS, FAIL
    try:
        a, ea = fa(), None
    except Exception as e:  # noqa: BLE001
        a, ea = None, type(e).__name__
    try:
        b, eb = fb(), None
    except Exception as e:  # noqa: BLE001
        b, eb = None, type(e).__name__
    if (ea is None) != (eb is None):
        FAIL += 1
        print(f"FAIL {name}: vf exc={ea} vs pd exc={eb}")
        return
    if ea is not None:
        if ea == eb:
            PASS += 1
            print(f"PASS {name}: both {ea}")
        else:
            FAIL += 1
            print(f"FAIL {name}: vf {ea} vs pd {eb}")
        return
    na, nb = norm(a), norm(b)
    if na == nb:
        PASS += 1
        print(f"PASS {name}: {na}")
    else:
        FAIL += 1
        print(f"FAIL {name}: vf {na} vs pd {nb}")


# ---- 列（vf / 主流库 同构数据；pandas int+None 自动提升 float，值可比）----
s_int_v = rpd.Series([1, 2, 3, None], dtype="int64")
s_int_p = pd.Series([1, 2, 3, None])
s_float_v = rpd.Series([1.5, 2.0, None, 3.7], dtype="float64")
s_float_p = pd.Series([1.5, 2.0, None, 3.7])
s_bool_v = rpd.Series([True, False, None, True], dtype="bool")
s_bool_p = pd.Series([True, False, None, True])
s_str_v = rpd.Series(["a", "b", None, "a"])
s_str_p = pd.Series(["a", "b", None, "a"])

# ---- ① int 列 + float 标量（提升 float 比较，非 int 截断）----
t("① int列+float >", lambda: list(s_int_v > 1.5), lambda: list(s_int_p > 1.5))
t("① int列+float ==", lambda: list(s_int_v == 1.0), lambda: list(s_int_p == 1.0))
t("① int列+float <=", lambda: list(s_int_v <= 2.5), lambda: list(s_int_p <= 2.5))
t("① int列+float >=", lambda: list(s_int_v >= 2.5), lambda: list(s_int_p >= 2.5))
t("① int列+float <=", lambda: list(s_int_v < 1.5), lambda: list(s_int_p < 1.5))

# ---- ② float 列 ==/!= int/bool 标量 ----
t("② float列==int", lambda: list(s_float_v == 2), lambda: list(s_float_p == 2))
t("② float列!=int", lambda: list(s_float_v != 2), lambda: list(s_float_p != 2))
t("② float列>int", lambda: list(s_float_v > 2), lambda: list(s_float_p > 2))
t("② float列< int", lambda: list(s_float_v < 3), lambda: list(s_float_p < 3))
t("② float列==bool", lambda: list(s_float_v == True), lambda: list(s_float_p == True))  # noqa: E712

# ---- ③ bool 列 ==/!= True/False/1 ----
t("③ bool列==True", lambda: list(s_bool_v == True), lambda: list(s_bool_p == True))  # noqa: E712
t("③ bool列==1", lambda: list(s_bool_v == 1), lambda: list(s_bool_p == 1))
t("③ bool列!=False", lambda: list(s_bool_v != False), lambda: list(s_bool_p != False))  # noqa: E712
t("③ bool列!=1", lambda: list(s_bool_v != 1), lambda: list(s_bool_p != 1))

# ---- ④ str 列 + 数值 / str 列 + str ----
t("④ str列==int", lambda: list(s_str_v == 1), lambda: list(s_str_p == 1))
t("④ str列!=int", lambda: list(s_str_v != 1), lambda: list(s_str_p != 1))
t("④ str列<int", lambda: list(s_str_v < 1), lambda: list(s_str_p < 1))
t("④ str列>int", lambda: list(s_str_v > 1), lambda: list(s_str_p > 1))
t("④ str列>str", lambda: list(s_str_v > "a"), lambda: list(s_str_p > "a"))
t("④ str列<str", lambda: list(s_str_v < "b"), lambda: list(s_str_p < "b"))
t("④ str列>=str", lambda: list(s_str_v >= "a"), lambda: list(s_str_p >= "a"))

# ---- ⑤ bool 列 排序 + 数值（0/1 提升比较，缺位 False）----
t("⑤ bool列<1", lambda: list(s_bool_v < 1), lambda: list(s_bool_p < 1))
t("⑤ bool列>=0", lambda: list(s_bool_v >= 0), lambda: list(s_bool_p >= 0))
t("⑤ bool列>False", lambda: list(s_bool_v > False), lambda: list(s_bool_p > False))  # noqa: E712
t("⑤ bool列<0.5", lambda: list(s_bool_v < 0.5), lambda: list(s_bool_p < 0.5))
t("⑤ bool列<=True", lambda: list(s_bool_v <= True), lambda: list(s_bool_p <= True))  # noqa: E712

# ---- 数值/bool 列 + str 标量（TypeError）----
t("int列<str", lambda: list(s_int_v < "a"), lambda: list(s_int_p < "a"))
t("int列==str", lambda: list(s_int_v == "a"), lambda: list(s_int_p == "a"))
t("float列>str", lambda: list(s_float_v > "a"), lambda: list(s_float_p > "a"))
t("bool列<str", lambda: list(s_bool_v < "a"), lambda: list(s_bool_p < "a"))

# ---- int/bool 列 + bool 标量 排序（bool→1/0）----
t("int列>True", lambda: list(s_int_v > True), lambda: list(s_int_p > True))  # noqa: E712
t("int列<False", lambda: list(s_int_v < False), lambda: list(s_int_p < False))  # noqa: E712

print(f"\nTOTAL: {PASS + FAIL}, PASS: {PASS}, FAIL: {FAIL}")
raise SystemExit(1 if FAIL else 0)
