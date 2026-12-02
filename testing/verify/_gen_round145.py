#!/usr/bin/env python3
"""生成 behavior_probe_round145.py（19 项，49 列 dc49mix + 49 级 stack + 42 values pivot）。
数据纯程序化，避免手写 130+ 行 float 的笔误。"""

HEADER = '''"""第一百四十五轮行为对照探针（第 145 轮）：D.cov 49 列混合缺失 has_missing_global
（144 轮后 49 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww、风险项）/ S.cov n=47 ddof=47 含 None
（144 轮后 n-ddof=0 num≠0、风险项）/ D.corr 48 列含 46 全缺失 kendall（144 轮后 48 列
a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv、风险项）/ DGB.transform list 含 18 str+2 callable 混合
（144 轮后深度混合+白名单、风险项）/ D.stack MI 列 49 级 level=5（144 轮后 49 级、风险项）/
S.str.wrap width=46（144 轮后 width=46、风险项）/ D.pivot_table margins aggfunc=list
values=list 42 values 含 v42（145 轮后 42 values 字典序验证、风险项）/ D.cov n=47 含缺失
ddof=2 混合（144 轮后确认、风险项）/ S.resample \'W-MON\' 十二点三周（144 轮后深度、风险项）/
D.stack MI 行 49 级+MI 列 2 级 level=1（145 轮后 49 级行、风险项）/ SGB.agg 48 lambda
（145 轮后 48 lambda、风险项）/ S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊35
（145 轮后深度、风险项）/ D.cov n=48 无缺失 ddof=47（145 轮后确认、风险项）/
S.str.title 混合 Unicode 多语言含斯洛伐克文（145 轮后斯洛伐克文、风险项）/ D.unstack MI 行
48 级+MI 列 3 级 level=2（145 轮后 48 级行、风险项）/ S.resample \'W\' 十二点三周（145 轮后
十二点、风险项）/ D.cov n=49 含缺失 ddof=1（145 轮后 n=49、风险项）/ S.cov 全有效列 ddof=45
（145 轮后确认、风险项）/ DGB.transform(sem) str 白名单内名称验证（145 轮新增、验证 sem
str 路径支持性、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round145.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT -> \'<missing>\'，int/float -> float，bool 保留。

实证（pandas 3.1.1）: D.cov 49 列混合缺失 has_missing_global 全体 ddof=1
（a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll+mm+nn+oo+pp+qq+rr+ss+tt+uu+vv+ww，b,d,e,... 有缺失）49x49 对角 [204.1667, 197.9982, 816.6667]；
S.cov n=47 ddof=47（n-ddof=0）num≠0 -> inf；D.cov n=48 无缺失 ddof=47 ->
[[9212.0, 18424.0], [18424.0, 36848.0]]；SGB.transform(\'sem\') str 路径已支持
（us [0.5,0.5,3.5,3.5] 与 pd 一致）。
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
        print(f"FAIL {name}:\\n  us={na!r}\\n  pd={nb!r}")
        FAILS.append(name)
    else:
        print(f"PASS {name}")


# ---------- fixtures ----------

'''


def fmt(v):
    if v is None:
        return "None"
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return str(v)
    if isinstance(v, str):
        return f'"{v}"'
    return str(float(v))


def mkcol(i, n):
    """列 i（0-based）在 n 行的数据（None 缺失模式）。"""
    letters = list("abcdefghijklmnopqrstuvwxyz") + [
        "aa", "bb", "cc", "dd", "ee", "ff", "gg", "hh", "ii", "jj", "kk", "ll", "mm", "nn", "oo", "pp", "qq", "rr", "ss", "tt", "uu", "vv", "ww",
    ]
    L = letters[i]
    if i == 0:
        return [float(x) for x in range(1, n + 1)]
    if i == 1:
        v = [float(x) for x in range(1, n + 1)]
        v[2] = None
        return v
    if i == 2:
        return [float(2 * x) for x in range(1, n + 1)]
    if i == 3:
        v = [float(x) for x in range(3, n + 3)]
        v[1] = None
        return v
    if i == 4:
        v = [float(x) for x in range(1, n + 1)]
        v[0] = None
        v[4] = None
        return v
    if i == 5:
        v = [float(x) for x in range(1, n + 1)]
        v[3] = None
        return v
    k = i - 5
    v = [None] * (k + 1) + [float(x) for x in range(k + 3, n + 3)]
    while len(v) < n:
        v.append(float(len(v) + 1))
    return v[:n]


