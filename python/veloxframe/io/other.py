"""ORC / Stata / HDF / SPSS / GBQ 等其他 IO

由 veloxframe/io.py 拆分而来，向后兼容通过 :mod:`veloxframe.io` 包入口保证。
"""

from __future__ import annotations

from ..dataframe import DataFrame
from ..series import Series  # noqa: F401  # 部分函数需要

from .arrow import _arrow_table_to_dataframe, _dataframe_to_arrow_table


def read_orc(path: str, **kwargs) -> DataFrame:
    """从 ORC 文件读取 DataFrame。

    需安装 pyarrow：pip install pyarrow
    """
    try:
        import pyarrow.orc as orc

        orc_file = orc.ORCFile(path)
        table = orc_file.read()
        return _arrow_table_to_dataframe(table)
    except ImportError:
        raise ImportError(
            "read_orc requires pyarrow to be installed. "
            "Install with: pip install pyarrow"
        )


def to_orc(df: DataFrame, path: str, **kwargs) -> None:
    """将 DataFrame 写入 ORC 文件。

    需安装 pyarrow：pip install pyarrow
    """
    try:
        import pyarrow.orc as orc

        table = _dataframe_to_arrow_table(df)
        orc.write_table(table, path)
    except ImportError:
        raise ImportError(
            "to_orc requires pyarrow to be installed. "
            "Install with: pip install pyarrow"
        )


def read_stata(path: str, **kwargs) -> DataFrame:
    """从 Stata .dta 文件读取 DataFrame。

    需安装 pyreadstat：pip install pyreadstat
    """
    try:
        import pyreadstat

        df, _ = pyreadstat.read_dta(path)
        # 转换为 veloxframe DataFrame
        return DataFrame(df.to_dict(orient="list"))
    except ImportError:
        raise ImportError(
            "read_stata requires pyreadstat to be installed. "
            "Install with: pip install pyreadstat"
        )


def to_stata(df: DataFrame, path: str, **kwargs) -> None:
    """将 DataFrame 写入 Stata .dta 文件。

    由于 veloxframe 不依赖 主流库，此函数回退为写入 CSV 格式。
    如需真正的 .dta 格式，请手动转换为 主流库 DataFrame 后使用 pyreadstat。
    """
    import warnings

    warnings.warn(
        "to_stata: veloxframe 不依赖 主流库，无法直接写入 .dta 格式。"
        "回退为写入 CSV 格式。如需 .dta 格式，请手动处理。"
    )
    from . import to_csv

    to_csv(df, path.replace(".dta", ".csv"))


def read_hdf(path_or_buf, key: str = "data", **kwargs) -> DataFrame:
    """从 HDF5 文件读取 DataFrame。

    需安装 tables：pip install tables
    """
    try:
        import tables

        with tables.open_file(path_or_buf, mode="r") as h5file:
            if key in h5file:
                table = h5file.get_node(key)
                data = {col: table.col(col) for col in table.colnames}
                return DataFrame(data)
            raise KeyError(f"Key '{key}' not found in HDF5 file")
    except ImportError:
        raise ImportError(
            "read_hdf requires tables to be installed. "
            "Install with: pip install tables"
        )


def to_hdf(
    df: DataFrame,
    path_or_buf,
    key: str = "data",
    mode: str = "a",
    **kwargs,
) -> None:
    """将 DataFrame 写入 HDF5 文件。

    需安装 tables：pip install tables
    """
    try:
        import tables

        with tables.open_file(path_or_buf, mode=mode, title="veloxframe_hdf") as h5file:
            # 创建或覆盖表格
            if key in h5file:
                h5file.remove_node(key)
            description = {col: tables.Float64Col() for col in df.columns}
            table = h5file.create_table("/", key, description)
            for i in range(len(df)):
                row = table.row
                for col in df.columns:
                    row[col] = (
                        df[col].values[i] if df[col].values[i] is not None else 0.0
                    )
                row.append()
            table.flush()
    except ImportError:
        raise ImportError(
            "to_hdf requires tables to be installed. "
            "Install with: pip install tables"
        )


