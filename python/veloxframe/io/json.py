"""JSON 读写：read_json / to_json

基于 Rust serde_json 实现，释放 GIL 进行解析和序列化，无需 Python json 模块。
"""

from __future__ import annotations

from ..dataframe import DataFrame
from typing import Optional


def _json_text_to_df(text, orient):
    """主流库 3.1.1: JSON 文本解析为 DataFrame (records/columns/split/index/values)。"""
    import json as _json

    root = _json.loads(text)
    # 主流库 3.1.1: 未显式指定 orient 时自动检测格式
    o = orient
    if o == "records" and not (
        isinstance(root, list) and root and isinstance(root[0], dict)
    ):
        if isinstance(root, list):
            o = "values"
        elif isinstance(root, dict):
            if "columns" in root and "data" in root:
                o = "split"
            elif all(isinstance(v, list) for v in root.values()):
                o = "columns"
            else:
                o = "index"

    if o == "records" and isinstance(root, list):
        cols: dict = {}
        for rec in root:
            for k, v in rec.items():
                cols.setdefault(str(k), []).append(v)
        n = len(root)
        for k in list(cols):
            cols[k] = (cols[k] + [None] * n)[:n]
        return DataFrame(cols)
    if o == "columns" and isinstance(root, dict):
        return DataFrame({str(k): list(v) for k, v in root.items()})
    if o == "split" and isinstance(root, dict):
        col_names = root.get("columns", [])
        data = root.get("data", [])
        idx = root.get("index")
        d = {
            str(c): [row[i] for row in data] for i, c in enumerate(col_names)
        }
        df = DataFrame(d)
        if idx is not None:
            df._index = list(idx)
        return df
    if o == "index" and isinstance(root, dict):
        cols = {}
        rows: list = []
        for label, rec in root.items():
            rows.append(label)
            for k, v in rec.items():
                cols.setdefault(str(k), []).append(v)
        return DataFrame(cols, index=rows)
    if o == "values" and isinstance(root, list):
        n_cols = max((len(r) for r in root), default=0)
        cols = {
            str(i): [row[i] if i < len(row) else None for row in root]
            for i in range(n_cols)
        }
        return DataFrame(cols)
    raise ValueError(f"Unsupported JSON orient: {o}")


def read_json(
    path: str,
    orient: Optional[str] = None,
    lines: bool = False,
    encoding: str = "utf-8",
) -> DataFrame:
    """从 JSON 文件读取 DataFrame。

    Parameters
    ----------
    path : str
        JSON 文件路径。
    orient : str, default None
        JSON 格式方向：
        - 'records': list[dict] (每行一个 dict)
        - 'columns': dict[str, dict] (每列一个 dict)
        - 'index': dict[str, dict] (行索引 → 列值)
        - 'split': {'columns': [...], 'data': [[...], ...]}
        - 'values': list[list] (纯二维数组)
        默认 None：主流库 3.1.1 默认 None 为自动检测；本实现未实现自动检测，
        None 按 to_json 的默认写出格式 'columns' 处理（保证写读往返一致）。
    lines : bool, default False
        是否按行读取 JSON (每行一个 JSON 对象)。
    encoding : str, default 'utf-8'
        文件编码。

    Returns
    -------
    DataFrame
    """
    from ..veloxframe import _DataFrame
    from ..veloxframe import read_json as _read_json_rust

    # 主流库 3.1.1: 支持 file-like 对象（StringIO 等）
    if hasattr(path, "read"):
        path = path.read()

    # 主流库 3.1.1: 默认 orient=None（自动检测）；本实现做简化自动检测：
    # 数组 → records，对象 → columns（覆盖 to_json 默认写出格式，保证
    # 写读往返与 records 文本读取的主流用法）
    if orient is None:
        if path.lstrip()[:1] in ("{", "["):
            first = path.lstrip()[:1]
        else:
            with open(path, "r", encoding="utf-8") as _f:
                for ch in _f.read(64):
                    if not ch.isspace():
                        first = ch
                        break
                else:
                    first = "{"
        orient = "records" if first == "[" else "columns"

    # 主流库 3.1.1: 形如 JSON 文本的 str → 直接解析（不当作文件路径）
    if isinstance(path, str) and path.lstrip()[:1] in ("{", "["):
        return _json_text_to_df(path, orient)

    headers, series_list, index = _read_json_rust(path, orient, lines, encoding)
    # 主流库 3.1.1: index 标签数值推断（str "0","1" → int 0,1）
    if index:
        try:
            index = [int(x) for x in index]
        except (TypeError, ValueError):
            try:
                index = [float(x) for x in index]
            except (TypeError, ValueError):
                pass
    return DataFrame._from_inner(
        _DataFrame(headers, series_list), index=index if index else None
    )