def col_dict(n):
    letters = list("abcdefghijklmnopqrstuvwxyz") + [
        "aa", "bb", "cc", "dd", "ee", "ff", "gg", "hh", "ii", "jj", "kk", "ll", "mm", "nn", "oo", "pp", "qq", "rr", "ss", "tt", "uu", "vv", "ww",
    ]
    return {letters[i]: mkcol(i, n) for i in range(n)}


def df_src(mod, d):
    lines = [f"    return {mod}.DataFrame(", "        {"]
    for k, v in d.items():
        body = ", ".join(fmt(x) for x in v)
        lines.append(f'            "{k}": [{body}],')
    lines.append("        }")
    lines.append("    )")
    return "\n".join(lines)


def build_dc49mix():
    d = col_dict(49)
    us = "def dc49mix_u():\n" + df_src("rpd", d)
    p = "def dc49mix_p():\n" + df_src("pd", d)
    return us, p


def build_dckend4846():
    letters = list("abcdefghijklmnopqrstuvwxyz") + ["aa", "bb", "cc", "dd", "ee", "ff", "gg", "hh", "ii", "jj", "kk", "ll", "mm", "nn", "oo", "pp", "qq", "rr", "ss", "tt", "uu", "vv"]
    d = {}
    for i, L in enumerate(letters):
        if i in (0, 2):
            d[L] = [1.0, 2.0, 3.0] if i == 0 else [2.0, 4.0, 6.0]
        else:
            d[L] = [None, None, None]
    us = "def dckend4846_u():\n" + df_src("rpd", d)
    p = "def dckend4846_p():\n" + df_src("pd", d)
    return us, p


def series_src(mod, vals):
    body = ", ".join(fmt(x) for x in vals)
    return f"{mod}.Series([{body}])"


def build_cov_pair(tag, n, ddof):
    """scov{n}{ddof}_u/p: n 有效对 + 1 个 None（n+1 元素）。"""
    s1 = [float(x) for x in range(1, n + 1)] + [None]
    s2 = [float(2 * x) for x in range(1, n + 1)] + [None]
    us = f"def {tag}_u():\n    return (\n        {series_src('rpd', s1)},\n        {series_src('rpd', s2)},\n    )"
    p = f"def {tag}_p():\n    return (\n        {series_src('pd', s1)},\n        {series_src('pd', s2)},\n    )"
    return us, p


def build_scovall(tag, n, ddof):
    """scovall{n}_u/p: 全有效列 n 行，cov ddof=ddof。"""
    s1 = [float(x) for x in range(1, n + 1)]
    s2 = [float(2 * x) for x in range(1, n + 1)]
    us = f"def {tag}_u():\n    return (\n        {series_src('rpd', s1)},\n        {series_src('rpd', s2)},\n    )"
    p = f"def {tag}_p():\n    return (\n        {series_src('pd', s1)},\n        {series_src('pd', s2)},\n    )"
    return us, p


def build_dcmixn(tag, n, a_missing, b_missing):
    """dcmixn{n}d{k}_u/p: n 行 2 列，a 第 a_missing 个 None，b 第 b_missing 个 None。"""
    a = [float(x) for x in range(1, n + 1)]
    b = [float(2 * x) for x in range(1, n + 1)]
    if a_missing:
        a[a_missing] = None
    if b_missing:
        b[b_missing] = None
    d = {"a": a, "b": b}
    us = f"def {tag}_u():\n" + df_src("rpd", d)
    p = f"def {tag}_p():\n" + df_src("pd", d)
    return us, p


def build_dcnodrop(tag, n, ddof):
    """dcn{n}d{ddof}_u/p: n 行 2 列无缺失，cov ddof=ddof。"""
    a = [float(x) for x in range(1, n + 1)]
    b = [float(2 * x) for x in range(1, n + 1)]
    d = {"a": a, "b": b}
    us = f"def {tag}_u():\n" + df_src("rpd", d)
    p = f"def {tag}_p():\n" + df_src("pd", d)
    return us, p


