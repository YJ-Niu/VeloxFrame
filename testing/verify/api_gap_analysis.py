"""API 差距分析：枚举 pandas 3.x 的 Series/DataFrame 公开方法，
对照 veloxframe 找出缺失项，供"对齐最新 pandas"任务使用。

用法: .venv/bin/python testing/verify/api_gap_analysis.py
"""

import inspect

import pandas as pd

import veloxframe as rpd
from veloxframe import DataFrame, Series


def public_names(obj_cls, exclude_prefix="_"):
    names = set()
    for name in dir(obj_cls):
        if name.startswith(exclude_prefix):
            continue
        attr = inspect.getattr_static(obj_cls, name, None)
        # 只要方法/属性（含 data descriptor），排除纯类属性常量
        names.add(name)
    return names


def is_method_like(cls, name):
    try:
        attr = inspect.getattr_static(cls, name, None)
    except Exception:
        return False
    if attr is None:
        return False
    if isinstance(attr, (staticmethod, classmethod, property)):
        return isinstance(attr, property)  # 属性单独归类
    if callable(attr):
        return True
    return False


def analyze(pd_cls, vf_cls, label):
    pd_names = public_names(pd_cls)
    vf_names = public_names(vf_cls)
    missing = sorted(n for n in pd_names - vf_names)
    extra = sorted(n for n in vf_names - pd_names)
    print(f"===== {label} =====")
    print(f"pandas {len(pd_names)} 个公开名 / veloxframe {len(vf_names)} 个公开名")
    print(f"缺失 {len(missing)}: " + ", ".join(missing))
    print(f"veloxframe 独有 {len(extra)}: " + ", ".join(extra))
    print()
    return missing


analyze(pd.Series, Series, "Series")
analyze(pd.DataFrame, DataFrame, "DataFrame")

# 顶层函数
import veloxframe

pd_top = {n for n in dir(pd) if not n.startswith("_") and n.islower() or (
    n for n in dir(pd) if not n.startswith("_"))}
vf_top = {n for n in dir(rpd) if not n.startswith("_")}
missing_top = sorted(n for n in dir(pd) if not n.startswith("_") and n not in vf_top)
print(f"===== 顶层 =====")
print(f"pandas 有 {len([n for n in dir(pd) if not n.startswith('_')])} 个顶层名")
print(f"缺失 {len(missing_top)}: " + ", ".join(missing_top))