def _iso_index_labels(idx, date_format):
    """主流库 3.1.1 date_format='iso': datetime 索引标签 → 'YYYY-MM-DDTHH:MM:SS.SSS'。"""
    from datetime import datetime as _dt

    if date_format != "iso":
        return idx
    return [
        v.strftime("%Y-%m-%dT%H:%M:%S") + ".%03d" % (v.microsecond // 1000)
        if isinstance(v, _dt)
        else v
        for v in idx
    ]


def _iso_datetime_df(df):
    """主流库 3.1.1 date_format='iso': datetime 列 → 'YYYY-MM-DDTHH:MM:SS.SSS' 字符串。"""
    from datetime import datetime as _dt

    from ..dataframe import DataFrame as _DF

    def _iso(v):
        if isinstance(v, _dt):
            return v.strftime("%Y-%m-%dT%H:%M:%S") + ".%03d" % (v.microsecond // 1000)
        sv = str(v)
        base = sv[:19]
        ms = "000"
        if len(sv) > 19 and sv[19] == ".":
            ms = (sv[20:26] + "000000")[:3]
        return base[:10] + "T" + base[11:] + "." + ms

    def _is_dt_col(c):
        vals = df._inner.get_column(c).values
        nn = [v for v in vals if v is not None]
        if not nn:
            return False
        if any(isinstance(v, _dt) for v in nn):
            return True
        return all(isinstance(v, str) and len(v) >= 19 and v[10] == " " for v in nn)

    dt_cols = [c for c in df._columns if _is_dt_col(c)]
    if not dt_cols:
        return df
    new_data = {}
    for c in df._columns:
        vals = df._inner.get_column(c).values
        if c in dt_cols:
            new_data[c] = [_iso(v) if v is not None else None for v in vals]
        else:
            new_data[c] = vals
    idx = list(df._index) if df._index is not None else None
    return _DF(new_data, index=idx)


def to_json(
    df: DataFrame,
    path: Optional[str] = None,
    orient: Optional[str] = None,
    date_format: str = "iso",
    double_precision: int = 10,
    force_ascii: bool = True,
    date_unit: str = "ms",
    default_handler=None,
    lines: bool = False,
    compression: str = "infer",
    index: bool = True,
    indent: Optional[int] = None,
) -> Optional[str]:
    """将 DataFrame 写入 JSON 文件或返回 JSON 字符串。

    Parameters
    ----------
    df : DataFrame
        要写入的 DataFrame。
    path : str, optional
        输出文件路径。None 则返回字符串。
    orient : str, default 'records'
        JSON 格式方向。
    date_format : str, default 'iso'
        日期格式（当前仅支持 'iso'，与 主流库 兼容）。
    double_precision : int, default 10
        浮点数精度（兼容签名，当前忽略）。
    force_ascii : bool, default True
        是否强制 ASCII 编码。
    date_unit : str, default 'ms'
        日期单位（兼容签名，当前忽略）。
    default_handler : callable, optional
        无法序列化对象的处理函数（兼容签名，当前忽略）。
    lines : bool, default False
        是否按行输出 JSON。
    compression : str, default 'infer'
        压缩格式（兼容签名，当前忽略）。
    index : bool, default True
        是否包含索引（兼容签名，当前忽略）。
    indent : int, optional
        缩进空格数。

    Returns
    -------
    str or None
    """
    from ..veloxframe import write_json as _write_json_rust

    # 默认 orient
    if orient is None:
        orient = "columns"

    # 主流库 3.1.1: date_format='iso' → datetime 列序列化为 'YYYY-MM-DDTHH:MM:SS.SSS'
    if date_format == "iso":
        df = _iso_datetime_df(df)

    cols = list(df.columns)
    # 主流库 3.1.1: table orient {schema, data}（数值保真）
    if orient == "table":
        import json
        from datetime import datetime as _dt

        idx = list(df._index) if df._index is not None else list(range(df._nrows))
        col_cache = {c: df._inner.get_column(c).values for c in cols}

        def _ttype(dtype_str):
            if dtype_str in ("int64", "int32", "int16", "int8"):
                return "integer"
            if dtype_str in ("float64", "float32"):
                return "number"
            if dtype_str == "bool":
                return "boolean"
            if "datetime" in dtype_str:
                return "datetime"
            return "string"

        def _jval(v):
            if isinstance(v, _dt):
                return v.strftime("%Y-%m-%dT%H:%M:%S") + ".%03d" % (
                    v.microsecond // 1000
                )
            return v

        if idx:
            _iv = idx[0]
            if isinstance(_iv, bool):
                idx_type = "boolean"
            elif isinstance(_iv, int):
                idx_type = "integer"
            elif isinstance(_iv, float):
                idx_type = "number"
            elif isinstance(_iv, _dt):
                idx_type = "datetime"
            else:
                idx_type = "string"
        else:
            idx_type = "integer"
        fields = [{"name": "index", "type": idx_type}]
        if idx_type == "string":
            fields[0]["extDtype"] = "str"
        for c in cols:
            f = {"name": c, "type": _ttype(df._inner.get_column(c).dtype)}
            if f["type"] == "string":
                f["extDtype"] = "str"
            fields.append(f)
        rows_out = []
        for i in range(df._nrows):
            row = {"index": _jval(idx[i])}
            for c in cols:
                row[c] = _jval(col_cache[c][i])
            rows_out.append(row)
        data = {
            "schema": {
                "fields": fields,
                "primaryKey": ["index"],
            },
            "data": rows_out,
        }
        text = json.dumps(
            data,
            ensure_ascii=force_ascii,
            indent=indent if indent else None,
            separators=(",", ":") if not indent else None,
        )
        if path is None:
            return text
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return None

    # 主流库 3.1.1: values orient [[...], ...]（数值保真）
    if orient == "values":
        import json

        col_cache = {c: df._inner.get_column(c).values for c in cols}
        data = [[col_cache[c][i] for c in cols] for i in range(df._nrows)]
        text = json.dumps(
            data,
            ensure_ascii=force_ascii,
            indent=indent if indent else None,
            separators=(",", ":") if not indent else None,
        )
        if path is None:
            return text
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return None

    # 主流库 3.1.1: split orient {columns, index, data}（数值保真）
    if orient == "split":
        import json

        idx = list(df._index) if df._index is not None else list(range(df._nrows))
        idx = _iso_index_labels(idx, date_format)
        col_cache = {c: df._inner.get_column(c).values for c in cols}
        data = {
            "columns": cols,
            "index": idx,
            "data": [[col_cache[c][i] for c in cols] for i in range(df._nrows)],
        }
        text = json.dumps(
            data,
            ensure_ascii=force_ascii,
            indent=indent if indent else None,
            separators=(",", ":") if not indent else None,
        )
        if path is None:
            return text
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return None

    # 主流库 3.1.1: columns orient {列: {索引标签: 值}}
    if orient == "columns":
        import json

        idx = list(df._index) if df._index is not None else list(range(df._nrows))
        idx = _iso_index_labels(idx, date_format)
        col_cache = {c: df._inner.get_column(c).values for c in cols}
        data = {
            c: {str(idx[i]): col_cache[c][i] for i in range(df._nrows)}
            for c in cols
        }
        text = json.dumps(
            data,
            ensure_ascii=force_ascii,
            indent=indent if indent else None,
            separators=(",", ":") if not indent else None,
        )
        if path is None:
            return text
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return None

    # 主流库 3.1.1: records orient 走 Python 层 JSON 序列化
    # (Rust 路径将数值字符串化，与 pd 的数值输出不符)
    if orient == "records":
        import json

        col_cache = {c: df._inner.get_column(c).values for c in cols}
        rows = [
            {c: col_cache[c][i] for c in cols} for i in range(df._nrows)
        ]
        if lines:
            text = "\n".join(
                json.dumps(r, ensure_ascii=force_ascii, separators=(",", ":"))
                for r in rows
            )
        else:
            text = json.dumps(
                rows,
                ensure_ascii=force_ascii,
                indent=indent if indent else None,
                separators=(",", ":") if not indent else None,
            )
        if path is None:
            return text
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return None

    series_list = [df._inner.get_column(c) for c in cols]
    return _write_json_rust(cols, series_list, path, orient, lines, force_ascii, indent)