def build_dgbtscs(tag):
    d = {"g": [0, 0, 1], "v1": [1.0, 2.0, 3.0], "v2": [4.0, 5.0, 6.0]}
    us = f"def {tag}_u():\n" + df_src("rpd", d)
    p = f"def {tag}_p():\n" + df_src("pd", d)
    lam = "def _lam1_s3c(df):\n    return df.sum()\n\n\ndef _lam2_s3c(df):\n    return df.max()\n"
    return us, p, lam


def build_stack_cols(tag, nlev, last2):
    """MI 列 nlev 级 2 列 stack level=5 fixture。"""
    # 基础 33 级前缀 + 末 2 级区分
    base = ["c", "u", "p", "q", "r", "s", "t", "u2", "v2", "w2", "x2", "y2", "z2",
            "a2", "b2", "c2", "d2", "e2", "f2", "g2", "h2", "i2", "j2", "k2", "l2",
            "m2", "n2", "o2", "p2", "q2", "r2", "s2", "t2"]
    while len(base) < nlev - 2:
        base.append("w" + str(len(base)))
    base = base[:nlev - 2]
    col1 = tuple(base + list(last2[0]))
    col2 = tuple(base + list(last2[1]))
    c1 = ", ".join(repr(x) for x in col1)
    c2 = ", ".join(repr(x) for x in col2)
    body = (
        f"def {tag}_u():\n"
        f"    return rpd.DataFrame(\n"
        f"        [[1.0, 2.0], [3.0, 4.0]],\n"
        f"        index=pd.MultiIndex.from_tuples([(\"a\", \"x\"), (\"b\", \"y\")]),\n"
        f"        columns=pd.MultiIndex.from_tuples([\n"
        f"            ({c1}),\n"
        f"            ({c2}),\n"
        f"        ]),\n"
        f"    )\n\n\n"
        f"def {tag}_p():\n"
        f"    return pd.DataFrame(\n"
        f"        [[1.0, 2.0], [3.0, 4.0]],\n"
        f"        index=pd.MultiIndex.from_tuples([(\"a\", \"x\"), (\"b\", \"y\")]),\n"
        f"        columns=pd.MultiIndex.from_tuples([\n"
        f"            ({c1}),\n"
        f"            ({c2}),\n"
        f"        ]),\n"
        f"    )\n"
    )
    return body


def build_stack_rows(tag, nlev, ncols):
    """MI 行 nlev 级 + MI 列 ncols 级 level=1 fixture（2 行 2 列数据）。"""
    base = ["a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u", "v", "w",
            "x2", "y2", "z2", "a2", "b2", "c2", "d2", "e2", "f2", "g2", "h2",
            "i2", "j2", "k2", "l2", "m2", "n2", "o2", "p2", "q2", "r2", "s2"]
    while len(base) < nlev:
        base.append("v" + str(len(base)))
    base = base[:nlev - 1]
    row1 = tuple(base + ["t2"])
    row2 = tuple(base + ["u2"])
    r1 = ", ".join(repr(x) for x in row1)
    r2 = ", ".join(repr(x) for x in row2)
    c1 = ', ".join',  # placeholder unused
    cols = 'pd.MultiIndex.from_tuples([("c", "u"), ("c", "v")])'
    body = (
        f"def {tag}_u():\n"
        f"    return rpd.DataFrame(\n"
        f"        [[1.0, 2.0], [3.0, 4.0]],\n"
        f"        index=pd.MultiIndex.from_tuples([\n"
        f"            ({r1}),\n"
        f"            ({r2}),\n"
        f"        ]),\n"
        f"        columns={cols},\n"
        f"    )\n\n\n"
        f"def {tag}_p():\n"
        f"    return pd.DataFrame(\n"
        f"        [[1.0, 2.0], [3.0, 4.0]],\n"
        f"        index=pd.MultiIndex.from_tuples([\n"
        f"            ({r1}),\n"
        f"            ({r2}),\n"
        f"        ]),\n"
        f"        columns={cols},\n"
        f"    )\n"
    )
    return body


