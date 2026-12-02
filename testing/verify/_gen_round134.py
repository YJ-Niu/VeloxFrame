#!/usr/bin/env python3
"""生成 behavior_probe_round134.py（19 项，38 列 dc38mix + 38 级 stack + 31 values pivot）。
数据纯程序化，避免手写 130+ 行 float 的笔误。"""

HEADER = '''"""第一百三十四轮行为对照探针（第 134 轮）：D.cov 38 列混合缺失 has_missing_global
（133 轮后 38 列 a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll、风险项）/ S.cov n=36 ddof=36 含 None
（133 轮后 n-ddof=0 num≠0、风险项）/ D.corr 37 列含 35 全缺失 kendall（133 轮后 37 列
a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk、风险项）/ DGB.transform list 含 18 str+2 callable 混合
（133 轮后深度混合+白名单、风险项）/ D.stack MI 列 38 级 level=5（133 轮后 38 级、风险项）/
S.str.wrap width=35（133 轮后 width=35、风险项）/ D.pivot_table margins aggfunc=list
values=list 31 values 含 v31（134 轮后 31 values 字典序验证、风险项）/ D.cov n=36 含缺失
ddof=2 混合（133 轮后确认、风险项）/ S.resample \'W-MON\' 十二点三周（133 轮后深度、风险项）/
D.stack MI 行 38 级+MI 列 2 级 level=1（134 轮后 38 级行、风险项）/ SGB.agg 37 lambda
（134 轮后 37 lambda、风险项）/ S.str.strip Unicode 混合中文+emoji+符号+数字+标点+特殊24
（134 轮后深度、风险项）/ D.cov n=37 无缺失 ddof=36（134 轮后确认、风险项）/
S.str.title 混合 Unicode 多语言含爱沙尼亚文（134 轮后爱沙尼亚文、风险项）/ D.unstack MI 行
37 级+MI 列 3 级 level=2（134 轮后 37 级行、风险项）/ S.resample \'W\' 十二点三周（134 轮后
十二点、风险项）/ D.cov n=38 含缺失 ddof=1（134 轮后 n=38、风险项）/ S.cov 全有效列 ddof=34
（134 轮后确认、风险项）/ DGB.transform(count) str 白名单内名称验证（134 轮新增、验证 count
str 路径支持性、风险项）。

用法: .venv/bin/python testing/verify/behavior_probe_round134.py
输出: 每项 PASS/FAIL + 差异详情；末尾汇总。
设计: 每项一行 t(name, fa, fb)；约定 fa=我方(veloxframe)、fb=pandas。
归一: None/nan/NaT -> \'<missing>\'，int/float -> float，bool 保留。

实证（pandas 3.1.1）: D.cov 38 列混合缺失 has_missing_global 全体 ddof=1
（a..z+aa+bb+cc+dd+ee+ff+gg+hh+ii+jj+kk+ll，b,d,e,... 有缺失）38x38 对角 [123.5, 119.1637, 494.0]；
S.cov n=36 ddof=36（n-ddof=0）num≠0 -> inf；D.cov n=37 无缺失 ddof=36 ->
[[4218.0, 8436.0], [8436.0, 16872.0]]；SGB.transform(\'count\') str 路径已支持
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
        "aa", "bb", "cc", "dd", "ee", "ff", "gg", "hh", "ii", "jj", "kk", "ll",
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
        "aa", "bb", "cc", "dd", "ee", "ff", "gg", "hh", "ii", "jj", "kk", "ll",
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


def build_dc38mix():
    d = col_dict(38)
    us = "def dc38mix_u():\n" + df_src("rpd", d)
    p = "def dc38mix_p():\n" + df_src("pd", d)
    return us, p


def build_dckend3735():
    letters = list("abcdefghijklmnopqrstuvwxyz") + ["aa", "bb", "cc", "dd", "ee", "ff", "gg", "hh", "ii", "jj", "kk"]
    d = {}
    for i, L in enumerate(letters):
        if i in (0, 2):
            d[L] = [1.0, 2.0, 3.0] if i == 0 else [2.0, 4.0, 6.0]
        else:
            d[L] = [None, None, None]
    us = "def dckend3735_u():\n" + df_src("rpd", d)
    p = "def dckend3735_p():\n" + df_src("pd", d)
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

    dc38_us, dc38_p = build_dc38mix()
    parts.append(dc38_us + "\n\n\n")
    parts.append(dc38_p + "\n\n\n")

    parts.append(build_cov_pair("scov3636", 36, 36)[0] + "\n\n\n")
    parts.append(build_cov_pair("scov3636", 36, 36)[1] + "\n\n\n")

    parts.append(build_dckend3735()[0] + "\n\n\n")
    parts.append(build_dckend3735()[1] + "\n\n\n")

    dgb_us, dgb_p, lam = build_dgbtscs("dgbtscs32")
    parts.append(dgb_us + "\n\n\n")
    parts.append(dgb_p + "\n\n\n")
    parts.append(lam + "\n\n")

    parts.append(build_stack_cols("dst385", 38, (["y3"], ["z3"])) + "\n\n")

    parts.append(build_wrap("sswr35", 35,
        "a b c d e f g h i j k l m n o p q r s t u v w x y z 1 2 3 4 5 6 7 8 9 10")[0] + "\n\n\n")
    parts.append(build_wrap("sswr35", 35,
        "a b c d e f g h i j k l m n o p q r s t u v w x y z 1 2 3 4 5 6 7 8 9 10")[1] + "\n\n\n")

    parts.append(build_pivot("dpivvv32", 31)[0] + "\n\n\n")
    parts.append(build_pivot("dpivvv32", 31)[1] + "\n\n\n")

    parts.append(build_dcmixn("dcmixn36d2", 36, 1, 2)[0] + "\n\n\n")
    parts.append(build_dcmixn("dcmixn36d2", 36, 1, 2)[1] + "\n\n\n")

    wrmon_dates = ["2024-01-01", "2024-01-03", "2024-01-05", "2024-01-08",
                   "2024-01-10", "2024-01-12", "2024-01-15", "2024-01-16",
                   "2024-01-17", "2024-01-19", "2024-01-21", "2024-01-23"]
    parts.append(build_resample("srwmon12", "W-MON", wrmon_dates, 12)[0] + "\n\n\n")
    parts.append(build_resample("srwmon12", "W-MON", wrmon_dates, 12)[1] + "\n\n\n")

    parts.append(build_stack_rows("dst3821", 38, 2) + "\n\n")

    parts.append(build_sgb("sgag37l")[0] + "\n\n\n")
    parts.append(build_sgb("sgag37l")[1] + "\n\n\n")

    parts.append(build_strip("ssshcs25", "\\U0001F318")[0] + "\n\n\n")
    parts.append(build_strip("ssshcs25", "\\U0001F318")[1] + "\n\n\n")

    parts.append(build_dcnodrop("dcn37d36", 37, 36)[0] + "\n\n\n")
    parts.append(build_dcnodrop("dcn37d36", 37, 36)[1] + "\n\n\n")

    parts.append(build_title("stee", ["tere maailm hello world", "café latte"])[0] + "\n\n\n")
    parts.append(build_title("stee", ["tere maailm hello world", "café latte"])[1] + "\n\n\n")

    parts.append(build_unstack("duns373l2", 37, 3) + "\n\n")

    wr_dates = ["2024-01-01", "2024-01-03", "2024-01-05", "2024-01-06",
                "2024-01-08", "2024-01-10", "2024-01-12", "2024-01-13",
                "2024-01-14", "2024-01-15", "2024-01-17", "2024-01-19"]
    parts.append(build_resample("srw12wk", "W", wr_dates, 12)[0] + "\n\n\n")
    parts.append(build_resample("srw12wk", "W", wr_dates, 12)[1] + "\n\n\n")

    parts.append(build_dcmixn("dcmixn38d1", 38, 1, 2)[0] + "\n\n\n")
    parts.append(build_dcmixn("dcmixn38d1", 38, 1, 2)[1] + "\n\n\n")

    parts.append(build_scovall("scovall34", 35, 34)[0] + "\n\n\n")
    parts.append(build_scovall("scovall34", 35, 34)[1] + "\n\n\n")

    # ---------- t lines ----------
    tlines = '''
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
'''
    parts.append(tlines)

    with open("testing/verify/behavior_probe_round134.py", "w", encoding="utf-8") as f:
        f.write("".join(parts))
    print("written behavior_probe_round134.py")


if __name__ == "__main__":
    main()