def read_spss(path: str, **kwargs) -> DataFrame:
    """从 SPSS .sav 文件读取 DataFrame。

    需安装 pyreadstat：pip install pyreadstat
    """
    try:
        import pyreadstat

        df, _ = pyreadstat.read_sav(path)
        return DataFrame(df.to_dict(orient="list"))
    except ImportError:
        raise ImportError(
            "read_spss requires pyreadstat to be installed. "
            "Install with: pip install pyreadstat"
        )


def read_gbq(query: str, project_id: str = None, **kwargs) -> DataFrame:
    """从 Google BigQuery 读取 DataFrame。

    需安装 google-cloud-bigquery：pip install google-cloud-bigquery
    """
    try:
        from google.cloud import bigquery

        client = bigquery.Client(project=project_id)
        query_job = client.query(query)
        results = query_job.result()

        # 转为字典列表
        rows_list = [dict(row) for row in results]
        if not rows_list:
            return DataFrame()

        # 构建 DataFrame
        data = {col: [row.get(col) for row in rows_list] for col in rows_list[0].keys()}
        return DataFrame(data)
    except ImportError:
        raise ImportError(
            "read_gbq requires google-cloud-bigquery to be installed. "
            "Install with: pip install google-cloud-bigquery"
        )


def to_gbq(
    df: DataFrame,
    destination_table: str,
    project_id: str = None,
    if_exists: str = "fail",
    **kwargs,
) -> None:
    """将 DataFrame 写入 Google BigQuery。

    需安装 google-cloud-bigquery：pip install google-cloud-bigquery
    """
    try:
        from google.cloud import bigquery

        client = bigquery.Client(project=project_id)
        table_ref = client.dataset(project_id or "default").table(destination_table)

        # 检查表是否存在
        try:
            client.get_table(table_ref)
            if if_exists == "fail":
                raise ValueError(f"Table {destination_table} already exists")
            elif if_exists == "replace":
                client.delete_table(table_ref)
        except Exception:
            pass

        # 插入数据
        rows_to_insert = [
            {col: df[col].values[i] for col in df.columns} for i in range(len(df))
        ]
        errors = client.insert_rows_json(table_ref, rows_to_insert)
        if errors:
            raise RuntimeError(f"Errors inserting rows: {errors}")
    except ImportError:
        raise ImportError(
            "to_gbq requires google-cloud-bigquery to be installed. "
            "Install with: pip install google-cloud-bigquery"
        )


# ============================================================================
# 辅助函数：to_csv（用于剪贴板等）
# ============================================================================


def _infer_fwf_colspecs(lines: list, nrows: int) -> list:
    """按前 nrows 行的空白对齐推断列范围 [(start, end), ...]。

    算法：以首行的 token 起点为基准列数，每列取所有行中该位置 token 起点
    的众数（平手取最小），与 pandas read_fwf 的推断行为对齐。
    """
    sample = lines[: max(1, int(nrows))]
    if not sample:
        return []

    def _token_starts(line: str) -> list:
        out, i, n = [], 0, len(line)
        while i < n:
            while i < n and line[i] == " ":
                i += 1
            if i < n:
                out.append(i)
                while i < n and line[i] != " ":
                    i += 1
        return out

    base = _token_starts(sample[0])
    if not base:
        return []
    cols = []
    for j in range(len(base)):
        counts: dict = {}
        for line in sample:
            ts = _token_starts(line)
            if j < len(ts):
                counts[ts[j]] = counts.get(ts[j], 0) + 1
        if counts:
            cols.append(min(counts, key=lambda p: (-counts[p], p)))
    cols = sorted(set(cols))
    max_len = max(len(ln) for ln in sample)
    return [(s, e) for s, e in zip(cols, cols[1:] + [max_len])]