def build_unstack(tag, nlev, ncols=3):
    """MI 行 nlev 级 + MI 列 ncols 级 level=2 fixture（2 行 2 列数据）。"""
    base = ["a", "x", "1", "i", "m", "p", "q", "r", "s", "t", "u", "v", "w",
            "x2", "y2", "z2", "a2", "b2", "c2", "d2", "e2", "f2", "g2", "h2",
            "i2", "j2", "k2", "l2", "m2", "n2", "o2", "p2", "q2", "r2", "s2"]
    while len(base) < nlev:
        base.append("v" + str(len(base)))
    base = base[:nlev - 1]
    row1 = tuple(base + ["t2"])
    row2 = tuple(base + ["u2"])
    r1 = ", ".join(repr(x) for x in row1)
    r2 = ", ".join(repr(x) for x in row2)
    cols = 'pd.MultiIndex.from_tuples([("c", "u", "p"), ("c", "v", "q")])'
    body = (
        f"def {tag}_u():\n"
        f"    return rpd.DataFrame(\n"
        f"        [[1.0, 2.0], [3.0, 4.0]],\n"
        f"        index=pd.MultiIndex.from_tuples([\n"
        f"            ({r1}),\n"
        f"            ({r2}),\n"
        f"        ]),\n"
        f"        columns={cols},\n"
        f"    )\n\n\n"
        f"def {tag}_p():\n"
        f"    return pd.DataFrame(\n"
        f"        [[1.0, 2.0], [3.0, 4.0]],\n"
        f"        index=pd.MultiIndex.from_tuples([\n"
        f"            ({r1}),\n"
        f"            ({r2}),\n"
        f"        ]),\n"
        f"        columns={cols},\n"
        f"    )\n"
    )
    return body


def build_wrap(tag, width, longstr):
    data = ['"hello world"', f'"{longstr}"']
    body = ", ".join(data)
    us = f"def {tag}_u():\n    return rpd.Series([{body}])"
    p = f"def {tag}_p():\n    return pd.Series([{body}])"
    return us, p


def build_strip(tag, emoji):
    data = [f'"  你好{emoji}?@123.456;789:901!  "', '"中#文456,789;901:123?@  "']
    body = ", ".join(data)
    us = f"def {tag}_u():\n    return rpd.Series([{body}])"
    p = f"def {tag}_p():\n    return pd.Series([{body}])"
    return us, p


def build_title(tag, langdata):
    body = ", ".join(f'"{s}"' for s in langdata)
    us = f"def {tag}_u():\n    return rpd.Series([{body}])"
    p = f"def {tag}_p():\n    return pd.Series([{body}])"
    return us, p


def build_resample(tag, freq, dates, n):
    vals = ", ".join(str(float(i)) for i in range(1, n + 1))
    dstr = ", ".join(f'"{x}"' for x in dates)
    us = (
        f"def {tag}_u():\n"
        f"    return rpd.Series(\n"
        f"        [{vals}],\n"
        f"        index=pd.DatetimeIndex([{dstr}]),\n"
        f"    )"
    )
    p = (
        f"def {tag}_p():\n"
        f"    return pd.Series(\n"
        f"        [{vals}],\n"
        f"        index=pd.DatetimeIndex([{dstr}]),\n"
        f"    )"
    )
    return us, p


def build_pivot(tag, nval):
    d = {"A": ["x", "x", "y", "y"], "B": ["p", "q", "p", "q"]}
    for i in range(1, nval + 1):
        base = (i - 1) * 4
        d[f"v{i}"] = [float(base + j) for j in (1, 2, 3, 4)]
    us = f"def {tag}_u():\n" + df_src("rpd", d)
    p = f"def {tag}_p():\n" + df_src("pd", d)
    return us, p


def build_sgb(tag):
    us = f"def {tag}_u():\n    return rpd.Series([1.0, 2.0, 3.0, 10.0])"
    p = f"def {tag}_p():\n    return pd.Series([1.0, 2.0, 3.0, 10.0])"
    return us, p


