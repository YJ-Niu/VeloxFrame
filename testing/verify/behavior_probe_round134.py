"""第一百三十四轮行为对照探针（第 134 轮）：D.cov 38 列混合缺失 has_missing_global
（133 轮后 38 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll、风险项）/ S.cov n=36 ddof=36 含 None
（133 轮后 n-ddof=0 num≠0、风险项）/ D.corr 37 列含 35 全缺失 kendall（133 轮后 37 列
a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk、风险项）/ DGB.transform list 含 18 str+2 callable 混合
（133 轮后深度混合+白名单、风险项）/ D.stack MI 列 38 级 level=5（133 轮后 38 级、风险项）/
S.str.wrap width=35（133 轮后 width=35、风险项）/ D.pivot_table margins aggfunc=list
values=list 31 values 含 v31（134 轮后 31 values 字典序验证、风险项）/ D.cov n=36 含缺失
ddof=2 混合（133 轮后确认、风险项）/ S.resample 'W-MON' 十二点三周（133 轮后深度、风险项）/
D.stack MI 行 38 级+MI 列 2 级 level=1（134 轮后 38 级行、风险项）/ SGB.agg 37 lambda
（134 轮后 37 lambda、风险项）/ S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊24
（134 轮后深度、风险项）/ D.cov n=37 无缺失 ddof=36（134 轮后确认、风险项）/
S.str.title 混合 Unicode 多语言含爱沙尼亚文（134 轮后爱沙尼亚文、风险项）/ D.unstack MI 行
37 级+MI 列 3 级 level=2（134 轮后 37 级行、风险项）/ S.resample 'W' 十二点三周（134 轮后
十二点、风险项）/ D.cov n=38 含缺失 ddof=1（134 轮后 n=38、风险项）/ S.cov 全有效列 ddof=34
（134 轮后确认、风险项）/ DGB.transform(count) str 白名单内名称验证（134 轮新增、验证 count
str 路径支持性、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round134.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT -> '<missing>'，int/float -> float，bool 保留。

实证（pandas 3.1.1）: D.cov 38 列混合缺失 has_missing_global 全体 ddof=1
（a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll，b,d,e,... 有缺失）38x38 对角 [123.5, 119.1637, 494.0]；
S.cov n=36 ddof=36（n-ddof=0）num≠0 -> inf；D.cov n=37 无缺失 ddof=36 ->
[[4218.0, 8436.0], [8436.0, 16872.0]]；SGB.transform('count') str 路径已支持
（us [2,2,2,2] 与 pd 一致）。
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
    if v is pd.NaT:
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


def srep_r(s, nd=10):
    """Series 归一 + 浮点容差（10 位小数）。"""
    vals = [
        round(v, nd) if isinstance(v, float) and not math.isnan(v) else v
        for v in s.values
    ]
    return (list(s.index), vals)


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


def drep_n(d):
    """drep + 列标签 str 归一（架构偏差 ⑥：我方列标签统一 str）。"""
    idx, cols, rows = drep(d)
    return (idx, [str(c) for c in cols], rows)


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

def dc38mix_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0, 72.0, 74.0, 76.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0, 40.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0],
            "g": [None, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "h": [None, None, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "i": [None, None, None, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "j": [None, None, None, None, None, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "k": [None, None, None, None, None, None, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "l": [None, None, None, None, None, None, None, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "m": [None, None, None, None, None, None, None, None, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "n": [None, None, None, None, None, None, None, None, None, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "o": [None, None, None, None, None, None, None, None, None, None, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "p": [None, None, None, None, None, None, None, None, None, None, None, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "q": [None, None, None, None, None, None, None, None, None, None, None, None, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "r": [None, None, None, None, None, None, None, None, None, None, None, None, None, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "s": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "t": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "u": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "v": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "w": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "x": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "y": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "z": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "aa": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "bb": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "cc": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "dd": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "ee": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "ff": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "gg": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "hh": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "ii": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "jj": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "kk": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "ll": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 35.0, 36.0, 37.0, 38.0, 39.0],
        }
    )


def dc38mix_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0],
            "b": [1.0, 2.0, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0],
            "c": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0, 72.0, 74.0, 76.0],
            "d": [3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0, 40.0],
            "e": [None, 2.0, 3.0, 4.0, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0],
            "f": [1.0, 2.0, 3.0, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0],
            "g": [None, None, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "h": [None, None, None, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "i": [None, None, None, None, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "j": [None, None, None, None, None, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "k": [None, None, None, None, None, None, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "l": [None, None, None, None, None, None, None, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "m": [None, None, None, None, None, None, None, None, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "n": [None, None, None, None, None, None, None, None, None, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "o": [None, None, None, None, None, None, None, None, None, None, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "p": [None, None, None, None, None, None, None, None, None, None, None, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "q": [None, None, None, None, None, None, None, None, None, None, None, None, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "r": [None, None, None, None, None, None, None, None, None, None, None, None, None, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "s": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "t": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "u": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "v": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "w": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "x": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "y": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "z": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "aa": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "bb": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "cc": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "dd": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "ee": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "ff": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "gg": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "hh": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "ii": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "jj": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "kk": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 34.0, 35.0, 36.0, 37.0, 38.0, 39.0],
            "ll": [None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, 35.0, 36.0, 37.0, 38.0, 39.0],
        }
    )


def scov3636_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, None]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0, 72.0, None]),
    )


def scov3636_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, None]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0, 72.0, None]),
    )


def dckend3735_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
            "e": [None, None, None],
            "f": [None, None, None],
            "g": [None, None, None],
            "h": [None, None, None],
            "i": [None, None, None],
            "j": [None, None, None],
            "k": [None, None, None],
            "l": [None, None, None],
            "m": [None, None, None],
            "n": [None, None, None],
            "o": [None, None, None],
            "p": [None, None, None],
            "q": [None, None, None],
            "r": [None, None, None],
            "s": [None, None, None],
            "t": [None, None, None],
            "u": [None, None, None],
            "v": [None, None, None],
            "w": [None, None, None],
            "x": [None, None, None],
            "y": [None, None, None],
            "z": [None, None, None],
            "aa": [None, None, None],
            "bb": [None, None, None],
            "cc": [None, None, None],
            "dd": [None, None, None],
            "ee": [None, None, None],
            "ff": [None, None, None],
            "gg": [None, None, None],
            "hh": [None, None, None],
            "ii": [None, None, None],
            "jj": [None, None, None],
            "kk": [None, None, None],
        }
    )


def dckend3735_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0],
            "b": [None, None, None],
            "c": [2.0, 4.0, 6.0],
            "d": [None, None, None],
            "e": [None, None, None],
            "f": [None, None, None],
            "g": [None, None, None],
            "h": [None, None, None],
            "i": [None, None, None],
            "j": [None, None, None],
            "k": [None, None, None],
            "l": [None, None, None],
            "m": [None, None, None],
            "n": [None, None, None],
            "o": [None, None, None],
            "p": [None, None, None],
            "q": [None, None, None],
            "r": [None, None, None],
            "s": [None, None, None],
            "t": [None, None, None],
            "u": [None, None, None],
            "v": [None, None, None],
            "w": [None, None, None],
            "x": [None, None, None],
            "y": [None, None, None],
            "z": [None, None, None],
            "aa": [None, None, None],
            "bb": [None, None, None],
            "cc": [None, None, None],
            "dd": [None, None, None],
            "ee": [None, None, None],
            "ff": [None, None, None],
            "gg": [None, None, None],
            "hh": [None, None, None],
            "ii": [None, None, None],
            "jj": [None, None, None],
            "kk": [None, None, None],
        }
    )


def dgbtscs32_u():
    return rpd.DataFrame(
        {
            "g": [0, 0, 1],
            "v1": [1.0, 2.0, 3.0],
            "v2": [4.0, 5.0, 6.0],
        }
    )


def dgbtscs32_p():
    return pd.DataFrame(
        {
            "g": [0, 0, 1],
            "v1": [1.0, 2.0, 3.0],
            "v2": [4.0, 5.0, 6.0],
        }
    )


def _lam1_s3c(df):
    return df.sum()


def _lam2_s3c(df):
    return df.max()


def dst385_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples([
            ('c', 'u', 'p', 'q', 'r', 's', 't', 'u2', 'v2', 'w2', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 't2', 'w33', 'w34', 'w35', 'y3'),
            ('c', 'u', 'p', 'q', 'r', 's', 't', 'u2', 'v2', 'w2', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 't2', 'w33', 'w34', 'w35', 'z3'),
        ]),
    )


def dst385_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")]),
        columns=pd.MultiIndex.from_tuples([
            ('c', 'u', 'p', 'q', 'r', 's', 't', 'u2', 'v2', 'w2', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 't2', 'w33', 'w34', 'w35', 'y3'),
            ('c', 'u', 'p', 'q', 'r', 's', 't', 'u2', 'v2', 'w2', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 't2', 'w33', 'w34', 'w35', 'z3'),
        ]),
    )


def sswr35_u():
    return rpd.Series(["hello world", "a b c d e f g h i j k l m n o p q r s t u v w x y z 1 2 3 4 5 6 7 8 9 10"])


def sswr35_p():
    return pd.Series(["hello world", "a b c d e f g h i j k l m n o p q r s t u v w x y z 1 2 3 4 5 6 7 8 9 10"])


def dpivvv32_u():
    return rpd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
            "v3": [9.0, 10.0, 11.0, 12.0],
            "v4": [13.0, 14.0, 15.0, 16.0],
            "v5": [17.0, 18.0, 19.0, 20.0],
            "v6": [21.0, 22.0, 23.0, 24.0],
            "v7": [25.0, 26.0, 27.0, 28.0],
            "v8": [29.0, 30.0, 31.0, 32.0],
            "v9": [33.0, 34.0, 35.0, 36.0],
            "v10": [37.0, 38.0, 39.0, 40.0],
            "v11": [41.0, 42.0, 43.0, 44.0],
            "v12": [45.0, 46.0, 47.0, 48.0],
            "v13": [49.0, 50.0, 51.0, 52.0],
            "v14": [53.0, 54.0, 55.0, 56.0],
            "v15": [57.0, 58.0, 59.0, 60.0],
            "v16": [61.0, 62.0, 63.0, 64.0],
            "v17": [65.0, 66.0, 67.0, 68.0],
            "v18": [69.0, 70.0, 71.0, 72.0],
            "v19": [73.0, 74.0, 75.0, 76.0],
            "v20": [77.0, 78.0, 79.0, 80.0],
            "v21": [81.0, 82.0, 83.0, 84.0],
            "v22": [85.0, 86.0, 87.0, 88.0],
            "v23": [89.0, 90.0, 91.0, 92.0],
            "v24": [93.0, 94.0, 95.0, 96.0],
            "v25": [97.0, 98.0, 99.0, 100.0],
            "v26": [101.0, 102.0, 103.0, 104.0],
            "v27": [105.0, 106.0, 107.0, 108.0],
            "v28": [109.0, 110.0, 111.0, 112.0],
            "v29": [113.0, 114.0, 115.0, 116.0],
            "v30": [117.0, 118.0, 119.0, 120.0],
            "v31": [121.0, 122.0, 123.0, 124.0],
        }
    )


def dpivvv32_p():
    return pd.DataFrame(
        {
            "A": ["x", "x", "y", "y"],
            "B": ["p", "q", "p", "q"],
            "v1": [1.0, 2.0, 3.0, 4.0],
            "v2": [5.0, 6.0, 7.0, 8.0],
            "v3": [9.0, 10.0, 11.0, 12.0],
            "v4": [13.0, 14.0, 15.0, 16.0],
            "v5": [17.0, 18.0, 19.0, 20.0],
            "v6": [21.0, 22.0, 23.0, 24.0],
            "v7": [25.0, 26.0, 27.0, 28.0],
            "v8": [29.0, 30.0, 31.0, 32.0],
            "v9": [33.0, 34.0, 35.0, 36.0],
            "v10": [37.0, 38.0, 39.0, 40.0],
            "v11": [41.0, 42.0, 43.0, 44.0],
            "v12": [45.0, 46.0, 47.0, 48.0],
            "v13": [49.0, 50.0, 51.0, 52.0],
            "v14": [53.0, 54.0, 55.0, 56.0],
            "v15": [57.0, 58.0, 59.0, 60.0],
            "v16": [61.0, 62.0, 63.0, 64.0],
            "v17": [65.0, 66.0, 67.0, 68.0],
            "v18": [69.0, 70.0, 71.0, 72.0],
            "v19": [73.0, 74.0, 75.0, 76.0],
            "v20": [77.0, 78.0, 79.0, 80.0],
            "v21": [81.0, 82.0, 83.0, 84.0],
            "v22": [85.0, 86.0, 87.0, 88.0],
            "v23": [89.0, 90.0, 91.0, 92.0],
            "v24": [93.0, 94.0, 95.0, 96.0],
            "v25": [97.0, 98.0, 99.0, 100.0],
            "v26": [101.0, 102.0, 103.0, 104.0],
            "v27": [105.0, 106.0, 107.0, 108.0],
            "v28": [109.0, 110.0, 111.0, 112.0],
            "v29": [113.0, 114.0, 115.0, 116.0],
            "v30": [117.0, 118.0, 119.0, 120.0],
            "v31": [121.0, 122.0, 123.0, 124.0],
        }
    )


def dcmixn36d2_u():
    return rpd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0, 72.0],
        }
    )


def dcmixn36d2_p():
    return pd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0, 72.0],
        }
    )


def srwmon12_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-03", "2024-01-05", "2024-01-08", "2024-01-10", "2024-01-12", "2024-01-15", "2024-01-16", "2024-01-17", "2024-01-19", "2024-01-21", "2024-01-23"]),
    )


def srwmon12_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-03", "2024-01-05", "2024-01-08", "2024-01-10", "2024-01-12", "2024-01-15", "2024-01-16", "2024-01-17", "2024-01-19", "2024-01-21", "2024-01-23"]),
    )


def dst3821_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([
            ('a', 'x', '1', 'i', 'm', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 'v35', 'v36', 't2'),
            ('a', 'x', '1', 'i', 'm', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 'v35', 'v36', 'u2'),
        ]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def dst3821_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([
            ('a', 'x', '1', 'i', 'm', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 'v35', 'v36', 't2'),
            ('a', 'x', '1', 'i', 'm', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 'v35', 'v36', 'u2'),
        ]),
        columns=pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")]),
    )


def sgag37l_u():
    return rpd.Series([1.0, 2.0, 3.0, 10.0])


def sgag37l_p():
    return pd.Series([1.0, 2.0, 3.0, 10.0])


def ssshcs25_u():
    return rpd.Series(["  你好\U0001F318?@123.456;789:901!  ", "中#文456,789;901:123?@  "])


def ssshcs25_p():
    return pd.Series(["  你好\U0001F318?@123.456;789:901!  ", "中#文456,789;901:123?@  "])


def dcn37d36_u():
    return rpd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0],
            "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0, 72.0, 74.0],
        }
    )


def dcn37d36_p():
    return pd.DataFrame(
        {
            "a": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0],
            "b": [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0, 72.0, 74.0],
        }
    )


def stee_u():
    return rpd.Series(["tere maailm hello world", "café latte"])


def stee_p():
    return pd.Series(["tere maailm hello world", "café latte"])


def duns373l2_u():
    return rpd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([
            ('a', 'x', '1', 'i', 'm', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 'v35', 't2'),
            ('a', 'x', '1', 'i', 'm', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 'v35', 'u2'),
        ]),
        columns=pd.MultiIndex.from_tuples([("c", "u", "p"), ("c", "v", "q")]),
    )


def duns373l2_p():
    return pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.MultiIndex.from_tuples([
            ('a', 'x', '1', 'i', 'm', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 'v35', 't2'),
            ('a', 'x', '1', 'i', 'm', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x2', 'y2', 'z2', 'a2', 'b2', 'c2', 'd2', 'e2', 'f2', 'g2', 'h2', 'i2', 'j2', 'k2', 'l2', 'm2', 'n2', 'o2', 'p2', 'q2', 'r2', 's2', 'v35', 'u2'),
        ]),
        columns=pd.MultiIndex.from_tuples([("c", "u", "p"), ("c", "v", "q")]),
    )


def srw12wk_u():
    return rpd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-03", "2024-01-05", "2024-01-06", "2024-01-08", "2024-01-10", "2024-01-12", "2024-01-13", "2024-01-14", "2024-01-15", "2024-01-17", "2024-01-19"]),
    )


def srw12wk_p():
    return pd.Series(
        [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-03", "2024-01-05", "2024-01-06", "2024-01-08", "2024-01-10", "2024-01-12", "2024-01-13", "2024-01-14", "2024-01-15", "2024-01-17", "2024-01-19"]),
    )


def dcmixn38d1_u():
    return rpd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0, 72.0, 74.0, 76.0],
        }
    )


def dcmixn38d1_p():
    return pd.DataFrame(
        {
            "a": [1.0, None, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0, 36.0, 37.0, 38.0],
            "b": [2.0, 4.0, None, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0, 72.0, 74.0, 76.0],
        }
    )


def scovall34_u():
    return (
        rpd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0]),
        rpd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0]),
    )


def scovall34_p():
    return (
        pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0, 32.0, 33.0, 34.0, 35.0]),
        pd.Series([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0, 54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0]),
    )



# ---------- D.cov 38列混合 / S.cov n=36 ddof=36 ----------

t("D.cov 38列混合 ddof=0", lambda: drep_n(dc38mix_u().cov(ddof=0)), lambda: drep_n(dc38mix_p().cov(ddof=0)))
t("S.cov n=36 ddof=36", lambda: norm(scov3636_u()[0].cov(scov3636_u()[1], ddof=36)), lambda: norm(scov3636_p()[0].cov(scov3636_p()[1], ddof=36)))

# ---------- D.corr 37列35全缺失 / DGB.transform 18str+2callable ----------

t("D.corr 37列35全缺失 kendall", lambda: drep_n(dckend3735_u().corr(method="kendall")), lambda: drep_n(dckend3735_p().corr(method="kendall")))
t("DGB.transform 18str+2callable", lambda: drep_n(dgbtscs32_u().groupby("g").transform(["sum", _lam1_s3c, "mean", _lam2_s3c, "min", "prod", "count", "std", "var", "sem", "skew", "kurt", "median", "size", "nunique", "max", "first", "last", "idxmin", "idxmax"])), lambda: drep_n(dgbtscs32_p().groupby("g").transform(["sum", _lam1_s3c, "mean", _lam2_s3c, "min", "prod", "count", "std", "var", "sem", "skew", "kurt", "median", "size", "nunique", "max", "first", "last", "idxmin", "idxmax"])))

# ---------- D.stack MI列38级 level=5 / S.str.wrap width=35 ----------

t("D.stack MI列38级 level=5", lambda: drep_n(dst385_u().stack(level=5)), lambda: drep_n(dst385_p().stack(level=5)))
t("S.str.wrap width=35", lambda: srep(sswr35_u().str.wrap(35)), lambda: srep(sswr35_p().str.wrap(35)))

# ---------- D.pivot_table margins list 31values / D.cov n=36含缺失 ddof=2 ----------

t("D.pivot_table margins list 31values", lambda: drep_n(dpivvv32_u().pivot_table(values=["v1", "v2", "v3", "v4", "v5", "v6", "v7", "v8", "v9", "v10", "v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19", "v20", "v21", "v22", "v23", "v24", "v25", "v26", "v27", "v28", "v29", "v30", "v31"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)), lambda: drep_n(dpivvv32_p().pivot_table(values=["v1", "v2", "v3", "v4", "v5", "v6", "v7", "v8", "v9", "v10", "v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19", "v20", "v21", "v22", "v23", "v24", "v25", "v26", "v27", "v28", "v29", "v30", "v31"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)))
t("D.cov n=36含缺失 ddof=2", lambda: drep_n(dcmixn36d2_u().cov(ddof=2)), lambda: drep_n(dcmixn36d2_p().cov(ddof=2)))

# ---------- S.resample W-MON 十二点三周 / D.stack 38行+2列 level=1 ----------

t("S.resample W-MON 十二点三周", lambda: srep_r(srwmon12_u().resample("W-MON").mean()), lambda: srep_r(srwmon12_p().resample("W-MON").mean()))
t("D.stack 38行+2列 level=1", lambda: drep_n(dst3821_u().stack(level=1)), lambda: drep_n(dst3821_p().stack(level=1)))

# ---------- SGB.agg 37 lambda / S.str.strip 中文+emoji+符号+数字+标点+特殊24 ----------

t("SGB.agg 37 lambda", lambda: drep_n(sgag37l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod(), lambda x: x.count(), lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.var(), lambda x: x.skew(), lambda x: x.kurt(), lambda x: x.nunique(), lambda x: x.size(), lambda x: x.max() - x.min(), lambda x: x.sum() / x.count(), lambda x: x.min() + x.max(), lambda x: x.std() + x.mean(), lambda x: x.max() * 2, lambda x: x.min() * 2, lambda x: x.mean() * 2, lambda x: x.count() + 1, lambda x: x.max() + 1, lambda x: x.min() + 1, lambda x: x.median() * 2, lambda x: x.prod() + 1, lambda x: x.count() * 2, lambda x: x.mean() + 1, lambda x: x.std() + 1, lambda x: x.var() + 1, lambda x: x.sem() + 1, lambda x: x.max() - x.min() + 1])), lambda: drep_n(sgag37l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod(), lambda x: x.count(), lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.var(), lambda x: x.skew(), lambda x: x.kurt(), lambda x: x.nunique(), lambda x: x.size(), lambda x: x.max() - x.min(), lambda x: x.sum() / x.count(), lambda x: x.min() + x.max(), lambda x: x.std() + x.mean(), lambda x: x.max() * 2, lambda x: x.min() * 2, lambda x: x.mean() * 2, lambda x: x.count() + 1, lambda x: x.max() + 1, lambda x: x.min() + 1, lambda x: x.median() * 2, lambda x: x.prod() + 1, lambda x: x.count() * 2, lambda x: x.mean() + 1, lambda x: x.std() + 1, lambda x: x.var() + 1, lambda x: x.sem() + 1, lambda x: x.max() - x.min() + 1])))
t("S.str.strip 中文+emoji+符号+数字+标点+特殊24", lambda: srep(ssshcs25_u().str.strip("!@#?0123456789.,;:")), lambda: srep(ssshcs25_p().str.strip("!@#?0123456789.,;:")))

# ---------- D.cov n=37 无缺失 ddof=36 / S.str.title 爱沙尼亚文 ----------

t("D.cov n=37 无缺失 ddof=36", lambda: drep_n(dcn37d36_u().cov(ddof=36)), lambda: drep_n(dcn37d36_p().cov(ddof=36)))
t("S.str.title 爱沙尼亚文", lambda: srep(stee_u().str.title()), lambda: srep(stee_p().str.title()))

# ---------- D.unstack 37行+3列 level=2 / S.resample W 十二点三周 ----------

t("D.unstack 37行+3列 level=2", lambda: drep_n(duns373l2_u().unstack(level=2)), lambda: drep_n(duns373l2_p().unstack(level=2)))
t("S.resample W 十二点三周", lambda: srep_r(srw12wk_u().resample("W").mean()), lambda: srep_r(srw12wk_p().resample("W").mean()))

# ---------- D.cov n=38 含缺失 ddof=1 / S.cov 全有效列 ddof=34 ----------

t("D.cov n=38 含缺失 ddof=1", lambda: drep_n(dcmixn38d1_u().cov(ddof=1)), lambda: drep_n(dcmixn38d1_p().cov(ddof=1)))
t("S.cov 全有效列 ddof=34", lambda: round(norm(scovall34_u()[0].cov(scovall34_u()[1], ddof=34)), 10), lambda: round(norm(scovall34_p()[0].cov(scovall34_p()[1], ddof=34)), 10))

# ---------- DGB.transform(count) str 白名单内名称验证 ----------

t("DGB.transform(count) str", lambda: drep_n(dgbtscs32_u().groupby("g").transform("count")), lambda: drep_n(dgbtscs32_p().groupby("g").transform("count")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