def read_fwf(
    filepath_or_buffer,
    *,
    colspecs: "str | list" = "infer",
    widths: "list | None" = None,
    infer_nrows: int = 100,
    iterator: bool = False,
    chunksize: "int | None" = None,
    **kwds,
) -> DataFrame:
    """读取定宽格式文本 (pandas 3.x read_fwf 对齐)。

    :param filepath_or_buffer: 文件路径或文件对象
    :param colspecs: 列范围 [(start, end), ...] / "infer" / "s-e,s-e,..." 字符串
    :param widths: 列宽列表（colspecs="infer" 时生效）
    :param infer_nrows: colspecs="infer" 时用于推断的行数
    :param iterator: 不支持（抛 NotImplementedError）
    :param chunksize: 不支持（抛 NotImplementedError）
    :param kwds: 兼容 read_csv 风格参数，支持 header (0/None) 与 names

    Examples:
        >>> # a.txt 内容: "A   B  C\\n1   2  3\\n45  6  78\\n"
        >>> df = read_fwf("a.txt")
    """
    import os

    if iterator or chunksize is not None:
        raise NotImplementedError("read_fwf: iterator/chunksize not supported")

    # 读取内容
    if hasattr(filepath_or_buffer, "read"):
        text = filepath_or_buffer.read()
    elif isinstance(filepath_or_buffer, (bytes, bytearray)):
        text = filepath_or_buffer.decode("utf-8")
    elif isinstance(filepath_or_buffer, str):
        if not os.path.exists(filepath_or_buffer):
            raise FileNotFoundError(
                f"[Errno 2] No such file or directory: '{filepath_or_buffer}'"
            )
        with open(filepath_or_buffer, "r", encoding="utf-8") as f:
            text = f.read()
    else:
        raise TypeError(
            f"Unsupported buffer type: {type(filepath_or_buffer).__name__}"
        )

    lines = [ln.rstrip("\r\n") for ln in text.splitlines()]
    lines = [ln for ln in lines if ln.strip() != ""]
    if not lines:
        raise ValueError("No rows to read")

    # 解析 colspecs
    if colspecs == "infer" and widths is not None:
        starts, pos = [], 0
        for w in widths:
            starts.append(pos)
            pos += int(w)
        max_len = max(len(ln) for ln in lines)
        specs = [(s, e) for s, e in zip(starts, starts[1:] + [max_len])]
    elif colspecs == "infer":
        specs = _infer_fwf_colspecs(lines, infer_nrows)
    elif isinstance(colspecs, str):
        specs = [
            (int(a), int(b))
            for part in colspecs.split(",")
            for a, b in [part.split("-")]
        ]
    else:
        specs = [(int(s), int(e)) for s, e in colspecs]

    if not specs:
        raise ValueError("No columns could be inferred from the file")

    ncols = len(specs)

    # 表头
    names = kwds.get("names")
    if names is not None:
        names = list(names)
        data_lines = lines
    else:
        header = kwds.get("header", 0)
        if header is None:
            names = [str(i) for i in range(ncols)]
            data_lines = lines
        elif header == 0:
            names = [lines[0][s:e].strip() for s, e in specs]
            data_lines = lines[1:]
        else:
            raise NotImplementedError("read_fwf: header only supports 0/None")

    if len(names) != ncols:
        raise ValueError(
            f"Number of names {len(names)} does not match number of columns {ncols}"
        )

    # 逐行解析：token 数与列数一致时按 token 取，否则按位置切片
    rows = []
    for ln in data_lines:
        toks = ln.split()
        if len(toks) == ncols:
            rows.append(toks)
        else:
            rows.append([ln[s:e].strip() for s, e in specs])

    def _convert(vals: list) -> list:
        vals = [None if v == "" else v for v in vals]
        non_null = [v for v in vals if v is not None]
        if not non_null:
            return vals
        try:
            return [int(v) if v is not None else None for v in vals]
        except (ValueError, TypeError):
            pass
        try:
            return [float(v) if v is not None else None for v in vals]
        except (ValueError, TypeError):
            pass
        return vals

    data = {name: _convert([r[j] for r in rows]) for j, name in enumerate(names)}
    return DataFrame(data)
