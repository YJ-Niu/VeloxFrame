"""Styler: DataFrame 样式 (pandas Styler 风格, 轻量实现)。

提供单元格级/列级样式设置、格式化、highlight/gradient 便利方法与
HTML / LaTeX / 字符串输出。
"""

from __future__ import annotations

import uuid as _uuid


class Styler:
    """DataFrame 样式对象 (由 ``DataFrame.style`` 返回)。

    Examples:
        >>> df.style.set_properties(**{"background-color": "#fff176"})
        >>> df.style.highlight_max(color="#90EE90")
    """

    # 简化配色表 (低值 → 高值)
    _CMAPS = {
        "PuBu": ("#f7fbff", "#08519c"),
        "YlGn": ("#ffffe0", "#00441b"),
        "RdYlBu": ("#ffffd4", "#313695"),
        "Blues": ("#f7fbff", "#08306b"),
    }

    def __init__(
        self,
        data,
        precision: int = None,
        table_attributes: str = None,
        caption: str = None,
        uuid: str = None,
        na_rep: str = None,
    ):
        from .dataframe import DataFrame

        if not isinstance(data, DataFrame):
            raise TypeError("Styler data must be a DataFrame")
        self._data = data
        self._precision = precision
        self._table_attributes = table_attributes or ""
        self._caption = caption
        self._uuid = uuid or _uuid.uuid4().hex[:5]
        self._na_rep = "" if na_rep is None else str(na_rep)
        # 单元格样式: {(row, col): {"css": str, "props": {prop: value}}}
        self._cell_styles: dict = {}
        # 格式化函数: {(row or None, col_name or None): formatter}
        self._format_funcs: dict = {}
        self._table_styles: list = []
        self._sticky = None

    # ---------- subset 解析 ----------

    def _subset_rows_cols(self, subset):
        """subset → (行位置列表, 列位置列表)。

        支持: None / 单个列标签 / (行, 列) 元组; 行/列可为标签、标签列表或 slice。
        """
        df = self._data
        idx_list = df._index if df._index is not None else list(range(len(df)))
        cols = list(df._columns)

        def resolve(labels, full):
            if labels is None:
                return list(range(len(full)))
            if isinstance(labels, slice):
                return list(range(len(full))[labels])
            if isinstance(labels, (list, tuple)):
                want = set(labels)
                return [i for i, x in enumerate(full) if x in want]
            if labels in full:
                return [full.index(labels)]
            return list(range(len(full)))

        if subset is None:
            return list(range(len(df))), list(range(len(cols)))
        if isinstance(subset, tuple) and len(subset) == 2:
            return resolve(subset[0], idx_list), resolve(subset[1], cols)
        return list(range(len(df))), resolve(subset, cols)

    def _set_cell(self, r, c, css=None, props=None):
        st = self._cell_styles.setdefault((r, c), {"css": "", "props": {}})
        if css:
            norm = str(css).strip()
            if norm and ":" not in norm:
                norm = f"background-color: {norm}"
            if norm:
                st["css"] = f"{st['css']}; {norm}" if st["css"] else norm
        if props:
            st["props"].update(props)

    # ---------- 样式设置 ----------

    def set_properties(self, subset=None, **kwargs):
        """设置单元格 CSS 属性。"""
        rows, col_idxs = self._subset_rows_cols(subset)
        for r in rows:
            for c in col_idxs:
                self._set_cell(r, c, props=dict(kwargs))
        return self

    def map(self, func, subset=None, na_rep=None):
        """对每个单元格值应用函数, 返回 CSS 字符串 (pandas 2.1 命名)。"""
        rows, col_idxs = self._subset_rows_cols(subset)
        df = self._data
        cols = df._columns
        for r in rows:
            for c in col_idxs:
                v = df[cols[c]].values[r]
                if v is None or (isinstance(v, float) and v != v):
                    css = na_rep or ""
                else:
                    css = func(v) or ""
                if css:
                    self._set_cell(r, c, css=css)
        return self

    applymap = map  # pandas 旧名

    def apply(self, func, axis: int = 0, subset=None):
        """对每列 (axis=0) 或每行 (axis=1) 应用返回 CSS 列表的函数。"""
        rows, col_idxs = self._subset_rows_cols(subset)
        df = self._data
        cols = df._columns
        if axis == 0:
            for c in col_idxs:
                vals = [df[cols[c]].values[r] for r in rows]
                res = func(vals)
                if isinstance(res, (list, tuple)):
                    for r, css in zip(rows, res):
                        if css:
                            self._set_cell(r, c, css=css)
        else:
            for r in rows:
                vals = [df[cols[c]].values[r] for c in col_idxs]
                res = func(vals)
                if isinstance(res, (list, tuple)):
                    for c, css in zip(col_idxs, res):
                        if css:
                            self._set_cell(r, c, css=css)
        return self

    # ---------- 格式化 ----------

    def format(
        self,
        formatter=None,
        subset=None,
        precision: int = None,
        na_rep: str = None,
    ):
        """设置显示格式化 (formatter 为 str 模板或函数)。"""
        if precision is not None:
            self._precision = precision
        if na_rep is not None:
            self._na_rep = str(na_rep)
        if formatter is not None:
            rows, col_idxs = self._subset_rows_cols(subset)
            cols = self._data._columns
            for c in col_idxs:
                self._format_funcs[(None, cols[c])] = formatter
        return self

    def set_precision(self, precision: int):
        self._precision = precision
        return self

    def set_na_rep(self, na_rep):
        self._na_rep = str(na_rep)
        return self

    def set_caption(self, caption: str):
        self._caption = caption
        return self

    def set_uuid(self, uuid: str):
        self._uuid = uuid
        return self

    def set_table_attributes(self, attributes: str):
        self._table_attributes = attributes
        return self

    def set_table_styles(self, styles, axis: int = 0, overwrite: bool = True):
        """设置表级 CSS 样式规则 (pandas 格式)。"""
        if overwrite:
            self._table_styles = []
        self._table_styles.extend(styles or [])
        return self

    def set_sticky(
        self, axis: str = "index", last_columns=None, rowspan=None, colheader_index=0
    ):
        """表头/索引粘滞 (简化: 仅记录参数并在 HTML 输出中附加标记)。"""
        self._sticky = {
            "axis": axis,
            "last_columns": last_columns,
            "rowspan": rowspan,
            "colheader_index": colheader_index,
        }
        return self

    # ---------- 便利方法 ----------

    def highlight_max(self, subset=None, color: str = "#fff176", axis: int = 0, **kwargs):
        """高亮最大值。"""

        def _f(vals):
            valid = [v for v in vals if v is not None]
            if not valid:
                return [""] * len(vals)
            m = max(valid)
            return [color if v is not None and v == m else "" for v in vals]

        return self.apply(_f, axis=axis, subset=subset)

    def highlight_min(self, subset=None, color: str = "#90EE90", axis: int = 0, **kwargs):
        """高亮最小值。"""

        def _f(vals):
            valid = [v for v in vals if v is not None]
            if not valid:
                return [""] * len(vals)
            m = min(valid)
            return [color if v is not None and v == m else "" for v in vals]

        return self.apply(_f, axis=axis, subset=subset)

    def highlight_null(self, subset=None, color: str = "#fff5f5", **kwargs):
        """高亮缺失值。"""

        def _f(vals):
            return [
                color
                if v is None or (isinstance(v, float) and v != v)
                else ""
                for v in vals
            ]

        return self.apply(_f, axis=0, subset=subset)

    @staticmethod
    def _mix_hex(a: str, b: str, t: float) -> str:
        ai = tuple(int(a[i : i + 2], 16) for i in (1, 3, 5))
        bi = tuple(int(b[i : i + 2], 16) for i in (1, 3, 5))
        mi = tuple(round(x + (y - x) * t) for x, y in zip(ai, bi))
        return "#%02x%02x%02x" % mi

    def background_gradient(
        self,
        cmap: str = "PuBu",
        subset=None,
        axis: int = 0,
        vmin=None,
        vmax=None,
        **kwargs,
    ):
        """按数值高低渐变背景色 (简化双色插值)。"""
        c1, c2 = self._CMAPS.get(cmap, self._CMAPS["PuBu"])

        def _f(vals):
            valid = [v for v in vals if v is not None]
            if not valid:
                return [""] * len(vals)
            lo = vmin if vmin is not None else min(valid)
            hi = vmax if vmax is not None else max(valid)
            if hi == lo:
                mid = self._mix_hex(c1, c2, 0.5)
                return [mid if v is not None else "" for v in vals]
            return [
                self._mix_hex(c1, c2, max(0.0, min(1.0, (v - lo) / (hi - lo))))
                if v is not None
                else ""
                for v in vals
            ]

        return self.apply(_f, axis=axis, subset=subset)

    def bar(self, subset=None, color: str = "#d65f5f", axis: int = 0, **kwargs):
        """按数值大小绘制条形背景 (简化实现)。"""

        def _f(vals):
            valid = [abs(v) for v in vals if v is not None]
            if not valid:
                return [""] * len(vals)
            mx = max(valid)
            out = []
            for v in vals:
                if v is None:
                    out.append("")
                    continue
                w = int(abs(v) / mx * 100)
                direction = "right" if v >= 0 else "left"
                out.append(
                    f"background: linear-gradient(to {direction}, "
                    f"{color} {w}%, transparent {w}%)"
                )
            return out

        return self.apply(_f, axis=axis, subset=subset)

    # ---------- 输出 ----------

    def _format_cell(self, r, ci, v):
        col = self._data._columns[ci]
        fmt = (
            self._format_funcs.get((r, col))
            or self._format_funcs.get((None, col))
            or self._format_funcs.get(None)
        )
        if v is None or (isinstance(v, float) and v != v):
            if fmt is not None and callable(fmt):
                try:
                    return str(fmt(v))
                except Exception:
                    pass
            return self._na_rep
        if fmt is not None:
            try:
                if callable(fmt):
                    return str(fmt(v))
                if isinstance(fmt, str) and "{" in fmt:
                    return fmt.format(v)
                return fmt % v
            except Exception:
                pass
        if isinstance(v, float) and self._precision is not None:
            return f"{v:.{self._precision}f}"
        return str(v)

    def _cell_style_str(self, r, ci) -> str:
        st = self._cell_styles.get((r, ci))
        if not st:
            return ""
        parts = []
        if st.get("css"):
            parts.append(st["css"])
        if st.get("props"):
            parts.append(
                "; ".join(f"{str(k).replace('_', '-')}: {val}" for k, val in st["props"].items())
            )
        return f' style="{"; ".join(parts)}"' if parts else ""

    def _attr_str(self) -> str:
        bits = [f' class="dataframe"', f' id="T_{self._uuid}"']
        if self._table_attributes:
            bits.append(f" {self._table_attributes}")
        return "".join(bits)

    def _css_text(self) -> str:
        """输出单元格样式对应的 CSS 文本 (供 export 使用)。"""
        cols = self._data._columns
        lines = []
        for (r, ci), st in sorted(self._cell_styles.items()):
            sel = f"#T_{self._uuid} .row{r} .col_{cols[ci]}"
            parts = []
            if st.get("css"):
                parts.append(st["css"])
            if st.get("props"):
                parts.append(
                    "; ".join(
                        f"{str(k).replace('_', '-')}: {val}"
                        for k, val in st["props"].items()
                    )
                )
            if parts:
                lines.append(f"{sel} {{ {'; '.join(parts)}; }}")
        return "\n".join(lines)

    def to_html(self, **kwargs) -> str:
        """渲染 HTML 表格 (内联样式)。"""
        df = self._data
        cols = df._columns
        idx_list = df._index if df._index is not None else list(range(len(df)))
        head = "".join(f"<th>{c}</th>" for c in cols)
        rows = []
        for r, i in enumerate(idx_list):
            tds = []
            for ci, c in enumerate(cols):
                v = df[c].values[r]
                style = self._cell_style_str(r, ci)
                text = self._format_cell(r, ci, v)
                tds.append(f'<td{style} class="col_{c}">{text}</td>')
            rows.append(
                f'<tr class="row{r}"><th>{"" if i is None else i}</th>{"".join(tds)}</tr>'
            )
        caption = f"<caption>{self._caption}</caption>" if self._caption else ""
        style_block = ""
        if self._table_styles:
            rules = []
            for rule in self._table_styles:
                sel = rule.get("selector", f"#T_{self._uuid}")
                props = rule.get("props", [])
                prop_str = "; ".join(
                    f"{p[0]}: {p[1]}" if isinstance(p, (list, tuple)) else str(p)
                    for p in props
                )
                rules.append(f"{sel} {{ {prop_str}; }}")
            style_block = f"<style type='text/css'>\n{chr(10).join(rules)}\n</style>\n"
        return (
            f'<div id="T_{self._uuid}_wrap">\n{style_block}'
            f'<table{self._attr_str()}>{caption}\n'
            f'<thead><tr><th></th>{head}</tr></thead>\n<tbody>\n'
            + "\n".join(rows)
            + "\n</tbody>\n</table></div>"
        )

    def to_latex(self, buf=None, **kwargs):
        """渲染 LaTeX tabular (不含样式)。buf=None 返回字符串, 否则写文件/文件对象。"""
        df = self._data
        cols = df._columns
        idx_list = df._index if df._index is not None else list(range(len(df)))
        lines = [r"\begin{tabular}{%s}" % ("l" + "r" * len(cols))]
        lines.append(" & ".join([""] + [str(c) for c in cols]) + r" \\")
        for r, i in enumerate(idx_list):
            cells = ["" if i is None else str(i)]
            for ci, c in enumerate(cols):
                cells.append(self._format_cell(r, ci, df[c].values[r]))
            lines.append(" & ".join(cells) + r" \\")
        lines.append(r"\end{tabular}")
        text = "\n".join(lines)
        if buf is None:
            return text
        if hasattr(buf, "write"):
            buf.write(text)
        else:
            with open(buf, "w", encoding="utf-8") as f:
                f.write(text)
        return None

    def to_string(self, **kwargs) -> str:
        """纯文本渲染 (委托 DataFrame.to_string, 不含样式)。"""
        return self._data.to_string()

    def export(self, stylesheet: str = "both"):
        """导出 (table_id, css_text)。"""
        return self._uuid, self._css_text()

    def pipe(self, func, *args, **kwargs):
        """将 self 传入 func (pandas 管道约定)。"""
        return func(self, *args, **kwargs)

    def __repr__(self) -> str:
        df = self._data
        return f"<Styler: {len(df)}x{len(df._columns)}>"

    def __str__(self) -> str:
        return self.to_html()
