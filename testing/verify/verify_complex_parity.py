# -*- coding: utf-8 -*-
"""复数（complex）支持 pandas 一致性探针。

覆盖：
  - to_numpy / _array 复数列（含 None）
  - astype("complex")：复数列 / 字符串列 / 非法字符串报错类型
  - 字符串列不误判（无 'j' 的字符串不解析为复数）
"""
import warnings

warnings.simplefilter("ignore")
import sys
sys.path.insert(0, ".")

import veloxframe as vf
import pandas as pd

PASS = 0
FAIL = 0


def check(name, vf_result, pd_result):
    global PASS, FAIL
    if vf_result == pd_result:
        PASS += 1
        print(f"  OK   {name}")
    else:
        FAIL += 1
        print(f"  FAIL {name}\n       vf={vf_result!r}\n       pd={pd_result!r}")


def ab(name, fn):
    import re

    def norm(s):
        # 归一化复数 repr 差异：np.complex128(1+2j) → 1+2j，
        # 列表内 (1+2j) → 1+2j，报错前缀
        s = re.sub(r"np\.complex128\(([^)]+)\)", r"\1", s)
        s = re.sub(r"\(([^()+\-]*[+-][^()]*j)\)", r"\1", s)
        s = s.replace("Cannot convert to complex: ", "")
        return s

    try:
        e = norm(repr(fn("vf")))
    except Exception as ex:
        e = f"{type(ex).__name__}: {ex}"
    try:
        p = norm(repr(fn("pd")))
    except Exception as ex:
        p = f"{type(ex).__name__}: {ex}"
    check(name, e, p)


def _mk(impl, data):
    return vf.Series(data) if impl == "vf" else pd.Series(data)


def to_numpy_c(impl):
    return list(_mk(impl, [1 + 2j, 3 - 1j, None, 0 + 0j]).to_numpy())


def to_numpy_c_no_none(impl):
    return list(_mk(impl, [1 + 2j, 3 - 1j]).to_numpy())


def astype_c(impl):
    return list(_mk(impl, [1 + 2j, 3 - 1j, None, 0 + 0j]).astype("complex").to_numpy())


def astype_c_from_str(impl):
    return list(_mk(impl, ["1+2j", "3-1j"]).astype("complex").to_numpy())


def astype_c_bad(impl):
    return list(_mk(impl, ["x", "y"]).astype("complex").to_numpy())


def str_col_not_complex(impl):
    return list(_mk(impl, ["a", "b"]).to_numpy())


def sort_c(impl):
    return list(_mk(impl, [1 + 2j, 3 - 1j, None, 0 + 0j]).sort_values().to_numpy())


print("== complex parity ==")
ab("to_numpy complex(含 None)", to_numpy_c)
ab("to_numpy complex(无 None)", to_numpy_c_no_none)
ab("astype complex", astype_c)
ab("astype complex from str", astype_c_from_str)
ab("astype complex 非法字符串", astype_c_bad)
ab("纯字符串列不误判", str_col_not_complex)
ab("sort_values complex", sort_c)

print(f"\n总计: PASS={PASS} FAIL={FAIL}")
sys.exit(1 if FAIL else 0)