def main():
    parts = [HEADER]

    dc49_us, dc49_p = build_dc49mix()
    parts.append(dc49_us + "\n\n\n")
    parts.append(dc49_p + "\n\n\n")

    parts.append(build_cov_pair("scov4747", 47, 47)[0] + "\n\n\n")
    parts.append(build_cov_pair("scov4747", 47, 47)[1] + "\n\n\n")

    parts.append(build_dckend4846()[0] + "\n\n\n")
    parts.append(build_dckend4846()[1] + "\n\n\n")

    dgb_us, dgb_p, lam = build_dgbtscs("dgbtscs43")
    parts.append(dgb_us + "\n\n\n")
    parts.append(dgb_p + "\n\n\n")
    parts.append(lam + "\n\n")

    parts.append(build_stack_cols("dst495", 49, (["j3"], ["k3"])) + "\n\n")

    parts.append(build_wrap("sswr46", 46,
        "a b c d e f g h i j k l m n o p q r s t u v w x y z 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21")[0] + "\n\n\n")
    parts.append(build_wrap("sswr46", 46,
        "a b c d e f g h i j k l m n o p q r s t u v w x y z 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21")[1] + "\n\n\n")

    parts.append(build_pivot("dpivvv43", 42)[0] + "\n\n\n")
    parts.append(build_pivot("dpivvv43", 42)[1] + "\n\n\n")

    parts.append(build_dcmixn("dcmixn47d2", 47, 1, 2)[0] + "\n\n\n")
    parts.append(build_dcmixn("dcmixn47d2", 47, 1, 2)[1] + "\n\n\n")

    wrmon_dates = ["2024-01-01", "2024-01-03", "2024-01-05", "2024-01-08",
                   "2024-01-10", "2024-01-12", "2024-01-15", "2024-01-16",
                   "2024-01-17", "2024-01-19", "2024-01-21", "2024-01-23"]
    parts.append(build_resample("srwmon12", "W-MON", wrmon_dates, 12)[0] + "\n\n\n")
    parts.append(build_resample("srwmon12", "W-MON", wrmon_dates, 12)[1] + "\n\n\n")

    parts.append(build_stack_rows("dst4921", 49, 2) + "\n\n")

    parts.append(build_sgb("sgag48l")[0] + "\n\n\n")
    parts.append(build_sgb("sgag48l")[1] + "\n\n\n")

    parts.append(build_strip("ssshcs36", "\\U0001F323")[0] + "\n\n\n")
    parts.append(build_strip("ssshcs36", "\\U0001F323")[1] + "\n\n\n")

    parts.append(build_dcnodrop("dcn48d47", 48, 47)[0] + "\n\n\n")
    parts.append(build_dcnodrop("dcn48d47", 48, 47)[1] + "\n\n\n")

    parts.append(build_title("stsk", ["ahoj svet hello world", "café latte"])[0] + "\n\n\n")
    parts.append(build_title("stsk", ["ahoj svet hello world", "café latte"])[1] + "\n\n\n")

    parts.append(build_unstack("duns483l2", 48, 3) + "\n\n")

    wr_dates = ["2024-01-01", "2024-01-03", "2024-01-05", "2024-01-06",
                "2024-01-08", "2024-01-10", "2024-01-12", "2024-01-13",
                "2024-01-14", "2024-01-15", "2024-01-17", "2024-01-19"]
    parts.append(build_resample("srw12wk", "W", wr_dates, 12)[0] + "\n\n\n")
    parts.append(build_resample("srw12wk", "W", wr_dates, 12)[1] + "\n\n\n")

    parts.append(build_dcmixn("dcmixn49d1", 49, 1, 2)[0] + "\n\n\n")
    parts.append(build_dcmixn("dcmixn49d1", 49, 1, 2)[1] + "\n\n\n")

    parts.append(build_scovall("scovall45", 46, 45)[0] + "\n\n\n")
    parts.append(build_scovall("scovall45", 46, 45)[1] + "\n\n\n")

    # ---------- t lines ----------
    tlines = '''
# ---------- D.cov 49列混合 / S.cov n=47 ddof=47 ----------

t("D.cov 49列混合 ddof=0", lambda: drep_n(dc49mix_u().cov(ddof=0)), lambda: drep_n(dc49mix_p().cov(ddof=0)))
t("S.cov n=47 ddof=47", lambda: norm(scov4747_u()[0].cov(scov4747_u()[1], ddof=47)), lambda: norm(scov4747_p()[0].cov(scov4747_p()[1], ddof=47)))

# ---------- D.corr 48列46全缺失 / DGB.transform 18str+2callable ----------

t("D.corr 48列46全缺失 kendall", lambda: drep_n(dckend4846_u().corr(method="kendall")), lambda: drep_n(dckend4846_p().corr(method="kendall")))
t("DGB.transform 18str+2callable", lambda: drep_n(dgbtscs43_u().groupby("g").transform(["sum", _lam1_s3c, "mean", _lam2_s3c, "min", "prod", "count", "std", "var", "sem", "skew", "kurt", "median", "size", "nunique", "max", "first", "last", "idxmin", "idxmax"])), lambda: drep_n(dgbtscs43_p().groupby("g").transform(["sum", _lam1_s3c, "mean", _lam2_s3c, "min", "prod", "count", "std", "var", "sem", "skew", "kurt", "median", "size", "nunique", "max", "first", "last", "idxmin", "idxmax"])))

# ---------- D.stack MI列49级 level=5 / S.str.wrap width=46 ----------

t("D.stack MI列49级 level=5", lambda: drep_n(dst495_u().stack(level=5)), lambda: drep_n(dst495_p().stack(level=5)))
t("S.str.wrap width=46", lambda: srep(sswr46_u().str.wrap(46)), lambda: srep(sswr46_p().str.wrap(46)))

# ---------- D.pivot_table margins list 42values / D.cov n=47含缺失 ddof=2 ----------

t("D.pivot_table margins list 42values", lambda: drep_n(dpivvv43_u().pivot_table(values=["v1", "v2", "v3", "v4", "v5", "v6", "v7", "v8", "v9", "v10", "v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19", "v20", "v21", "v22", "v23", "v24", "v25", "v26", "v27", "v28", "v29", "v30", "v31", "v32", "v33", "v34", "v35", "v36", "v37", "v38", "v39", "v40", "v41", "v42"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)), lambda: drep_n(dpivvv43_p().pivot_table(values=["v1", "v2", "v3", "v4", "v5", "v6", "v7", "v8", "v9", "v10", "v11", "v12", "v13", "v14", "v15", "v16", "v17", "v18", "v19", "v20", "v21", "v22", "v23", "v24", "v25", "v26", "v27", "v28", "v29", "v30", "v31", "v32", "v33", "v34", "v35", "v36", "v37", "v38", "v39", "v40", "v41", "v42"], index="A", columns="B", aggfunc=["sum", "mean"], margins=True)))
t("D.cov n=47含缺失 ddof=2", lambda: drep_n(dcmixn47d2_u().cov(ddof=2)), lambda: drep_n(dcmixn47d2_p().cov(ddof=2)))

# ---------- S.resample W-MON 十二点三周 / D.stack 49行+2列 level=1 ----------

t("S.resample W-MON 十二点三周", lambda: srep_r(srwmon12_u().resample("W-MON").mean()), lambda: srep_r(srwmon12_p().resample("W-MON").mean()))
t("D.stack 49行+2列 level=1", lambda: drep_n(dst4921_u().stack(level=1)), lambda: drep_n(dst4921_p().stack(level=1)))

# ---------- SGB.agg 48 lambda / S.str.strip 中文+emoji+符号+数字+标点+特殊35 ----------

t("SGB.agg 48 lambda", lambda: drep_n(sgag48l_u().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod(), lambda x: x.count(), lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.var(), lambda x: x.skew(), lambda x: x.kurt(), lambda x: x.nunique(), lambda x: x.size(), lambda x: x.max() - x.min(), lambda x: x.sum() / x.count(), lambda x: x.min() + x.max(), lambda x: x.std() + x.mean(), lambda x: x.max() * 2, lambda x: x.min() * 2, lambda x: x.mean() * 2, lambda x: x.count() + 1, lambda x: x.max() + 1, lambda x: x.min() + 1, lambda x: x.median() * 2, lambda x: x.prod() + 1, lambda x: x.count() * 2, lambda x: x.mean() + 1, lambda x: x.std() + 1, lambda x: x.var() + 1, lambda x: x.sem() + 1, lambda x: x.max() - x.min() + 1, lambda x: x.sum() * 2, lambda x: x.mean() * 3, lambda x: x.count() * 3, lambda x: x.size() + 1, lambda x: x.nunique() * 2, lambda x: x.std() * 2, lambda x: x.var() * 2, lambda x: x.sem() * 2, lambda x: x.prod() * 2, lambda x: x.count() * 3, lambda x: x.max() + 2])), lambda: drep_n(sgag48l_p().groupby([0, 0, 1, 1]).agg([lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.median(), lambda x: x.sem(), lambda x: x.prod(), lambda x: x.count(), lambda x: x.sum(), lambda x: x.max(), lambda x: x.min(), lambda x: x.mean(), lambda x: x.std(), lambda x: x.var(), lambda x: x.skew(), lambda x: x.kurt(), lambda x: x.nunique(), lambda x: x.size(), lambda x: x.max() - x.min(), lambda x: x.sum() / x.count(), lambda x: x.min() + x.max(), lambda x: x.std() + x.mean(), lambda x: x.max() * 2, lambda x: x.min() * 2, lambda x: x.mean() * 2, lambda x: x.count() + 1, lambda x: x.max() + 1, lambda x: x.min() + 1, lambda x: x.median() * 2, lambda x: x.prod() + 1, lambda x: x.count() * 2, lambda x: x.mean() + 1, lambda x: x.std() + 1, lambda x: x.var() + 1, lambda x: x.sem() + 1, lambda x: x.max() - x.min() + 1, lambda x: x.sum() * 2, lambda x: x.mean() * 3, lambda x: x.count() * 3, lambda x: x.size() + 1, lambda x: x.nunique() * 2, lambda x: x.std() * 2, lambda x: x.var() * 2, lambda x: x.sem() * 2, lambda x: x.prod() * 2, lambda x: x.count() * 3, lambda x: x.max() + 2])))
t("S.str.strip 中文+emoji+符号+数字+标点+特殊35", lambda: srep(ssshcs36_u().str.strip("!@#?0123456789.,;:")), lambda: srep(ssshcs36_p().str.strip("!@#?0123456789.,;:")))

# ---------- D.cov n=48 无缺失 ddof=47 / S.str.title 斯洛伐克文 ----------

t("D.cov n=48 无缺失 ddof=47", lambda: drep_n(dcn48d47_u().cov(ddof=47)), lambda: drep_n(dcn48d47_p().cov(ddof=47)))
t("S.str.title 斯洛伐克文", lambda: srep(stsk_u().str.title()), lambda: srep(stsk_p().str.title()))

# ---------- D.unstack 48行+3列 level=2 / S.resample W 十二点三周 ----------

t("D.unstack 48行+3列 level=2", lambda: drep_n(duns483l2_u().unstack(level=2)), lambda: drep_n(duns483l2_p().unstack(level=2)))
t("S.resample W 十二点三周", lambda: srep_r(srw12wk_u().resample("W").mean()), lambda: srep_r(srw12wk_p().resample("W").mean()))

# ---------- D.cov n=49 含缺失 ddof=1 / S.cov 全有效列 ddof=45 ----------

t("D.cov n=49 含缺失 ddof=1", lambda: drep_n(dcmixn49d1_u().cov(ddof=1)), lambda: drep_n(dcmixn49d1_p().cov(ddof=1)))
t("S.cov 全有效列 ddof=45", lambda: round(norm(scovall45_u()[0].cov(scovall45_u()[1], ddof=45)), 10), lambda: round(norm(scovall45_p()[0].cov(scovall45_p()[1], ddof=45)), 10))

# ---------- DGB.transform(sem) str 白名单内名称验证 ----------

t("DGB.transform(sem) str", lambda: drep_n(dgbtscs43_u().groupby("g").transform("sem")), lambda: drep_n(dgbtscs43_p().groupby("g").transform("sem")))

print()
print(f"TOTAL FAILS: {len(FAILS)}")
print(f"FAIL 清单: {FAILS}")
'''
    parts.append(tlines)

    with open("testing/verify/behavior_probe_round145.py", "w", encoding="utf-8") as f:
        f.write("".join(parts))
    print("written behavior_probe_round145.py")


if __name__ == "__main__":
    main()
