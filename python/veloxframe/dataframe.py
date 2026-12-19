from __future__ import annotations

from datetime import datetime, timedelta
from itertools import compress

import rsarray as rnp

# ============================================================================
# 重新导出辅助类（向后兼容）
# 这些类已迁移到子模块，但 dataframe.py 仍重新导出以保持向后兼容
# ============================================================================
from .groupby.dataframe_groupby import DataFrameGroupBy  # noqa: F401
from .indexing.dataframe_indexers import (  # noqa: F401
    _AtIndexer,
    _IatIndexer,
    _ILocIndexer,
    _IndexerBase,
    _LocIndexer,
)

from .series import Series, _AlignmentResult, _is_missing
from ._internal._sentinels import (  # noqa: F401
    no_default,
    no_default_false,
    no_default_true,
)
from ._internal._series_helpers import shared_default_index
from ._internal._dataframe_helpers import (
    _convert_list_to_basic,
    _is_ndarray,
    _normalize_dtype,
    _to_pylist_columns,
)
from veloxframe.veloxframe import _DataFrame as _PyDataFrame  # type: ignore
from veloxframe.veloxframe import _Series as _PySeries
from veloxframe.veloxframe import (
    read_csv_path,
    read_csv_string,
)
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple, Union

if TYPE_CHECKING:
    from .io import StreamDataFrame
    from .lazyframe import LazyFrame


def _csv_date_format(val, date_format: str) -> str:
    """应用 date_format（datetime 对象走 strftime；字符串化 datetime 反解析后格式化）。

    主流库 3.1.1: date_format 作用于日期类型值；非日期值原样输出。
    """
    if hasattr(val, "strftime"):
        return val.strftime(date_format)
    if isinstance(val, str):
        from datetime import datetime as _dt

        for _fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%d",
        ):
            try:
                return _dt.strptime(val, _fmt).strftime(date_format)
            except ValueError:
                continue
    return str(val)


class DataFrame:
    """二维表格，

    Examples:
        >>> df = DataFrame({'a': [1, 2, 3], 'b': ['x', 'y', 'z']})
        >>> df.shape
        (3, 2)
        >>> df['a'].sum()
        6
    """

    def __init__(
        self,
        data=None,
        columns: Optional[List[str]] = None,
        index=None,
        dtype=None,
        copy: bool = False,
        fastpath: bool = False,
    ):
        """构造 DataFrame。

        :param data: dict[str, list] | list[dict] | list[list] | ndarray | DataFrame
        :param columns: list[str] | None
        :param index: 行索引
        :param dtype: 数据类型
        :param copy: 是否复制数据
        :param fastpath: 是否走快速路径 (内部使用)
        """
        # 如果输入是 Series，转换为单列 DataFrame
        if isinstance(data, Series):
            col_name = data.name if data.name is not None else "0"
            if columns is not None:
                col_name = columns[0] if len(columns) > 0 else col_name
            if index is None:
                index = list(data._index) if data._index is not None else None
            data = {col_name: data.values}

        # 如果输入是 DataFrame，直接复制
        if isinstance(data, DataFrame):
            if columns is None:
                columns = list(data._columns)
            if index is None:
                index = list(data._index) if data._index is not None else None
            col_dict = {}
            for c in columns:
                if c in data._columns:
                    col_dict[c] = data._inner.get_column(c).values
                else:
                    col_dict[c] = [None] * data._nrows
        else:
            col_dict = _to_pylist_columns(data, columns)

        # 处理 dict 中 Series 的 index 对齐
        if isinstance(data, dict) and "__series_alignment__" in col_dict:
            series_alignment = col_dict.pop("__series_alignment__")
            if series_alignment is not None:
                # 确定目标 index
                target_idx = index
                if target_idx is None:
                    # 计算所有 Series index 的并集
                    target_idx = []
                    seen = set()
                    for idx in series_alignment:
                        for i in idx:
                            if i not in seen:
                                seen.add(i)
                                target_idx.append(i)
                # 重新对齐每列数据
                for k, v in data.items():
                    if isinstance(v, Series) and v._index is not None and k in col_dict:
                        if v._index != list(target_idx):
                            val_map = dict(zip(v._index, v.values))
                            col_dict[k] = [val_map.get(i) for i in target_idx]
                # 如果 index 未指定，使用对齐后的目标 index
                if index is None:
                    index = list(target_idx)

        # 处理 dict of dicts 的 index（从内层 dict 的 key 中提取）
        dict_index = col_dict.pop("__dict_index__", None)
        if dict_index is not None and index is None:
            index = list(dict_index)

        # 如果指定了 columns，按照 columns 顺序重排，缺失的列用 None 填充
        if columns is not None:
            # 先确定目标行数（从已有列中获取）
            existing_lengths = [len(col_dict[c]) for c in columns if c in col_dict]
            target_len = max(existing_lengths) if existing_lengths else 0
            col_dict = {c: col_dict.get(c, [None] * target_len) for c in columns}

        col_names = list(col_dict.keys())
        col_values = [col_dict[c] for c in col_names]

        # 处理标量广播：如果某列长度为 1，且其他列长度 > 1，则广播
        max_len = max((len(vs) for vs in col_values), default=0)
        for i, vs in enumerate(col_values):
            if len(vs) == 1 and max_len > 1:
                col_values[i] = vs * max_len

        # 校验每列长度一致
        n = len(col_values[0]) if col_values else 0
        for c, vs in zip(col_names, col_values):
            if len(vs) != n:
                raise ValueError(f"column '{c}' has length {len(vs)} != {n}")

        # 主流库 语义: index 长于列 → 列用 None 补齐到 index 长度;
        # index 短于列 → ValueError
        if index is not None and col_values:
            idx_len = len(index)
            # 主流库 3.1.1: 长度 1 的列广播填充到 index 长度（非 None 补齐）
            for i, vs in enumerate(col_values):
                if len(vs) == 1 and idx_len > 1:
                    col_values[i] = vs * idx_len
            n = len(col_values[0])
            if n < idx_len:
                col_values = [
                    list(vs) + [None] * (idx_len - len(vs)) for vs in col_values
                ]
                n = idx_len
            elif n > idx_len:
                raise ValueError(
                    f"Length of values ({n}) does not match length of index "
                    f"({idx_len})"
                )

        # 构造 Rust 端 Series（转换非基础类型为基础类型）
        # 将非字符串列名转换为字符串（Rust 层要求字符串）
        str_col_names = [str(c) for c in col_names]
        # 规范化 dtype：Python type 对象转换为字符串
        norm_dtype = _normalize_dtype(dtype)
        rust_series_list = []
        # 检测列级别的 dtype 覆盖（如 category、float32 等）
        col_dtype_overrides: Dict[str, str] = {}
        if isinstance(data, dict):
            from . import Categorical as _Categorical
            from .series import Series as _Series
            from . import Timestamp as _Timestamp

            for k, v in data.items():
                if isinstance(v, _Categorical):
                    col_dtype_overrides[str(k)] = "category"
                elif isinstance(v, _Series):
                    # 保留 Series 的 dtype 信息（如 float32/int8/uint8 等数值子类型）
                    sd = v._dtype_str
                    if sd in (
                        "float32",
                        "int8",
                        "int16",
                        "int32",
                        "uint8",
                        "uint16",
                        "uint32",
                        "uint64",
                        "str",
                        "bool",
                        "category",
                        "datetime64[us]",
                        "timedelta64[us]",
                    ):
                        col_dtype_overrides[str(k)] = sd
                elif isinstance(v, _Timestamp):
                    # Timestamp 标量：标记为 datetime64[us]
                    col_dtype_overrides[str(k)] = "datetime64[us]"
                elif isinstance(v, str):
                    # str 标量广播：标记为 str（避免被 Rust 层推断为 object）
                    col_dtype_overrides[str(k)] = "str"
                elif _is_ndarray(v) and hasattr(v, "dtype"):
                    # rsarray ndarray: 保留数值子类型信息
                    nd_dt = str(v.dtype)
                    if nd_dt in (
                        "uint8",
                        "uint16",
                        "uint32",
                        "uint64",
                        "int8",
                        "int16",
                        "int32",
                        "float32",
                    ):
                        col_dtype_overrides[str(k)] = nd_dt
                elif (
                    hasattr(v, "values")
                    and hasattr(v, "__len__")
                    and not isinstance(v, str)
                    and not isinstance(v, (_Series, _Categorical))
                ):
                    # 处理 DatetimeSeries 等有 values 属性的可迭代对象
                    val_dtype = getattr(v, "dtype", None)
                    if isinstance(val_dtype, str) and val_dtype.startswith(
                        "datetime64"
                    ):
                        col_dtype_overrides[str(k)] = "datetime64[us]"
                    elif isinstance(val_dtype, str) and val_dtype.startswith(
                        "timedelta64"
                    ):
                        col_dtype_overrides[str(k)] = "timedelta64[us]"
        self._col_object_values: Dict[str, list] = {}  # 混合类型列的原始值缓存
        for c, vs in zip(str_col_names, col_values):
            # 检测列级 dtype（单遍扫描：all-datetime / all-timedelta / 混合 / 全基础类型），
            # 替代原 non_null 列表 + 多次 all() / 循环的多遍扫描
            col_dtype = norm_dtype
            all_basic = True  # 与 _convert_to_basic 原样返回条件一致（None 或 int/float/str/bool 及子类）
            s0 = None  # P1 快路径候选：Rust C 速度推断的列 Series
            if col_dtype is None:
                # P1 快路径预检：前 64 个非 None 元素皆基础类型 → Rust 推断（C 速度）。
                # 快路径仅用于纯数值（int/float）样本或全 str 样本；样本含 bool
                # （int+bool 混合原路径判 object 混合列，Rust 推断会误捕为数值）→ 全扫。
                all_basic64 = True
                all_str64 = True
                all_numeric64 = True
                seen64 = 0
                for v in vs[:64]:
                    if v is None:
                        continue
                    t = type(v)
                    if t is not bool and t is not int and t is not float and t is not str:
                        all_basic64 = False
                        break
                    if t is not str:
                        all_str64 = False
                    if t is not int and t is not float:
                        all_numeric64 = False
                    seen64 += 1
                    if seen64 >= 64:
                        break
                if all_basic64 and seen64 > 0 and (all_numeric64 or all_str64):
                    s0 = _PySeries(vs, c, dtype=None)
                    if (all_numeric64 and s0.dtype != "object") or (
                        all_str64 and s0.dtype == "object"
                    ):
                        # 纯数值列（非 Object 结果）或全 str 列 → 快路径成功
                        rust_series_list.append(s0)
                        continue
                    # Object + 非全 str：复扫区分（str+数值混合可复用 s0；dt/td/混合走原路径）
                has_non_null = False
                all_dt = True
                all_td = True
                has_numeric = False
                has_other = False
                for v in vs:
                    if v is None:
                        continue
                    has_non_null = True
                    t = type(v)
                    if all_dt and not (t is datetime or isinstance(v, datetime)):
                        all_dt = False
                    if all_td and not (t is timedelta or isinstance(v, timedelta)):
                        all_td = False
                    if all_basic and not (
                        t is int
                        or t is float
                        or t is str
                        or t is bool
                        or isinstance(v, (int, float, str, bool))
                    ):
                        all_basic = False
                    if t is bool:
                        has_other = True
                    elif t is int or t is float:
                        has_numeric = True
                    elif isinstance(v, bool):
                        has_other = True
                    elif isinstance(v, (int, float)):
                        has_numeric = True
                    else:
                        has_other = True
                    if (
                        not all_dt
                        and not all_td
                        and has_numeric
                        and has_other
                        and not all_basic
                    ):
                        # 各判定均已定型，无需继续扫描
                        break
                if has_non_null and all_dt:
                    col_dtype = "datetime64[us]"
                    col_dtype_overrides[c] = "datetime64[us]"
                elif has_non_null and all_td:
                    col_dtype = "timedelta64[us]"
                    col_dtype_overrides[c] = "timedelta64[us]"
                elif has_numeric and has_other:
                    # 混合类型列（int/float + 其他），缓存原始值以便后续还原
                    self._col_object_values[c] = list(vs)
                    col_dtype = "object"
                    col_dtype_overrides[c] = "object"
            # 根据 dtype 预转换值，避免 Rust 端类型不匹配
            if col_dtype == "bool":
                vs = [bool(v) if v is not None else None for v in vs]
            elif col_dtype in ("int64", "int32", "int"):
                vs = [int(v) if v is not None else None for v in vs]
            elif col_dtype in ("float64", "float32", "float"):
                vs = [float(v) if v is not None else None for v in vs]
            elif col_dtype == "object":
                # 混合类型列：转换为字符串供 Rust 层存储，原始值保留在 _col_object_values
                vs = [str(v) if v is not None else None for v in vs]
            elif col_dtype is None and all_basic:
                # 元素皆基础类型（或 None）：Rust 端可直接接受，跳过逐元素转换
                pass
            else:
                # datetime/timedelta/非基础类型（或用户指定特殊 dtype）→ 转基础类型
                vs = _convert_list_to_basic(vs)
            converted_vs = vs
            # P1：预检通过且复扫判定全基础类型（无 dt/td/混合覆盖）→ s0 即
            # _PySeries(vs, c, dtype=None) 的同参结果，直接复用（免二次构造）
            if s0 is not None and col_dtype is None and all_basic:
                rust_series_list.append(s0)
            else:
                rust_series_list.append(_PySeries(converted_vs, c, dtype=col_dtype))

        # 构造 Rust 端 DataFrame
        self._inner = _PyDataFrame(str_col_names, rust_series_list)

        self._raw_columns: List[Any] = list(col_names)
        self._columns: List[str] = str_col_names
        self._nrows: int = n
        # 索引共享缓存：如果传入 Index 对象，保存引用用于 rs.index is df.index 判断
        from .indexes import Index, RangeIndex, MultiIndex, DatetimeIndex

        self._cached_index_ref: Optional[object] = None
        if isinstance(index, (Index, RangeIndex, MultiIndex, DatetimeIndex)):
            self._cached_index_ref = index
            self._index = list(index._data) if hasattr(index, "_data") else list(index)
        elif index is not None:
            self._index = list(index)
        else:
            # 默认 0..n-1 索引：同长度共享列表（免重复物化 1M PyLong）
            self._index = shared_default_index(n)
        self._index_explicit = index is not None
        # MultiIndex 元数据缓存（供 sub(level=...) 等使用）
        self._index_names: Optional[list] = (
            getattr(index, "names", None) if index is not None else None
        )
        if self._index_names is None and index is not None:
            # 单层 Index 也可能有 name
            single_name = getattr(index, "name", None)
            self._index_names = [single_name] if single_name is not None else None
        self._index_freq = getattr(index, "_freq", None) if index is not None else None
        self._index_name_val: Optional[str] = (
            None  # 索引名称（如 from_records 的 index 参数）
        )
        self._columns_name: Optional[str] = None  # 列轴名称
        self._col_dtypes: Dict[str, str] = (
            col_dtype_overrides  # 列 dtype 覆盖（如 category）
        )
        self._col_categories: Dict[str, list] = (
            {}
        )  # 列 categories 保存（如 category 类型的完整 categories）

    # ---------- 属性 ----------

    @property
    def shape(self) -> Tuple[int, int]:
        return (self._nrows, len(self._columns))

    @property
    def columns(self):
        from .indexes import Index, MultiIndex

        mi = getattr(self, "_mi_columns", None)
        if mi is not None:
            return MultiIndex.from_tuples(list(mi))
        # crosstab 等场景：列标签保留原始类型（内部以 str 存储，_col_labels_raw 持原标签）
        raw_labels = getattr(self, "_col_labels_raw", None)
        if raw_labels is not None:
            return Index(
                list(raw_labels),
                name=getattr(self, "_columns_name", None),
            )
        return Index(
            list(self._raw_columns),
            name=getattr(self, "_columns_name", None),
        )

    @columns.setter
    def columns(self, value: List[str]) -> None:
        if len(value) != len(self._columns):
            raise ValueError(
                f"new columns length {len(value)} != old {len(self._columns)}"
            )
        # 将新列名转换为字符串用于 Rust 层（支持 MultiIndex 元组列名）
        str_value = [str(c) if not isinstance(c, str) else c for c in value]
        # 更新 Rust 端 column 名称 - 通过重命名每个 series
        # MVP 简化: 用 values 重建
        old_data = {c: self._inner.get_column(c).values for c in self._columns}
        new_series = [
            _PySeries(old_data[c], str_value[i]) for i, c in enumerate(self._columns)
        ]
        self._inner = _PyDataFrame(str_value, new_series)
        self._columns = list(str_value)
        self._raw_columns = list(value)

    @property
    def dtypes(self) -> "Series":
        result = {}
        for c in self._columns:
            if c in self._col_dtypes:
                result[c] = self._col_dtypes[c]
            else:
                ser = self._inner.get_column(c)
                dt = ser.dtype
                # 映射 Rust 层 dtype
                if dt == "object":
                    vals = ser.values
                    non_null = [v for v in vals if v is not None]
                    if non_null:
                        if all(isinstance(v, str) for v in non_null):
                            # 检查是否为日期格式字符串
                            is_date = True
                            for v in non_null[:20]:
                                if not (
                                    isinstance(v, str)
                                    and len(v) == 10
                                    and v[4] == "-"
                                    and v[7] == "-"
                                ):
                                    is_date = False
                                    break
                            if is_date and len(non_null) > 0:
                                try:
                                    from datetime import datetime

                                    for v in non_null[:5]:
                                        datetime.strptime(v, "%Y-%m-%d")
                                    result[c] = "datetime64[us]"
                                except (ValueError, TypeError):
                                    result[c] = "str"
                            else:
                                result[c] = "str"
                        else:
                            result[c] = "object"
                    else:
                        result[c] = "object"
                else:
                    result[c] = dt
        return Series(result, name=None, dtype="object")

    @property
    def index(self):
        from .indexes import DatetimeIndex, Index
        from datetime import datetime

        # 优先返回缓存的 Index 对象引用，实现索引共享
        if self._cached_index_ref is not None:
            return self._cached_index_ref

        if self._index is not None:
            # 获取 freq（如果存储的 index 有 _freq 属性）
            idx_freq = (
                getattr(self._index, "_freq", None) if self._index is not None else None
            )
            # 主流库 3.1.1: 单层索引名传播（rename_axis 等设置 _index_name_val）
            idx_name = (
                getattr(self, "_index_name_val", None)
                if getattr(self, "_index_names", None) is None
                else None
            )
            # 如果是 datetime 值列表，返回 DatetimeIndex
            if self._index and all(isinstance(v, datetime) for v in self._index):
                result = DatetimeIndex(self._index, freq=idx_freq, name=idx_name)
            else:
                result = Index(self._index, name=idx_name)
            # 缓存创建的 Index 对象，后续访问返回同一引用
            self._cached_index_ref = result
            return result
        return None

    @index.setter
    def index(self, value):
        """设置 DataFrame 的索引。

        :param value: Index / MultiIndex / list / RangeIndex / Series 等
        """
        from .indexes import Index, MultiIndex, RangeIndex, DatetimeIndex

        # 提取内部 list 及可能的 names / freq
        names = None
        freq = None
        # 清除旧的缓存引用
        self._cached_index_ref = None
        if isinstance(value, (MultiIndex, Index, RangeIndex, DatetimeIndex)):
            # 保存 Index 对象引用，用于共享
            self._cached_index_ref = value
        if isinstance(value, MultiIndex):
            values = value.values
            names = getattr(value, "names", None)
        elif isinstance(value, Index):
            values = value.values
            names = getattr(value, "name", None)
            freq = getattr(value, "_freq", None)
        elif isinstance(value, RangeIndex):
            values = value.values
        elif isinstance(value, list):
            values = list(value)
        elif isinstance(value, dict):
            values = list(value.keys())
        elif hasattr(value, "tolist"):
            values = list(value.tolist())
        elif hasattr(value, "__iter__"):
            values = list(value)
        else:
            raise TypeError(f"Cannot use {type(value).__name__} as DataFrame index")

        # 长度校验
        if len(values) != self._nrows:
            raise ValueError(
                f"Length mismatch: Expected axis has {self._nrows} elements, "
                f"new values have {len(values)} elements"
            )

        self._index = values
        # MultiIndex 元数据缓存（供 groupby / sub(level=...) 使用）
        self._index_names = names
        self._index_freq = freq

    @property
    def empty(self) -> bool:
        return self._nrows == 0 or len(self._columns) == 0

    @property
    def size(self) -> int:
        return self._nrows * len(self._columns)

    @property
    def ndim(self) -> int:
        return 2

    @property
    def loc(self):
        """基于标签的索引器。"""
        return _LocIndexer(self)

    @property
    def iloc(self):
        """基于位置的索引器。"""
        return _ILocIndexer(self)

    @property
    def values(self) -> list:
        """返回 list[dict]，每行一个 dict。"""
        # 批量预取列值，消除 N×M 次 PyO3 跨边界
        col_cache = self._cache_columns(self._columns)
        result = []
        for i in range(self._nrows):
            row = {c: col_cache[c][i] for c in self._columns}
            result.append(row)
        return result

    @property
    def T(self) -> "DataFrame":
        """转置 DataFrame。"""
        return self.transpose()

    @property
    def axes(self) -> list:
        """返回轴标签列表 [index, columns]。"""
        return [self._index, list(self._columns)]

    @property
    def nbytes(self) -> int:
        """返回 DataFrame 占用的字节数。"""
        total = 0
        for c in self._columns:
            ser = self._inner.get_column(c)
            total += ser.nbytes
        return total

    @property
    def style(self):
        """返回 Styler 对象 (主流库 Styler 风格)。"""
        from .style import Styler

        return Styler(self)

    # ---------- dunder ----------

    def __len__(self) -> int:
        return self._nrows

    def __repr__(self) -> str:
        return self._format_repr()

    def __str__(self) -> str:
        return self._format_repr()

    # ---------- 比较操作 ----------

    def _apply_comparison(
        self, other, op, op_name="eq", axis=None, level=None, fill_value=None
    ) -> "DataFrame":
        """应用比较操作。

        :param op: 比较函数 (a, b) -> bool
        :param op_name: "eq", "ne", "lt", "gt", "le", "ge" — 用于 NaN 比较规则
        :param axis: 轴向 (当 other 为 Series 时)
        :param level: MultiIndex 层级 (当 axis=0 时)
        :param fill_value: 当"至多一个"操作数缺失时用此值替换缺失方后比较；
            两者均缺失时遵循 NaN 比较规则 (ne → True, 其他 → False)。
        """

        def _is_missing(v) -> bool:
            if v is None:
                return True
            try:
                return v != v  # type: ignore[operator]
            except TypeError:
                return False

        def _compare_pair(a, b) -> bool:
            a_missing = _is_missing(a)
            b_missing = _is_missing(b)
            # 两者都缺失 → NaN 比较规则: ne → True, 其他 → False
            if a_missing and b_missing:
                return op_name == "ne"
            # 至多一个缺失：用 fill_value 替换缺失方
            if a_missing:
                a = fill_value
            if b_missing:
                b = fill_value
            # 替换后仍缺失（fill_value 为 None 时）
            if _is_missing(a) or _is_missing(b):
                return op_name == "ne"
            try:
                return bool(op(a, b))
            except (TypeError, ValueError):
                return op_name == "ne"

        new_data = {}
        # 自动检测 axis
        if axis is None:
            if isinstance(other, Series):
                other_index = (
                    list(other._index)
                    if other._index is not None
                    else list(range(len(other)))
                )
                axis = 1 if set(other_index).issubset(set(self._columns)) else 0
            else:
                axis = 1

        self_index = (
            self._index if self._index is not None else list(range(self._nrows))
        )

        # 计算索引并集 (用于 DataFrame 对齐)
        union_index = None
        other_index = None
        if isinstance(other, DataFrame):
            other_index = (
                other._index if other._index is not None else list(range(other._nrows))
            )
            if self_index != other_index:
                union_index = list(self_index)
                seen = set(self_index)
                for idx in other_index:
                    if idx not in seen:
                        seen.add(idx)
                        union_index.append(idx)
                try:
                    union_index = sorted(union_index)
                except TypeError:
                    pass
            else:
                union_index = list(self_index)

        for c in self._columns:
            ser = self._inner.get_column(c)
            values = ser.values
            if isinstance(other, DataFrame):
                if c in other._columns:
                    other_ser = other._inner.get_column(c)
                    other_values = other_ser.values
                    if len(values) == len(other_values) and union_index == self_index:
                        # 长度相同且索引一致：直接逐元素比较
                        new_data[c] = [
                            _compare_pair(a, b) for a, b in zip(values, other_values)
                        ]
                    else:
                        # 按索引对齐
                        self_map = dict(zip(self_index, values))
                        other_map = dict(zip(other_index, other_values))
                        new_data[c] = [
                            _compare_pair(self_map.get(idx), other_map.get(idx))
                            for idx in union_index
                        ]
                else:
                    # 列在 other 中不存在：self 视为有值，other 缺失
                    if union_index is not None and len(union_index) > len(values):
                        self_map = dict(zip(self_index, values))
                        new_data[c] = [
                            _compare_pair(self_map.get(idx), None)
                            for idx in union_index
                        ]
                    else:
                        new_data[c] = [_compare_pair(a, None) for a in values]
            elif isinstance(other, Series):
                if axis == 0:
                    other_idx = (
                        other._index
                        if other._index is not None
                        else list(range(len(other)))
                    )
                    other_values = other.values
                    other_map = dict(zip(other_idx, other_values))
                    # level 处理
                    if (
                        level is not None
                        and self._index
                        and isinstance(self._index[0], tuple)
                    ):
                        names = getattr(self, "_index_names", None)
                        if isinstance(level, str):
                            if not names or level not in names:
                                raise ValueError(
                                    f"level name {level!r} not found in index names {names}"
                                )
                            level_idx = names.index(level)
                        elif isinstance(level, int):
                            level_idx = level
                        else:
                            raise TypeError(
                                f"level must be int or str, got {type(level).__name__}"
                            )
                        aligned_values = [
                            other_map.get(idx[level_idx]) for idx in self._index
                        ]
                    else:
                        aligned_values = [other_map.get(idx) for idx in self._index]
                    new_data[c] = [
                        _compare_pair(a, b) for a, b in zip(values, aligned_values)
                    ]
                elif axis == 1:
                    other_val = other.get(c)
                    new_data[c] = [_compare_pair(a, other_val) for a in values]
            elif isinstance(other, (int, float, bool, str)):
                new_data[c] = [_compare_pair(a, other) for a in values]
            else:
                raise TypeError(
                    f"comparison not supported between DataFrame and {type(other).__name__}"
                )

        # 处理 other DataFrame 中独有的列
        if isinstance(other, DataFrame) and union_index is not None:
            for c in other._columns:
                if c not in self._columns:
                    other_ser = other._inner.get_column(c)
                    other_values = other_ser.values
                    other_map = dict(zip(other_index, other_values))
                    new_data[c] = [
                        _compare_pair(None, other_map.get(idx)) for idx in union_index
                    ]

        result_df = DataFrame(new_data)
        if union_index is not None:
            result_df.index = union_index
        return result_df

    def __gt__(self, other) -> "DataFrame":
        return self._apply_comparison(other, lambda a, b: a > b, op_name="gt")

    def __lt__(self, other) -> "DataFrame":
        return self._apply_comparison(other, lambda a, b: a < b, op_name="lt")

    def __ge__(self, other) -> "DataFrame":
        return self._apply_comparison(other, lambda a, b: a >= b, op_name="ge")

    def __le__(self, other) -> "DataFrame":
        return self._apply_comparison(other, lambda a, b: a <= b, op_name="le")

    def __eq__(self, other) -> "DataFrame":
        return self._apply_comparison(other, lambda a, b: a == b, op_name="eq")

    def __ne__(self, other) -> "DataFrame":
        return self._apply_comparison(other, lambda a, b: a != b, op_name="ne")

    # ---------- 命名比较方法 ----------

    def gt(self, other, axis="columns", level=None) -> "DataFrame":
        """大于比较: self > other"""
        return self._apply_comparison(
            other,
            lambda a, b: a > b,
            op_name="gt",
            axis=axis,
            level=level,
        )

    def lt(self, other, axis="columns", level=None) -> "DataFrame":
        """小于比较: self < other"""
        return self._apply_comparison(
            other,
            lambda a, b: a < b,
            op_name="lt",
            axis=axis,
            level=level,
        )

    def ge(self, other, axis="columns", level=None) -> "DataFrame":
        """大于等于比较: self >= other"""
        return self._apply_comparison(
            other,
            lambda a, b: a >= b,
            op_name="ge",
            axis=axis,
            level=level,
        )

    def le(self, other, axis="columns", level=None) -> "DataFrame":
        """小于等于比较: self <= other"""
        return self._apply_comparison(
            other,
            lambda a, b: a <= b,
            op_name="le",
            axis=axis,
            level=level,
        )

    def eq(self, other, axis="columns", level=None) -> "DataFrame":
        """等于比较: self == other"""
        return self._apply_comparison(
            other,
            lambda a, b: a == b,
            op_name="eq",
            axis=axis,
            level=level,
        )

    def ne(self, other, axis="columns", level=None) -> "DataFrame":
        """不等于比较: self != other"""
        return self._apply_comparison(
            other,
            lambda a, b: a != b,
            op_name="ne",
            axis=axis,
            level=level,
        )

    # ---------- 算术操作 ----------

    def __add__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: a + b)

    def __radd__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: b + a)

    def __sub__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: a - b)

    def __rsub__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: b - a)

    def __mul__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: a * b)

    def __rmul__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: b * a)

    def __truediv__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: a / b if b != 0 else None)

    def __rtruediv__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: b / a if a != 0 else None)

    def __floordiv__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: a // b if b != 0 else None)

    def __rfloordiv__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: b // a if a != 0 else None)

    def __pow__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: a**b)

    def __rpow__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: b**a)

    def __mod__(self, other) -> "DataFrame":
        return self._apply_arithmetic(other, lambda a, b: a % b if b != 0 else None)

    def __and__(self, other) -> "DataFrame":
        return self._apply_arithmetic(
            other,
            lambda a, b: (
                bool(a) and bool(b) if a is not None and b is not None else None
            ),
        )

    def __or__(self, other) -> "DataFrame":
        return self._apply_arithmetic(
            other,
            lambda a, b: (
                bool(a) or bool(b) if a is not None and b is not None else None
            ),
        )

    def __xor__(self, other) -> "DataFrame":
        return self._apply_arithmetic(
            other,
            lambda a, b: (
                bool(a) != bool(b) if a is not None and b is not None else None
            ),
        )

    def __neg__(self) -> "DataFrame":
        # 对 bool 列，取负相当于逻辑 NOT
        # 批量预取列值，消除 M 次 PyO3 跨边界（内层列表推导式不再重复调用 get_column）
        col_cache = self._cache_columns(self._columns)
        new_data = {}
        for c in self._columns:
            vals = col_cache[c]
            if self._inner.get_column(c).dtype == "bool":
                new_data[c] = [not bool(v) if v is not None else None for v in vals]
            else:
                new_data[c] = [-v if v is not None else None for v in vals]
        return DataFrame(new_data, index=self._index)

    def __invert__(self) -> "DataFrame":
        # 批量预取列值，消除 M 次 PyO3 跨边界
        col_cache = self._cache_columns(self._columns)
        new_data = {}
        for c in self._columns:
            new_data[c] = [
                (not bool(v)) if v is not None else None for v in col_cache[c]
            ]
        return DataFrame(new_data, index=self._index)

    def __abs__(self) -> "DataFrame":
        # 批量预取列值，消除 M 次 PyO3 跨边界
        col_cache = self._cache_columns(self._columns)
        new_data = {}
        for c in self._columns:
            new_data[c] = [abs(v) if v is not None else None for v in col_cache[c]]
        return DataFrame(new_data, index=self._index)

    def _apply_arithmetic(
        self, other, op, axis=None, level=None, fill_value=None
    ) -> "DataFrame":
        """应用算术操作。

        :param level: 当 axis=0 且 self.index 为 MultiIndex 时，按指定层级 (int/name)
            的标签与 other 的索引对齐做广播运算；为 None 时按整体 index 对齐。
        :param fill_value: 当"至多一个"操作数缺失 (None/NaN) 时用此值替换缺失方
        """
        # 主流库: list/tuple 输入视为按列对齐的 Series
        if isinstance(other, (list, tuple)):
            other = Series(list(other), index=list(self._columns))

        def _is_missing(v) -> bool:
            """判断值是否为缺失 (None 或 NaN)。"""
            if v is None:
                return True
            # NaN 检查: v != v 仅对 NaN 为 True
            try:
                return v != v  # type: ignore[operator]
            except TypeError:
                return False

        def _apply_op(a, b):
            """对单对值应用 op，处理缺失值与 fill_value。

            - 两者均缺失 → None (NaN)
            - 至多一个缺失且 fill_value 非 None → 用 fill_value 替换缺失方后运算
            - 至多一个缺失且 fill_value 为 None → None (NaN)
            """
            a_missing = _is_missing(a)
            b_missing = _is_missing(b)
            if a_missing and b_missing:
                return None
            # 至多一个缺失：用 fill_value 替换缺失方
            if a_missing:
                a = fill_value
            if b_missing:
                b = fill_value
            # 替换后仍可能为缺失（fill_value 为 None 时）
            if _is_missing(a) or _is_missing(b):
                return None
            try:
                return op(a, b)
            except (TypeError, ValueError, ZeroDivisionError):
                return None

        # 主流库 语义：other 为 Series 时按列对齐 (axis='columns')，其余按行
        if axis is None:
            axis = 1 if isinstance(other, Series) else 0

        # 规范化 axis 参数
        if isinstance(axis, str):
            if axis == "index" or axis == "rows":
                axis = 0
            elif axis == "columns" or axis == "cols":
                axis = 1
            else:
                raise ValueError(
                    f"axis must be 0, 1, 'index', or 'columns', got {axis}"
                )
        elif axis not in (0, 1):
            raise ValueError(f"axis must be 0 or 1, got {axis}")

        new_data = {}
        # 预计算索引对齐信息（用于 DataFrame + DataFrame）
        self_index = (
            self._index if self._index is not None else list(range(self._nrows))
        )
        other_index = None
        union_index = None
        if isinstance(other, DataFrame):
            other_index = (
                other._index if other._index is not None else list(range(other._nrows))
            )
            # 计算索引并集（保持顺序，先 self 后 other 中新增的）
            union_index = list(self_index)
            seen = set(self_index)
            for idx in other_index:
                if idx not in seen:
                    seen.add(idx)
                    union_index.append(idx)

        for c in self._columns:
            ser = self._inner.get_column(c)
            values = ser.values
            if isinstance(other, DataFrame):
                if c in other._columns:
                    other_ser = other._inner.get_column(c)
                    other_values = other_ser.values
                    if len(values) == len(other_values):
                        # 长度相同：直接逐元素运算
                        new_data[c] = [
                            _apply_op(a, b) for a, b in zip(values, other_values)
                        ]
                    else:
                        # 长度不同：按索引对齐，缺失用 fill_value 填充
                        self_map = dict(zip(self_index, values))
                        other_map = dict(zip(other_index, other_values))
                        new_data[c] = [
                            _apply_op(self_map.get(idx), other_map.get(idx))
                            for idx in union_index
                        ]
                else:
                    # 列在 other 中不存在：self 视为 NaN，用 fill_value 替换
                    if union_index is not None and len(union_index) > len(values):
                        self_map = dict(zip(self_index, values))
                        new_data[c] = [
                            _apply_op(self_map.get(idx), None) for idx in union_index
                        ]
                    else:
                        new_data[c] = [_apply_op(a, None) for a in values]
            elif isinstance(other, Series):
                if axis == 0:
                    # 按行对齐 (index) - 构建从 index label 到 value 的映射
                    other_index = (
                        other._index
                        if other._index is not None
                        else list(range(len(other)))
                    )
                    other_values = other.values
                    other_map = dict(zip(other_index, other_values))
                    # level 处理：当 self._index 是 MultiIndex (tuple list) 时，
                    # 按指定层级的标签与 other 的索引对齐
                    if (
                        level is not None
                        and self._index
                        and isinstance(self._index[0], tuple)
                    ):
                        names = getattr(self, "_index_names", None)
                        if isinstance(level, str):
                            if not names or level not in names:
                                raise ValueError(
                                    f"level name {level!r} not found in index names "
                                    f"{names}"
                                )
                            level_idx = names.index(level)
                        elif isinstance(level, int):
                            level_idx = level
                        else:
                            raise TypeError(
                                f"level must be int or str, got {type(level).__name__}"
                            )
                        # 提取每行该层级的标签
                        aligned_values = [
                            other_map.get(idx[level_idx]) for idx in self._index
                        ]
                    else:
                        # 根据 self._index 整体对齐
                        aligned_values = [other_map.get(idx) for idx in self._index]
                    new_data[c] = [
                        _apply_op(a, b) for a, b in zip(values, aligned_values)
                    ]
                elif axis == 1:
                    # 按列对齐 (columns)
                    other_val = other.get(c)
                    new_data[c] = [_apply_op(a, other_val) for a in values]
            elif isinstance(other, (int, float)):
                new_data[c] = [_apply_op(a, other) for a in values]
            else:
                raise TypeError(
                    f"arithmetic not supported between DataFrame and {type(other).__name__}"
                )

        # 处理 other DataFrame 中独有的列（self 没有的列）
        # self 中没有此列视为 NaN，用 fill_value 替换后与 other 的值做运算
        if isinstance(other, DataFrame) and union_index is not None:
            for c in other._columns:
                if c not in self._columns:
                    other_ser = other._inner.get_column(c)
                    other_values = other_ser.values
                    other_map = dict(zip(other_index, other_values))
                    new_data[c] = [
                        _apply_op(None, other_map.get(idx)) for idx in union_index
                    ]

        # 确定结果的 index
        result_index = self._index
        if isinstance(other, DataFrame) and union_index is not None:
            if len(union_index) != self._nrows:
                result_index = union_index
            elif self._index is None:
                result_index = union_index

        result_df = DataFrame(new_data, index=result_index)

        # 确保 float 列保持 float 类型（避免 Rust 层将 5.0 转换为 int64）
        for c in self._columns:
            ser = self._inner.get_column(c)
            original_dtype = ser.dtype
            if original_dtype in ("float64", "float32", "float16", "float"):
                if c in new_data and new_data[c]:
                    vals = [v for v in new_data[c] if v is not None]
                    if vals and any(isinstance(v, float) for v in vals):
                        # 用 float64 重新创建该列
                        col_idx = result_df._columns.index(c)
                        float_vals = [
                            float(v) if v is not None else None for v in new_data[c]
                        ]
                        new_series = _PySeries(float_vals, c, dtype="float64")
                        # 替换 Rust 层中的列
                        current_cols = list(result_df._columns)
                        current_series = [
                            result_df._inner.get_column(col) for col in current_cols
                        ]
                        current_series[col_idx] = new_series
                        result_df._inner = _PyDataFrame(current_cols, current_series)

        return result_df

    def add(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """加法操作。

        :param other: 另一操作数 (Series / DataFrame / 标量)
        :param axis: 轴向 (0/index 或 1/columns)
        :param level: MultiIndex 的某层级 (int 或 name)，按该层标签与 other 索引对齐
        :param fill_value: 当某操作数为 None/NaN 时用此值替换后再做运算
        """
        return self._apply_arithmetic(
            other,
            lambda a, b: a + b,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def radd(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """反向加法: other + self。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: b + a,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def subtract(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """减法操作 (sub 的别名)。"""
        return self.sub(other, axis=axis, level=level, fill_value=fill_value)

    def sub(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """减法操作。

        :param other: 另一操作数 (Series / DataFrame / 标量)
        :param axis: 轴向 (0/index 或 1/columns)
        :param level: MultiIndex 的某层级 (int 或 name)，按该层标签与 other 索引对齐
        :param fill_value: 当某操作数为 None/NaN 时用此值替换后再做运算
        """
        return self._apply_arithmetic(
            other,
            lambda a, b: a - b,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def rsub(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """反向减法: other - self。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: b - a,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def mul(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """乘法操作。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: a * b,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def rmul(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """反向乘法: other * self。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: b * a,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def multiply(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """mul 的别名。"""
        return self.mul(other, axis=axis, level=level, fill_value=fill_value)

    def div(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """除法操作 (truediv)。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: a / b if b != 0 else None,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def truediv(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """真除法 (div 的别名)。"""
        return self.div(other, axis=axis, level=level, fill_value=fill_value)

    def divide(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """truediv 的别名 (主流库 3.x 对齐)。"""
        return self.truediv(other, axis=axis, level=level, fill_value=fill_value)

    def rdiv(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """反向除法: other / self。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: b / a if a != 0 else None,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def rtruediv(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """反向真除法 (rdiv 的别名)。"""
        return self.rdiv(other, axis=axis, level=level, fill_value=fill_value)

    def floordiv(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """向下整除。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: a // b if b != 0 else None,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def rfloordiv(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """反向向下整除: other // self。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: b // a if a != 0 else None,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def mod(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """取模。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: a % b if b != 0 else None,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def rmod(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """反向取模: other % self。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: b % a if a != 0 else None,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def pow(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """幂运算。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: a**b,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def rpow(self, other, axis="columns", level=None, fill_value=None) -> "DataFrame":
        """反向幂运算: other ** self。"""
        return self._apply_arithmetic(
            other,
            lambda a, b: b**a,
            axis=axis,
            level=level,
            fill_value=fill_value,
        )

    def __getitem__(self, key) -> Union[Series, "DataFrame"]:
        # str -> 单列
        if isinstance(key, str):
            return self._get_column_as_series(key)
        # list 列名 -> 多列（保留索引; str 或已存在的其他类型列名如 int, 列名内部按 str 存储）
        if isinstance(key, list) and (
            all(isinstance(x, str) for x in key)
            or all(x in self._columns or str(x) in self._columns for x in key)
        ):
            col_key = {c: c if c in self._columns else str(c) for c in key}
            # 8.82: get_column 深拷贝 + _from_inner 零穿越（原整列物化 + 构造器重解析）
            names = [c if isinstance(c, str) else str(c) for c in key]
            new_df = DataFrame._from_inner(
                _PyDataFrame(names, [self._inner.get_column(col_key[c]) for c in key]),
                index=list(self._index) if self._index is not None else None,
            )
            stored = set(col_key.values())
            new_df._col_dtypes = {
                k: v for k, v in self._col_dtypes.items() if k in stored
            }
            new_df._col_categories = {
                k: v for k, v in self._col_categories.items() if k in stored
            }
            return new_df
        # DataFrame -> 布尔掩码过滤 (df[bool_df] 形式)
        if isinstance(key, DataFrame):
            return self._filter_with_dataframe_mask(key)
        # list[bool] / Series -> 行 mask 过滤
        # Series 直传（不物化 list）：_filter_with_mask 内部分派 bool Series
        # 零穿越快路径 / 非 bool Series 回退物化慢路径
        if isinstance(key, Series):
            return self._filter_with_mask(key)
        if isinstance(key, list) and all(isinstance(x, bool) for x in key):
            return self._filter_with_mask(key)
        # int 列名 -> 单列 (主流库 标签语义; 列名内部按 str 存储); 否则按行位置
        if isinstance(key, int) and (
            key in self._columns or str(key) in self._columns
        ):
            return self._get_column_as_series(
                key if key in self._columns else str(key)
            )
        # int -> 单行 dict
        if isinstance(key, int):
            if key < 0:
                key += self._nrows
            if key < 0 or key >= self._nrows:
                raise IndexError("index out of range")
            return {c: self._inner.get_column(c).values[key] for c in self._columns}
        # slice -> 行切片
        if isinstance(key, slice):
            # 处理字符串索引切片 (如 df["20130102":"20130104"])
            if isinstance(key.start, str) or isinstance(key.stop, str):
                from ._datetime import to_datetime

                start_idx = None
                stop_idx = None
                if isinstance(key.start, str):
                    # 将字符串解析为 datetime，然后在 index 中查找
                    target = to_datetime(key.start)
                    for i, idx in enumerate(self._index):
                        if idx == target:
                            start_idx = i
                            break
                    if start_idx is None:
                        raise KeyError(f"index '{key.start}' not found")
                if isinstance(key.stop, str):
                    target = to_datetime(key.stop)
                    for i, idx in enumerate(self._index):
                        if idx == target:
                            stop_idx = i + 1  # 切片时 stop 是包含的
                            break
                    if stop_idx is None:
                        raise KeyError(f"index '{key.stop}' not found")
                if start_idx is None:
                    start_idx = 0
                if stop_idx is None:
                    stop_idx = self._nrows
                step = key.step or 1
                idx = list(range(start_idx, stop_idx, step))
            else:
                start, stop, step = key.indices(self._nrows)
                idx = list(range(start, stop, step))
            # 批量预取列值，消除 M×len(idx) 次 PyO3 跨边界
            col_cache = self._cache_columns(self._columns)
            new_data = {c: [col_cache[c][i] for i in idx] for c in self._columns}
            new_index = [self._index[i] for i in idx]
            return DataFrame(new_data, index=new_index)
        raise TypeError(f"Cannot index DataFrame with {type(key).__name__}")

    def __getattr__(self, name: str):
        """支持通过属性访问列 (如 df.A)。"""
        if name.startswith("_"):
            raise AttributeError(f"'DataFrame' object has no attribute '{name}'")
        if name in self._columns:
            return self._get_column_as_series(name)
        raise AttributeError(f"'DataFrame' object has no attribute '{name}'")

    def __dir__(self):
        """dir() 包含列名 (与 主流库 表面一致)。"""
        try:
            cols = self._columns
        except AttributeError:
            cols = []
        return sorted(set(dir(type(self))) | set(vars(self)) | set(cols))

    def _filter_with_mask(self, mask) -> "DataFrame":
        if len(mask) != self._nrows:
            raise ValueError(f"mask length {len(mask)} != nrows {self._nrows}")
        if isinstance(mask, Series) and mask._dtype_str == "bool":
            # 163 零穿越：Rust 行过滤 + True 位置 + _from_inner（免 mask 物化、
            # 免逐列 .values 物化、免 ctor 全量重建；dtype 记账继承 → dt/td 列
            # 过滤后保留原 dtype，对齐主流库）
            positions = mask._inner.true_positions()
            new_inner = self._inner.filter_rows_series(mask._inner)
            new_index = (
                list(positions)
                if not self._index_explicit
                else [self._index[i] for i in positions]
            )
            return DataFrame._from_inner(
                new_inner, index=new_index, src=self, positions=positions
            )
        cols = self._columns
        mask_inner = None
        if isinstance(mask, Series):
            # 快路径：mask 为 bool Series → 逐列 filter_by_series 零穿越
            mask_inner = mask._inner
            mask_bool = [bool(x) for x in mask.values]
        else:
            mask_bool = [bool(x) for x in mask]
        new_data = {}
        for c in cols:
            ser = self._inner.get_column(c)
            if mask_inner is not None:
                new_data[c] = ser.filter_series(mask_inner).values
            else:
                new_data[c] = ser.filter(mask_bool).values
        new_index = [i for i, m in zip(self._index, mask_bool) if m]
        return DataFrame(new_data, index=new_index)

    def _cache_columns(self, columns: Optional[List[str]] = None) -> Dict[str, list]:
        """批量预取列值，返回 {列名: list(values)}。

        消除 N×M 次 PyO3 跨边界调用，改为 M 次（每列一次）。
        所有循环内调用 ``self._inner.get_column(c).values[i]`` 的方法都应先调用本方法。
        """
        if columns is None:
            columns = self._columns
        return {c: self._inner.get_column(c).values for c in columns}

    def _filter_with_dataframe_mask(self, mask_df: "DataFrame") -> "DataFrame":
        """使用 DataFrame 作为布尔掩码过滤。True 保留值，False 置为 NaN。

        主流库 行为：int 列中引入 NaN 时，整列 upcast 为 float64；
        若无 NaN 引入则保留原 dtype（如 int32）。
        """
        new_data = {}
        col_dtype_overrides: Dict[str, str] = {}
        for c in self._columns:
            ser = self._inner.get_column(c)
            values = ser.values
            if c in mask_df._columns:
                mask_ser = mask_df._inner.get_column(c)
                mask_values = mask_ser.values
                # True 保留原值，False 置为 NaN（而非 None）
                import math

                new_vals = [v if m else math.nan for v, m in zip(values, mask_values)]
                new_data[c] = new_vals
                # 判断是否引入了 NaN
                has_nan = any((m is False or m == 0) for m in mask_values)
                # 获取原 dtype（优先 col_dtypes，其次 Series._dtype_str）
                orig_dtype = self._col_dtypes.get(c, ser.dtype)
                if has_nan:
                    # 引入 NaN 时，整数类型 upcast 为 float64
                    if orig_dtype in (
                        "int8",
                        "int16",
                        "int32",
                        "int64",
                        "int",
                        "uint8",
                        "uint16",
                        "uint32",
                        "uint64",
                    ):
                        col_dtype_overrides[c] = "float64"
                    else:
                        # 浮点类型保持不变
                        if orig_dtype in ("float32",):
                            col_dtype_overrides[c] = "float32"
                        elif orig_dtype in ("float64", "float"):
                            col_dtype_overrides[c] = "float64"
                else:
                    # 无 NaN 引入：保留原 dtype
                    if orig_dtype in ("int8", "int16", "int32", "float32"):
                        col_dtype_overrides[c] = orig_dtype
            else:
                new_data[c] = values
        new_df = DataFrame(new_data, index=self._index)
        if col_dtype_overrides:
            new_df._col_dtypes.update(col_dtype_overrides)
        return new_df

    def __setitem__(self, key, value) -> None:
        """df['new_col'] = values 添加/更新列，或 df[bool_mask] = value 布尔掩码赋值。"""
        # 如果 key 是 DataFrame，使用布尔掩码赋值
        if isinstance(key, DataFrame):
            self._setitem_with_mask(key, value)
            return

        if isinstance(key, list) and all(isinstance(x, bool) for x in key):
            self._setitem_with_list_mask(key, value)
            return

        # df[['a', 'b']] = value: 按列名列表批量赋值（支持 DataFrame/列表/标量）
        if isinstance(key, list) and all(isinstance(x, str) for x in key):
            self._setitem_with_col_list(key, value)
            return

        # 原有逻辑：df['col'] = values
        _zc = False
        if isinstance(value, Series):
            _series_dtype = getattr(value, "_dtype_str", None)
            # P3 零穿越快路径：长度匹配 + 基础 dtype + (新列或同 dtype 列)
            # → set_column 直接替换 Rust 列，避免全列物化 + 全量重建
            _zc = (
                isinstance(key, str)
                and len(value) == self._nrows
                and _series_dtype in ("int64", "float64", "bool")
                and (
                    key not in self._columns
                    or self._inner.get_column(key).dtype == _series_dtype
                )
            )
            values = None if _zc else value.values
            if not _zc and len(values) < self._nrows:
                values = values + [None] * (self._nrows - len(values))
            if value.dtype == "category":
                self._col_dtypes[key] = "category"
                # 保存 categories
                if hasattr(value, "_categories") and value._categories:
                    self._col_categories[key] = list(value._categories)
                elif key in self._col_categories:
                    del self._col_categories[key]
            else:
                # 保留 Series 的 dtype 信息（如 float32/int8 等子类型）
                # 主流库 行为：df['A'] = df['A'].astype('float32') 后 dtype 为 float32
                if key in self._col_categories:
                    del self._col_categories[key]
                # 检查 Series 的 _dtype_str 是否有子类型信息
                series_dtype = getattr(value, "_dtype_str", None)
                if series_dtype in (
                    "float32",
                    "int8",
                    "int16",
                    "int32",
                    "uint8",
                    "uint16",
                    "uint32",
                    "uint64",
                    "str",
                    "bool",
                    "datetime64[us]",
                    "timedelta64[us]",
                ):
                    self._col_dtypes[key] = series_dtype
                elif key in self._col_dtypes:
                    # 清除不再适用的 dtype 覆盖
                    del self._col_dtypes[key]
        elif isinstance(value, _PySeries):
            values = value.values
            if len(values) < self._nrows:
                values = values + [None] * (self._nrows - len(values))
        elif _is_ndarray(value):
            # rsarray ndarray: 转换为列表
            values = list(value)
            if len(values) < self._nrows:
                values = values + [None] * (self._nrows - len(values))
            # 保留 ndarray 的 dtype 子类型信息
            nd_dtype = str(value.dtype) if hasattr(value, "dtype") else None
            if nd_dtype in (
                "uint8",
                "uint16",
                "uint32",
                "uint64",
                "int8",
                "int16",
                "int32",
                "float32",
            ):
                self._col_dtypes[key] = nd_dtype
            elif key in self._col_dtypes:
                del self._col_dtypes[key]
            if key in self._col_categories:
                del self._col_categories[key]
        elif (
            hasattr(value, "values")
            and hasattr(value, "__len__")
            and not isinstance(value, str)
        ):
            # 处理 DatetimeSeries 等有 values 属性的可迭代对象
            values = value.values
            if len(values) < self._nrows:
                values = values + [None] * (self._nrows - len(values))
            # 检测 DatetimeSeries (duck-typing: dtype 属性返回 datetime64)
            val_dtype = getattr(value, "dtype", None)
            if isinstance(val_dtype, str) and val_dtype.startswith("datetime64"):
                self._col_dtypes[key] = "datetime64[us]"
            elif isinstance(val_dtype, str) and val_dtype.startswith("timedelta64"):
                self._col_dtypes[key] = "timedelta64[us]"
            elif key in self._col_dtypes:
                del self._col_dtypes[key]
            if key in self._col_categories:
                del self._col_categories[key]
        elif isinstance(value, (list, tuple)):
            values = list(value)
            if key in self._col_dtypes:
                del self._col_dtypes[key]
            if key in self._col_categories:
                del self._col_categories[key]
        else:
            # 标量值：广播到所有行
            values = [value] * self._nrows
            # str 标量：设置 str dtype（避免被 Rust 层推断为 object）
            if isinstance(value, str):
                self._col_dtypes[key] = "str"
            elif key in self._col_dtypes:
                del self._col_dtypes[key]
            if key in self._col_categories:
                del self._col_categories[key]

        # P3 零穿越：set_column 原位添加/替换单列（零物化、零全量重建）
        if _zc:
            self._inner.set_column(key, value._inner)
            if key not in self._columns:
                self._columns.append(key)
                self._raw_columns.append(key)
            return

        if len(values) != self._nrows:
            raise ValueError(
                f"length of values {len(values)} != length of DataFrame {self._nrows}"
            )

        if key in self._columns:
            # 更新现有列：重建 DataFrame，保持原列 dtype
            new_data = {
                c: self._inner.get_column(c).values for c in self._columns
            }
            # 获取原列 dtype，整数赋值给 float 列时保持 float 类型
            orig_dtype = self._inner.get_column(key).dtype
            if orig_dtype in ("float64", "float32", "float16", "float"):
                # 将整数转换为 float 以保持 dtype
                converted = []
                for v in values:
                    if v is None:
                        converted.append(None)
                    elif isinstance(v, bool):
                        converted.append(float(v))
                    elif isinstance(v, int):
                        converted.append(float(v))
                    else:
                        converted.append(v)
                values = converted
            new_data[key] = values
            self._reload(new_data)
        else:
            # 新增列
            new_data = {
                c: self._inner.get_column(c).values for c in self._columns
            }
            new_data[key] = values
            self._reload(new_data)
            self._columns.append(key)
            self._raw_columns.append(key)

    def _setitem_with_col_list(self, keys: list, value) -> None:
        """按列名列表批量赋值（df[['a', 'b']] = other_df 或标量）。

        主流库 行为：按位置（而非列名）将 value 的列分配到 keys。
        - 若 value 是 DataFrame，按位置取其列值
        - 若 value 是 Series，广播到所有 keys
        - 若 value 是 list，要求长度与 keys 相同（每列一个值列表）或与 nrows 相同（广播）
        """
        # 收集每列的目标值
        col_values: Dict[str, list] = {}
        col_dtype_overrides: Dict[str, str] = {}

        if isinstance(value, DataFrame):
            # DataFrame: 按位置取列值（而非列名匹配）
            value_cols = value._columns
            value_cache = value._cache_columns(value_cols)
            for i, k in enumerate(keys):
                if i < len(value_cols):
                    col_values[k] = list(value_cache[value_cols[i]])
                    # 继承 dtype 覆盖（如 uint8/float32）
                    if value_cols[i] in value._col_dtypes:
                        col_dtype_overrides[k] = value._col_dtypes[value_cols[i]]
                else:
                    # value 列不足，用 None 填充
                    col_values[k] = [None] * self._nrows
        elif isinstance(value, Series):
            # Series: 广播到所有 keys
            vals = value.values
            if len(vals) < self._nrows:
                vals = vals + [None] * (self._nrows - len(vals))
            for k in keys:
                col_values[k] = list(vals)
        elif isinstance(value, (list, tuple)):
            # list: 如果是嵌套列表（长度等于 keys 数量），每元素是一列的值
            # 否则视为单列值广播到所有 keys
            if len(value) == len(keys) and all(
                isinstance(v, (list, tuple)) for v in value
            ):
                for i, k in enumerate(keys):
                    col_values[k] = list(value[i])
            else:
                for k in keys:
                    col_values[k] = list(value)
        else:
            # 标量: 广播到所有 keys
            for k in keys:
                col_values[k] = [value] * self._nrows

        # 长度校验
        for k, vs in col_values.items():
            if len(vs) != self._nrows:
                raise ValueError(
                    f"length of values {len(vs)} != length of DataFrame {self._nrows}"
                )

        # 重建 DataFrame：保留未修改列 + 更新指定列
        new_data = {c: self._inner.get_column(c).values for c in self._columns}
        for k, vs in col_values.items():
            new_data[k] = vs
            # 新增列：追加到 _columns/_raw_columns
            if k not in self._columns:
                self._columns.append(k)
                self._raw_columns.append(k)

        self._reload(new_data)
        # 应用 dtype 覆盖（保留子类型信息如 uint8/float32）
        self._col_dtypes.update(col_dtype_overrides)

    def _setitem_with_mask(self, mask_df: "DataFrame", value) -> None:
        """使用布尔 DataFrame 作为掩码进行赋值。"""
        new_data = {}
        for c in self._columns:
            ser = self._inner.get_column(c)
            values = ser.values
            if c in mask_df._columns:
                mask_ser = mask_df._inner.get_column(c)
                mask_values = mask_ser.values
                if isinstance(value, DataFrame) and c in value._columns:
                    val_ser = value._inner.get_column(c)
                    val_values = val_ser.values
                    values = [
                        v if not m else val_v
                        for v, m, val_v in zip(values, mask_values, val_values)
                    ]
                elif isinstance(value, (int, float)):
                    values = [
                        v if not m else value for v, m in zip(values, mask_values)
                    ]
                else:
                    values = [
                        v if not m else val
                        for v, m, val in zip(
                            values,
                            mask_values,
                            (
                                list(value)
                                if hasattr(value, "__iter__")
                                and not isinstance(value, str)
                                else [value] * self._nrows
                            ),
                        )
                    ]
            new_data[c] = values
        self._reload(new_data)

    def _setitem_with_list_mask(self, mask: list, value) -> None:
        """使用布尔列表作为掩码进行行赋值。"""
        new_data = {}
        values_list = (
            list(value)
            if hasattr(value, "__iter__") and not isinstance(value, str)
            else [value] * self._nrows
        )
        for c in self._columns:
            ser = self._inner.get_column(c)
            values = ser.values
            new_values = []
            val_idx = 0
            for i, m in enumerate(mask):
                if m:
                    if val_idx < len(values_list):
                        new_values.append(values_list[val_idx])
                        val_idx += 1
                    else:
                        new_values.append(values_list[-1] if values_list else None)
                else:
                    new_values.append(values[i])
            new_data[c] = new_values
        self._reload(new_data)

    def __contains__(self, col) -> bool:
        return col in self._columns

    def _reload(self, col_dict: Dict[str, list]) -> None:
        cols = list(col_dict.keys())
        rust_series_list = [_PySeries(col_dict[c], c) for c in cols]
        self._inner = _PyDataFrame(cols, rust_series_list)

    def _get_column_as_series(self, name: str) -> Series:
        if name in self._col_dtypes:
            override = self._col_dtypes[name]
            # 混合类型列：跳过 Series 构造函数多次遍历，直接构建；
            # 存储字符串复用 Rust 层 _inner 的列数据，避免逐值 ``str(v)`` 重复转换。
            if override == "object" and name in self._col_object_values:
                vals = self._col_object_values[name]
                s = Series.__new__(Series)
                s._inner = self._inner.get_column(name)
                s._object_values = vals
                s._dtype_str = "object"
                s._index = (
                    list(self._index)
                    if self._index is not None
                    else list(range(len(vals)))
                )
                s._dt_values = None
                s._dt_tz = None
                s._period_freq = None
                s._td_values = None
                s._cached_index_ref = None
                s._freq = None
                return s
        ser = self._inner.get_column(name)
        if name in self._col_dtypes:
            override = self._col_dtypes[name]
            vals = ser.values
            if override == "datetime64[us]":
                # datetime 列在 Rust 层以字符串存储，这里还原为 datetime 对象
                from datetime import datetime

                restored = []
                for v in vals:
                    if v is None:
                        restored.append(None)
                    elif isinstance(v, datetime):
                        restored.append(v)
                    else:
                        try:
                            restored.append(datetime.fromisoformat(str(v)))
                        except (ValueError, TypeError):
                            restored.append(v)
                s = Series(restored, name=name, dtype="object", index=self._index)
                s._dtype_str = "datetime64[us]"
                # 同步 _dt_values 缓存以支持 .dt 访问器
                s._dt_values = list(restored)
                return s
            if override == "timedelta64[us]":
                # timedelta 列在 Rust 层以格式化字符串存储（"N days HH:MM:SS[.ffffff]"），
                # 这里还原为 timedelta 对象以支持 .dt 访问器；存储保持原字符串（显示不变）
                from datetime import timedelta as _td_cls

                def _parse_td_str(s):
                    d = 0
                    if " days " in s:
                        dpart, s = s.split(" days ", 1)
                        d = int(dpart)
                    elif s.endswith(" days"):
                        return _td_cls(days=int(s[:-5].strip()))
                    us = 0
                    if "." in s:
                        s, usec = s.split(".", 1)
                        us = int(usec)
                    h, m, sec = (int(x) for x in s.split(":"))
                    return _td_cls(days=d, hours=h, minutes=m, seconds=sec, microseconds=us)

                restored = []
                for v in vals:
                    if v is None:
                        restored.append(None)
                    elif isinstance(v, _td_cls):
                        restored.append(v)
                    else:
                        try:
                            restored.append(_parse_td_str(str(v)))
                        except (ValueError, TypeError):
                            restored.append(v)
                s = Series(vals, name=name, dtype="object", index=self._index)
                s._dtype_str = "timedelta64[us]"
                # 同步 _td_values 缓存以支持 .dt 访问器
                s._td_values = restored
                return s
            s = Series(vals, name=name, dtype="object", index=self._index)
            s._dtype_str = override
            # 恢复 categories
            if name in self._col_categories and self._col_categories[name]:
                s._categories = list(self._col_categories[name])
            return s
        # 通用路径：get_column 已返回 Rust Series → 零物化零推断直接包装
        return Series._from_inner(ser, self._index, ser.dtype)

    # ---------- 子集 ----------

    def head(self, n: int = 5) -> "DataFrame":
        # 主流库 3.1.1: 负数 n = nrows + n（截断到 0）
        if n < 0:
            n = max(self._nrows + n, 0)
        cols = self._columns
        new_data = {c: self._inner.get_column(c).head(n).values for c in cols}
        new_df = DataFrame(new_data, index=self._index[:n])
        new_df._col_dtypes = dict(self._col_dtypes)
        new_df._col_categories = dict(self._col_categories)
        return new_df

    def tail(self, n: int = 5) -> "DataFrame":
        # 主流库 3.1.1: 负数 n = nrows + n（截断到 0）
        if n < 0:
            n = max(self._nrows + n, 0)
        cols = self._columns
        new_data = {c: self._inner.get_column(c).tail(n).values for c in cols}
        new_df = DataFrame(new_data, index=self._index[-n:])
        new_df._col_dtypes = dict(self._col_dtypes)
        new_df._col_categories = dict(self._col_categories)
        return new_df

    def sort_values(
        self,
        by,
        *,
        axis: int = 0,
        ascending=True,
        inplace=no_default_false,
        kind: str = "quicksort",
        na_position: str = "last",
        ignore_index: bool = False,
        key=None,
    ) -> "DataFrame":
        """按 by 列排序。

        :param by: 排序列名（str 或 list[str]）
        :param axis: 轴方向（仅支持 0）
        :param ascending: 是否升序（可为 bool 或与 by 等长的 bool 列表）
        :param inplace: 是否原地修改
        :param kind: 排序算法
        :param na_position: NaN 位置（'first'/'last'，可为与 by 等长的列表）
        :param ignore_index: 是否忽略索引并从 0 开始重新生成
        :param key: 排序键函数或 {列名: 函数} 字典（按列应用，如 ``lambda col: col.str.lower()``）
        """
        # by 可为 str、tuple（MultiIndex 列名）或 list
        if isinstance(by, (str, tuple)):
            by = [by]
        n = self._nrows

        # 每个 by 键可以是「列名」「MultiIndex 元组列名」或（索引的）「级别名」。
        # 解析级别名 → 级别位置索引；None 表示来源是列。列名与级别名冲突时列优先。
        level_map: Dict[str, int] = {}
        if self._index_names:
            for li, nm in enumerate(self._index_names):
                if nm is not None and nm not in level_map and nm not in self._columns:
                    level_map[nm] = li

        # 构建原始列名（可能为 tuple）→ Rust 层字符串列名 的映射，支持 MultiIndex 元组列名
        raw_to_col: Dict[Any, str] = {}
        if len(self._raw_columns) == len(self._columns):
            for raw, col in zip(self._raw_columns, self._columns):
                if raw != col:
                    raw_to_col[raw] = col

        # 校验 by 键来源合法性
        src_by: List[Tuple[Any, object]] = []  # [(key, ('col' | 'lvl', srcinfo))]
        for c in by:
            if c in raw_to_col:
                src_by.append((c, ("col", raw_to_col[c])))
            elif c in self._columns:
                src_by.append((c, ("col", c)))
            elif c in level_map:
                src_by.append((c, ("lvl", level_map[c])))
            else:
                raise KeyError(f"column/level not found: {c}")

        def _get_key_vals(src: object) -> List[object]:
            """根据来源返回长度为 n 的值列表。"""
            kind, info = src
            if kind == "col":
                return self._inner.get_column(info).values
            # kind == 'lvl'：从 MultiIndex tuple 中取对应级别
            li: int = info
            vals: List[object] = [None] * n
            for i in range(n):
                idxv = self._index[i]
                if isinstance(idxv, tuple) and li < len(idxv):
                    vals[i] = idxv[li]
                else:
                    vals[i] = idxv if li == 0 else None
            return vals

        # 规范化 ascending / na_position（支持逐列列表）
        if isinstance(ascending, (list, tuple)):
            if len(ascending) != len(by):
                raise ValueError(
                    f"Length of ascending ({len(ascending)}) != length of by ({len(by)})"
                )
            asc_list = list(ascending)
        else:
            asc_list = [ascending] * len(by)
        if isinstance(na_position, (list, tuple)):
            if len(na_position) != len(by):
                raise ValueError(
                    f"Length of na_position ({len(na_position)}) != length of by ({len(by)})"
                )
            na_list = list(na_position)
        else:
            na_list = [na_position] * len(by)

        # 8.84: 全列来源 + 无 key 函数 → Rust 多键排序内核（C 级比较 + rayon
        # 行重排 + perm 返回；原 cmp_to_key 为 O(n log n) Python 级比较，
        # 1M×4 多键 ≈476ms）。level 来源 / key 函数 → 下方原路径。
        by_specs: Optional[List[Tuple[int, bool, bool]]] = None
        if key is None:
            specs: Optional[List[Tuple[int, bool, bool]]] = []
            for j, (_, (kind, info)) in enumerate(src_by):
                if kind != "col":
                    specs = None
                    break
                ci = self._inner.column_index(info)
                if ci is None:
                    specs = None
                    break
                specs.append((ci, bool(asc_list[j]), na_list[j] == "first"))
            by_specs = specs
        if by_specs is not None:
            sorted_inner, perm = self._inner.sort_values_multi(by_specs)
            new_index = (
                list(range(n)) if ignore_index else [self._index[i] for i in perm]
            )
            out = DataFrame._from_inner(sorted_inner, index=new_index)
            if not ignore_index:
                if self._index_names is not None:
                    out._index_names = list(self._index_names)
                if getattr(self, "_index_name_val", None) is not None:
                    out._index_name_val = self._index_name_val
            if inplace:
                self.__dict__.update(out.__dict__)
                if ignore_index:
                    self._index_names = None
                return self
            return out

        # key 可为 callable 或 {列名: callable} 字典
        if key is None or callable(key):
            key_map = {c: key for c in by}
        else:
            key_map = key

        # 计算每个 by 键的 keyed 排序值（支持列或级别）
        keyed_cols: Dict[str, List[object]] = {}
        for c, src in src_by:
            raw_vals = _get_key_vals(src)
            k = key_map.get(c)
            if k is not None:
                tmp = Series(raw_vals, index=list(range(n)))
                transformed = k(tmp)
                if hasattr(transformed, "values"):
                    tvals = list(transformed.values)
                elif hasattr(transformed, "tolist"):
                    tvals = list(transformed.tolist())
                else:
                    tvals = list(transformed)
                if len(tvals) != n:
                    raise ValueError(
                        "key function must return an index of the same length"
                    )
                keyed_cols[c] = tvals
            else:
                keyed_cols[c] = raw_vals

        # 逐行构造排序键（多列时按 by 顺序比较）
        sort_keys = [tuple(keyed_cols[c][i] for c in by) for i in range(n)]

        # 使用 Python 实现（保留原始索引标签，并支持多列、key、
        # 逐列 ascending/na_position、ignore_index；Rust 层会重排索引，故不使用）
        from functools import cmp_to_key

        def _row_cmp(i1: int, i2: int) -> int:
            for j in range(len(by)):
                v1 = sort_keys[i1][j]
                v2 = sort_keys[i2][j]
                a = asc_list[j]
                np_ = na_list[j]
                if v1 is None and v2 is None:
                    continue
                if v1 is None:
                    return -1 if np_ == "first" else 1
                if v2 is None:
                    return 1 if np_ == "first" else -1
                if v1 < v2:
                    return -1 if a else 1
                if v1 > v2:
                    return 1 if a else -1
            return 0

        try:
            order = sorted(range(n), key=cmp_to_key(_row_cmp))
        except TypeError:
            raise TypeError("cannot sort mixed types")

        # 批量预取列值后按 order 重排（消除 N×M 次 PyO3 跨边界）
        col_cache = self._cache_columns(self._columns)
        new_data = {c: [col_cache[c][i] for i in order] for c in self._columns}
        new_index = list(range(n)) if ignore_index else [self._index[i] for i in order]

        if inplace:
            self._reload(new_data)
            self._index = new_index
            if ignore_index:
                self._index_names = None
            return self

        if ignore_index:
            return DataFrame(new_data, index=new_index)
        return self._make_sorted_df(new_data, new_index)

    def filter_rows(self, mask: list) -> "DataFrame":
        if len(mask) != self._nrows:
            raise ValueError(f"mask length {len(mask)} != nrows {self._nrows}")
        # 使用字典推导式替代显式 for 循环
        bool_mask = [bool(x) for x in mask]
        new_data = {
            c: self._inner.get_column(c).filter(bool_mask).values
            for c in self._columns
        }
        return DataFrame(new_data)

    def merge(
        self,
        right: "DataFrame",
        how: str = "inner",
        on=None,
        left_on=None,
        right_on=None,
        left_index: bool = False,
        right_index: bool = False,
        sort: bool = False,
        suffixes=("_x", "_y"),
        copy=no_default_true,
        indicator: bool = False,
        validate=None,
    ) -> "DataFrame":
        """连接两个 DataFrame。

        :param right: 另一个 DataFrame
        :param how: 连接方式 ('inner'/'outer'/'left'/'right'/'cross')
        :param on: 连接键列（两侧同名）
        :param left_on: 左侧连接键列
        :param right_on: 右侧连接键列
        :param left_index: 是否使用左侧索引
        :param right_index: 是否使用右侧索引
        :param sort: 是否排序结果
        :param suffixes: 重复列的后缀 (左, 右)
        :param copy: 是否复制数据（始终复制，保持兼容）
        :param indicator: 是否添加 _merge 指示列
        :param validate: 验证方式 ('one_to_one'/'1:1'/'one_to_many'/'1:m'/'many_to_one'/'m:1'/'many_to_many'/'m:m')
        """
        # 优先调用 Rust 层（仅支持单列连接、无 indicator/validate/left_index/right_index）
        # 注意: 仅 inner 走 Rust 路径 —— Rust merge_typed 对 outer/left/right 的
        # 缺失侧键列填充 None, 与 主流库 的键列并集语义不符, 其余 how 走 Python 回退
        if (
            isinstance(on, str)
            and left_on is None
            and right_on is None
            and not left_index
            and not right_index
            and not indicator
            and validate is None
            and how == "inner"
            and on in self._columns
            and on in right._columns
        ):
            try:
                # 检查列名冲突（右表非键列与左表列名冲突时不调用 Rust 层）
                right_non_key_cols = [c for c in right._columns if c != on]
                conflict = [c for c in right_non_key_cols if c in self._columns]
                if not conflict:
                    left_idx = self._columns.index(on)
                    right_idx = right._columns.index(on)
                    # 保类型合并：Rust 层直接按行索引 gather 源列，
                    # 输出列保留 Int/Float/Bool/String/Categorical 原始类型
                    result_inner = self._inner.merge_typed(
                        right._inner, left_idx, right_idx, how
                    )
                    result_df = DataFrame._from_inner(result_inner)
                    # 主流库 3.1.1: sort=True → 按连接键排序（Rust 路径补后处理）
                    if sort:
                        key_cols = [on] if isinstance(on, str) else list(on)
                        result_df = result_df.sort_values(key_cols, ignore_index=True)
                    return result_df
            except Exception:
                pass

        return self._merge_python_fallback(
            right,
            how,
            on,
            left_on,
            right_on,
            left_index,
            right_index,
            sort,
            suffixes,
            copy,
            indicator,
            validate,
        )

    def _merge_python_fallback(
        self,
        right: "DataFrame",
        how: str,
        on,
        left_on,
        right_on,
        left_index,
        right_index,
        sort,
        suffixes,
        copy: bool = True,
        indicator: bool = False,
        validate=None,
    ) -> "DataFrame":
        # 回退到 Python 实现
        # 确定连接键 (主流库 语义): left: left_index > left_on > on;
        # right: right_index > right_on > on
        # left_index/right_index: True → 用索引作键; 列表 → 列名组
        other = right  # 兼容性
        if left_index:
            left_use_index = left_index is True
            left_key_cols = [] if left_index is True else list(left_index)
        elif left_on is not None:
            left_use_index = False
            left_key_cols = (
                [left_on] if isinstance(left_on, str) else list(left_on)
            )
        elif on is not None:
            left_use_index = False
            left_key_cols = [on] if isinstance(on, str) else list(on)
        else:
            left_use_index = False
            left_key_cols = []
        if right_index:
            right_use_index = right_index is True
            right_key_cols = [] if right_index is True else list(right_index)
        elif right_on is not None:
            right_use_index = False
            right_key_cols = (
                [right_on] if isinstance(right_on, str) else list(right_on)
            )
        elif on is not None:
            right_use_index = False
            right_key_cols = [on] if isinstance(on, str) else list(on)
        else:
            right_use_index = False
            right_key_cols = []
        if not (left_use_index or left_key_cols) or not (
            right_use_index or right_key_cols
        ):
            raise ValueError(
                "on, left_on, right_on, or left_index/right_index must be specified"
            )
        # 列型键存在性校验
        missing_left = [k for k in left_key_cols if k not in self._columns]
        if missing_left:
            raise KeyError(f"column {missing_left[0]!r} not in left")
        missing_right = [k for k in right_key_cols if k not in other._columns]
        if missing_right:
            raise KeyError(f"column {missing_right[0]!r} not in right")

        # 兼容下游引用 (列名冲突后缀 / sort by)
        left_keys = left_key_cols
        right_keys = right_key_cols

        # 批量预取列值，消除 N×(K+C) 次 PyO3 跨边界调用
        left_cache = self._cache_columns(self._columns)
        right_cache = other._cache_columns(other._columns)

        lidx_vals = (
            list(self._index) if self._index is not None else list(range(self._nrows))
        )
        ridx_vals = (
            list(other._index)
            if other._index is not None
            else list(range(other._nrows))
        )

        # 每行键元组（索引键包装为单元素元组）
        if left_use_index:
            left_key_tuples = [(v,) for v in lidx_vals]
        else:
            left_key_tuples = [
                tuple(left_cache[k][i] for k in left_key_cols)
                for i in range(self._nrows)
            ]
        if right_use_index:
            right_key_tuples = [(v,) for v in ridx_vals]
        else:
            right_key_tuples = [
                tuple(right_cache[k][i] for k in right_key_cols)
                for i in range(other._nrows)
            ]

        # 验证 (validate 参数)
        if validate is not None:
            left_counts: Dict[tuple, int] = {}
            right_counts: Dict[tuple, int] = {}
            for key in left_key_tuples:
                left_counts[key] = left_counts.get(key, 0) + 1
            for key in right_key_tuples:
                right_counts[key] = right_counts.get(key, 0) + 1

            if validate in ("one_to_one", "1:1"):
                if any(c > 1 for c in left_counts.values()) or any(
                    c > 1 for c in right_counts.values()
                ):
                    raise ValueError(
                        "Merge keys are not unique in one or both datasets"
                    )
            elif validate in ("one_to_many", "1:m"):
                if any(c > 1 for c in left_counts.values()):
                    raise ValueError("Left merge keys are not unique")
            elif validate in ("many_to_one", "m:1"):
                if any(c > 1 for c in right_counts.values()):
                    raise ValueError("Right merge keys are not unique")
            # many_to_many / m:m 无需验证

        left = [
            (
                left_key_tuples[i],
                {c: left_cache[c][i] for c in self._columns},
            )
            for i in range(self._nrows)
        ]
        right = [
            (
                right_key_tuples[i],
                {c: right_cache[c][i] for c in other._columns},
            )
            for i in range(other._nrows)
        ]
        left_keys_map = {lk: i for i, (lk, _) in enumerate(left)}
        right_keys_map = {rk: i for i, (rk, _) in enumerate(right)}

        merged_rows: List[dict] = []
        merge_indicators: List[str] = []  # for indicator parameter
        # 结果索引: inner/left 保留左索引, right 保留右索引, outer/cross 重置
        merged_index: Optional[List[Any]] = None

        # 主流库 3.1.1: 行级 (left_row, right_row) 元组（缺失侧 None），
        # suffixed 冲突列各取本侧值（合并 dict 会让右表覆盖左表，无法表达两侧）
        if how == "inner":
            # 主流库 语义: 保留左侧行序 (set 迭代序不确定)
            right_seen = set(right_keys_map)
            matched = [
                i for i in range(self._nrows) if left_key_tuples[i] in right_seen
            ]
            merged_rows = [
                (left[i][1], right[right_keys_map[left_key_tuples[i]]][1])
                for i in matched
            ]
            merged_index = [lidx_vals[i] for i in matched]
            if indicator:
                merge_indicators = ["both"] * len(merged_rows)
        elif how == "left":
            merged_rows = [
                (lv, right[right_keys_map[lk]][1] if lk in right_keys_map else None)
                for lk, lv in left
            ]
            merged_index = list(lidx_vals)
            if indicator:
                merge_indicators = [
                    "both" if rv is not None else "left_only" for _, rv in merged_rows
                ]
        elif how == "right":
            merged_rows = [
                (left[left_keys_map[rk]][1] if rk in left_keys_map else None, rv)
                for rk, rv in right
            ]
            merged_index = list(ridx_vals)
            if indicator:
                merge_indicators = [
                    "both" if lv is not None else "right_only" for lv, _ in merged_rows
                ]
        elif how == "outer":
            # 左侧行（含未匹配） + 仅右侧的行
            left_pairs = [
                (lv, right[right_keys_map[lk]][1] if lk in right_keys_map else None)
                for lk, lv in left
            ]
            seen_l = {lk for lk, _ in left}
            right_only_pairs = [
                (left[left_keys_map[rk]][1] if rk in left_keys_map else None, rv)
                for rk, rv in right
                if rk not in seen_l
            ]
            merged_rows = left_pairs + right_only_pairs
            if indicator:
                merge_indicators = [
                    "both" if rv is not None else "left_only" for _, rv in left_pairs
                ] + [
                    "both" if lv is not None else "right_only"
                    for lv, _ in right_only_pairs
                ]
        elif how == "cross":
            # 笛卡尔积 - 使用列表推导式替代嵌套 for 循环
            merged_rows = [(lv, rv) for _, lv in left for _, rv in right]
            if indicator:
                merge_indicators = ["both"] * len(merged_rows)
        else:
            raise ValueError(f"unsupported how: {how}")

        # 处理重复列名 (添加后缀); 空后缀 → 跳过重命名
        # 主流库 3.1.1: 列序 = 左表顺序（冲突列加左后缀）+ 右表非重复列（冲突列加右后缀）
        if suffixes and (suffixes[0] or suffixes[1]):
            left_set = set(self._columns)
            conflict_cols = [
                c
                for c in other._columns
                if c in left_set and c not in left_keys + right_keys
            ]
            all_cols: List[str] = [
                c + suffixes[0] if c in conflict_cols else c for c in self._columns
            ]
            for c in other._columns:
                if c in conflict_cols:
                    all_cols.append(c + suffixes[1])
                elif c not in left_set:
                    all_cols.append(c)
        else:
            all_cols = list(dict.fromkeys(list(self._columns) + list(other._columns)))

        # 添加 indicator 列
        if indicator:
            all_cols.append("_merge")

        col_data: Dict[str, list] = {c: [] for c in all_cols}
        # 预计算每个列名对应的基础列名，避免循环内重复字符串切片
        # (空后缀时恒等映射，避免 endswith("") 恒真)
        col_base_map = {}
        if suffixes and (suffixes[0] or suffixes[1]):
            for c in all_cols:
                if c == "_merge":
                    continue
                if c.endswith(suffixes[0]):
                    col_base_map[c] = c[: -len(suffixes[0])]
                elif c.endswith(suffixes[1]):
                    col_base_map[c] = c[: -len(suffixes[1])]
                else:
                    col_base_map[c] = c
        else:
            col_base_map = {c: c for c in all_cols}
        # 各列取值：suffixed 列名取本侧值；无后缀双侧列（键列/冲突列）右优先
        left_cols = set(self._columns)
        right_cols = set(other._columns)
        for c in all_cols:
            if c == "_merge":
                continue
            base_c = col_base_map[c]
            is_sfx_l = bool(suffixes and suffixes[0]) and c.endswith(suffixes[0])
            is_sfx_r = bool(suffixes and suffixes[1]) and c.endswith(suffixes[1])
            if is_sfx_l:
                col_data[c] = [
                    l_.get(base_c) if l_ is not None else None for l_, _ in merged_rows
                ]
            elif is_sfx_r:
                col_data[c] = [
                    r_.get(base_c) if r_ is not None else None for _, r_ in merged_rows
                ]
            elif base_c in left_cols and base_c in right_cols:
                col_data[c] = [
                    (r_ or l_).get(base_c) if (l_ is not None or r_ is not None) else None
                    for l_, r_ in merged_rows
                ]
            elif base_c in left_cols:
                col_data[c] = [
                    l_.get(base_c) if l_ is not None else None for l_, _ in merged_rows
                ]
            else:
                col_data[c] = [
                    r_.get(base_c) if r_ is not None else None for _, r_ in merged_rows
                ]

        # 添加 merge indicator 数据
        if indicator:
            col_data["_merge"] = merge_indicators

        result_df = (
            DataFrame(col_data, index=merged_index)
            if merged_index is not None
            else DataFrame(col_data)
        )

        # 排序
        if sort:
            result_df = result_df.sort_values(
                by=left_keys if left_keys else self._columns[0]
            )

        # 主流库 3.1.1: merge 结果索引恒重置为 RangeIndex
        result_df._index = shared_default_index(result_df._nrows)
        result_df._cached_index_ref = None

        return result_df

    @staticmethod
    def concat(frames: List["DataFrame"], axis: int = 0) -> "DataFrame":
        """拼接 DataFrame (v0.4.0)。"""
        if not frames:
            return DataFrame({})
        if axis == 0:
            # 使用 dict.fromkeys 保持顺序去重，替代显式 for 循环
            all_cols: List[str] = list(
                dict.fromkeys(c for f in frames for c in f._columns)
            )
            col_data: Dict[str, list] = {c: [] for c in all_cols}
            for f in frames:
                f_cols = set(f._columns)
                for c in all_cols:
                    if c in f_cols:
                        col_data[c].extend(f._inner.get_column(c).values)
                    else:
                        col_data[c].extend([None] * f._nrows)
            return DataFrame(col_data)
        elif axis == 1:
            nrows = frames[0]._nrows
            if any(f._nrows != nrows for f in frames[1:]):
                raise ValueError("all frames must have the same number of rows")
            # 使用 dict.fromkeys 保持顺序去重，替代显式 for 循环
            all_cols: List[str] = list(
                dict.fromkeys(c for f in frames for c in f._columns)
            )
            col_data: Dict[str, list] = {c: [] for c in all_cols}
            for f in frames:
                for c in f._columns:
                    col_data[c].extend(f._inner.get_column(c).values)
            return DataFrame(col_data)
        else:
            raise ValueError(f"axis must be 0 or 1, got {axis}")

    def dropna(
        self,
        *,
        axis: int = 0,
        how=no_default,
        thresh=no_default,
        subset=None,
        inplace=no_default_false,
        ignore_index: bool = False,
    ) -> "DataFrame":
        """删除缺失值 (主流库 3.x 签名)。

        :param axis: 0=按行删除, 1=按列删除
        :param how: 'any' (有一个 NaN 就删) 或 'all' (全是 NaN 才删), 默认 None 按 'any'
        :param thresh: 要求至少 N 个非 NaN 值
        :param subset: 仅考虑指定列
        :param inplace: 是否原地修改
        :param ignore_index: True 时新索引为 RangeIndex
        """
        if how is no_default:
            how = None
        if thresh is no_default:
            thresh = None
        if how is None:
            how = "any"
        if axis == 0:
            # 按行删除
            cols_to_check = subset if subset is not None else self._columns
            n = self._nrows

            def _keep_row(row_values):
                """判断单行是否保留。"""
                non_null_count = sum(1 for v in row_values if v is not None)
                if thresh is not None:
                    return non_null_count >= thresh
                elif how == "any":
                    return all(v is not None for v in row_values)
                elif how == "all":
                    return any(v is not None for v in row_values)
                raise ValueError(f"invalid how: {how}")

            # 快路径：无 subset/thresh 的 how="any" → Rust 整帧内核（rayon 行并行，
            # 与 Python 侧 "all(v is not None)" 语义一致：NaN 两侧均视为非缺失）
            if subset is None and thresh is None and how == "any":
                keep_mask = self._inner.notnull_rows()
            else:
                # 批量预取列值，消除 N×M 次 PyO3 跨边界
                col_cache = self._cache_columns(cols_to_check)
                keep_mask = [
                    _keep_row([col_cache[c][i] for c in cols_to_check])
                    for i in range(n)
                ]

            # 列重建走 Rust filter_rows（免 Python 逐列过滤 + DataFrame 重解析）
            new_inner = self._inner.filter_rows(keep_mask)
            if ignore_index or self._index is None:
                new_index = shared_default_index(new_inner.nrows)
            else:
                new_index = list(compress(self._index, keep_mask))

            if inplace:
                self._inner = new_inner
                self._index = new_index
                self._nrows = new_inner.nrows
                self._cached_index_ref = None
                self._col_object_values = {}
                return None
            return DataFrame._from_inner(new_inner, index=new_index, src=self)

        elif axis == 1:
            # 按列删除
            def _keep_col(col_values):
                """判断单列是否保留。"""
                non_null_count = sum(1 for v in col_values if v is not None)
                if thresh is not None:
                    return non_null_count >= thresh
                elif how == "any":
                    return all(v is not None for v in col_values)
                elif how == "all":
                    return any(v is not None for v in col_values)
                raise ValueError(f"invalid how: {how}")

            # 使用列表推导式替代显式 for 循环（保持原行为：空表时不校验 how）
            keep_cols = [
                c
                for c in self._columns
                if _keep_col(self._inner.get_column(c).values)
            ]

            new_data = {c: self._inner.get_column(c).values for c in keep_cols}

            if inplace:
                self._reload(new_data)
                self._columns = keep_cols
                if ignore_index:
                    self._index = shared_default_index(self._nrows)
                return None
            if ignore_index:
                return DataFrame(new_data, index=shared_default_index(self._nrows))
            return DataFrame(new_data, index=self._index)

        else:
            raise ValueError(f"axis must be 0 or 1, got {axis}")

    def fillna(
        self,
        value=None,
        *,
        axis=None,
        inplace: bool = False,
        limit=None,
    ) -> "DataFrame":
        """填充整个 DataFrame 中所有列的缺失值 (主流库 3.x 签名: method/downcast 已移除, 传入抛 TypeError)。

        :param value: 标量 -> 应用到所有列; dict -> 按列名填充不同值
        :param axis: 轴方向（暂不支持）
        :param inplace: 是否原地修改
        :param limit: 最大填充数量
        """
        if value is None:
            # 主流库 3.1.1: value 为必需参数（消息前缀用 __qualname__ 对齐 NDFrame）
            raise TypeError("NDFrame.fillna() missing 1 required positional argument: 'value'")
        if isinstance(value, dict):
            # 按列填充 - 批量预取列值，消除 M 次 PyO3 跨边界
            # 主流库 3.1.1: limit = 最大连续填充数（连续缺失段仅填前 limit 个）
            col_cache = self._cache_columns(self._columns)
            new_data: Dict[str, list] = {}
            for c in self._columns:
                fill_val = value.get(c)
                if fill_val is None:
                    new_data[c] = col_cache[c]
                    continue
                filled_vals = []
                run = 0
                for v in col_cache[c]:
                    if _is_missing(v):
                        if limit is None or run < limit:
                            filled_vals.append(fill_val)
                            run += 1
                        else:
                            filled_vals.append(v)
                    else:
                        run = 0
                        filled_vals.append(v)
                new_data[c] = filled_vals

            if inplace:
                self._reload(new_data)
                return self
            return DataFrame(new_data, index=self._index)

        # 标量: 快路径 - 无 limit → Rust 内核逐列 fillna（零穿越组装；
        # 按列 dtype 归一 value：int 列收 int、float 列收 float、object 列收 str；
        # 任何类型不匹配回退下方 Python 实现以兼容 value=0.0 等混合标量）
        if limit is None:
            try:
                from .veloxframe import _DataFrame

                series_list = []
                for c in self._columns:
                    col = self._inner.get_column(c)
                    d = col.dtype
                    if d == "int64":
                        v = int(value)
                    elif d == "float64":
                        v = float(value)
                    elif d == "bool":
                        v = bool(value)
                    else:
                        if not isinstance(value, str):
                            raise TypeError
                        v = value
                    series_list.append(col.fillna(v))
                new_inner = _DataFrame(list(self._columns), series_list)
                if inplace:
                    self._inner = new_inner
                    return self
                return DataFrame._from_inner(
                    new_inner, index=self._index
                )
            except (TypeError, ValueError):
                pass
        col_cache = self._cache_columns(self._columns)
        if limit is not None:
            # 限制填充数量 - 显式循环（涉及 fill_count 状态）
            new_data: Dict[str, list] = {}
            for c in self._columns:
                filled_vals = []
                fill_count = 0
                for v in col_cache[c]:
                    if _is_missing(v) and fill_count < limit:
                        filled_vals.append(value)
                        fill_count += 1
                    else:
                        filled_vals.append(v)
                new_data[c] = filled_vals
        else:
            # 无 limit - 使用字典推导式批量填充
            def _fill_val(v):
                return value if _is_missing(v) else v

            new_data: Dict[str, list] = {
                c: [_fill_val(v) for v in col_cache[c]] for c in self._columns
            }

        if inplace:
            self._reload(new_data)
            return self
        return DataFrame(new_data, index=self._index)

    def agg(self, func=None, axis: int = 0, *args, **kwargs):
        """聚合操作。

        :param func: 聚合函数（str/list/dict/callable）
        :param axis: 轴方向（仅支持 0）
        :param args: 位置参数
        :param kwargs: 关键字参数
        """
        if func is None:
            return self

        # 简化实现：支持字符串和列表
        if isinstance(func, str):
            # 单个聚合函数
            result = {}
            for c in self._columns:
                ser = self._get_column_as_series(c)
                if hasattr(ser, func):
                    result[c] = getattr(ser, func)()
                else:
                    result[c] = None
            return Series(result)
        elif isinstance(func, list):
            # 多个聚合函数 → DataFrame, 行索引为函数名
            row_names = []
            for agg_func in func:
                # 确定行名
                if isinstance(agg_func, str):
                    row_name = agg_func
                elif callable(agg_func):
                    row_name = getattr(agg_func, "__name__", "<lambda>")
                else:
                    row_name = str(agg_func)
                row_names.append(row_name)

            # 构建数据: 每列一个 list, 每个元素对应一个聚合函数的结果
            new_data = {}
            for c in self._columns:
                ser = self._get_column_as_series(c)
                col_results = []
                for agg_func in func:
                    if isinstance(agg_func, str):
                        if hasattr(ser, agg_func):
                            col_results.append(getattr(ser, agg_func)())
                        else:
                            col_results.append(None)
                    elif callable(agg_func):
                        col_results.append(agg_func(ser))
                    else:
                        col_results.append(None)
                new_data[c] = col_results
            return DataFrame(new_data, index=row_names)
        elif isinstance(func, dict):
            # 每列指定聚合函数
            # 判断是否有 list-like 值
            has_list = any(isinstance(v, list) for v in func.values())

            if not has_list:
                # 所有值都是标量 → Series
                result = {}
                for c, agg_func in func.items():
                    ser = self._get_column_as_series(c)
                    if isinstance(agg_func, str):
                        if hasattr(ser, agg_func):
                            result[c] = getattr(ser, agg_func)()
                        else:
                            result[c] = None
                    elif callable(agg_func):
                        result[c] = agg_func(ser)
                    else:
                        result[c] = None
                return Series(result)
            else:
                # 有 list-like → DataFrame (矩阵式输出)
                # 收集所有唯一的函数名 (保持顺序)
                all_func_names = []
                for c, agg_funcs in func.items():
                    funcs = agg_funcs if isinstance(agg_funcs, list) else [agg_funcs]
                    for f in funcs:
                        name = (
                            f
                            if isinstance(f, str)
                            else getattr(f, "__name__", "<lambda>")
                        )
                        if name not in all_func_names:
                            all_func_names.append(name)

                # 为每列计算每个函数的结果
                new_data = {}
                for c, agg_funcs in func.items():
                    ser = self._get_column_as_series(c)
                    funcs = agg_funcs if isinstance(agg_funcs, list) else [agg_funcs]

                    # 计算该列指定的函数结果
                    col_results = {}
                    for f in funcs:
                        if isinstance(f, str):
                            name = f
                            if hasattr(ser, f):
                                col_results[name] = getattr(ser, f)()
                            else:
                                col_results[name] = None
                        elif callable(f):
                            name = getattr(f, "__name__", "<lambda>")
                            col_results[name] = f(ser)
                        else:
                            name = str(f)
                            col_results[name] = None

                    # 填充所有函数名，不适用的为 NaN
                    new_data[c] = [
                        col_results.get(fn, float("nan")) for fn in all_func_names
                    ]

                return DataFrame(new_data, index=all_func_names)
        elif callable(func):
            # 可调用对象
            result = {}
            for c in self._columns:
                ser = self._get_column_as_series(c)
                result[c] = func(ser, *args, **kwargs)
            return Series(result)
        else:
            raise TypeError(f"Unsupported func type: {type(func)}")

    aggregate = agg  # 别名

    def apply(
        self,
        func,
        axis=0,
        raw=False,
        result_type=None,
        args=(),
        by_row: Optional[str] = "compat",
        engine=None,
        engine_kwargs=None,
        **kwargs,
    ):
        """沿轴应用函数 (主流库 3.x 签名)。

        :param func: 函数、字符串方法名或可调用对象
        :param axis: 0=按列 (每列传入 Series); 1=按行 (每行传入 Series)
        :param raw: True 时传递 ndarray 而非 Series
        :param result_type: reduce/broadcast/expand/None
        :param args: 传递给 func 的位置参数
        :param by_row: 是否逐行应用 (占位, 默认 'compat')
        :param engine: 执行引擎 (占位)
        :param engine_kwargs: 引擎参数 (占位)
        :param kwargs: 传递给 func 的关键字参数
        :return: Series 或 DataFrame
        """
        from .series import Series

        # 字符串方法名分发
        if isinstance(func, str):
            method_name = func

            def _call_method(series, *a, **kw):
                method = getattr(series, method_name)
                return method(*a, **kw)

            func = _call_method

        # 判断结果是否为 list-like
        def _is_list_like(v):
            return isinstance(v, (list, tuple)) or (
                hasattr(v, "__iter__") and not isinstance(v, str)
            )

        from ._internal._series_helpers import _DtypeScalar

        def _unwrap(v):
            return v._value if isinstance(v, _DtypeScalar) else v

        def _unl(l_like):
            return [_unwrap(x) for x in l_like]

        # 获取列数据
        def _get_col_data(c):
            col = self._inner.get_column(c)
            values = col.values
            if raw:
                # 转为 rsarray ndarray
                try:
                    import rsarray as rnp

                    return rnp.array(values)
                except ImportError:
                    return values
            return Series(values, name=c, index=self._index)

        # 获取行数据（批量预取列值，消除 N×M 次 PyO3 跨边界）
        col_cache_for_rows = self._cache_columns(self._columns)

        def _get_row_data(i):
            values = [col_cache_for_rows[c][i] for c in self._columns]
            if raw:
                try:
                    import rsarray as rnp

                    return rnp.array(values)
                except ImportError:
                    return values
            row_name = str(self._index[i]) if self._index else None
            return Series(values, index=list(self._columns), name=row_name)

        # 应用函数
        if axis == 0:
            results = [func(_get_col_data(c), *args, **kwargs) for c in self._columns]
            result_index = list(self._columns)
        else:
            results = [
                func(_get_row_data(i), *args, **kwargs) for i in range(self._nrows)
            ]
            result_index = (
                list(self._index) if self._index else list(range(self._nrows))
            )

        # 返回类型推断
        # 检查结果类型
        all_scalar = all(
            not isinstance(r, (Series, list, tuple)) and not _is_list_like(r)
            for r in results
        )
        all_series = all(isinstance(r, Series) for r in results)
        all_list_like = all(_is_list_like(r) for r in results)

        if result_type == "reduce":
            # 强制返回 Series
            return Series(results, index=result_index)

        if result_type == "broadcast":
            # 广播为原始形状
            if axis == 0:
                new_data = {}
                for i, c in enumerate(self._columns):
                    new_data[c] = (
                        _unl(list(results[i]))
                        if _is_list_like(results[i])
                        else [results[i]] * self._nrows
                    )
                return DataFrame(new_data, index=self._index)
            else:
                new_data = {}
                for j, c in enumerate(self._columns):
                    new_data[c] = [
                        (
                            _unwrap(list(results[i])[j])
                            if _is_list_like(results[i])
                            else results[i]
                        )
                        for i in range(self._nrows)
                    ]
                return DataFrame(new_data, index=self._index)

        # func 返回 DataFrame (主流库 3.1.1):
        # - axis=0 (expand 与否) / axis=1+expand: all-scalar 错误
        # - axis=1 默认: 返回 Series (每个元素是 DataFrame 结果)
        if any(isinstance(r, DataFrame) for r in results):
            if axis == 0 or result_type == "expand":
                raise ValueError("If using all scalar values, you must pass an index")
            return Series(results, index=result_index)

        if result_type == "expand":
            if axis == 1:
                # 行方向: list-like 结果展开为列 (对齐 主流库)
                max_len = max(
                    (len(list(r)) for r in results if _is_list_like(r)),
                    default=0,
                )
                new_data = {}
                for j in range(max_len):
                    new_data[j] = [
                        (
                            _unwrap(list(results[i])[j])
                            if _is_list_like(results[i]) and j < len(list(results[i]))
                            else None
                        )
                        for i in range(len(results))
                    ]
                return DataFrame(new_data, index=result_index)
            if not all_series:
                # 列方向: list-like 结果与默认一致 (每列 list 成为列值);
                # Series 结果走默认 Series 组合路径 (对齐 主流库)
                lengths = [len(list(r)) for r in results if _is_list_like(r)]
                if lengths and len(set(lengths)) == 1:
                    new_data = {
                        c: _unl(list(results[i]))
                        for i, c in enumerate(self._columns)
                    }
                    common_len = lengths[0]
                    df_index = (
                        self._index
                        if common_len == self._nrows
                        else list(range(common_len))
                    )
                    return DataFrame(new_data, index=df_index)

        # 默认行为
        if all_series:
            # 函数返回 Series → DataFrame
            if axis == 0:
                # 列方向: 每个 Series 结果成为一列
                new_data = {}
                for i, c in enumerate(self._columns):
                    s = results[i]
                    new_data[c] = s.values
                # index 来自第一个 Series
                first_series = results[0]
                df_index = first_series._index if first_series._index else None
                return DataFrame(new_data, index=df_index)
            else:
                # 行方向: 每个 Series 结果成为一行
                # 收集所有列名
                all_cols = []
                for r in results:
                    for idx in r._index:
                        if idx not in all_cols:
                            all_cols.append(idx)
                new_data = {c: [] for c in all_cols}
                for r in results:
                    val_map = dict(zip(r._index, r.values))
                    for c in all_cols:
                        new_data[c].append(val_map.get(c))
                return DataFrame(new_data, index=result_index)

        if all_list_like and not all_scalar:
            if axis == 0:
                # 列方向: 每列 list 成为列值 (长度==行数时保留原 index, 对齐 主流库)
                lengths = [len(list(r)) for r in results]
                if len(set(lengths)) == 1:
                    common_len = lengths[0]
                    new_data = {
                        c: _unl(list(results[i]))
                        for i, c in enumerate(self._columns)
                    }
                    df_index = (
                        self._index
                        if common_len == self._nrows
                        else list(range(common_len))
                    )
                    return DataFrame(new_data, index=df_index)
                # 长度不同 → 返回 Series (list 作为元素)
                return Series(
                    [_unl(list(r)) for r in results], index=result_index
                )
            # 行方向: list 作为元素返回 Series (对齐 主流库)
            return Series(
                [_unl(list(r)) for r in results], index=result_index
            )

        # 标量结果 → Series
        return Series(results, index=result_index)

    def map(self, func, na_action: Optional[str] = None, **kwargs) -> "DataFrame":
        """元素级映射 (主流库 3.1.1: applymap 已移除，仅接受 callable)。

        :param func: 元素级函数 (dict/Series 抛 TypeError)
        :param na_action: 'ignore' 跳过 NA, None 对 NA 也调用函数
        """
        if not callable(func):
            raise TypeError("the first argument must be callable")
        if na_action == "ignore":
            new_data: Dict[str, list] = {
                c: [v if _is_missing(v) else func(v) for v in self[c].values]
                for c in self._columns
            }
        else:
            # na_action=None: 对所有值调用 func (包括 None/NaN)
            new_data = {
                c: [func(float("nan") if v is None else v) for v in self[c].values]
                for c in self._columns
            }
        return DataFrame(new_data, index=self._index)

    def abs(self) -> "DataFrame":
        """返回绝对值的 DataFrame。"""
        # 使用字典推导式替代显式 for 循环
        new_data: Dict[str, list] = {
            c: [None if v is None else abs(v) for v in self[c].values]
            for c in self._columns
        }
        return DataFrame(new_data)

    def copy(self, deep: bool = True) -> "DataFrame":
        """复制 DataFrame。

        :param deep: True=深拷贝, False=浅拷贝
        """
        if deep:
            # 快路径: get_column 即 Rust 数据深拷贝 (owned ColumnData)，直接组装
            # 新 _PyDataFrame 零穿越包装——免 Python 逐列物化 + 构造器重解析；
            # 索引元数据经 src= 继承（索引列表另行拷贝避免别名）
            new_df = DataFrame._from_inner(
                _PyDataFrame(
                    list(self._columns),
                    [self._inner.get_column(c) for c in self._columns],
                ),
                index=list(self._index) if self._index is not None else None,
                src=self,
            )
            new_df._flags = dict(getattr(self, "_flags", {}))
            if hasattr(self, "_attrs"):
                new_df._attrs = dict(self._attrs)
            return new_df
        new_df = DataFrame._from_inner(self._inner)
        new_df._col_dtypes = dict(self._col_dtypes)
        new_df._col_categories = dict(self._col_categories)
        if self._index_names is not None:
            new_df._index_names = list(self._index_names)
        new_df._index_name_val = self._index_name_val
        new_df._columns_name = self._columns_name
        new_df._flags = dict(getattr(self, "_flags", {}))
        if hasattr(self, "_attrs"):
            new_df._attrs = dict(self._attrs)
        return new_df

    def isna(self) -> "DataFrame":
        """返回布尔 DataFrame，True 表示该位置是 None。"""
        # 调用 Rust 列并行 isna（避免 Python 逐列逐元素列表推导）
        inner_df = self._inner.par_isnull_all()
        out: DataFrame = object.__new__(DataFrame)
        out.__dict__.update(self.__dict__)
        out._inner = inner_df
        return out

    def notna(self) -> "DataFrame":
        """返回布尔 DataFrame，True 表示该位置不是 None。"""
        inner_df = self._inner.par_notnull_all()
        out: DataFrame = object.__new__(DataFrame)
        out.__dict__.update(self.__dict__)
        out._inner = inner_df
        return out

    def isnull(self) -> "DataFrame":
        """isna 的别名。"""
        return self.isna()

    def notnull(self) -> "DataFrame":
        """notna 的别名。"""
        return self.notna()

    def nlargest(self, n: int, columns, keep: str = "first") -> "DataFrame":
        """返回按 columns 排序后最大的 N 行 (主流库 3.x: n 为必需参数)。

        等价于 ``DataFrame.nlargest``。单列时调用 Rust 层 ``arg_top_n``
        以获得 O(n log n) 性能；多列时回退到 Python 稳定排序。

        :param n: 返回的行数
        :param columns: 用于排序的列 (str 或 list[str])
        :param keep: 重复值的保留方式 ('first' / 'last' / 'all')
        """
        return self._top_n(n, columns, keep, largest=True, method_name="nlargest")

    def nsmallest(self, n: int, columns, keep: str = "first") -> "DataFrame":
        """返回按 columns 排序后最小的 N 行。

        等价于 ``DataFrame.nsmallest``。单列时调用 Rust 层 ``arg_top_n``
        以获得 O(n log n) 性能；多列时回退到 Python 稳定排序。

        :param n: 返回的行数
        :param columns: 用于排序的列 (str 或 list[str])
        :param keep: 重复值的保留方式 ('first' / 'last' / 'all')
        """
        return self._top_n(n, columns, keep, largest=False, method_name="nsmallest")

    def _top_n(
        self, n: int, columns, keep: str, largest: bool, method_name: str = "nlargest"
    ) -> "DataFrame":
        """nlargest/nsmallest 共用实现。"""
        if columns is None:
            columns = self._columns[0] if self._columns else []
        if isinstance(columns, str):
            columns = [columns]

        missing = [c for c in columns if c not in self._columns]
        if missing:
            raise KeyError(f"column not found: {missing[0]}")

        # 主流库 3.1.1: object dtype 列不支持（nlargest/nsmallest）
        # （请求列序首个 object 列报错）
        for col0 in columns:
            if self._inner.get_column(col0).dtype == "object":
                raise TypeError(
                    f"Column '{col0}' has dtype object, cannot use method "
                    f"'{method_name}' with this dtype"
                )

        if n < 0:
            raise ValueError("n must be non-negative")

        # 单列：直接走 Rust 层 arg_top_n（None/NaN 一律跳过，与 主流库 一致）
        if len(columns) == 1:
            col = columns[0]
            idx_list = list(self._inner.get_column(col).arg_top_n(n, keep, largest))
            col_cache = self._cache_columns(self._columns)
            new_data = {c: [col_cache[c][i] for i in idx_list] for c in self._columns}
            new_index = [self._index[i] for i in idx_list] if self._index else None
            return DataFrame(new_data, index=new_index)

        # 多列：Python 稳定排序。从最后一列向前依次稳定排序，
        # 保证前面的列优先级更高。None 始终排最后（主流库 默认 na_position='last'）。
        col_cache = self._cache_columns(columns)
        order = list(range(self._nrows))

        # 从最后一列向前稳定排序
        for c in reversed(columns):
            vals = col_cache[c]
            # None 排最后：构造 key = (is_none, value_or_default)
            # - is_none=0 (有值) 排前；is_none=1 (None) 排后
            # - value_or_default：有值时取实际值，None 时取 0（不影响，因为先按 is_none 比较）
            order.sort(
                key=lambda i, c=c, vals=vals: (
                    1 if vals[i] is None else 0,
                    vals[i] if vals[i] is not None else 0,
                ),
                reverse=largest,
            )

        # reverse=largest 同时反转了 (is_none, value)；
        # 但我们希望 None 始终排最后（不论升降序），所以反转后再把 None 移到末尾。
        none_idx = [i for i in order if any(col_cache[c][i] is None for c in columns)]
        non_none_idx = [i for i in order if i not in set(none_idx)]
        order = non_none_idx + none_idx

        # keep 处理
        if keep == "last":
            # 主流库 3.1.1: n 切断相同 key 段时取段尾部分；
            # 结果行序 = 原行序（非反转）
            if len(order) > n:
                cut_key = tuple(col_cache[c][order[n - 1]] for c in columns)
                si = n - 1
                while (
                    si > 0
                    and tuple(col_cache[c][order[si - 1]] for c in columns) == cut_key
                ):
                    si -= 1
                seg_end = si
                while (
                    seg_end < len(order)
                    and tuple(col_cache[c][order[seg_end]] for c in columns) == cut_key
                ):
                    seg_end += 1
                take = n - si
                if take < seg_end - si:
                    # n 切断段：取段尾 take 个（原序）
                    order = order[:si] + order[seg_end - take:seg_end]
            order = order[:n]
        elif keep == "all":
            if len(order) > n:
                # 阈值：第 n 个值的 key
                threshold_idx = order[n - 1]
                threshold_key = tuple(col_cache[c][threshold_idx] for c in columns)
                order = [
                    i
                    for i in order
                    if tuple(col_cache[c][i] for c in columns) == threshold_key
                ]
            # 否则保留全部
        else:
            order = order[:n]

        all_cache = self._cache_columns(self._columns)
        new_data = {c: [all_cache[c][i] for i in order] for c in self._columns}
        new_index = [self._index[i] for i in order] if self._index else None
        return DataFrame(new_data, index=new_index)

    def corr(
        self,
        method: str = "pearson",
        min_periods: int = 1,
        numeric_only: bool = False,
    ) -> "DataFrame":
        """计算列之间的相关系数矩阵 (主流库 3.x 签名)。

        :param method: 相关系数方法 ('pearson'/'kendall'/'spearman')
        :param min_periods: 最少非空值数
        :param numeric_only: 是否仅计算数值列 (占位)
        """
        # 主流库 3.1.1: 数值列或全缺失/全数值 object 列保留（字符串列 → ValueError）
        numeric_cols = [
            c
            for c in self._columns
            if self._inner.get_column(c).dtype in ("int64", "float64")
            or all(
                v is None or isinstance(v, (int, float))
                for v in self._inner.get_column(c).values
            )
        ]
        # 主流库 3.1.1: 字符串（非数值）列 → ValueError（与 cov 同款守卫）
        for c in self._columns:
            if c in numeric_cols:
                continue
            for v in self._inner.get_column(c).values:
                if v is not None and not isinstance(v, (int, float)):
                    raise ValueError(
                        f"could not convert string to float: {v!r}"
                    )
        n = len(numeric_cols)
        # 预取所有数值列的值，避免循环内重复取值
        col_values = {c: self._inner.get_column(c).values for c in numeric_cols}

        def _pearson(pairs):
            """计算 pearson 相关系数。"""
            ma = sum(a for a, _ in pairs) / len(pairs)
            mb = sum(b for _, b in pairs) / len(pairs)
            num = sum((a - ma) * (b - mb) for a, b in pairs)
            da = (sum((a - ma) ** 2 for a, _ in pairs)) ** 0.5
            db = (sum((b - mb) ** 2 for _, b in pairs)) ** 0.5
            if da == 0 or db == 0:
                return None
            return num / (da * db)

        def _spearman(pairs):
            """计算 spearman 秩相关系数。"""
            ranks_i = sorted(range(len(pairs)), key=lambda k: pairs[k][0])
            ranks_j = sorted(range(len(pairs)), key=lambda k: pairs[k][1])
            rank_i = {k: i for i, k in enumerate(ranks_i)}
            rank_j = {k: i for i, k in enumerate(ranks_j)}
            d2 = sum((rank_i[k] - rank_j[k]) ** 2 for k in range(len(pairs)))
            n_pairs = len(pairs)
            return 1 - (6 * d2) / (n_pairs * (n_pairs**2 - 1))

        def _kendall(pairs):
            """计算 kendall tau 相关系数。"""
            n_pairs = len(pairs)
            total = n_pairs * (n_pairs - 1) / 2
            if total == 0:
                return None
            # 使用 sum + 生成器表达式替代嵌套 for 循环
            concordant = sum(
                1
                for k1 in range(n_pairs)
                for k2 in range(k1 + 1, n_pairs)
                if (pairs[k1][0] < pairs[k2][0] and pairs[k1][1] < pairs[k2][1])
                or (pairs[k1][0] > pairs[k2][0] and pairs[k1][1] > pairs[k2][1])
            )
            discordant = sum(
                1
                for k1 in range(n_pairs)
                for k2 in range(k1 + 1, n_pairs)
                if (pairs[k1][0] < pairs[k2][0] and pairs[k1][1] > pairs[k2][1])
                or (pairs[k1][0] > pairs[k2][0] and pairs[k1][1] < pairs[k2][1])
            )
            return (concordant - discordant) / total

        def _calc(a_vals, b_vals):
            """计算两列之间的相关系数。"""
            pairs = [
                (a, b)
                for a, b in zip(a_vals, b_vals)
                if a is not None and b is not None
            ]
            if len(pairs) < min_periods or len(pairs) < 2:
                return None
            if method == "pearson":
                return _pearson(pairs)
            elif method == "spearman":
                return _spearman(pairs)
            elif method == "kendall":
                return _kendall(pairs)
            raise ValueError(f"Unsupported method: {method}")

        # 使用字典推导式 + 列表推导式替代嵌套 for 循环
        # 主流库 3.1.1: 对角（自相关）有效对阈值按 method：
        # pearson/spearman 需 >= 2；kendall 需 >= 1（n=1 时 kendall 对角 = 1.0）
        valid_counts = {
            c: sum(1 for v in col_values[c] if v is not None) for c in numeric_cols
        }
        corr_data: Dict[str, list] = {
            numeric_cols[i]: [
                (
                    1.0
                    if i == j
                    and valid_counts[numeric_cols[i]]
                    >= (1 if method == "kendall" else 2)
                    else _calc(col_values[numeric_cols[i]], col_values[numeric_cols[j]])
                )
                for j in range(n)
            ]
            for i in range(n)
        }

        # 结果矩阵的 index 为列名 (主流库 语义)
        return DataFrame(corr_data, index=list(numeric_cols))

    # corr_matrix 作为 corr 的别名（扩展功能命名）
    corr_matrix = corr

    def cov(
        self,
        min_periods: Optional[int] = None,
        ddof: int = 1,
        numeric_only: bool = False,
    ) -> "DataFrame":
        """计算列之间的协方差矩阵 (主流库 3.x 签名)。

        :param min_periods: 最少非空值数 (None 按 1)
        :param ddof: 自由度修正值
        :param numeric_only: 是否仅计算数值列 (占位)
        """
        if min_periods is None:
            min_periods = 1
        # 主流库 3.1.1: 全 None 列按 float 推断（pd 构造器）→ 我方 object
        # dtype（全 None）按数值处理（cov 结果全 NaN、保留列）
        numeric_cols = [
            c
            for c in self._columns
            if self._inner.get_column(c).dtype in ("int64", "float64")
            or (
                self._inner.get_column(c).dtype == "object"
                and self._nrows > 0
                and all(v is None for v in self._inner.get_column(c).values)
            )
        ]
        # 主流库 3.1.1: 空 DF cov → 全 NaN 矩阵（保留列）
        if self._nrows == 0:
            cols0 = list(self._columns)
            return DataFrame(
                {c: [None] * len(cols0) for c in cols0}, index=list(cols0)
            )
        # 主流库 3.1.1: 字符串（非数值）列 → ValueError
        for c in self._columns:
            if c in numeric_cols:
                continue
            for v in self._inner.get_column(c).values:
                if v is not None and not isinstance(v, (int, float)):
                    raise ValueError(
                        f"could not convert string to float: {v!r}"
                    )
        n = len(numeric_cols)
        # 预取所有数值列的值，避免循环内重复取值
        col_values = {c: self._inner.get_column(c).values for c in numeric_cols}

        def _cov(a_vals, b_vals, ddof_eff, has_missing):
            """计算两列之间的协方差（主流库 3.1.1 双分支语义）。

            整矩阵有缺失 → nancorr(cov=True)：divisor = nobs-1（ddof≡1），
            nobs=1 → NaN、nobs=0 (mp=0) → -0.0；
            无缺失 → np.cov(mat.T, ddof)：c / (N-ddof)，0 分母 → inf/nan（视 c 符号）、
            负分母 → 负值。
            """
            pairs = [
                (a, b)
                for a, b in zip(a_vals, b_vals)
                if a is not None and b is not None
            ]
            n_pairs = len(pairs)
            if n_pairs < min_periods:
                return None
            if has_missing:
                # 主流库 3.1.1 nancorr(cov=True)：divisor = nobs - 1（ddof≡1）
                if n_pairs == 0:
                    return -0.0
                if n_pairs == 1:
                    return None
                ma = sum(a for a, _ in pairs) / n_pairs
                mb = sum(b for _, b in pairs) / n_pairs
                return sum((a - ma) * (b - mb) for a, b in pairs) / (n_pairs - 1)
            # 无缺失：主流库 3.1.1 np.cov(mat.T, ddof) → c / (N - ddof)
            ma = sum(a for a, _ in pairs) / n_pairs
            mb = sum(b for _, b in pairs) / n_pairs
            c = sum((a - ma) * (b - mb) for a, b in pairs)
            denom = n_pairs - ddof_eff
            if denom > 0:
                return c / denom
            # denom <= 0: 主流库 np.cov → inf (c>0) / -inf (c<0) / nan (c==0)
            if c > 0:
                return float("inf")
            if c < 0:
                return float("-inf")
            return float("nan")

        # 使用字典推导式 + 列表推导式替代嵌套 for 循环
        # 主流库 3.1.1: numeric_cols 任一根有缺失（n_valid < n_total）→ 全体 ddof=1；
        # 无缺失 → ddof = ddof 参数
        n_total = self._nrows
        has_missing_global = any(
            sum(1 for v in col_values[c] if v is not None) < n_total
            for c in numeric_cols
        )
        ddof_eff_global = 1 if has_missing_global else ddof
        cov_data: Dict[str, list] = {
            numeric_cols[i]: [
                _cov(
                    col_values[numeric_cols[i]],
                    col_values[numeric_cols[j]],
                    ddof_eff_global,
                    has_missing_global,
                )
                for j in range(n)
            ]
            for i in range(n)
        }

        # 结果矩阵的 index 为列名 (主流库 语义)
        return DataFrame(cov_data, index=list(numeric_cols))

    def corrwith(
        self,
        other,
        axis: int = 0,
        drop: bool = False,
        method: str = "pearson",
        numeric_only: bool = False,
        min_periods=None,
    ) -> Series:
        """计算与另一个 DataFrame/Series 的相关系数。

        :param other: 另一个 DataFrame 或 Series
        :param axis: 0=按列计算
        :param drop: 是否丢弃缺失值
        :param method: 相关系数方法 (仅实现 'pearson')
        :param numeric_only: 是否仅计算数值列
        :param min_periods: 最少有效观测对数
        """
        if method != "pearson":
            raise NotImplementedError(
                f"corrwith(method={method!r}) 不支持，仅实现 'pearson'"
            )
        if numeric_only:
            _cols = [
                c
                for c in self._columns
                if self._inner.get_column(c).dtype in ("int64", "float64", "bool")
            ]
        else:
            _cols = list(self._columns)

        def _pearson(pairs):
            """计算 pearson 相关系数。"""
            if len(pairs) < 2 or (
                min_periods is not None and len(pairs) < min_periods
            ):
                return None
            ma = sum(a for a, _ in pairs) / len(pairs)
            mb = sum(b for _, b in pairs) / len(pairs)
            num = sum((a - ma) * (b - mb) for a, b in pairs)
            da = (sum((a - ma) ** 2 for a, _ in pairs)) ** 0.5
            db = (sum((b - mb) ** 2 for _, b in pairs)) ** 0.5
            if da == 0 or db == 0:
                return None
            return num / (da * db)

        def _pairs(a_vals, b_vals):
            """构造非空值对。"""
            return [
                (a, b)
                for a, b in zip(a_vals, b_vals)
                if a is not None and b is not None
            ]

        # 主流库 3.1.1: 按索引对齐，仅计算索引交集位置
        own_index = list(self._index) if self._index else list(range(self._nrows))
        if isinstance(other, DataFrame):
            other_index = (
                list(other._index) if other._index else list(range(other._nrows))
            )
            other_pos = dict(zip(other_index, range(len(other_index))))
            results = {}
            for c in _cols:
                if c not in other._columns:
                    if not drop:
                        results[c] = None
                    continue
                o_vals = other._inner.get_column(c).values
                pairs = [
                    (a, o_vals[other_pos[i]])
                    for i, a in zip(own_index, self._inner.get_column(c).values)
                    if i in other_pos
                    and a is not None
                    and o_vals[other_pos[i]] is not None
                ]
                results[c] = _pearson(pairs)
            if drop:
                results = {c: v for c, v in results.items() if v is not None}
            return Series(list(results.values()), index=list(results.keys()))
        elif isinstance(other, Series):
            # 只物化一次，len 与 map 复用（原 .values 被调两次 = 两次全量物化）
            other_vals = other.values
            other_index = (
                list(other._index)
                if other._index
                else list(range(len(other_vals)))
            )
            other_map = dict(zip(other_index, other_vals))
            results = {
                c: _pearson(
                    [
                        (a, other_map[i])
                        for i, a in zip(own_index, self._inner.get_column(c).values)
                        if i in other_map
                        and a is not None
                        and other_map[i] is not None
                    ]
                )
                for c in _cols
            }
            return Series(list(results.values()), index=list(results.keys()))
        else:
            raise TypeError("other must be DataFrame or Series")

    def sort_index(
        self,
        *,
        axis: int = 0,
        level=None,
        ascending: bool = True,
        inplace=no_default_false,
        kind: str = "quicksort",
        na_position: str = "last",
        sort_remaining: bool = True,
        ignore_index: bool = False,
        key=None,
    ) -> "DataFrame":
        """按索引排序 (主流库 3.x 签名)。

        :param axis: 0=按行索引, 1=按列名
        :param level: 多级索引层级（可为 int 或级别名称）
        :param ascending: 是否升序
        :param inplace: 是否原地修改
        :param kind: 排序算法
        :param na_position: NaN 位置（'first'/'last'）
        :param sort_remaining: 是否对剩余级别排序
        :param ignore_index: True 时新索引为 RangeIndex (占位)
        :param key: 应用于索引值的排序键函数（如 ``lambda idx: idx.str.lower()``）
        """
        if axis == 0:
            # 带 level 时：按多级索引的指定层级排序（支持 key）
            if level is not None:
                return self._sort_index_level(
                    level=level,
                    ascending=ascending,
                    inplace=inplace,
                    na_position=na_position,
                    sort_remaining=sort_remaining,
                    key=key,
                )

            # 尝试调用 Rust 层加速（仅在默认 RangeIndex 时）
            # Rust 层 sort_index: ascending=True 保持原顺序，ascending=False 反转
            # 对默认 RangeIndex 而言，按索引值排序等价于保持/反转原顺序
            is_default_idx = list(self._index) == list(range(self._nrows))
            if is_default_idx:
                try:
                    new_inner = self._inner.sort_index(ascending=ascending)
                    new_nrows = new_inner.nrows
                    if inplace:
                        self._inner = new_inner
                        self._nrows = new_nrows
                        self._index = (
                            shared_default_index(new_nrows)
                            if ascending
                            else list(range(new_nrows - 1, -1, -1))
                        )
                        return self
                    new_df = DataFrame._from_inner(new_inner)
                    if not ascending:
                        new_df._index = list(range(new_nrows - 1, -1, -1))
                    return new_df
                except Exception:
                    pass

            # 回退到原 Python 实现（自定义索引或 Rust 调用失败时）
            if self._index is None:
                return self.copy()

            # 计算排序键（支持 key 参数）
            sort_values = list(self._index)
            if key is not None:
                tmp = Series(sort_values, index=list(range(self._nrows)))
                transformed = key(tmp)
                if hasattr(transformed, "values"):
                    transformed_vals = list(transformed.values)
                elif hasattr(transformed, "tolist"):
                    transformed_vals = list(transformed.tolist())
                else:
                    transformed_vals = list(transformed)
                if len(transformed_vals) != self._nrows:
                    raise ValueError(
                        "key function must return an index of the same length"
                    )
                sort_values = transformed_vals

            # 处理 NaN 索引
            indexed = [(v, i) for i, v in enumerate(sort_values)]

            if na_position == "first":
                indexed.sort(
                    key=lambda x: (
                        0 if x[0] is None else 1,
                        x[0] if x[0] is not None else "",
                    ),
                    reverse=not ascending,
                )
            else:  # "last"
                indexed.sort(
                    key=lambda x: (
                        1 if x[0] is None else 0,
                        x[0] if x[0] is not None else "",
                    ),
                    reverse=not ascending,
                )

            order = [i for _, i in indexed]
            col_cache = {c: self._inner.get_column(c).values for c in self._columns}
            new_data = {c: [col_cache[c][i] for i in order] for c in self._columns}
            new_index = [self._index[i] for i in order]

            if inplace:
                self._reload(new_data)
                self._index = new_index
                return self
            return self._make_sorted_df(new_data, new_index)
        elif axis == 1:
            # 按列名排序
            new_cols = sorted(self._columns, reverse=not ascending)
            new_data = {c: self._inner.get_column(c).values for c in new_cols}
            if inplace:
                self._reload(new_data)
                self._columns = new_cols
                return self
            return DataFrame(new_data, index=self._index)
        else:
            raise ValueError(f"axis must be 0 or 1, got {axis}")

    def _make_sorted_df(self, new_data, new_index) -> "DataFrame":
        """构造排序后的 DataFrame，并保留索引元数据（多级索引名称等）。"""
        df = DataFrame(new_data, index=new_index)
        if self._index_names is not None:
            df._index_names = list(self._index_names)
        if getattr(self, "_index_name_val", None) is not None:
            df._index_name_val = self._index_name_val
        return df

    def _sort_index_level(
        self,
        level,
        ascending: bool,
        inplace: bool,
        na_position: str,
        sort_remaining: bool,
        key,
    ) -> "DataFrame":
        """按多级索引的指定层级排序（支持 key 参数）。"""
        n = self._nrows

        # 判断是否为多级索引（索引值为 tuple）
        is_multi = bool(self._index) and isinstance(self._index[0], tuple)

        if is_multi:
            names = getattr(self, "_index_names", None)
            arity = len(self._index[0])
            # 解析 level：str 名称 或 int 索引
            if isinstance(level, str):
                if names and level in names:
                    lvl = names.index(level)
                else:
                    raise KeyError(f"Level {level} not found in index names: {names}")
            else:
                lvl = int(level)
                if lvl < 0:
                    lvl += arity
                if not (0 <= lvl < arity):
                    raise IndexError(f"Level {level} is out of range")
            level_values = [self._index[i][lvl] for i in range(n)]
        else:
            # 单层索引：仅支持 level 0 或索引名
            if isinstance(level, str):
                single_name = (
                    getattr(self, "_index_name_val", None)
                    or (getattr(self, "_index_names", None) or [None])[0]
                )
                if single_name is not None and level != single_name:
                    raise KeyError(f"Level {level} not found")
            elif int(level) != 0:
                raise IndexError(f"Level {level} is out of range")
            level_values = list(self._index)
            lvl = 0
            arity = 1

        # 应用 key 函数（若有）
        sort_keys = level_values
        if key is not None:
            tmp = Series(level_values, index=list(range(n)))
            transformed = key(tmp)
            if hasattr(transformed, "values"):
                transformed_vals = list(transformed.values)
            elif hasattr(transformed, "tolist"):
                transformed_vals = list(transformed.tolist())
            else:
                transformed_vals = list(transformed)
            if len(transformed_vals) != n:
                raise ValueError("key function must return an index of the same length")
            sort_keys = transformed_vals

        # 构造排序键：先按指定层级，再按其余层级（sort_remaining 时）
        def _row_key(i: int, na_first: bool) -> tuple:
            v = sort_keys[i]
            head = (
                (0 if v is None else 1, "" if v is None else v)
                if na_first
                else (1 if v is None else 0, "" if v is None else v)
            )
            if sort_remaining and is_multi and arity > 1:
                rest = tuple(self._index[i][j] for j in range(arity) if j != lvl)
                return head + rest
            return head

        order = sorted(
            range(n),
            key=lambda i: _row_key(i, na_position == "first"),
            reverse=not ascending,
        )
        col_cache = {c: self._inner.get_column(c).values for c in self._columns}
        new_data = {c: [col_cache[c][i] for i in order] for c in self._columns}
        new_index = [self._index[i] for i in order]

        if inplace:
            self._reload(new_data)
            self._index = new_index
            return self
        return self._make_sorted_df(new_data, new_index)

    def reindex(
        self,
        labels=None,
        *,
        index=None,
        columns=None,
        axis=None,
        method=None,
        copy=no_default,
        level=None,
        fill_value=float("nan"),
        limit=None,
        tolerance=None,
    ) -> "DataFrame":
        """重新索引。

        :param labels: 新的轴标签 (配合 axis 使用)
        :param index: 新的行索引
        :param columns: 新的列标签
        :param axis: 'index'/0 或 'columns'/1，决定 labels 应用到哪个轴
        :param method: 填充方法 ('ffill'/'bfill'/'nearest'/None)
        :param copy: 是否复制 (未实现，仅占位)
        :param level: 多级索引级别 (未实现，仅占位)
        :param fill_value: 缺失值填充 (默认 NaN, 未实现，仅占位)
        :param limit: 填充限制 (未实现，仅占位)
        :param tolerance: 容差 (未实现，仅占位)
        """
        # 处理 labels + axis 组合：将 labels 分发到 index 或 columns
        if labels is not None:
            if axis is None or axis in ("index", 0):
                if index is None:
                    index = labels
                else:
                    raise TypeError(
                        "Cannot specify both 'labels' and 'index' (or default axis)"
                    )
            elif axis in ("columns", 1):
                if columns is None:
                    columns = labels
                else:
                    raise TypeError(
                        "Cannot specify both 'labels' and 'columns' (or axis=1)"
                    )
            else:
                raise ValueError(f"axis must be 'index'/0 or 'columns'/1, got {axis!r}")

        if index is None and columns is None:
            return self.copy()
        from .indexes import Index, RangeIndex, MultiIndex, DatetimeIndex

        # 保存 Index 对象引用，用于共享
        index_obj_ref = None
        if isinstance(index, (Index, RangeIndex, MultiIndex, DatetimeIndex)):
            index_obj_ref = index

        if columns is not None:
            if not isinstance(columns, list):
                columns = list(columns)
            new_cols = columns
        else:
            new_cols = self._columns

        if index is not None:
            if not isinstance(index, list):
                index_list = list(index)
            else:
                index_list = index
            # 使用字典推导式替代显式 for 循环
            old_index_map = {
                idx: i for i, idx in enumerate(self._index or range(self._nrows))
            }
            new_order = [old_index_map.get(label) for label in index_list]
        else:
            new_order = list(range(self._nrows))
            index_list = self._index or list(range(self._nrows))

        # 主流库 3.1.1: 新（不存在）索引按 fill_value 填充（默认 NaN → missing 不变）
        import math

        if fill_value is None or (
            isinstance(fill_value, float) and math.isnan(fill_value)
        ):
            _fill = None
        else:
            _fill = fill_value
        # 主流库 3.1.1: method = 行级源点查找（新索引 label 不存在时，取源点行的
        # 整行值）——先算行号映射（src_values 传行号），再构造数据
        if method is not None:
            from .series import Series as _SeriesClass

            src_index = self._index or list(range(self._nrows))
            old_index_map = {idx: i for i, idx in enumerate(src_index)}
            row_order = _SeriesClass._apply_fill_method(
                [
                    old_index_map[label] if label in old_index_map else None
                    for label in index_list
                ],
                src_index,
                old_index_map,
                index_list,
                method,
                limit=limit,
                tolerance=tolerance,
                src_values=list(range(self._nrows)),
            )
        else:
            row_order = new_order
        # 使用字典推导式替代显式 for 循环
        new_data = {
            c: (
                [
                    self._inner.get_column(c).values[ri] if ri is not None else _fill
                    for ri in row_order
                ]
                if c in self._columns
                else [_fill] * len(row_order)
            )
            for c in new_cols
        }

        result = DataFrame(new_data, index=index_list)
        # 主流库 3.1.1: 0 列结果保留行数（无列时 _nrows 由 index 决定）
        if not new_cols and index_list:
            result._nrows = len(index_list)
        # 如果传入的是 Index 对象，共享其引用
        if index_obj_ref is not None:
            result._cached_index_ref = index_obj_ref
        return result

    # ---------- 高级操作 (v1.0.0) ----------

    def assign(self, **kwargs) -> "DataFrame":
        """添加新列 (链式调用友好)。

        支持多种值类型：
        - Series / list：直接使用
        - callable（如 lambda）：调用 ``value(df)`` 获取结果
        - _Expr（惰性表达式）：调用 ``value.evaluate(df)`` 求值
        - 标量：广播到所有行

        多个 kwargs 按声明顺序依次处理，后续列可引用先添加的列。
        """
        new_data = {c: self._inner.get_column(c).values for c in self._columns}

        def _resolve(name, value, current_data):
            """解析列值为列表。"""
            # callable（lambda 函数）：用包含已有列 + 已添加列的临时 DataFrame 调用
            if callable(value):
                temp_df = DataFrame(current_data)
                value = value(temp_df)
            # _Expr（惰性表达式）：求值
            if hasattr(value, "evaluate") and callable(getattr(value, "evaluate")):
                temp_df = DataFrame(current_data)
                value = value.evaluate(temp_df)
            if isinstance(value, Series):
                return value.values
            try:
                iter(value)
                return list(value)
            except TypeError:
                return [value] * self._nrows

        # 按顺序处理每个 kwarg，后续列可引用前面添加的列
        for name, value in kwargs.items():
            new_data[name] = _resolve(name, value, new_data)
        df = DataFrame(new_data)
        # 主流库 3.1.1: 保留原索引
        df._index = list(self._index) if self._index is not None else list(range(self._nrows))
        return df

    def eval(self, expr: str, *, inplace=no_default_false, **kwargs):
        """用字符串表达式计算 (主流库 3.x 签名)。

        :param expr: 表达式字符串
        :param inplace: 是否原地修改（仅对赋值表达式有效）
        :param kwargs: 兼容参数 (占位)
        """
        import re

        local_dict = kwargs.get("local_dict") or {}
        global_dict = kwargs.get("global_dict") or {}
        assign = re.match(r"^\s*(\w+)\s*=(?!=)\s*(.+)$", expr, re.S)
        code = assign.group(2) if assign else expr

        # 批量预取列值消除 N×M 次 PyO3 跨边界；
        # None 归一为 nan，使比较/算术语义与 主流库 (NaN) 一致
        col_cache = self._cache_columns(self._columns)
        nan = float("nan")
        row_vals = [
            eval(
                code,
                dict(global_dict),
                {
                    **{
                        c: (nan if col_cache[c][i] is None else col_cache[c][i])
                        for c in self._columns
                    },
                    **dict(local_dict),
                },
            )
            for i in range(self._nrows)
        ]
        # 赋值表达式（如 "c = a + b"）：主流库 语义 inplace=True 返回 None，
        # 否则返回带新列的新 DataFrame
        if assign:
            new_col = assign.group(1)
            if inplace:
                self[new_col] = row_vals
                return None
            out = self.copy()
            out[new_col] = row_vals
            return out
        return Series(row_vals, index=self._index)

    def query(
        self,
        expr: str,
        *,
        parser: str = "主流库",
        engine=None,
        local_dict=None,
        global_dict=None,
        resolvers=None,
        level: int = 0,
        inplace=no_default_false,
    ) -> "DataFrame":
        """用字符串表达式过滤行 (主流库 3.x 签名)。

        :param expr: 表达式字符串
        :param parser: 解析方式 (占位)
        :param engine: 执行引擎 (占位)
        :param local_dict: 额外局部变量 (表达式中可引用)
        :param global_dict: 额外全局变量 (表达式中可引用)
        :param resolvers: 额外解析器 (占位)
        :param level: 多级索引级别 (占位)
        :param inplace: 是否原地修改
        """
        # 主流库 3.1.1: 仅允许单个表达式（分号多语句/赋值不支持）
        if ";" in expr:
            raise SyntaxError("only a single expression is allowed")

        # Python 实现：批量预取列值消除 N×M 次 PyO3 跨边界
        # None 归一为 nan，使比较表达式与 主流库 (NaN 语义) 一致：nan > 1 -> False
        col_cache = self._cache_columns(self._columns)
        extra_local = dict(local_dict) if local_dict else {}
        eval_globals = dict(global_dict) if global_dict else {}
        nan = float("nan")

        # 主流库 3.x: @name 引用调用者 frame 的局部变量（去 @ 换临时变量）
        expr_eval = expr
        temps: Dict[str, Any] = {}
        if "@" in expr:
            import re as _re
            import sys as _sys

            caller = {}
            try:
                caller = _sys._getframe(1).f_locals
            except Exception:
                pass

            def _resolve(m):
                nm = m.group(1)
                if nm in extra_local:
                    val = extra_local[nm]
                elif nm in caller:
                    val = caller[nm]
                elif nm in eval_globals:
                    val = eval_globals[nm]
                else:
                    raise NameError(f"local variable '{nm}' is not defined")
                tname = f"__vf_{nm}"
                temps[tname] = val
                return tname

            expr_eval = _re.sub(r"@(\w+)", _resolve, expr)

        mask = [
            bool(
                eval(
                    expr_eval,
                    eval_globals,
                    {
                        **{
                            c: (nan if col_cache[c][i] is None else col_cache[c][i])
                            for c in self._columns
                        },
                        **extra_local,
                        **temps,
                    },
                )
            )
            for i in range(self._nrows)
        ]

        new_data = {
            c: [col_cache[c][i] for i in range(self._nrows) if mask[i]]
            for c in self._columns
        }
        new_index = [self._index[i] for i in range(self._nrows) if mask[i]]

        if inplace:
            self._reload(new_data)
            self._index = new_index
            self._nrows = len(new_index)
            return self

        return DataFrame(new_data, index=new_index)

    def pipe(self, func, *args, **kwargs):
        """管道方法: df.pipe(func, ...) == func(df, ...)。"""
        return func(self, *args, **kwargs)

    def transform(self, func, axis: int = 0, *args, **kwargs) -> "DataFrame":
        """对每列应用 func 并返回相同形状的 DataFrame。

        :param func: 变换函数（str/callable/list/dict）
        :param axis: 轴方向（仅支持 0）
        :param args: 位置参数
        :param kwargs: 关键字参数
        """
        new_data: Dict[str, list] = {}

        if isinstance(func, dict):
            # dict: 选择性变换指定列
            # 判断是否有 list 值
            has_list = any(isinstance(v, list) for v in func.values())

            if not has_list:
                # 标量 dict → 普通列名 DataFrame
                for c, f in func.items():
                    ser = self[c]
                    if isinstance(f, str):
                        if hasattr(ser, f):
                            result = getattr(ser, f)(*args, **kwargs)
                        else:
                            result = f
                    else:
                        result = f(ser, *args, **kwargs)

                    if isinstance(result, Series):
                        new_data[c] = result.values
                    else:
                        new_data[c] = [result] * self._nrows
            else:
                # list dict → MultiIndex 列 DataFrame
                for c, funcs in func.items():
                    ser = self[c]
                    # 标准化为 list
                    funcs_list = funcs if isinstance(funcs, list) else [funcs]

                    for f in funcs_list:
                        # 确定函数名
                        if isinstance(f, str):
                            fname = f
                        elif callable(f):
                            fname = getattr(f, "__name__", "<lambda>")
                        else:
                            fname = str(f)

                        # 应用函数
                        if isinstance(f, str):
                            if hasattr(ser, f):
                                result = getattr(ser, f)(*args, **kwargs)
                            else:
                                result = f
                        else:
                            result = f(ser, *args, **kwargs)

                        col_key = (c, fname)
                        if isinstance(result, Series):
                            new_data[col_key] = result.values
                        elif isinstance(result, rnp.ndarray):
                            new_data[col_key] = list(result)
                        else:
                            new_data[col_key] = [result] * self._nrows
        elif isinstance(func, list):
            # 多个函数：生成 MultiIndex 列 (原始列名, 函数名)
            # 收集函数名
            func_names = []
            for f in func:
                if isinstance(f, str):
                    func_names.append(f)
                elif callable(f):
                    func_names.append(getattr(f, "__name__", "<lambda>"))
                else:
                    func_names.append(str(f))

            # 按原始列分组，每个列下有多个函数结果
            for c in self._columns:
                for f, fname in zip(func, func_names):
                    ser = self[c]
                    if isinstance(f, str):
                        if hasattr(ser, f):
                            result = getattr(ser, f)(*args, **kwargs)
                        else:
                            result = f
                    else:
                        result = f(ser, *args, **kwargs)

                    col_key = (c, fname)
                    if isinstance(result, Series):
                        new_data[col_key] = result.values
                    elif isinstance(result, rnp.ndarray):
                        new_data[col_key] = list(result)
                    else:
                        new_data[col_key] = [result] * self._nrows
        else:
            # 单个函数
            for c in self._columns:
                ser = self[c]
                if isinstance(func, str):
                    if hasattr(ser, func):
                        result = getattr(ser, func)(*args, **kwargs)
                    else:
                        result = func
                else:
                    result = func(ser, *args, **kwargs)

                if isinstance(result, Series):
                    new_data[c] = result.values
                elif isinstance(result, rnp.ndarray):
                    new_data[c] = list(result)
                else:
                    new_data[c] = [result] * self._nrows

        return DataFrame(new_data, index=self._index)

    def replace(
        self,
        to_replace=None,
        value=no_default,
        *,
        inplace: bool = False,
        regex: bool = False,
    ) -> "DataFrame":
        """替换 DataFrame 中的值。

        :param to_replace: 要替换的值（str/number/list/dict/None）
        :param value: 替换后的值
        :param inplace: 是否原地修改
        :param limit: 最大替换数量
        :param regex: 是否正则表达式
        :param method: 填充方法（已弃用）
        """
        if value is no_default:
            value = None
        # 先将 to_replace 形式归一化，避免每列重复判断类型
        if isinstance(to_replace, dict):
            to_map = to_replace
            new_data: Dict[str, list] = {}
            # 主流库 3.1.1: regex + dict → 键为模式（字符串值部分替换，按 dict 序）
            if regex:
                import re

                compiled = [
                    (re.compile(k) if isinstance(k, str) else k, v)
                    for k, v in to_map.items()
                ]
                for c in self._columns:
                    col_vals = list(self[c].values)
                    out = []
                    for v in col_vals:
                        if isinstance(v, str):
                            for pat, rep in compiled:
                                # 主流库 3.1.1: regex 模式下仅 str 键生效（其余忽略）
                                if isinstance(pat, re.Pattern):
                                    v = pat.sub(rep, v)
                        out.append(v)
                    new_data[c] = out
            else:
                for c in self._columns:
                    col_vals = list(self[c].values)
                    new_data[c] = [to_map.get(v, v) for v in col_vals]
        elif regex and isinstance(to_replace, str):
            import re

            pattern = re.compile(to_replace)
            new_data = {}
            for c in self._columns:
                col_vals = list(self[c].values)
                # 主流库 3.1.1: regex 做部分替换（re.sub），非整值替换
                new_data[c] = [
                    pattern.sub(value, v) if isinstance(v, str) else v
                    for v in col_vals
                ]
        elif isinstance(to_replace, (list, tuple)):
            # 主流库 3.1.1: to_replace 列表形式（value 为列表 → 成对替换；
            # 否则列表内所有值统一替换为同一 value）
            if isinstance(value, (list, tuple)) and len(value) == len(to_replace):
                pair = {old: new for old, new in zip(to_replace, value)}
                new_data = {}
                for c in self._columns:
                    col_vals = list(self[c].values)
                    new_data[c] = [pair.get(v, v) for v in col_vals]
            else:
                new_data = {}
                for c in self._columns:
                    col_vals = list(self[c].values)
                    new_data[c] = [value if v in to_replace else v for v in col_vals]
        else:
            # 标量 to_replace 形式
            new_data = {}
            for c in self._columns:
                col_vals = list(self[c].values)
                new_data[c] = [value if v == to_replace else v for v in col_vals]

        if inplace:
            self._reload(new_data)
            return self
        return DataFrame(new_data)

    def duplicated(self, subset=None, keep: str = "first") -> "Series":
        """标记重复行。"""
        if subset is None:
            subset = self._columns
        elif isinstance(subset, str):
            subset = [subset]
        # 每列只物化一次后用 C 速 zip 取行 key tuple（原实现逐行物化整列 → O(n²k)）
        n = self._nrows
        row_keys = list(zip(*(self._inner.get_column(c).values for c in subset)))
        seen: set = set()
        if keep == "first":
            # 使用 seen.add 副作用技巧替代显式 for 循环
            mark = [k in seen or (seen.add(k), False)[1] for k in row_keys]
        elif keep == "last":
            # 反向遍历检测重复，再反转结果
            rev_mark = [
                k in seen or (seen.add(k), False)[1] for k in reversed(row_keys)
            ]
            mark = list(reversed(rev_mark))
        elif keep is False:
            from collections import Counter

            c = Counter(row_keys)
            dup = {k for k, n in c.items() if n > 1}
            mark = [k in dup for k in row_keys]
        return Series(mark, name=None, index=list(range(n)))

    def drop_duplicates(
        self,
        subset=None,
        *,
        keep: str = "first",
        inplace=no_default_false,
        ignore_index: bool = False,
    ) -> "DataFrame":
        """删除重复行 (主流库 3.x 签名)。

        :param subset: 用于判定重复的列
        :param keep: 'first'/'last'/False
        :param inplace: 是否原地修改
        :param ignore_index: True 时新索引为 RangeIndex (默认保留原索引)
        """
        if subset is None:
            subset = self._columns
        elif isinstance(subset, str):
            subset = [subset]
        # n = self._nrows
        row_keys = list(zip(*(self._inner.get_column(c).values for c in subset)))
        seen: set = set()
        if keep == "first":
            # 使用 seen.add 副作用技巧替代显式 for 循环
            keep_idx = [
                i for i, k in enumerate(row_keys) if k not in seen and not seen.add(k)
            ]
        elif keep == "last":
            # 反向遍历保留最后一次出现
            rev_keep = [
                i
                for i, k in reversed(list(enumerate(row_keys)))
                if k not in seen and not seen.add(k)
            ]
            keep_idx = list(reversed(rev_keep))
        else:
            # keep=False: 丢弃所有重复行（仅保留唯一值）
            from collections import Counter

            counts = Counter(row_keys)
            keep_idx = [i for i, k in enumerate(row_keys) if counts[k] == 1]
        # 每列只物化一次后按位置收集（原实现 .values 在 comprehension 内 → O(n²k)）
        col_cache = {c: self._inner.get_column(c).values for c in self._columns}
        new_data: Dict[str, list] = {
            c: [col_cache[c][i] for i in keep_idx] for c in self._columns
        }
        new_index = None
        if not ignore_index and self._index is not None:
            new_index = [self._index[i] for i in keep_idx]
        return DataFrame(new_data, index=new_index)

    def nunique(self, axis: int = 0, dropna: bool = True) -> "Series":
        """每列/每行不同值数量 (主流库 3.x 签名)。

        :param axis: 0=按列, 1=按行
        :param dropna: 是否排除 None/NaN (主流库 3.1.1: False 时缺失计为一个不同值)
        """

        def _missing(v) -> bool:
            if v is None:
                return True
            return isinstance(v, float) and v != v

        def _key(v):
            # None/NaN 统一哨兵 (主流库 isna 语义: 缺失值计为一个)
            return ("__missing__",) if _missing(v) else v

        if axis in (1, "columns"):
            cache = self._cache_columns(self._columns)
            out = {}
            for i in range(self._nrows):
                if dropna:
                    row_vals = {
                        cache[c][i]
                        for c in self._columns
                        if not _missing(cache[c][i])
                    }
                else:
                    row_vals = {_key(cache[c][i]) for c in self._columns}
                key = self._index[i] if self._index is not None else i
                out[key] = len(row_vals)
            return Series(out)
        if dropna:
            # 调用 Rust 列并行 nunique（消除 Python 逐列循环）
            all_vals = list(self._inner.par_nunique_all())
            out = dict(zip(self._columns, all_vals))
        else:
            # 主流库 3.1.1: dropna=False → 缺失计为一个不同值
            out = {
                c: len({_key(v) for v in self._inner.get_column(c).values})
                for c in self._columns
            }
        return Series(out, name=None, index=list(self._columns))

    @property
    def _array(self):
        """返回底层 rsarray ndarray 的核心数组，使 rsarray ufunc 能直接处理 DataFrame。"""
        return self.to_numpy()._array

    def to_numpy(self, dtype=None, copy: bool = False, na_value=no_default):
        """转换为 rsarray 二维数组 (主流库 3.x 签名)。

        :param dtype: 目标 dtype
        :param copy: 是否拷贝 (占位，本实现恒返回新数组)
        :param na_value: 替换 None 的值
        """
        if na_value is no_default:
            na_value = None
        cols = list(self._columns)
        # 批量预取列值消除 N×M 次 PyO3 跨边界
        col_cache = self._cache_columns(cols)
        # 混合类型列: Rust 层存 str, 从缓存还原原始值 (主流库 object dtype 语义)
        obj_vals = getattr(self, "_col_object_values", {})
        has_object = any(c in obj_vals for c in cols)
        # 8.85: 全 int64/float64/bool 列（非全 bool）且无 None 无 object →
        # Rust 行主序打包 + num_core.from_buffer_typed 2D 直构（原嵌套列表
        # + rnp.array ≈919ms/1M×4；≈35ms）。提升语义对齐主流库：含 float64
        # 列 → float64，否则 int64（bool → 0/1）。str/dt 列（object 存储）/
        # 含 None / dtype 参数 / na_value / 全 bool / 0 行 → 下方原路径。
        if (
            dtype is None
            and na_value is None
            and not has_object
            and self._nrows > 0
        ):
            dts = [self._inner.get_column(c).dtype for c in cols]
            if (
                all(d in ("int64", "float64", "bool") for d in dts)
                and not all(d == "bool" for d in dts)
            ):
                try:
                    if all(
                        self._inner.get_column(c).count() == self._nrows
                        for c in cols
                    ) and all(
                        # Rust 内部列序须与 Python 列序一致（D.insert(loc) 只
                        # 重排 Python 侧列名、Rust 数据为追加序——失同步时
                        # 回退按名路径）
                        self._inner.column_index(c) == i
                        for i, c in enumerate(cols)
                    ):
                        buf = self._inner.to_flat_buffer_rowmajor()
                        import rsarray.num_core as _rs_nc

                        out_dtype = "float64" if "float64" in dts else "int64"
                        raw = _rs_nc.from_buffer_typed(
                            buf,
                            "<f8" if out_dtype == "float64" else "<i8",
                            (self._nrows, len(cols)),
                        )
                        return rnp.ndarray._wrap(raw, _dtype=out_dtype)
                except ValueError:
                    pass
        # 8.82 注: 曾试逐列 rnp.array + column_stack 快路径，实测 932ms ≈ 嵌套
        # 路径 934ms（column_stack 自身多一次 412ms 整拷，rsarray 无更优 2D
        # 构造 API）→ 保留嵌套路径；真正改善需 Rust to_numpy 内核（见
        # OPTIMIZATION_LIST 8.82/8.83）
        if has_object:
            data = [
                [
                    obj_vals[c][i] if c in obj_vals else col_cache[c][i]
                    for c in cols
                ]
                for i in range(self._nrows)
            ]
        else:
            data = [[col_cache[c][i] for c in cols] for i in range(self._nrows)]
        if na_value is not None:
            data = [[na_value if v is None else v for v in row] for row in data]
        if dtype is not None:
            return rnp.array(data, dtype=dtype)
        # 8.82: 纯数值存储 (int64/float64/bool) 的值必为数值或 None，免
        # O(n×k) isinstance 重扫（1M×4 ≈0.5s；131 探针 + 电池等价性验证）
        if has_object or any(
            self._inner.get_column(c).dtype not in ("int64", "float64", "bool")
            for c in cols
        ) or not all(
            v is None or isinstance(v, (int, float, bool))
            for row in data
            for v in row
        ):
            # 主流库 语义: 混合类型 → object dtype 2D 数组
            # (rsarray 对混合嵌套列表推断定长 str 并扁平化, 必须显式 object)
            import warnings

            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                return rnp.array(data, dtype="object")
        return rnp.array(data)

    @classmethod
    def from_numpy(cls, arr, columns=None, index=None, dtype=None) -> "DataFrame":
        """从 rsarray 二维数组构造 DataFrame。

        Parameters
        ----------
        arr : rsarray.ndarray
            二维输入数组。
        columns : list[str], optional
            列名。
        index : list, optional
            行索引。
        dtype : str, optional
            目标类型。

        Returns
        -------
        DataFrame
        """
        if not isinstance(arr, rnp.ndarray):
            raise TypeError(f"expected rsarray.ndarray, got {type(arr).__name__}")
        if arr.ndim == 1:
            arr = arr.reshape(-1, 1)
        data = arr.tolist()
        if columns is None:
            columns = [str(i) for i in range(arr.shape[1])]
        return cls(data, columns=columns, index=index, dtype=dtype)

    def to_arrow(self):
        """转换为 PyArrow Table。

        基于 Rust 层 Arrow IPC 流格式序列化（`to_arrow_ipc_bytes`），
        再由 pyarrow.ipc 反序列化为 Table，避免 Python 层逐元素 list 中转和
        重复类型推断。列类型由 Rust 层 ColumnData 精确映射（Int→int64、
        Float→float64、Bool→bool、String→utf8、Categorical→utf8 展开）。

        Returns
        -------
        pyarrow.Table
        """
        try:
            import pyarrow as pa
        except ImportError:
            raise ImportError("pyarrow is required for to_arrow()")
        from io import BytesIO

        from .veloxframe import to_arrow_ipc_bytes as _to_ipc_bytes

        cols = list(self._columns)
        series_list = [self._inner.get_column(c) for c in cols]
        ipc_bytes = _to_ipc_bytes(cols, series_list)
        # IPC 流格式（StreamWriter）对应 pyarrow.ipc.open_stream
        reader = pa.ipc.open_stream(BytesIO(ipc_bytes))
        return reader.read_all()

    @classmethod
    def from_arrow(cls, data) -> "DataFrame":
        """从 PyArrow Table 构造 DataFrame。

        基于 Rust 层 Arrow IPC 流格式反序列化（`from_arrow_ipc_bytes`）：
        先用 pyarrow.ipc 将 Table 序列化为 bytes，再由 Rust 层零 Python list
        中转地解析为 Series 列。相比旧的 `to_pylist()` 路径性能大幅提升。

        Parameters
        ----------
        data : pyarrow.Table
            PyArrow 表。

        Returns
        -------
        DataFrame
        """
        try:
            import pyarrow as pa
        except ImportError:
            raise ImportError("pyarrow is required for from_arrow()")
        from io import BytesIO

        from .veloxframe import from_arrow_ipc_bytes as _from_ipc_bytes

        if not isinstance(data, pa.Table):
            raise TypeError("expected pyarrow.Table")
        # 将 Table 序列化为 IPC 流格式 bytes，交给 Rust 层反序列化
        sink = BytesIO()
        writer = pa.ipc.new_stream(sink, data.schema)
        writer.write_table(data)
        writer.close()
        ipc_bytes = sink.getvalue()

        cols, series_list = _from_ipc_bytes(ipc_bytes)
        inner = _PyDataFrame(cols, series_list)
        return cls._from_inner(inner)

    @staticmethod
    def read_json(
        path: str,
        orient: Optional[str] = None,
        lines: bool = False,
        encoding: str = "utf-8",
    ) -> "DataFrame":
        """从 JSON 文件读取 DataFrame (v1.2.0)。

        :param path: JSON 文件路径
        :param orient: JSON 格式方向 (默认 None，按 'columns' 处理——主流库
            默认 None 为自动检测，本实现未实现自动检测，None 取 to_json 的
            默认写出格式 'columns' 保证写读往返)
        :param lines: 是否按行读取 JSON
        :param encoding: 文件编码
        """
        from .io import read_json as _read_json

        return _read_json(path, orient=orient, lines=lines, encoding=encoding)

    @staticmethod
    def read_excel(
        path: str,
        sheet_name=0,
        header: int = 0,
        **kwargs,
    ) -> "DataFrame":
        """从 Excel 文件读取 DataFrame (v1.2.0)。

        :param path: Excel 文件路径
        :param sheet_name: 工作表名称或索引
        :param header: 用作列名的行号
        """
        from .io import read_excel as _read_excel

        return _read_excel(path, sheet_name=sheet_name, header=header, **kwargs)

    @staticmethod
    def read_parquet(path: str, **kwargs) -> "DataFrame":
        """从 Parquet 文件读取 DataFrame (v1.2.0)。

        :param path: Parquet 文件路径
        """
        from .io import read_parquet as _read_parquet

        return _read_parquet(path, **kwargs)

    @staticmethod
    def read_feather(path: str, **kwargs) -> "DataFrame":
        """从 Feather 文件读取 DataFrame (v1.5.0)。

        :param path: Feather 文件路径
        """
        from .io import read_feather as _read_feather

        return _read_feather(path, **kwargs)

    @staticmethod
    def read_pickle(path: str, **kwargs) -> "DataFrame":
        """从 Pickle 文件读取 DataFrame (v1.2.0)。

        :param path: Pickle 文件路径
        """
        from .io import read_pickle as _read_pickle

        return _read_pickle(path, **kwargs)

    @staticmethod
    def read_sql(query: str, conn, **kwargs) -> "DataFrame":
        """从 SQL 数据库读取 DataFrame (v1.2.0)。

        :param query: SQL 查询语句
        :param conn: 数据库连接
        """
        from .io import read_sql as _read_sql

        return _read_sql(query, conn, **kwargs)

    @classmethod
    def _from_inner(
        cls,
        inner,
        index: Optional[list] = None,
        src: "DataFrame" = None,
        positions: Optional[list] = None,
    ) -> "DataFrame":
        """从 Rust DataFrame 直接构造 Python DataFrame（零穿越包装）。

        - 无参（既有 5 处调用）：默认 index + 空记账。
        - src 给定（163 行过滤快路径）：继承 src 的 dtype/记账/索引元数据，
          混合列原始值按 positions 过滤；dt/td 列过滤后保留原 dtype。
        """
        cols = list(inner.columns)
        df = cls.__new__(cls)
        df._inner = inner
        df._columns = cols
        df._raw_columns: List[Any] = (
            list(src._raw_columns) if src is not None else list(cols)
        )
        df._nrows = inner.nrows
        df._index = list(range(df._nrows)) if index is None else index
        df._index_explicit = index is not None
        df._cached_index_ref = None
        if src is not None:
            df._col_dtypes = dict(src._col_dtypes)
            df._col_categories = {k: list(v) for k, v in src._col_categories.items()}
            obj_vals = src._col_object_values
            if positions is not None and obj_vals:
                df._col_object_values = {
                    c: [vals[i] for i in positions] for c, vals in obj_vals.items()
                }
            else:
                df._col_object_values = {}
            df._index_names = src._index_names
            df._index_freq = src._index_freq
            df._index_name_val = src._index_name_val
            df._columns_name = src._columns_name
        else:
            df._col_dtypes = {}
            df._col_categories: Dict[str, list] = {}
            df._col_object_values: Dict[str, list] = {}
            df._index_names: Optional[list] = None
            df._index_freq = None
            df._index_name_val = None
            df._columns_name = None
        return df

    @classmethod
    def _from_rust_series(
        cls,
        columns: List[str],
        series_list,
        object_values: Optional[Dict[str, list]] = None,
        col_dtypes: Optional[Dict[str, str]] = None,
    ) -> "DataFrame":
        """从 Rust 层 typed CSV 读取结果直接构造 DataFrame。

        绕过 Python 层类型推断，避免对大规模列再做逐值二次遍历。
        仅混合类型（object）列通过 ``object_values`` 还原原始 Python 对象。

        :param columns: 列名列表（str）
        :param series_list: Rust ``_Series`` 列表（与 columns 对齐）
        :param object_values: {列名: 混合类型 Python 对象列表}
        :param col_dtypes: 列 dtype 覆盖字典
        """
        df = cls.__new__(cls)
        df._inner = _PyDataFrame(columns, series_list)
        df._columns = list(columns)
        df._raw_columns: List[Any] = list(columns)
        df._nrows = series_list[0].size if series_list else 0
        df._index = list(range(df._nrows))
        df._index_explicit = False  # 默认索引，未显式指定
        df._col_dtypes = dict(col_dtypes or {})
        df._col_object_values: Dict[str, list] = dict(object_values or {})
        df._col_categories: Dict[str, list] = {}
        df._cached_index_ref: Optional[object] = None
        df._index_name_val: Optional[str] = None
        df._index_names: Optional[list] = None
        df._columns_name: Optional[str] = None
        df._index_freq: Optional[Any] = None
        return df

    # ---------- 索引操作 (v1.0.0) ----------

    def drop(
        self,
        labels=None,
        *,
        axis: int = 0,
        index=None,
        columns=None,
        level=None,
        inplace=no_default_false,
        errors: str = "raise",
    ) -> "DataFrame":
        """删除行或列。

        :param labels: 要删除的标签 (str/int 或 list)
        :param axis: 0=行, 1=列
        :param index: 要删除的行标签（替代 labels + axis=0）
        :param columns: 要删除的列名（替代 labels + axis=1）
        :param level: 多级索引层级（暂不支持）
        :param inplace: 是否原地修改
        :param errors: 'raise' (找不到时抛错) 或 'ignore' (静默忽略)
        """
        # 处理 index / columns 参数优先级
        if index is not None:
            labels = index
            axis = 0
        elif columns is not None:
            labels = columns
            axis = 1

        if labels is None:
            raise ValueError("labels, index, or columns must be specified")

        if not isinstance(labels, (list, tuple)):
            labels = [labels]

        if axis == 0:
            # 删除行 - 使用列表推导式替代显式 for 循环
            label_set = set(labels)
            keep_idx = [
                i
                for i in range(self._nrows)
                if (self._index[i] if self._index else i) not in label_set
            ]

            if errors == "raise":
                missing = [
                    l_ for l_ in labels if l_ not in (self._index or range(len(self)))
                ]
                if missing:
                    raise KeyError(f"labels {missing} not found in axis")

            col_cache = {c: self._inner.get_column(c).values for c in self._columns}
            new_data = {c: [col_cache[c][i] for i in keep_idx] for c in self._columns}
            new_index = [self._index[i] for i in keep_idx] if self._index else None
            result = DataFrame(new_data, index=new_index)
        else:
            # 删除列
            if errors == "raise":
                missing = [l_ for l_ in labels if l_ not in self._columns]
                if missing:
                    raise KeyError(f"labels {missing} not found in axis")
            new_cols = [c for c in self._columns if c not in labels]
            new_data = {c: self._inner.get_column(c).values for c in new_cols}
            result = DataFrame(new_data, index=self._index)

        if inplace:
            self._reload(new_data)
            if axis == 0:
                self._index = new_index if self._index else list(range(self._nrows))
            else:
                self._columns = new_cols
            return self
        return result

    def rename(
        self,
        mapper=None,
        *,
        index=None,
        columns=None,
        axis=None,
        copy=no_default_true,
        inplace=no_default_false,
        level=None,
        errors: str = "ignore",
    ) -> "DataFrame":
        """重命名行或列。

        :param mapper: dict {old_name: new_name} 或 callable
        :param index: 行索引重命名映射（dict 或 callable）
        :param columns: 列名重命名映射（dict 或 callable）
        :param axis: 指定 mapper 应用的轴（0=行, 1=列）
        :param copy: 是否复制数据
        :param inplace: 是否原地修改
        :param level: 多级索引层级（暂不支持）
        :param errors: 'raise' 或 'ignore'
        """
        # 处理 axis 与 mapper 的兼容性
        if axis is not None:
            if axis == 1 or axis == "columns":
                columns = mapper
            else:
                index = mapper
        elif columns is not None:
            pass
        elif index is not None:
            pass
        elif mapper is not None:
            # 默认行为：若 mapper 为 dict 且无 axis，尝试推断
            index = mapper

        new_data = {c: self._inner.get_column(c).values for c in self._columns}
        new_index = list(self._index) if self._index else None
        new_cols = list(self._columns)

        # 重命名列
        if columns is not None:
            if isinstance(columns, dict):
                new_cols = [columns.get(c, c) for c in self._columns]
            elif callable(columns):
                new_cols = [columns(c) for c in self._columns]
            else:
                raise TypeError("columns must be dict or callable")
            # 处理重复列名（简单去重）
            seen = set()
            for i, c in enumerate(new_cols):
                if c in seen:
                    new_cols[i] = f"{c}.{i}"
                seen.add(c)
            new_data = {new_cols[i]: new_data[c] for i, c in enumerate(self._columns)}

        # 重命名索引
        if index is not None:
            if self._index is not None:
                if isinstance(index, dict):
                    new_index = [index.get(label, label) for label in self._index]
                elif callable(index):
                    new_index = [index(label) for label in self._index]
                else:
                    raise TypeError("index must be dict or callable")
            else:
                new_index = list(range(self._nrows))

        result = DataFrame(new_data, index=new_index)

        if inplace:
            self._reload(new_data)
            self._index = new_index
            self._columns = new_cols
            return self
        return result

    def set_index(
        self,
        keys,
        *,
        drop: bool = True,
        append: bool = False,
        inplace=no_default_false,
        verify_integrity=no_default_false,
    ) -> "DataFrame":
        """设置索引列 (主流库 3.x 签名)。

        :param keys: 用作索引的列名 (str 或 list)
        :param drop: 是否从数据中删除索引列
        :param append: 是否追加到现有索引 (多级索引, 部分支持)
        :param inplace: 是否原地修改
        :param verify_integrity: 是否检查索引唯一性
        """
        if isinstance(keys, str):
            keys = [keys]
        else:
            keys = list(keys)
        for k in keys:
            if k not in self._columns:
                raise KeyError(f"column not found: {k}")
        if append and self._index is not None:
            raise NotImplementedError(
                "set_index(append=True) with an existing non-default index "
                "is not supported"
            )
        new_index = []
        for i in range(self._nrows):
            if len(keys) == 1:
                new_index.append(self._inner.get_column(keys[0]).values[i])
            else:
                new_index.append(
                    tuple(self._inner.get_column(k).values[i] for k in keys)
                )
        if verify_integrity and len(keys) == 1:
            seen = set()
            for v in new_index:
                if v in seen:
                    raise ValueError(
                        f"cannot set as index because of duplicates: {v!r}"
                    )
                seen.add(v)
        if drop:
            new_data = {
                c: self._inner.get_column(c).values
                for c in self._columns
                if c not in keys
            }
        else:
            new_data = {
                c: self._inner.get_column(c).values for c in self._columns
            }
        if inplace:
            if drop:
                self._columns = [c for c in self._columns if c not in keys]
                self._raw_columns = [c for c in self._raw_columns if c not in keys]
                self._reload(new_data)
            self._index = new_index
            self._index_names = list(keys)
            return None
        df = DataFrame(new_data)
        df._index = new_index
        # 设置索引级别名称（单层为 [name]，多层为 keys 列表）
        df._index_names = list(keys)
        return df

    def reset_index(
        self,
        level=None,
        *,
        drop: bool = False,
        inplace=no_default_false,
        col_level: int = 0,
        col_fill: str = "",
        allow_duplicates: bool = False,
        names=None,
    ) -> "DataFrame":
        """重置索引为默认 RangeIndex (主流库 3.x 签名)。

        :param level: 要重置的索引级别（暂不支持多级索引级别筛选）
        :param drop: 是否丢弃索引列而不是插入到 DataFrame 中
        :param inplace: 是否原地修改
        :param col_level: 列多级索引级别（暂不支持）
        :param col_fill: 列多级索引填充值（暂不支持）
        :param allow_duplicates: 索引名已存在时是否静默跳过（False 时抛 ValueError）
        :param names: 索引级别重命名（占位）
        """
        # 8.82: 数据列走 get_column 深拷贝 + _from_inner 零穿越（原整列物化 +
        # 构造器重解析）；索引列是 Python 对象列表，经 Series 构造器解析
        extra_cols = []  # (列名, 值列表)，按插入顺序前置
        if not drop and self._index is not None:
            index_name = "index"
            if hasattr(self._index, "name") and self._index.name is not None:
                index_name = self._index.name
            elif isinstance(self._index, list) and len(self._index) > 0:
                pass

            # 处理多级索引（tuple 索引）
            if self._index and isinstance(self._index[0], tuple):
                nlevels = len(self._index[0])
                if level is not None:
                    levels_to_reset = [level] if isinstance(level, int) else list(level)
                else:
                    levels_to_reset = list(range(nlevels))

                for lvl in sorted(levels_to_reset, reverse=True):
                    lvl_name = f"level_{lvl}"
                    if lvl_name in self._columns:
                        if not allow_duplicates:
                            raise ValueError(
                                f"Index {lvl_name!r} already present, "
                                "use allow_duplicates=True to add it anyway"
                            )
                    else:
                        extra_cols.insert(0, (lvl_name, [idx[lvl] for idx in self._index]))
            else:
                if index_name in self._columns:
                    if not allow_duplicates:
                        raise ValueError(
                            f"Index {index_name!r} already present, "
                            "use allow_duplicates=True to add it anyway"
                        )
                else:
                    extra_cols.append((index_name, list(self._index)))

        # 按最终列序组装（索引列在前，与 主流库 一致）
        new_columns = [name for name, _ in extra_cols] + list(self._columns)
        col_series = [
            Series(vals, name=name)._inner for name, vals in extra_cols
        ] + [self._inner.get_column(c) for c in self._columns]
        result = DataFrame._from_inner(_PyDataFrame(new_columns, col_series), index=None)

        if inplace:
            self.__dict__.update(result.__dict__)
            return self
        return result

    # ---------- CSV I/O ----------

    @classmethod
    def read_csv(
        cls,
        path: str,
        has_header: bool = True,
    ) -> "DataFrame":
        """从 CSV 文件读取 DataFrame。"""
        cols, series_list = read_csv_path(path, has_header)
        return cls._from_inner(_PyDataFrame(cols, series_list))

    @classmethod
    def read_csv_from_string(
        cls,
        content: str,
        has_header: bool = True,
    ) -> "DataFrame":
        """从 CSV 字符串构造 DataFrame。"""
        cols, series_list = read_csv_string(content, has_header)
        return cls._from_inner(_PyDataFrame(cols, series_list))

    def to_csv(
        self,
        path_or_buf=None,
        *,
        sep: str = ",",
        na_rep: str = "",
        float_format=None,
        columns=None,
        header: Union[bool, List[str]] = True,
        index: bool = True,
        index_label=None,
        mode: str = "w",
        encoding: Optional[str] = None,
        compression: str = "infer",
        quoting=None,
        quotechar: str = '"',
        lineterminator=None,
        chunksize=None,
        date_format=None,
        doublequote: bool = True,
        escapechar=None,
        decimal: str = ".",
        errors: str = "strict",
        storage_options=None,
    ) -> Optional[str]:
        """写入 CSV。

        :param path_or_buf: 文件路径或缓冲区；为 None 时返回字符串
        :param sep: 分隔符
        :param na_rep: 缺失值表示字符串
        :param float_format: 浮点数格式化字符串
        :param columns: 要写入的列名列表
        :param header: 是否写入表头，或自定义列名列表
        :param index: 是否写入索引列
        :param index_label: 索引列的列名
        :param mode: 文件打开模式 ('w'/'a')
        :param encoding: 文件编码
        :param compression: 压缩格式 ('infer'/'gzip'/'bz2'/'zip'/'xz'/None)
        :param quoting: 引用方式
        :param quotechar: 引用字符
        :param lineterminator: 行终止符
        :param chunksize: 每次写入的行数
        :param date_format: 日期格式字符串
        :param doublequote: 是否双引号转义
        :param escapechar: 转义字符
        :param decimal: 小数点字符
        :param errors: 编码错误处理方式
        :return: 如果 path_or_buf 为 None，返回 CSV 字符串
        """
        # 兼容 path 参数
        path = path_or_buf

        # 选择列
        if columns is None:
            selected_columns = list(self._columns)
        else:
            selected_columns = list(columns)

        # 构建数据
        series_list = [self._inner.get_column(c) for c in selected_columns]

        # 处理索引列
        if index and self._index:
            from .veloxframe import _Series as _PySeries

            idx_series = _PySeries(self._index, index_label if index_label else "")
            columns_to_write = [index_label if index_label else ""] + selected_columns
            series_to_write = [idx_series] + series_list
        else:
            columns_to_write = selected_columns
            series_to_write = series_list

        # ------------------------------------------------------------------
        # Rust 快速路径：默认选项下直接用 Rust 序列化，避免 Python 逐行拼接
        # ------------------------------------------------------------------
        _rust_ok = (
            sep == ","
            and na_rep == ""
            and float_format is None
            and date_format is None
            and decimal == "."
            and quotechar == '"'
            and isinstance(header, bool)
            and (lineterminator is None or lineterminator == "\n")
            and mode == "w"
            and (encoding is None or encoding.lower() in ("utf-8", "utf8"))
            and chunksize is None
            and compression in (None, "infer")
            and (index_label is None or isinstance(index_label, str))
        )
        # 推断压缩格式（infer 且带压缩扩展名时回退到 Python 路径）
        if _rust_ok and compression == "infer":
            _lp = path.lower() if isinstance(path, str) else ""
            if _lp.endswith((".gz", ".bz2", ".zip", ".xz", ".zst")):
                _rust_ok = False
        # 浮点列回退：Rust get_str_at 的 f64 格式化与 Python str() 不一致，
        # 为避免 dtype 回读偏差，仅当所有列均非浮点时走 Rust
        if _rust_ok:
            for _s in series_to_write:
                if _s.dtype in ("float64", "float32"):
                    _rust_ok = False
                    break
        # 主流库 3.1.1: QUOTE_ALL(1)/QUOTE_NONNUMERIC(3) 走 Python csv 层
        if quoting in (1, 3):
            import csv as _csv
            import io as _io
            import os

            def _field(val):
                if val is None:
                    return na_rep
                if float_format is not None and isinstance(val, float):
                    return float_format % val
                if date_format is not None:
                    return _csv_date_format(val, date_format)
                if decimal != "." and isinstance(val, float):
                    return str(val).replace(".", decimal)
                return str(val)

            _buf = _io.StringIO()
            _w = _csv.writer(
                _buf,
                delimiter=sep,
                quoting=_csv.QUOTE_ALL
                if quoting == 1
                else _csv.QUOTE_NONNUMERIC,
                quotechar=quotechar,
                lineterminator="\n",
            )
            if header:
                if isinstance(header, list):
                    _w.writerow([str(h) for h in header])
                else:
                    _w.writerow([str(c) for c in columns_to_write])
            _cols_q = [ser.values for ser in series_to_write]
            for i in range(self._nrows):
                _w.writerow([_field(cv[i]) for cv in _cols_q])
            content = _buf.getvalue()
            if path is None:
                return content
            if isinstance(path, (str, os.PathLike)):
                with open(path, "w", encoding=encoding or "utf-8") as f:
                    f.write(content)
            else:
                path.write(content)
            return None
        if _rust_ok:
            import os
            from .veloxframe import write_csv_path as _wc_path
            from .veloxframe import write_csv_string as _wc_str

            _include_header = bool(header)
            _cols = [str(c) for c in columns_to_write]
            if path is None:
                return _wc_str(_cols, series_to_write, _include_header, sep)
            if isinstance(path, (str, os.PathLike)):
                _wc_path(str(path), _cols, series_to_write, _include_header, sep)
                return None
            # 文件对象：序列化为字符串后一次写入
            _content = _wc_str(_cols, series_to_write, _include_header, sep)
            path.write(_content)
            return None

        # 生成 CSV 内容（带参数处理）
        content_lines = []

        # 表头
        if header:
            if isinstance(header, list):
                # 使用自定义列名
                content_lines.append(sep.join([str(h) for h in header]))
            else:
                content_lines.append(sep.join([str(c) for c in columns_to_write]))

        # 数据行 - 使用辅助函数 + 列表推导式替代嵌套 for 循环
        def _format_value(val):
            """格式化单个值为 CSV 字段。"""
            if val is None:
                return na_rep
            if float_format is not None and isinstance(val, float):
                return float_format % val
            if date_format is not None:
                return _csv_date_format(val, date_format)
            if decimal != "." and isinstance(val, float):
                return str(val).replace(".", decimal)
            return str(val)

        # 预取所有列的值列表，避免循环内重复访问
        cols_values = [ser.values for ser in series_to_write]
        n_rows = self._nrows
        content_lines.extend(
            sep.join(_format_value(col_vals[i]) for col_vals in cols_values)
            for i in range(n_rows)
        )

        if lineterminator is not None:
            content = lineterminator.join(content_lines)
            # 与 veloxframe 行为一致：每行（含最后一行）以行终止符结尾
            if content and not content.endswith(lineterminator):
                content += lineterminator
        else:
            content = "\n".join(content_lines)
            # 与 veloxframe 行为一致：每行（含最后一行）以换行符结尾
            if content and not content.endswith("\n"):
                content += "\n"

        if path is None:
            return content

        # 处理压缩
        import os

        if compression == "infer":
            if isinstance(path, str) and path.endswith(".gz"):
                compression = "gzip"
            elif isinstance(path, str) and path.endswith(".bz2"):
                compression = "bz2"
            else:
                compression = None

        # 写入文件（支持追加模式）
        actual_header = header
        # 支持 str 和 PathLike (包括 pathlib.Path)
        if isinstance(path, (str, os.PathLike)):
            if mode == "a" and os.path.exists(path) and os.path.getsize(path) > 0:
                # 追加模式：去掉表头
                lines = content.split("\n")
                if actual_header and len(lines) > 1:
                    content = "\n".join(lines[1:])
                if not content.endswith("\n"):
                    content += "\n"
                # 确保文件末尾有换行符，避免追加内容与已有最后一行合并
                try:
                    with open(path, "rb") as _f:
                        _f.seek(-1, 2)
                        _last_byte = _f.read(1)
                        if _last_byte and _last_byte not in (b"\n", b"\r"):
                            content = "\n" + content
                except OSError:
                    pass

            if compression == "gzip":
                import gzip

                with gzip.open(path, mode + "t", encoding=encoding, errors=errors) as f:
                    f.write(content)
            elif compression == "bz2":
                import bz2

                with bz2.open(path, mode + "t", encoding=encoding, errors=errors) as f:
                    f.write(content)
            else:
                from .veloxframe import write_string_to_file as _write_string_to_file

                # 确保 path 是字符串（Rust 绑定期望 str）
                path_str = str(path) if isinstance(path, os.PathLike) else path
                _write_string_to_file(path_str, content)
        else:
            # path_or_buf 是文件对象
            path.write(content)

        return None

    def to_dict(self, orient: str = "dict", *, into=dict, index: bool = True) -> dict:
        """转换为字典 (主流库 3.x 签名)。

        :param orient: 方向格式 ('dict'/'list'/'records'/'index'/'columns'/'split'/'tight')
        :param into: 用于构建结果的映射类型 (默认 dict)
        :param index: 是否包含索引 (仅 'split'/'tight' 有效, index=False 时省略)
        """
        if not index and orient not in ("split", "tight"):
            raise ValueError(
                "'index=False' is only valid when 'orient' is 'split' or 'tight'"
            )
        # 预取所有列的值和索引，避免循环内重复访问
        cols_values = {c: self._inner.get_column(c).values for c in self._columns}
        # 索引已是 list 时免拷贝（list() 复制 1M 元素 ~1.6ms）
        idx_list = (
            self._index
            if isinstance(self._index, list)
            else (
                list(self._index)
                if self._index is not None
                else shared_default_index(self._nrows)
            )
        )

        if orient == "dict":
            # 使用嵌套字典推导式替代显式 for 循环；内层 zip 为 C 级迭代
            return into(
                (c, into(zip(idx_list, col_vals)))
                for c, col_vals in cols_values.items()
            )
        elif orient == "list":
            # 使用字典推导式替代显式 for 循环；col_vals 已是 list，免拷贝
            return into((c, col_vals) for c, col_vals in cols_values.items())
        elif orient == "records":
            # 使用列表推导式替代显式 for 循环
            return [
                into((c, cols_values[c][i]) for c in self._columns)
                for i in range(self._nrows)
            ]
        elif orient == "index":
            # 使用字典推导式替代显式 for 循环
            return into(
                (
                    idx_list[i],
                    into((c, cols_values[c][i]) for c in self._columns),
                )
                for i in range(self._nrows)
            )
        elif orient == "columns":
            # 与 'dict' 方向相同（按列存储，键为索引）
            return into(
                (
                    c,
                    into((idx_list[i], col_vals[i]) for i in range(self._nrows)),
                )
                for c, col_vals in cols_values.items()
            )
        elif orient == "split":
            if index:
                return into(
                    index=idx_list,
                    columns=list(self._columns),
                    data=[
                        [cols_values[c][i] for c in self._columns]
                        for i in range(self._nrows)
                    ],
                )
            return into(
                columns=list(self._columns),
                data=[
                    [cols_values[c][i] for c in self._columns]
                    for i in range(self._nrows)
                ],
            )
        elif orient == "tight":
            if index:
                return into(
                    index=idx_list,
                    columns=list(self._columns),
                    data=[
                        [cols_values[c][i] for c in self._columns]
                        for i in range(self._nrows)
                    ],
                    data_headers=list(self._columns),
                    index_names=[None],
                )
            return into(
                columns=list(self._columns),
                data=[
                    [cols_values[c][i] for c in self._columns]
                    for i in range(self._nrows)
                ],
                data_headers=list(self._columns),
                index_names=[None],
            )
        else:
            raise ValueError(f"Unsupported orient: {orient}")

    @classmethod
    def from_dict(cls, data, orient="columns", dtype=None, columns=None):
        """从字典创建 DataFrame。

        Parameters
        ----------
        data : dict
            orient="columns" 时：{列名: list}
            orient="index" 时：{行标签: list}
        orient : str, default "columns"
            方向 ('columns' 或 'index')
        dtype : dtype, optional
            数据类型
        columns : list, optional
            列名列表
        """
        if orient == "columns":
            return cls(data, columns=columns, dtype=dtype)
        elif orient == "index":
            labels = list(data.keys())
            values_list = list(data.values())
            ncols = max(len(v) for v in values_list) if values_list else 0
            default_cols = columns is None
            if columns is None:
                columns = [str(i) for i in range(ncols)]
            else:
                columns = list(columns)
            # 构建 list[dict] 格式（每行一个 dict）
            row_dicts = []
            for row_idx, row_label in enumerate(labels):
                row_dict = {}
                for col_idx, col_name in enumerate(columns):
                    if col_idx < len(values_list[row_idx]):
                        row_dict[col_name] = values_list[row_idx][col_idx]
                    else:
                        row_dict[col_name] = None
                row_dicts.append(row_dict)
            result = cls(row_dicts, index=labels)
            # 主流库 3.1.1: 未显式指定 columns 时默认列名为 int (0..n-1)
            if default_cols:
                result._col_labels_raw = list(range(ncols))
            return result
        else:
            raise ValueError(f"Unsupported orient: {orient}")

    @classmethod
    def from_records(
        cls,
        data,
        index=None,
        exclude=None,
        columns=None,
        coerce_float: bool = False,
        nrows=None,
    ):
        """从记录列表创建 DataFrame (主流库 3.x 签名)。

        Parameters
        ----------
        data : list[dict] | list[tuple] | list[list]
            记录列表
        index : str | list, optional
            用作索引的列名，或索引列表
        exclude : str | list, optional
            排除的列名 (仅对 dict 记录生效)
        columns : list, optional
            列名
        coerce_float : bool, optional
            是否将数值字符串转为 float (占位)
        nrows : int, optional
            最多读取行数
        """
        if exclude is not None and data and isinstance(data[0], dict):
            excl = (
                exclude if isinstance(exclude, (list, tuple, set)) else [exclude]
            )
            data = [{k: v for k, v in rec.items() if k not in excl} for rec in data]
        if isinstance(index, str):
            # index 是列名：提取该列作为索引，并从数据中移除
            # 先构造 DataFrame
            df = cls(data, columns=columns)
            # 提取索引列
            if index in df._columns:
                idx_values = list(df._inner.get_column(index).values)
                # 删除该列
                col_idx = df._columns.index(index)
                del df._columns[col_idx]
                # 同步删除 _raw_columns 中的对应项
                if col_idx < len(df._raw_columns):
                    del df._raw_columns[col_idx]
                # 重建 _inner（不含该列）
                remaining_cols = list(df._columns)
                remaining_series = [df._inner.get_column(c) for c in remaining_cols]
                from .veloxframe import _DataFrame as _PyDataFrame

                df._inner = _PyDataFrame(remaining_cols, remaining_series)
                df._nrows = len(idx_values)
                df._index = idx_values
                df._index_name_val = index  # 保存索引名称
                return df
            return cls(data, index=index, columns=columns)
        return cls(data, index=index, columns=columns)

    # ---------- IO 扩展 (v1.2.0) ----------

    def to_json(
        self,
        path_or_buf=None,
        *,
        orient: Optional[str] = None,
        date_format=None,
        double_precision: int = 10,
        force_ascii: bool = True,
        date_unit: str = "ms",
        default_handler=None,
        lines: bool = False,
        compression: str = "infer",
        index: Optional[bool] = None,
        indent: Optional[int] = None,
        storage_options=None,
        mode: str = "w",
    ) -> Optional[str]:
        """将 DataFrame 写入 JSON 文件或返回 JSON 字符串。

        :param path_or_buf: 文件路径或缓冲区；为 None 时返回字符串
        :param orient: JSON 格式方向 ('split'/'records'/'index'/'columns'/'values'/'table')
        :param date_format: 日期格式 ('iso'/'epoch')
        :param double_precision: 浮点数精度位数
        :param force_ascii: 是否强制 ASCII 编码
        :param date_unit: 日期单位 ('s'/'ms'/'us'/'ns')
        :param default_handler: 无法序列化对象的处理函数
        :param lines: 是否按行输出 JSON (仅 orient='records')
        :param compression: 压缩格式 ('infer'/'gzip'/'bz2'/'xz'/None)
        :param index: 是否包含索引 (仅 orient='split'/'table')
        :param indent: 缩进空格数
        :return: 如果 path_or_buf 为 None，返回 JSON 字符串
        """
        if date_format is no_default:
            date_format = "iso"
        if index is None:
            index = True
        from .io import to_json as _to_json

        return _to_json(
            self,
            path_or_buf,
            orient=orient,
            date_format=date_format,
            double_precision=double_precision,
            force_ascii=force_ascii,
            date_unit=date_unit,
            default_handler=default_handler,
            lines=lines,
            compression=compression,
            index=index,
            indent=indent,
        )

    def to_excel(
        self,
        excel_writer,
        *,
        sheet_name: str = "Sheet1",
        na_rep: str = "",
        float_format=None,
        columns=None,
        header: bool = True,
        index: bool = True,
        index_label=None,
        startrow=0,
        startcol=0,
        engine=None,
        merge_cells: bool = True,
        inf_rep: str = "inf",
        freeze_panes=None,
        storage_options=None,
        engine_kwargs=None,
        autofilter: bool = False,
    ) -> None:
        """将 DataFrame 写入 Excel 文件。

        :param excel_writer: 输出文件路径或 ExcelWriter 对象
        :param sheet_name: 工作表名称
        :param index: 是否写入行索引
        :param header: 是否写入列名
        """
        path = excel_writer
        from .io import ExcelWriter
        from .io import to_excel as _to_excel

        if isinstance(path, ExcelWriter):
            path.write(self, sheet_name=sheet_name, index=index, header=header)
        else:
            _to_excel(
                self, path, sheet_name=sheet_name, index=index, header=header
            )

    def to_parquet(
        self,
        path: Optional[str] = None,
        *,
        engine=no_default,
        compression: Optional[str] = "snappy",
        index=None,
        partition_cols=None,
        storage_options=None,
        filesystem=None,
        **kwargs,
    ) -> None:
        """将 DataFrame 写入 Parquet 文件。

        :param path: 输出文件路径
        :param compression: 压缩算法 (snappy, gzip, brotli, zstd, none)
        """
        if engine is no_default:
            engine = None
        from .io import to_parquet as _to_parquet

        _to_parquet(self, path, compression=compression, **kwargs)

    def to_feather(
        self,
        path: str,
        **kwargs,
    ) -> None:
        """将 DataFrame 写入 Feather 文件 (v1.5.0)。

        :param path: 输出文件路径
        """
        from .io import to_feather as _to_feather

        _to_feather(self, path, **kwargs)

    def to_pickle(
        self,
        path: str,
        *,
        compression: str = "infer",
        protocol: int = 5,
        storage_options=None,
    ) -> None:
        """将 DataFrame 写入 Pickle 文件。

        :param path: 输出文件路径
        """
        from .io import to_pickle as _to_pickle

        _to_pickle(self, path)

    def to_stata(
        self,
        path: str,
        *,
        convert_dates=None,
        write_index: bool = True,
        byteorder=None,
        time_stamp=None,
        data_label=None,
        variable_labels=None,
        version: int = 114,
        convert_strl=None,
        compression: str = "infer",
        storage_options=None,
        value_labels=None,
    ) -> None:
        """将 DataFrame 写入 Stata 文件 (委托 io 层)。

        :param path: 输出文件路径
        """
        from .io import to_stata as _to_stata

        _to_stata(self, path)

    def to_orc(
        self,
        path: str = None,
        *,
        engine: str = "pyarrow",
        index=None,
        engine_kwargs=None,
    ) -> None:
        """将 DataFrame 写入 ORC 文件 (委托 io 层)。

        :param path: 输出文件路径
        """
        from .io import to_orc as _to_orc

        _to_orc(self, path)

    def to_hdf(
        self,
        path_or_buf: str,
        *,
        key: str,
        mode: str = "a",
        complevel=None,
        complib=None,
        append: bool = False,
        format=None,
        index: bool = True,
        min_itemsize=None,
        nan_rep=None,
        dropna=no_default,
        data_columns=None,
        errors: str = "strict",
        encoding: str = "UTF-8",
    ) -> None:
        """将 DataFrame 写入 HDF5 文件 (委托 io 层)。

        :param path_or_buf: 输出文件路径
        :param key: HDF5 存储键名
        """
        from .io import to_hdf as _to_hdf

        _to_hdf(self, path_or_buf, key=key)

    def to_clipboard(self, *, excel: bool = True, sep=None, **kwargs) -> None:
        """将 DataFrame 复制到系统剪贴板 (委托 io 层)。

        :param excel: 是否按 Excel 兼容制表符分隔
        """
        from .io import to_clipboard as _to_clipboard

        _to_clipboard(self, excel=excel, **kwargs)

    def to_sql(
        self,
        name: str,
        con,
        *,
        schema=None,
        if_exists: str = "fail",
        index: bool = True,
        index_label=None,
        chunksize=None,
        dtype=None,
        method=None,
    ) -> None:
        """将 DataFrame 写入 SQL 数据库 (v1.2.0)。

        :param name: 目标表名
        :param con: 数据库连接
        :param if_exists: 'fail' / 'replace' / 'append'
        :param index: 是否写入行索引
        """
        from .io import to_sql as _to_sql

        _to_sql(self, name, con, if_exists=if_exists, index=index)

    # ---------- 索引器辅助 ----------

    def _select_row(self, idx: int) -> "DataFrame":
        if idx < 0:
            idx += self._nrows
        if idx < 0 or idx >= self._nrows:
            raise IndexError("single positional indexer is out-of-bounds")
        new_data = {c: [self._inner.get_column(c).values[idx]] for c in self._columns}
        idx_val = self._index[idx] if idx < len(self._index) else idx
        return DataFrame(new_data, index=[idx_val])

    def _to_series_row(self, row_idx: int) -> "Series":
        """将单行转换为 Series（索引为列名，值为该行数据）。"""
        data = {}
        for c in self._columns:
            data[c] = self._inner.get_column(c).values[row_idx]
        # 设置 Series 的 name 为行索引值
        idx_val = self._index[row_idx] if row_idx < len(self._index) else row_idx
        return Series(data, name=str(idx_val))

    def _select_slice(self, start, stop, step) -> "DataFrame":
        if start is None:
            start = 0
        if stop is None:
            stop = self._nrows
        if step is None:
            step = 1
        if start < 0:
            start += self._nrows
        if stop < 0:
            stop += self._nrows
        if start is None or stop is None or start >= self._nrows:
            return DataFrame({})
        stop = min(stop, self._nrows)
        idx = list(range(start, stop, step))
        col_cache = {c: self._inner.get_column(c).values for c in self._columns}
        new_data = {c: [col_cache[c][i] for i in idx] for c in self._columns}
        new_index = [self._index[i] for i in idx]
        return DataFrame(new_data, index=new_index)

    def _select_indices(self, indices: list) -> "DataFrame":
        from datetime import datetime

        n = self._nrows
        norm = []
        for i in indices:
            if isinstance(i, datetime):
                # datetime key: 在索引中查找位置
                found = False
                for j, idx in enumerate(self._index):
                    if idx == i:
                        norm.append(j)
                        found = True
                        break
                if not found:
                    raise KeyError(f"index {i} not found")
            elif isinstance(i, str):
                # 字符串键: 尝试在索引中查找
                found = False
                for j, idx in enumerate(self._index):
                    if str(idx) == i:
                        norm.append(j)
                        found = True
                        break
                if not found:
                    # 尝试解析为 datetime
                    try:
                        from ._datetime import to_datetime

                        target = to_datetime(i)
                        for j, idx in enumerate(self._index):
                            if idx == target:
                                norm.append(j)
                                found = True
                                break
                    except Exception:
                        pass
                if not found:
                    raise KeyError(f"index '{i}' not found")
            else:
                # 整数索引
                idx = int(i)
                if idx < 0:
                    idx += n
                if idx < 0 or idx >= n:
                    raise IndexError(f"index {idx} out of range")
                norm.append(idx)
        col_cache = {c: self._inner.get_column(c).values for c in self._columns}
        new_data = {c: [col_cache[c][i] for i in norm] for c in self._columns}
        new_index = [self._index[i] for i in norm]
        return DataFrame(new_data, index=new_index)

    # ---------- 概览 ----------

    def info(
        self,
        verbose: bool = None,
        buf=None,
        max_cols: int = None,
        memory_usage=None,
        show_counts=None,
    ) -> None:
        """输出 DataFrame 结构信息 (主流库 3.x 签名)。

        :param verbose: 详细输出 (占位)
        :param buf: 输出目标 (None=stdout, str=文件路径, 文件对象)
        :param max_cols: 最多显示的列数
        :param memory_usage: 内存段 (占位, 恒显示)
        :param show_counts: 非空计数 (占位, 恒显示)
        """
        nrows = self._nrows
        ncols = len(self._columns)
        # 主流库 max_cols 语义：ncols > max_cols 切换 non-verbose 视图（无逐列表格）
        if max_cols is None:
            max_cols = 100  # 主流库 display.max_info_columns 默认
        verbose_mode = ncols <= max_cols

        def _p(s=""):
            if buf is None:
                print(s)
            elif hasattr(buf, "write"):
                buf.write(s + "\n")
            else:
                with open(str(buf), "a") as f:
                    f.write(s + "\n")

        def _col_dtype(c):
            dt = self._inner.get_column(c).dtype
            # 映射 object 到 str（如果所有值都是字符串，主流库 3.x str dtype）
            if dt == "object":
                vals = [v for v in self._inner.get_column(c).values if v is not None]
                if vals and all(isinstance(v, str) for v in vals):
                    dt = "str"
            return dt

        _p("<class 'veloxframe.DataFrame'>")
        if getattr(self, "_index_explicit", True):
            # 对齐 主流库 Index._summary：n>=2 带 "first to last"，n==1 单值
            if nrows == 0:
                _p("Index: 0 entries")
            elif nrows == 1:
                _p(f"Index: 1 entry, {self._index[0]}")
            else:
                _p(f"Index: {nrows} entries, {self._index[0]} to {self._index[-1]}")
        else:
            if nrows == 0:
                _p("RangeIndex: 0 entries")
            else:
                _p(f"RangeIndex: {nrows} entries, 0 to {nrows - 1}")
        if verbose_mode:
            _p(f"Data columns (total {ncols} columns):")
            headers = [" # ", "Column", "Non-Null Count", "Dtype"]
            rows = [
                (
                    f" {i}",
                    str(c),
                    f"{self._inner.get_column(c).count()} non-null",
                    _col_dtype(c),
                )
                for i, c in enumerate(self._columns)
            ]
            # 主流库 3.x 排版：列宽 = max(表头, 表体)，双空格分隔
            widths = [len(h) for h in headers]
            for row in rows:
                for i, cell in enumerate(row):
                    widths[i] = max(widths[i], len(cell))
            spacing = "  "
            _p(spacing.join(h.ljust(w) for h, w in zip(headers, widths)))
            _p(spacing.join(("-" * len(h)).ljust(w) for h, w in zip(headers, widths)))
            for row in rows:
                _p(spacing.join(cell.ljust(w) for cell, w in zip(row, widths)))
        else:
            # non-verbose：columns 摘要一行（主流库 ids._summary(name="Columns")）
            if ncols == 0:
                _p("Columns: 0 entries")
            elif ncols == 1:
                _p(f"Columns: 1 entry, {self._columns[0]}")
            else:
                _p(
                    f"Columns: {ncols} entries, "
                    f"{self._columns[0]} to {self._columns[-1]}"
                )
        # 收集 dtype 统计
        from collections import Counter

        dtype_counts = Counter(_col_dtype(c) for c in self._columns)
        dtypes_str = ", ".join(
            f"{dt}({cnt})" for dt, cnt in sorted(dtype_counts.items())
        )
        _p(f"dtypes: {dtypes_str}")
        # 内存使用：索引内存（默认 RangeIndex 恒 132）+ 各列 8*n；
        # 格式化对齐 主流库 _sizeof_fmt：f"{n:3.1f} {unit}"
        idx_mem = (
            len(self._index) * 8
            if getattr(self, "_index_explicit", True)
            else 132
        )
        total_bytes = idx_mem + sum(8 * nrows for _ in self._columns)
        # 主流库 3.1.1: "+" qualifier（shallow 模式）= 存在真 object 列
        # 或 index._is_memory_usage_qualified（仅 str index = True；
        # RangeIndex/数值 index = False；str 列 = StringDtype，不触发）
        has_object = any(
            self._inner.get_column(c).dtype == "object"
            and any(
                v is not None and not isinstance(v, str)
                for v in self._inner.get_column(c).values
            )
            for c in self._columns
        )
        _idx_vals_q = list(self._index) if self._index is not None else []
        idx_qualified = bool(_idx_vals_q) and all(
            isinstance(v, str) for v in _idx_vals_q
        )
        qual = "+" if (has_object or idx_qualified) else ""
        if total_bytes < 1024:
            _p(f"memory usage: {total_bytes:3.1f}{qual} bytes")
        else:
            for unit in ("KB", "MB", "GB", "TB", "PB"):
                total_bytes = total_bytes / 1024.0
                if total_bytes < 1024.0:
                    _p(f"memory usage: {total_bytes:3.1f}{qual} {unit}")
                    break

    def describe(self, percentiles=None, include=None, exclude=None) -> "DataFrame":
        """对列做统计摘要。

        数值列: count/mean/std/min/分位数/max
        非数值列: count/unique/top/freq
        include="all": 所有列，混合统计 (不适用的用 NaN 填充)

        :param percentiles: 分位数列表 (默认 [0.25, 0.5, 0.75])
        :param include: 包含的列类型 (None/'all'/'number'/'str'/类型列表)
        :param exclude: 排除的列类型
        :return: DataFrame
        """
        from collections import Counter

        nan = float("nan")

        def _is_missing(v) -> bool:
            """判断值是否为缺失 (None 或 NaN)。"""
            if v is None:
                return True
            try:
                return v != v  # type: ignore[operator]
            except TypeError:
                return False

        # 分位数处理 (主流库 3.1.1: 显式 percentiles 替换默认集，不强制含 50%)
        if percentiles is None:
            percentiles = [0.25, 0.5, 0.75]
        else:
            percentiles = list(percentiles)
        # 校验分位数范围
        for p in percentiles:
            if not (0.0 <= p <= 1.0):
                raise ValueError(f"percentiles 应在 [0, 1] 范围内，得到 {p}")
        percentiles = sorted(set(percentiles))

        def _col_dtype(c):
            return self._inner.get_column(c).dtype

        def _is_numeric(c):
            return _col_dtype(c) in ("int64", "float64")

        def _is_string(c):
            return _col_dtype(c) in ("object", "string")

        # 确定要分析的列
        if include == "all":
            cols_to_analyze = list(self._columns)
        elif include is not None:
            sub = self.select_dtypes(include=include)
            cols_to_analyze = list(sub._columns)
        else:
            # 默认仅数值列；若无数值列则用字符串列
            numeric_cols = [c for c in self._columns if _is_numeric(c)]
            cols_to_analyze = (
                numeric_cols
                if numeric_cols
                else [c for c in self._columns if _is_string(c)]
            )

        # 排除列
        if exclude is not None:
            excluded = set(self.select_dtypes(include=exclude)._columns)
            cols_to_analyze = [c for c in cols_to_analyze if c not in excluded]

        if not cols_to_analyze:
            return DataFrame({}, index=[])

        # 判断列类型组合，决定统计指标顺序
        has_numeric = any(_is_numeric(c) for c in cols_to_analyze)
        has_string = any(_is_string(c) for c in cols_to_analyze)

        if has_numeric and has_string:
            # 混合统计 (include="all" 场景)
            stat_names = (
                ["count", "unique", "top", "freq"]
                + ["mean", "std", "min"]
                + [f"{int(round(p * 100))}%" for p in percentiles]
                + ["max"]
            )
        elif has_numeric:
            stat_names = (
                ["count", "mean", "std", "min"]
                + [f"{int(round(p * 100))}%" for p in percentiles]
                + ["max"]
            )
        else:
            stat_names = ["count", "unique", "top", "freq"]

        def _quantile(sorted_vals: list, q: float) -> float:
            """线性插值法计算分位数。"""
            n = len(sorted_vals)
            if n == 1:
                return sorted_vals[0]
            pos = q * (n - 1)
            lo = int(pos)
            hi = min(lo + 1, n - 1)
            frac = pos - lo
            return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac

        def _col_stats(c):
            """计算单列统计指标。"""
            vals_all = self._inner.get_column(c).values
            # 过滤 None 和 NaN
            non_null = [v for v in vals_all if not _is_missing(v)]
            stats: dict = {}

            if _is_numeric(c):
                # count 为 float ()
                stats["count"] = float(len(non_null))
                # 提取纯数值 (排除 bool)
                vals = [
                    float(v)
                    for v in non_null
                    if isinstance(v, (int, float)) and not isinstance(v, bool)
                ]
                n = len(vals)
                if n > 0:
                    mean_val = sum(vals) / n
                    if n > 1:
                        std_val = (
                            sum((v - mean_val) ** 2 for v in vals) / (n - 1)
                        ) ** 0.5
                    else:
                        std_val = nan
                    sorted_vals = sorted(vals)
                    stats["mean"] = mean_val
                    stats["std"] = std_val
                    stats["min"] = sorted_vals[0]
                    stats["max"] = sorted_vals[-1]
                    for p in percentiles:
                        stats[f"{int(round(p * 100))}%"] = _quantile(sorted_vals, p)
                else:
                    stats["mean"] = nan
                    stats["std"] = nan
                    stats["min"] = nan
                    stats["max"] = nan
                    for p in percentiles:
                        stats[f"{int(p * 100)}%"] = nan
                # 字符串统计为 NaN (混合场景下显示为 NaN)
                stats["unique"] = nan
                stats["top"] = nan
                stats["freq"] = nan
            else:
                # 非数值列: count 为 int
                stats["count"] = len(non_null)
                counter = Counter(non_null)
                if counter:
                    # most_common(1) 返回频次最高且首次出现的值 ()
                    top, freq = counter.most_common(1)[0]
                else:
                    top, freq = nan, 0
                stats["unique"] = len(counter)
                stats["top"] = top
                stats["freq"] = freq
                # 数值统计为 NaN
                stats["mean"] = nan
                stats["std"] = nan
                stats["min"] = nan
                stats["max"] = nan
                for p in percentiles:
                    stats[f"{int(p * 100)}%"] = nan

            return stats

        # 对每列计算统计
        all_stats = {c: _col_stats(c) for c in cols_to_analyze}

        # 转置输出: 统计指标为行，列为列
        out: Dict[str, list] = {
            c: [all_stats[c][s] for s in stat_names] for c in cols_to_analyze
        }
        return DataFrame(out, index=stat_names)

    # ---------- 统计方法 ----------

    def sum(
        self,
        *,
        axis=0,
        skipna=True,
        numeric_only: bool = False,
        min_count=0,
        **kwargs,
    ) -> "Series":
        """按列或按行求和 (主流库 3.x 签名)。

        :param axis: 轴方向（None/0=按列, 1/"columns"=按行）
        :param skipna: 是否跳过 None/NaN 值 (默认 True)
        :param numeric_only: 是否仅计算数值列
        :param min_count: 最少非空值数
        """
        # 确定要计算的列
        target_cols = [
            c
            for c in self._columns
            if numeric_only is None
            or not numeric_only
            or self._inner.get_column(c).dtype in ("int64", "float64")
        ]

        if axis == 1 or axis == "columns":
            # 按行求和（提升有限，保留原实现）
            def _is_missing(v) -> bool:
                if v is None:
                    return True
                try:
                    return v != v  # type: ignore[operator]
                except TypeError:
                    return False

            result = []
            # 批量预取列值（消除 N×M 次 PyO3 跨边界，改为 M 次）
            col_cache = self._cache_columns(target_cols)
            for i in range(self._nrows):
                vals = []
                for c in target_cols:
                    v = col_cache[c][i]
                    if _is_missing(v):
                        if not skipna:
                            result.append(None)
                            break
                    else:
                        vals.append(v)
                else:
                    if len(vals) < min_count:
                        result.append(None)
                    else:
                        result.append(sum(vals) if vals else None)
            return Series(result, index=self._index)
        # 按列求和 (默认)：一次性调用 Rust 列并行方法
        all_vals = list(self._inner.par_sum_all())
        col_to_val = dict(zip(self._columns, all_vals))
        result_dict = {}
        for c in target_cols:
            v = col_to_val.get(c)
            if self._inner.get_column(c).dtype in ("str", "object"):
                # 字符串列：拼接 (主流库 语义)
                vals = self._inner.get_column(c).values
                if skipna:
                    vals = [x for x in vals if isinstance(x, str)]
                result_dict[c] = "".join(vals) if len(vals) >= min_count else None
            elif skipna is False or min_count > 0:
                # 回退逐列以检查 min_count / skipna=False 细节
                col = self._get_column_as_series(c)
                result_dict[c] = col.sum(skipna=skipna, min_count=min_count)
            else:
                result_dict[c] = v
        return Series(result_dict)

    def mean(
        self,
        *,
        axis=0, skipna=True, numeric_only: bool = False, **kwargs
    ) -> "Series":
        """按列或按行求均值 (主流库 3.x 签名)。

        :param axis: 轴方向（None/0=按列, 1/"columns"=按行）
        :param skipna: 是否跳过 None/NaN 值 (默认 True)
        :param numeric_only: 是否仅计算数值列
        """
        target_cols = [
            c
            for c in self._columns
            if numeric_only is None
            or not numeric_only
            or self._inner.get_column(c).dtype in ("int64", "float64")
        ]
        if numeric_only is None or not numeric_only:
            for c in target_cols:
                if self._inner.get_column(c).dtype in ("str", "object"):
                    raise TypeError(
                        f"Cannot perform reduction 'mean' with "
                        f"{self._inner.get_column(c).dtype} dtype"
                    )
        if axis == 1 or axis == "columns":
            # 按行求均值（批量预取列值，消除 N×M 次 PyO3 跨边界）
            col_cache = self._cache_columns(target_cols)
            result = []
            for i in range(self._nrows):
                vals = []
                has_missing = False
                for c in target_cols:
                    v = col_cache[c][i]
                    if v is None or (isinstance(v, float) and v != v):
                        has_missing = True
                    elif isinstance(v, (int, float)):
                        vals.append(v)
                if not skipna and has_missing:
                    result.append(None)
                elif vals:
                    result.append(sum(vals) / len(vals))
                else:
                    result.append(None)
            return Series(result, index=self._index)
        # 按列求均值：一次性调用 Rust 列并行
        all_vals = list(self._inner.par_mean_all())
        col_to_val = dict(zip(self._columns, all_vals))
        return Series({c: col_to_val.get(c) for c in target_cols})

    def min(
        self,
        *,
        axis=0, skipna=True, numeric_only: bool = False, **kwargs
    ) -> "Series":
        """按列或按行求最小值 (主流库 3.x 签名)。

        :param axis: 轴方向（None/0=按列, 1/"columns"=按行）
        :param skipna: 是否跳过 None/NaN 值 (默认 True)
        :param numeric_only: 是否仅计算数值列
        """
        target_cols = [
            c
            for c in self._columns
            if numeric_only is None
            or not numeric_only
            or self._inner.get_column(c).dtype in ("int64", "float64")
        ]
        if axis == 1 or axis == "columns":
            # 按行求最小值（批量预取列值，消除 N×M 次 PyO3 跨边界）
            col_cache = self._cache_columns(target_cols)
            result = []
            for i in range(self._nrows):
                vals = []
                has_missing = False
                for c in target_cols:
                    v = col_cache[c][i]
                    if v is None or (isinstance(v, float) and v != v):
                        has_missing = True
                    elif isinstance(v, (int, float)):
                        vals.append(v)
                if not skipna and has_missing:
                    result.append(None)
                elif vals:
                    result.append(min(vals))
                else:
                    result.append(None)
            return Series(result, index=self._index)
        # 按列：Rust 列并行（字符串列走字典序）
        all_vals = list(self._inner.par_min_all())
        col_to_val = dict(zip(self._columns, all_vals))
        result_dict = {}
        for c in target_cols:
            if self._inner.get_column(c).dtype in ("str", "object"):
                vals = [
                    x for x in self._inner.get_column(c).values if isinstance(x, str)
                ]
                result_dict[c] = min(vals) if vals else None
            else:
                result_dict[c] = col_to_val.get(c)
        return Series(result_dict)

    def max(
        self,
        *,
        axis=0, skipna=True, numeric_only: bool = False, **kwargs
    ) -> "Series":
        """按列或按行求最大值 (主流库 3.x 签名)。

        :param axis: 轴方向（None/0=按列, 1/"columns"=按行）
        :param skipna: 是否跳过 None/NaN 值 (默认 True)
        :param numeric_only: 是否仅计算数值列
        """
        target_cols = [
            c
            for c in self._columns
            if numeric_only is None
            or not numeric_only
            or self._inner.get_column(c).dtype in ("int64", "float64")
        ]
        if axis == 1 or axis == "columns":
            # 按行求最大值（批量预取列值，消除 N×M 次 PyO3 跨边界）
            col_cache = self._cache_columns(target_cols)
            result = []
            for i in range(self._nrows):
                vals = []
                has_missing = False
                for c in target_cols:
                    v = col_cache[c][i]
                    if v is None or (isinstance(v, float) and v != v):
                        has_missing = True
                    elif isinstance(v, (int, float)):
                        vals.append(v)
                if not skipna and has_missing:
                    result.append(None)
                elif vals:
                    result.append(max(vals))
                else:
                    result.append(None)
            return Series(result, index=self._index)
        # 按列：Rust 列并行（字符串列走字典序）
        all_vals = list(self._inner.par_max_all())
        col_to_val = dict(zip(self._columns, all_vals))
        result_dict = {}
        for c in target_cols:
            if self._inner.get_column(c).dtype in ("str", "object"):
                vals = [
                    x for x in self._inner.get_column(c).values if isinstance(x, str)
                ]
                result_dict[c] = max(vals) if vals else None
            else:
                result_dict[c] = col_to_val.get(c)
        return Series(result_dict)

    def count(self, axis: int = 0, numeric_only: bool = False) -> "Series":
        """按列/行计数 (非空值, 主流库 3.x 签名)：调用 Rust 列并行实现。"""
        if axis in (1, "columns"):
            # 按行计数（批量预取列值，消除 N×M 次 PyO3 跨边界）
            col_cache = self._cache_columns(self._columns)
            vals = []
            for i in range(self._nrows):
                c = 0
                for col in self._columns:
                    v = col_cache[col][i]
                    if v is not None and not (isinstance(v, float) and v != v):
                        c += 1
                vals.append(c)
            return Series(vals, index=self._index)
        # axis=0：一次性调用 Rust 列并行
        all_counts = list(self._inner.par_count_all())
        return Series(dict(zip(self._columns, all_counts)))

    def std(
        self,
        *,
        axis=0,
        skipna=True,
        ddof: int = 1,
        numeric_only: bool = False,
        **kwargs,
    ) -> "Series":
        """按列或按行求标准差 (主流库 3.x 签名)。

        :param axis: 轴方向（None/0=按列, 1/"columns"=按行）
        :param skipna: 是否跳过 None/NaN 值 (默认 True)
        :param ddof: 自由度修正值 (默认 1)
        :param numeric_only: 是否仅计算数值列
        """
        target_cols = [
            c
            for c in self._columns
            if numeric_only is None
            or not numeric_only
            or self._inner.get_column(c).dtype in ("int64", "float64")
        ]

        def _is_missing(v) -> bool:
            if v is None:
                return True
            try:
                return v != v  # type: ignore[operator]
            except TypeError:
                return False

        if numeric_only is None or not numeric_only:
            for c in target_cols:
                if self._inner.get_column(c).dtype in ("str", "object"):
                    raise TypeError(
                        f"Cannot perform reduction 'std' with "
                        f"{self._inner.get_column(c).dtype} dtype"
                    )
        if axis == 1 or axis == "columns":
            # 按行求标准差（批量预取列值，消除 N×M 次 PyO3 跨边界）
            col_cache = self._cache_columns(target_cols)

            def _std_vals(vals):
                non_null = [v for v in vals if not _is_missing(v)]
                if not skipna and len(non_null) < len(vals):
                    return None
                if len(non_null) < 2:
                    return None
                m = sum(non_null) / len(non_null)
                var = sum((v - m) ** 2 for v in non_null) / (len(non_null) - ddof)
                return var**0.5

            result = []
            for i in range(self._nrows):
                vals = [col_cache[c][i] for c in target_cols]
                result.append(_std_vals(vals))
            return Series(result, index=self._index)
        # 按列求标准差：一次性调用 Rust 列并行
        all_vals = list(self._inner.par_std_all(ddof))
        col_to_val = dict(zip(self._columns, all_vals))
        return Series({c: col_to_val.get(c) for c in target_cols})

    def var(
        self,
        *,
        axis=0,
        skipna=True,
        ddof: int = 1,
        numeric_only: bool = False,
        **kwargs,
    ) -> "Series":
        """按列或按行求方差 (主流库 3.x 签名)。

        :param axis: 轴方向（None/0=按列, 1/"columns"=按行）
        :param skipna: 是否跳过 None/NaN 值 (默认 True)
        :param ddof: 自由度修正值 (默认 1)
        :param numeric_only: 是否仅计算数值列
        """
        target_cols = [
            c
            for c in self._columns
            if numeric_only is None
            or not numeric_only
            or self._inner.get_column(c).dtype in ("int64", "float64")
        ]

        def _is_missing(v) -> bool:
            if v is None:
                return True
            try:
                return v != v  # type: ignore[operator]
            except TypeError:
                return False

        def _var_vals(vals):
            """计算一组值的方差。"""
            non_null = [v for v in vals if not _is_missing(v)]
            if not skipna and len(non_null) < len(vals):
                return None
            if len(non_null) < 2:
                return None
            m = sum(non_null) / len(non_null)
            return sum((v - m) ** 2 for v in non_null) / (len(non_null) - ddof)

        if numeric_only is None or not numeric_only:
            for c in target_cols:
                if self._inner.get_column(c).dtype in ("str", "object"):
                    raise TypeError(
                        f"Cannot perform reduction 'var' with "
                        f"{self._inner.get_column(c).dtype} dtype"
                    )
        if axis == 1 or axis == "columns":
            # 按行求方差（批量预取列值，消除 N×M 次 PyO3 跨边界）
            col_cache = self._cache_columns(target_cols)
            result = []
            for i in range(self._nrows):
                vals = [col_cache[c][i] for c in target_cols]
                result.append(_var_vals(vals))
            return Series(result, index=self._index)
        # 按列求方差
        return Series(
            {c: _var_vals(self._inner.get_column(c).values) for c in target_cols}
        )

    def median(
        self,
        *,
        axis=0, skipna=True, numeric_only: bool = False, **kwargs
    ) -> "Series":
        """按列求中位数 (主流库 3.x 签名)。

        :param axis: 轴方向（None/0=按列）
        :param skipna: 是否跳过 NaN
        :param numeric_only: 是否仅计算数值列
        """
        target_cols = [
            c
            for c in self._columns
            if numeric_only is None
            or not numeric_only
            or self._inner.get_column(c).dtype in ("int64", "float64")
        ]
        # 使用字典推导式替代显式 for 循环
        return Series({c: self._get_column_as_series(c).median() for c in target_cols})

    def any(
        self,
        *,
        axis: int = 0, bool_only: bool = False, skipna: bool = True, **kwargs
    ) -> "Series":
        """按列判断是否有真值 (主流库 3.x 签名)。"""
        if axis in (0, "index"):
            # 调用 Rust 列并行 any（消除 Python 逐列循环）
            all_vals = list(self._inner.par_any_all())
            result_dict: Dict[str, object] = {}
            for c, v in zip(self._columns, all_vals):
                result_dict[c] = v
            return Series(result_dict)
        # axis=1 逐行：批量预取列值，消除 N×M 次 PyO3 跨边界
        col_cache = self._cache_columns(self._columns)
        return Series(
            {
                i: any(
                    v for v in (col_cache[c][i] for c in self._columns) if v is not None
                )
                for i in range(self._nrows)
            }
        )

    def all(
        self,
        *,
        axis: int = 0, bool_only: bool = False, skipna: bool = True, **kwargs
    ) -> "Series":
        """按列判断是否全为真值 (主流库 3.x 签名)。"""
        if axis in (0, "index"):
            all_vals = list(self._inner.par_all_all())
            result_dict: Dict[str, object] = {}
            for c, v in zip(self._columns, all_vals):
                result_dict[c] = v
            return Series(result_dict)
        # axis=1 逐行：批量预取列值，消除 N×M 次 PyO3 跨边界
        col_cache = self._cache_columns(self._columns)
        return Series(
            {
                i: all(
                    v for v in (col_cache[c][i] for c in self._columns) if v is not None
                )
                for i in range(self._nrows)
            }
        )

    # ---------- 显示 ----------

    def _format_repr(self) -> str:
        # 使用全局选项
        from . import get_option

        max_colwidth = get_option("display.max_colwidth")
        max_rows = get_option("display.max_rows")
        max_columns = get_option("display.max_columns")

        # 辅助函数：格式化 datetime 值
        def _fmt_val(v):
            """格式化单个值，datetime 去除 00:00:00。"""
            from datetime import datetime

            if isinstance(v, datetime):
                # 如果时间部分为 0，只显示日期
                if (
                    v.hour == 0
                    and v.minute == 0
                    and v.second == 0
                    and v.microsecond == 0
                ):
                    return v.strftime("%Y-%m-%d")
                # 用空格替代 ISO 默认的 'T'，与 主流库 显示一致
                return v.isoformat().replace("T", " ", 1)
            return str(v)

        # 准备每列的字符串化数据
        col_strs: Dict[str, list] = {}
        col_widths: Dict[str, int] = {}

        def _format_floats_col(values, precision=6):
            """

            不添加前导空格，对齐在 _format_repr 中通过 rjust 处理。
            """
            valid_floats = []
            valid_indices = []
            for i, v in enumerate(values):
                if v is None:
                    continue
                try:
                    fv = float(v)
                    # 跳过 NaN
                    if fv != fv:
                        continue
                    valid_floats.append(fv)
                    valid_indices.append(i)
                except (ValueError, TypeError):
                    pass

            if not valid_floats:
                return [
                    (
                        "NaN"
                        if (
                            v is None
                            or (isinstance(v, float) and v != v)
                            or (isinstance(v, str) and v in ("NaN", "None", "nan"))
                        )
                        else str(v)
                    )
                    for v in values
                ]

            # 格式化为 6 位小数，找出最大精度
            formatted_all = [f"{fv:.{precision}f}" for fv in valid_floats]
            decimal_counts = []
            for fmt in formatted_all:
                if "." in fmt:
                    stripped = fmt.rstrip("0")
                    if stripped.endswith("."):
                        decimal_counts.append(1)
                    else:
                        dec_part = stripped.split(".")[1] if "." in stripped else ""
                        decimal_counts.append(len(dec_part))
                else:
                    decimal_counts.append(1)

            max_decimals = max(max(decimal_counts), 1)

            # 极大/极小值用科学计数法
            use_sci = [
                abs(fv) >= 1e15 or (fv != 0 and abs(fv) < 0.001) for fv in valid_floats
            ]

            precise_format = f".{max_decimals}f"
            result = []
            for j, fv in enumerate(valid_floats):
                if use_sci[j]:
                    result.append(f"{fv:.6g}")
                else:
                    result.append(f"{fv:{precise_format}}")

            full_result = list(values)
            for i, idx in enumerate(valid_indices):
                full_result[idx] = result[i]

            # 替换无效值
            for i, v in enumerate(full_result):
                if v is None:
                    full_result[i] = "NaN"
                elif isinstance(v, str) and v in ("NaN", "None", "nan", "inf", "-inf"):
                    pass
                elif not isinstance(v, str):
                    try:
                        fv = float(v)
                        if fv != fv:
                            full_result[i] = "NaN"
                        else:
                            full_result[i] = f"{fv:{precise_format}}"
                    except (ValueError, TypeError):
                        full_result[i] = str(v)

            return full_result

        # 创建原始列名到字符串列名的映射
        raw_to_str = {}
        for raw, s in zip(self._raw_columns, self._columns):
            raw_to_str[raw] = s

        # 使用原始列名进行显示（支持 tuple 等复合类型）
        display_columns = self._raw_columns

        for raw_c in display_columns:
            c = raw_to_str[raw_c]  # Rust 层使用的字符串列名
            ser = self._inner.get_column(c)
            dtype = ser.dtype
            if dtype in ("float64", "float32", "float16", "float"):
                raw_values = ser.values
                svec = _format_floats_col(raw_values)
            else:
                svec = ser.to_string_vec()
            col_strs[raw_c] = svec
            # MultiIndex 列: 使用最后一级的值作为宽度参考
            if isinstance(raw_c, tuple):
                header_width = len(str(raw_c[-1]))
            else:
                header_width = len(str(raw_c))
            # 对齐: 列宽基于值字符串长度（忽略负号）
            # 的 col_width = max(len(v.lstrip('-')) for v in values)
            non_ellipsis_strs = [s for s in svec if s != "..."]
            if non_ellipsis_strs:
                # 忽略负号计算列宽（对齐 行为）
                max_val_width = max(len(s.lstrip("-")) for s in non_ellipsis_strs)
                col_widths[raw_c] = max(header_width, max_val_width)
            else:
                col_widths[raw_c] = header_width

        # 截断列: 基于 max_columns 或 display.width
        display_width = get_option("display.width")

        # 对齐: max_columns=0 表示根据 display.width 自动检测
        ellipsis_pos = None  # ... 的插入位置
        if max_columns > 0:
            if len(display_columns) > max_columns:
                # 最多显示 max_columns 列: 前 (max_columns - 3) 列 + ... + 后 3 列
                front = max(max_columns - 3, 1)
                back = min(3, max_columns - 1)
                shown_cols = display_columns[:front] + display_columns[-back:]
                ellipsis_pos = front
            else:
                # 列数 <= max_columns，显示所有列 (不受 display.width 影响)
                shown_cols = list(display_columns)
        else:
            # 根据 display.width 判断是否截断
            # 计算所有列的总宽度
            total_width = 0
            for raw_c in display_columns:
                total_width += col_widths.get(raw_c, len(str(raw_c))) + 2  # 2 空格间距

            # 估算索引宽度
            idx_width_est = max(
                (len(str(self._index[i])) for i in range(min(5, len(self._index)))),
                default=0,
            )
            total_width += idx_width_est + 2

            if total_width > display_width and len(display_columns) > 2:
                # 基于 display.width 截断: 计算能放下的列数
                avail_width = display_width - idx_width_est - 2
                # 估算每列平均宽度
                avg_col_width = sum(
                    col_widths.get(c, len(str(c))) + 2 for c in display_columns
                ) / len(display_columns)
                # 计算能放下的列数（预留 ... 的空间）
                fit_cols = max(int(avail_width / avg_col_width) - 1, 1)
                half = max(fit_cols // 2, 1)
                shown_cols = display_columns[:half] + display_columns[-half:]
                ellipsis_pos = half
            else:
                shown_cols = list(display_columns)

        # 截断行: > max_rows 时显示前 half + ... + 后 half
        half_rows = max(max_rows // 2, 5)
        n = self._nrows
        if n > max_rows:
            shown_rows = list(range(half_rows)) + list(range(n - half_rows, n))
        else:
            shown_rows = list(range(n))

        # 判断是否为 MultiIndex（索引值为 tuple）
        is_multiindex = any(isinstance(self._index[i], tuple) for i in shown_rows)

        # 索引列宽度（使用实际索引值）
        if is_multiindex:
            # MultiIndex: 获取每个层级的值
            level_strs: list[list[str]] = []
            for i in shown_rows:
                idx = self._index[i]
                if isinstance(idx, tuple):
                    level_strs.append([str(v) for v in idx])
                else:
                    level_strs.append([str(idx)])
            # 补齐到相同层级数
            max_levels = max(len(ls) for ls in level_strs)
            for ls in level_strs:
                while len(ls) < max_levels:
                    ls.append("")
            # 每列宽度 = max(该层级值的最大宽度, 该层级名称的长度)
            level_widths = []
            for lvl in range(max_levels):
                val_w = max(len(ls[lvl]) for ls in level_strs)
                name_w = 0
                if (
                    self._index_names is not None
                    and lvl < len(self._index_names)
                    and self._index_names[lvl] is not None
                ):
                    name_w = len(str(self._index_names[lvl]))
                level_widths.append(max(val_w, name_w))
            idx_width = sum(level_widths) + (max_levels - 1)  # 1 空格间距
        else:
            idx_strs = [_fmt_val(self._index[i]) for i in shown_rows]
            idx_width = max((len(v) for v in idx_strs), default=1)

        # 应用 max_colwidth 到列值
        if max_colwidth is not None:
            for c in shown_cols:
                col_strs[c] = [
                    s[:max_colwidth] + "..." if len(s) > max_colwidth else s
                    for s in col_strs[c]
                ]
                # MultiIndex 列: 使用最后一级的值作为宽度参考
                if isinstance(c, tuple):
                    header_width = len(str(c[-1]))
                else:
                    header_width = len(str(c))
                # 对齐: 忽略负号计算列宽
                non_ellipsis = [s for s in col_strs[c] if s != "..."]
                if non_ellipsis:
                    max_val_width = max(len(s.lstrip("-")) for s in non_ellipsis)
                    col_widths[c] = max(header_width, max_val_width)
                else:
                    col_widths[c] = header_width

        # 检测 MultiIndex 列（列名为 tuple）
        is_col_multiindex = any(isinstance(c, tuple) for c in self._raw_columns)

        # 表头（右对齐，对齐 行为）
        is_col_truncated = len(shown_cols) < len(self._raw_columns)

        if is_col_multiindex:
            # MultiIndex 列: 构建多层表头
            col_levels = (
                len(self._raw_columns[0])
                if isinstance(self._raw_columns[0], tuple)
                else 1
            )

            # 构建每层表头
            header_lines = []
            for lvl in range(col_levels):
                if lvl == 0:
                    # Level 0: 与第一列的 level 1 对齐
                    # 按 level 0 值分组
                    groups = []  # [(group_key, first_col_index)]
                    current_key = None
                    current_cols = []
                    for ci, c in enumerate(shown_cols):
                        if isinstance(c, tuple):
                            key = c[lvl] if lvl < len(c) else ""
                        else:
                            key = str(c)
                        if key != current_key:
                            if current_key is not None:
                                groups.append((current_key, current_cols[0]))
                            current_key = key
                            current_cols = [ci]
                        else:
                            current_cols.append(ci)
                    # 处理最后一组
                    if current_key is not None:
                        groups.append((current_key, current_cols[0]))

                    # 构建 level 0 表头字符串
                    # 先构建 level 1 行以获取列位置
                    level1_cells = []
                    for c in shown_cols:
                        if isinstance(c, tuple):
                            val = str(c[lvl + 1]) if lvl + 1 < len(c) else ""
                        else:
                            val = str(c)
                        cw = col_widths.get(c, len(str(c)))
                        level1_cells.append((val.ljust(cw), cw))

                    # 计算 level 1 行中每列的起始位置
                    col_positions = []
                    pos = 0
                    for i, (cell, cw) in enumerate(level1_cells):
                        col_positions.append(pos)
                        pos += cw + 2  # 列宽 + 间距
                    total_width = pos - 2  # 去掉最后一个间距

                    # 构建 level 0 行
                    line = [" "] * total_width
                    for key, first_ci in groups:
                        key_str = str(key)
                        start_pos = col_positions[first_ci]
                        for i, ch in enumerate(key_str):
                            if start_pos + i < total_width:
                                line[start_pos + i] = ch
                    header_lines.append("".join(line))
                else:
                    # 其他级别: 直接显示每个列的值
                    cells = []
                    for c in shown_cols:
                        if isinstance(c, tuple):
                            val = str(c[lvl]) if lvl < len(c) else ""
                        else:
                            val = str(c)
                        cw = col_widths.get(c, len(str(c)))
                        cells.append(val.ljust(cw))
                    if is_col_truncated:
                        mid = (
                            ellipsis_pos
                            if ellipsis_pos is not None
                            else len(shown_cols) // 2
                        )
                        cells.insert(mid, "...")
                    header_lines.append("  ".join(cells))

            # 合并表头（MultiIndex 列时增加额外缩进以对齐）
            header = "\n".join(
                " " * (idx_width + 2) + "  " + line for line in header_lines
            )
            lines = [header]
            # 添加索引名称行
            idx_name_line = self._build_index_name_line(
                is_multiindex=is_multiindex,
                level_widths=level_widths if "level_widths" in locals() else None,
                idx_width=idx_width,
                header_width=len(header),
            )
            if idx_name_line is not None:
                lines.append(idx_name_line)
        else:
            # 对齐: 每列右对齐到 (col_width + 2)，索引后直接接列
            header_cells = [str(c).rjust(col_widths[c] + 2) for c in shown_cols]
            if is_col_truncated:
                mid = ellipsis_pos if ellipsis_pos is not None else len(shown_cols) // 2
                header_cells.insert(mid, "  ...")
            header = " " * idx_width + "".join(header_cells)
            lines = [header]
            # 添加索引名称行
            idx_name_line = self._build_index_name_line(
                is_multiindex=is_multiindex,
                level_widths=level_widths if "level_widths" in locals() else None,
                idx_width=idx_width,
                header_width=len(header),
            )
            if idx_name_line is not None:
                lines.append(idx_name_line)

        prev_i = -1
        # 追踪 MultiIndex 行的上一级值
        prev_idx_levels = None
        for pos, i in enumerate(shown_rows):
            if prev_i >= 0 and i != prev_i + 1:
                # 行截断时，每列显示 ...
                ellipsis_cells = ["...".rjust(col_widths[c] + 2) for c in shown_cols]
                if is_col_truncated:
                    mid = (
                        ellipsis_pos
                        if ellipsis_pos is not None
                        else len(shown_cols) // 2
                    )
                    ellipsis_cells.insert(mid, "  ...")
                lines.append("..." + "".join(ellipsis_cells))
            # 值右对齐到 (col_width + 2)（对齐 行为）
            row_cells = [
                col_strs[c][i].rjust(col_widths[c] + 2) if i < len(col_strs[c]) else ""
                for c in shown_cols
            ]
            if is_col_truncated:
                mid = ellipsis_pos if ellipsis_pos is not None else len(shown_cols) // 2
                row_cells.insert(mid, "  ...")
            if is_multiindex:
                idx = self._index[i]
                if isinstance(idx, tuple):
                    # MultiIndex 行: 从左到右找第一个不同的级别，
                    # 从该级别（含）往后全部显示，前面的级别留空。
                    # 注意：最后一个级别（最右）永不留空，保证索引始终有锚点。
                    idx_levels = [str(v) for v in idx]
                    n_levels = len(idx_levels)
                    if prev_idx_levels is not None and len(prev_idx_levels) == n_levels:
                        # 找到第一个不同的级别（不超过 n_levels - 1，保证最后一级必显示）
                        first_diff = n_levels  # 默认全部相同，显示最后一级
                        for lvl in range(n_levels):
                            if idx_levels[lvl] != prev_idx_levels[lvl]:
                                first_diff = lvl
                                break
                        # first_diff 最多到 n_levels - 1，最后一级强制显示
                        if first_diff >= n_levels:
                            first_diff = n_levels - 1
                        # 构建显示: first_diff 之前留空，之后（含）全部显示
                        display_levels = [""] * first_diff + idx_levels[first_diff:]
                    else:
                        display_levels = idx_levels
                    # 计算每个级别的显示宽度
                    if "level_widths" in locals():
                        if len(level_widths) == len(display_levels):
                            parts = [
                                display_levels[lvl].ljust(level_widths[lvl])
                                for lvl in range(len(display_levels))
                            ]
                        else:
                            parts = [display_levels[0].ljust(idx_width)]
                    else:
                        parts = [display_levels[0].ljust(idx_width)]
                    idx_str = " ".join(parts)
                    prev_idx_levels = idx_levels
                else:
                    idx_str = str(idx).ljust(idx_width)
                    prev_idx_levels = None
            else:
                idx_str = _fmt_val(self._index[i])
                prev_idx_levels = None
            lines.append(f"{idx_str:<{idx_width}}" + "".join(row_cells))
            prev_i = i

        # 截断时显示 summary 行（对齐 行为）
        # 对齐: max_columns=0 时不按列数判断截断
        is_truncated = (
            n > max_rows
            or (max_columns > 0 and len(self._raw_columns) > max_columns)
            or is_col_truncated
        )
        if is_truncated:
            return (
                "\n".join(lines) + f"\n\n[{n} rows x {len(self._raw_columns)} columns]"
            )
        return "\n".join(lines)

    def _build_index_name_line(
        self,
        is_multiindex: bool,
        level_widths: Optional[list],
        idx_width: int,
        header_width: Optional[int] = None,
    ) -> Optional[str]:
        """构建索引名称行，支持 MultiIndex 级别名称，并填充到与表头同宽（对齐）。"""

        def _pad(line: str) -> str:
            if header_width is not None and len(line) < header_width:
                return line + " " * (header_width - len(line))
            return line

        if self._index_names is not None:
            has_names = any(n is not None for n in self._index_names)
            if not has_names:
                # 所有级别名都为 None，检查 _index_name_val
                if self._index_name_val is not None:
                    return _pad(f"{self._index_name_val:>{idx_width}}  ")
                return None

            if is_multiindex:
                # MultiIndex: 显示所有级别名称
                if level_widths is not None:
                    name_parts = []
                    for lvl, name in enumerate(self._index_names):
                        if name is not None and lvl < len(level_widths):
                            name_parts.append(name.ljust(level_widths[lvl]))
                        elif lvl < len(level_widths):
                            name_parts.append(" " * level_widths[lvl])
                        else:
                            name_parts.append(str(name) if name else "")
                    line = " ".join(name_parts) + "  "
                else:
                    line = (
                        " ".join(str(n) for n in self._index_names if n is not None)
                        + "  "
                    )
                return _pad(line)
            else:
                # 单列索引: 显示单个名称
                name = self._index_names[0] if self._index_names else None
                if name is not None:
                    return _pad(f"{str(name):>{idx_width}}  ")
        elif self._index_name_val is not None:
            return _pad(f"{self._index_name_val:>{idx_width}}  ")
        return None

    def groupby(
        self,
        by=None,
        level=None,
        *,
        as_index: bool = True,
        sort: bool = True,
        group_keys: bool = True,
        observed: bool = True,
        dropna: bool = True,
    ):
        """按 by 列分组。

        :param by: 分组列名（str/list/None，可含 Grouper）
        :param axis: 轴方向（仅支持 0）
        :param level: 多级索引层级（暂不支持）
        :param as_index: 是否将分组键作为索引
        :param sort: 是否对组键排序
        :param group_keys: 是否在结果中添加组键（暂不支持）
        :param squeeze: 是否压缩维度（已弃用）
        :param observed: 是否仅使用观察到的分类值
        :param dropna: 是否删除 NaN 组
        """
        axis = 0  # noqa: F841  # 主流库 3.x 已移除 axis 参数，保留内部兼容
        from .groupby.grouper import Grouper, _check_grouper_level, resolve_groupers

        if by is not None:
            items = (
                [by]
                if isinstance(by, (str, Grouper)) or not isinstance(by, (list, tuple))
                else list(by)
            )
            # Grouper(level=...) 索引层级分组：索引值构造临时列委托常规分组
            if len(items) == 1 and isinstance(items[0], Grouper) and items[0].level is not None:
                g = items[0]
                # 主流库 3.x：key 与 level 互斥
                if g.key is not None:
                    raise ValueError("The Grouper cannot specify both a key and a level!")
                _check_grouper_level(g)
                if g.freq is not None:
                    # 主流库 3.x：level+freq 走 TimeGrouper 路径，等价于按索引 resample
                    return self.resample(g.freq)
                # 主流库 对 level 分组保持首次出现顺序（不排序）
                idx = self._index
                keys = list(idx) if idx is not None else list(range(self._nrows))
                temp = "__grouper_level__"
                j = 0
                while temp in self._columns:
                    j += 1
                    temp = f"__grouper_level__{j}"
                data = {
                    c: self._get_column_as_series(c).to_list() for c in self._columns
                }
                data[temp] = keys
                return DataFrameGroupBy(
                    DataFrame(data),
                    [temp],
                    as_index=as_index,
                    sort=False,
                    dropna=dropna,
                    observed=observed,
                )
            # Grouper(freq=...) 时间频率分组：委托 resample（主流库 TimeGrouper 语义）
            if len(items) == 1 and isinstance(items[0], Grouper) and items[0].freq is not None:
                g = items[0]
                if g.level is None:
                    if g.key is not None:
                        # key 型时间频率分组：委托 resample(on=...)
                        return self.resample(g.freq, on=g.key)
                    return self.resample(g.freq)
        # 主流库 3.x: 裸 level 分组 (by=None, level=...) — 索引值构造临时列委托常规分组
        if by is None and level is not None:
            idx = self._index
            keys = list(idx) if idx is not None else list(range(self._nrows))
            temp = "__grouper_level__"
            j = 0
            while temp in self._columns:
                j += 1
                temp = f"__grouper_level__{j}"
            data = {
                c: self._get_column_as_series(c).to_list() for c in self._columns
            }
            data[temp] = keys
            return DataFrameGroupBy(
                DataFrame(data),
                [temp],
                as_index=as_index,
                sort=sort,
                dropna=dropna,
                observed=observed,
            )
        by = resolve_groupers(self, by)
        return DataFrameGroupBy(
            self, by, as_index=as_index, sort=sort, dropna=dropna, observed=observed
        )

    def melt(
        self,
        id_vars=None,
        value_vars=None,
        var_name: Optional[str] = None,
        value_name: str = "value",
        col_level=None,
        ignore_index: bool = True,
    ) -> "DataFrame":
        """将宽表转为长表 (主流库 3.x 签名)。

        将 id_vars 之外 (或 value_vars 指定) 的列"折叠"成 variable + value 两列。

        :param id_vars: 用作标识符的列 (str | list[str] | None)
        :param value_vars: 要展开为值的列 (str | list[str] | None)，None 表示其余列
        :param var_name: 存放原列名的列名 (None 时默认 'variable')
        :param value_name: 存放原值的列名
        :param col_level: 列多级索引级别 (占位)
        :param ignore_index: 是否重置索引
        :return: DataFrame

        Examples:
            >>> df = DataFrame({'A': [1, 2], 'B': [3, 4], 'C': [5, 6]})
            >>> df.melt(id_vars=['A'])
               A variable  value
            0  1        B      3
            1  2        B      4
            2  1        C      5
            3  2        C      6
        """
        if var_name is None:
            var_name = "variable"
        # 解析 id_vars
        if id_vars is None:
            id_vars = []
        elif isinstance(id_vars, str):
            id_vars = [id_vars]
        else:
            id_vars = list(id_vars)
        for c in id_vars:
            if c not in self._columns:
                raise KeyError(f"id_var column not found: {c}")

        # 解析 value_vars
        if value_vars is None:
            value_vars = [c for c in self._columns if c not in id_vars]
        elif isinstance(value_vars, str):
            value_vars = [value_vars]
        else:
            value_vars = list(value_vars)
        for c in value_vars:
            if c not in self._columns:
                raise KeyError(f"value_var column not found: {c}")

        if not value_vars:
            raise ValueError("value_vars cannot be empty")

        # 构建结果 (主流库 语义：按 value 列分组展开，列优先顺序，保留原 dtype)
        new_data: Dict[str, list] = {c: [] for c in id_vars}
        new_data[var_name] = []
        new_data[value_name] = []
        col_vals = {
            c: self._inner.get_column(c).values
            for c in dict.fromkeys(list(id_vars) + list(value_vars))
        }
        for vc in value_vars:
            for i in range(self._nrows):
                for iv in id_vars:
                    new_data[iv].append(col_vals[iv][i])
                new_data[var_name].append(vc)
                new_data[value_name].append(col_vals[vc][i])
        result = DataFrame(new_data)
        # ignore_index=False: 保留原索引（列优先，每行重复 len(value_vars) 次）
        if not ignore_index and self._index is not None:
            result._index = [self._index[i % self._nrows] for i in range(result._nrows)]
        return result

    def pivot(
        self,
        *,
        columns,
        index=no_default,
        values=no_default,
    ) -> "DataFrame":
        """将长表转为宽表 (主流库 3.x 参数顺序)。

        与 pivot_table 不同，pivot 不支持聚合，仅在每个 (index, columns) 组合
        对应一个唯一 value 时使用。

        :param index: 用作行索引的列 (str | None -> 使用现有 index)
        :param columns: 用作列的列 (str)
        :param values: 填充值的列 (str | list[str] | None)
        :return: DataFrame

        Examples:
            >>> df = DataFrame({
            ...     'foo': ['one', 'one', 'two', 'two'],
            ...     'bar': ['A', 'B', 'A', 'B'],
            ...     'baz': [1, 2, 3, 4],
            ... })
            >>> df.pivot(index='foo', columns='bar', values='baz')
            bar    A    B
            foo
            one    1    2
            two    3    4
        """
        if columns is None:
            raise ValueError("columns must be specified")

        # 主流库 3.1.1: index 缺省/None 时用原索引
        n = self._nrows
        if index is no_default or index is None:
            base_idx = (
                self._index if self._index is not None else list(range(n))
            )
            idx_tuples = [(iv,) for iv in base_idx]
            single_idx = True
        elif isinstance(index, str):
            index = [index]
            col0 = self._inner.get_column(index[0]).values
            idx_tuples = [(col0[i],) for i in range(n)]
            single_idx = True
        else:
            index = list(index)
            cols = [self._inner.get_column(c).values for c in index]
            idx_tuples = [tuple(c[i] for c in cols) for i in range(n)]
            single_idx = len(index) == 1

        # 主流库 3.1.1: 显式 str values → 扁平列；list/None → MultiIndex 列 (value 外层)
        flat_single = isinstance(values, str)
        if values is no_default or values is None:
            values = [c for c in self._columns if c not in index and c != columns]
            if not values:
                raise ValueError("no columns to pivot")
        elif isinstance(values, str):
            values = [values]
        else:
            values = list(values)

        for c in [columns] + values + index:
            if c not in self._columns:
                raise KeyError(f"column not found: {c}")

        col_vals = self._inner.get_column(columns).values

        # 主流库 3.1.1: (index, columns) 组合必须唯一
        keys = list(zip(idx_tuples, col_vals))
        if len(set(keys)) != len(keys):
            raise ValueError("Index contains duplicate entries, cannot reshape")

        # 主流库 3.1.1: index/columns 排序顺序
        idx_set = sorted(set(idx_tuples))
        col_set = sorted(set(col_vals))

        # 构造 (idx_tuple, col_val) -> [value...] dict
        cell: Dict[tuple, list] = {}
        for i in range(n):
            key = (idx_tuples[i], col_vals[i])
            cell.setdefault(key, []).extend(
                self._inner.get_column(v).values[i] for v in values
            )

        new_data: Dict[str, list] = {}
        if flat_single:
            # 显式 str values：扁平列（_col_labels_raw 保留原始类型标签）
            for cv in col_set:
                col_data = []
                for it in idx_set:
                    vals = cell.get((it, cv))
                    col_data.append(vals[0] if vals else None)
                new_data[str(cv)] = col_data
            result_df = DataFrame(new_data)
            result_df._col_labels_raw = list(col_set)
        else:
            # auto/多 values：MultiIndex 列 (value 外层, column 内层)
            for j, v in enumerate(values):
                for cv in col_set:
                    col_data = []
                    for it in idx_set:
                        vals = cell.get((it, cv))
                        col_data.append(vals[j] if vals and j < len(vals) else None)
                    new_data[f"{v}\x1f{cv}"] = col_data
            result_df = DataFrame(new_data)
            result_df._mi_columns = [(v, cv) for v in values for cv in col_set]

        if single_idx:
            result_df._index = [t[0] for t in idx_set]
        else:
            result_df._index = [t if len(t) > 1 else t[0] for t in idx_set]
        return result_df

    def pivot_table(
        self,
        values=None,
        index=None,
        columns=None,
        aggfunc: str = "mean",
        fill_value=None,
        margins: bool = False,
        dropna: bool = True,
        margins_name: str = "All",
        observed: bool = True,
        sort: bool = True,
        **kwargs,
    ) -> "DataFrame":
        """创建透视表。

        :param values: 聚合的列 (str | list[str] | None -> 所有数值列)
        :param index: 行分组列 (str | list[str])
        :param columns: 列分组列 (str | list[str])
        :param aggfunc: 聚合函数 ('sum' / 'mean' / 'count' / 'min' / 'max' / 'median' / 'std')
        :param fill_value: 用于替换缺失值的标量
        :param margins: 是否添加边际汇总
        :param dropna: 是否删除全 NaN 行/列 (主流库 3.1.1 默认 True, 先于 fill_value)
        :param margins_name: 边际列名
        :return: DataFrame

        Examples:
            >>> df = DataFrame({
            ...     'A': ['foo', 'foo', 'bar', 'bar'],
            ...     'B': ['one', 'two', 'one', 'two'],
            ...     'C': [1, 2, 3, 4],
            ...     'D': [10, 20, 30, 40],
            ... })
            >>> df.pivot_table(values='C', index='A', columns='B')
            B      one  two
            A
            bar      3    4
            foo      1    2
        """
        # 主流库 3.1.1: aggfunc 列表 → MI 列 (func, col)，func 外层
        if isinstance(aggfunc, (list, tuple)):
            mi_cols: list = []
            merged: Dict[str, list] = {}
            part_index: list = []
            for f in aggfunc:
                part = self.pivot_table(
                    values=values,
                    index=index,
                    columns=columns,
                    aggfunc=f,
                    fill_value=fill_value,
                    margins=margins,
                    margins_name=margins_name,
                    dropna=dropna,
                    sort=sort,
                )
                part_index = list(part.index)
                part_cols = list(part.columns)
                # part 可能为 MI 列（tuple）——get_column 仅接受 str 键，
                # 用 _columns（str 键，与 columns 同序）按位置取值
                part_str_cols = list(part._columns)
                part_cache = {
                    c: list(part._inner.get_column(part_str_cols[i]).values)
                    for i, c in enumerate(part_cols)
                }
                for c in part_cols:
                    # 主流库 3.1.1: part 为 MI 列（tuple）时 mk 扁平为 (f, v, col)
                    mk = (f, c) if not isinstance(c, tuple) else (f,) + c
                    mi_cols.append(mk)
                    merged[str(mk)] = list(part_cache[c])
            out = DataFrame(merged, index=part_index)
            out._mi_columns = mi_cols
            return out

        # 解析 values
        # 主流库 3.1.1: str values → 扁平列（x 值）；list values（含长度 1）→ MultiIndex（value 外层, x 内层）
        values_is_str = isinstance(values, str)
        if values is None:
            # 默认选所有数值列
            values = [
                c
                for c in self._columns
                if self._inner.get_column(c).dtype in ("int64", "float64")
            ]
        if isinstance(values, str):
            values = [values]
        else:
            values = list(values)
        for v in values:
            if v not in self._columns:
                raise KeyError(f"value column not found: {v}")

        # 解析 index
        if index is None:
            index_cols: list = []
        elif isinstance(index, str):
            index_cols = [index]
        else:
            index_cols = list(index)
        for c in index_cols:
            if c not in self._columns:
                raise KeyError(f"index column not found: {c}")

        # 解析 columns
        if columns is None:
            col_cols = []
        elif isinstance(columns, str):
            col_cols = [columns]
        else:
            col_cols = list(columns)
        for c in col_cols:
            if c not in self._columns:
                raise KeyError(f"column key not found: {c}")

        n = self._nrows
        idx_tuples = [
            tuple(self._inner.get_column(c).values[i] for c in index_cols)
            for i in range(n)
        ]
        col_tuples = [
            tuple(self._inner.get_column(c).values[i] for c in col_cols)
            for i in range(n)
        ]

        # 收集所有 index 值
        idx_set: list = []
        idx_seen = set()
        for t in idx_tuples:
            if t not in idx_seen:
                idx_set.append(t)
                idx_seen.add(t)

        # 收集所有 column 值
        col_set: list = []
        col_seen = set()
        for t in col_tuples:
            if t not in col_seen:
                col_set.append(t)
                col_seen.add(t)

        # 构造 (idx, col) -> list of values
        groups: Dict[tuple, Dict[str, list]] = {}
        for i in range(n):
            key = (idx_tuples[i], col_tuples[i])
            if key not in groups:
                groups[key] = {v: [] for v in values}
            for v in values:
                groups[key][v].append(self._inner.get_column(v).values[i])

        # 主流库 3.1.1: index/columns 排序顺序，结果不含 index 列，index = 分组键
        idx_set = sorted(idx_set)
        col_set = sorted(col_set)
        if not col_cols:
            col_set = []

        def _agg(vals):
            # 主流库 3.1.1: 空/全缺失组 → None（NaN），fill_value 在 dropna
            # 之后统一应用（count/sum 空组为 0）
            if aggfunc == "sum":
                return sum(x for x in vals if x is not None)
            if aggfunc == "mean":
                nums = [x for x in vals if x is not None]
                return sum(nums) / len(nums) if nums else None
            if aggfunc == "count":
                return sum(1 for x in vals if x is not None)
            if aggfunc == "min":
                nums = [x for x in vals if x is not None]
                return min(nums) if nums else None
            if aggfunc == "max":
                nums = [x for x in vals if x is not None]
                return max(nums) if nums else None
            if aggfunc == "median":
                nums = sorted([x for x in vals if x is not None])
                if not nums:
                    return None
                if len(nums) % 2:
                    return nums[len(nums) // 2]
                return (nums[len(nums) // 2 - 1] + nums[len(nums) // 2]) / 2
            if aggfunc == "std":
                nums = [x for x in vals if x is not None]
                if len(nums) < 2:
                    return None
                m = sum(nums) / len(nums)
                var = sum((x - m) ** 2 for x in nums) / len(nums)
                return var**0.5
            raise ValueError(f"unsupported aggfunc: {aggfunc}")

        new_data: Dict[str, list] = {}
        col_pairs: list = []
        if values_is_str:
            v0 = values[0]
            for ct in (col_set or [()]):
                key = str(ct[0]) if ct else v0
                col_data = []
                for it in idx_set:
                    g = groups.get((it, ct))
                    if g is None or not g[v0]:
                        col_data.append(None)
                    else:
                        col_data.append(_agg(g[v0]))
                new_data[key] = col_data
        else:
            # 主流库 3.1.1: values list → v 维度字典序（v1 < v10 < v2），
            # col 维度字典序（col_set 已 sorted），f 维度输入序（aggfunc list 递归）
            for v in sorted(values):
                for ct in (col_set or [()]):
                    cname = v if not ct else f"{v}\x1f{ct[0]}"
                    col_data = []
                    for it in idx_set:
                        g = groups.get((it, ct))
                        if g is None or not g[v]:
                            col_data.append(None)
                        else:
                            col_data.append(_agg(g[v]))
                    new_data[cname] = col_data
                    col_pairs.append((v, ct[0] if ct else v))

        # 主流库 3.1.1: dropna=True 删除全 NaN 行/列（聚合后、fill_value 前）
        # 注: col_pairs 仅 values list 分支追加（与 new_data 键同序），
        # values_is_str 分支为空——列过滤一律以 new_data 自身键为准
        if dropna and new_data:
            all_keys = list(new_data.keys())
            col_keep = [
                k for k in all_keys if any(v is not None for v in new_data[k])
            ]
            keep_set = set(col_keep)
            new_data = {k: new_data[k] for k in col_keep}
            if len(col_pairs) == len(all_keys):
                col_pairs = [p for k, p in zip(all_keys, col_pairs) if k in keep_set]
            row_keep = [
                i
                for i in range(len(idx_set))
                if any(new_data[k][i] is not None for k in new_data)
            ]
            new_data = {k: [new_data[k][i] for i in row_keep] for k in new_data}
            idx_set = [idx_set[i] for i in row_keep]
        if fill_value is not None:
            for k in new_data:
                new_data[k] = [
                    fill_value if v is None else v for v in new_data[k]
                ]

        if margins and not col_set:
            for v in values:
                all_vals = [x for x in self._inner.get_column(v).values]
                new_data[v].append(_agg(all_vals))

        # 主流库 3.1.1: margins（有列）→ All 列 + All 行
        if margins and col_set:
            import math as _math

            def _valid(vals):
                return [
                    x
                    for x in vals
                    if x is not None and not (isinstance(x, float) and _math.isnan(x))
                ]

            if not values_is_str:
                # 主流库 3.1.1: values list + margins → per-value All 列（aggfunc）
                # + All 行（aggfunc，基于原始数据）；列序 value 外层、All 紧随
                new_col_keys = []
                new_col_data: Dict[str, list] = {}
                # 主流库 3.1.1: margins values list → v 维度字典序（同单 aggfunc）
                for v in sorted(values):
                    for ct in col_set:
                        ck = f"{v}\x1f{ct[0]}"
                        new_col_keys.append(ck)
                        new_col_data[ck] = list(new_data[ck])
                    # (v, All) 列：每行 v 跨所有 col 的 aggfunc
                    all_ck = f"{v}\x1f{margins_name}"
                    all_col = []
                    for it in idx_set:
                        row_vals = []
                        for ct in col_set:
                            g = groups.get((it, ct))
                            if g is not None:
                                row_vals.extend(
                                    x for x in g[v] if x is not None
                                )
                        all_col.append(_agg(row_vals) if row_vals else None)
                    new_col_keys.append(all_ck)
                    new_col_data[all_ck] = all_col
                # All 行：每列跨所有行的 aggfunc（基于原始数据）
                all_row = []
                for ck in new_col_keys:
                    parts = ck.split("\x1f")
                    v = parts[0]
                    ct_label = parts[1] if len(parts) > 1 else None
                    all_vals = []
                    for it in idx_set:
                        for ct in col_set:
                            if ct_label == margins_name or ct[0] == ct_label:
                                g = groups.get((it, ct))
                                if g is not None:
                                    all_vals.extend(
                                        x for x in g[v] if x is not None
                                    )
                    all_row.append(_agg(all_vals) if all_vals else None)
                for j, ck in enumerate(new_col_keys):
                    new_col_data[ck].append(all_row[j])
                new_data = new_col_data
                col_pairs = []
                # 主流库 3.1.1: col_pairs 与 new_col_keys 同序 → v 维度字典序
                for v in sorted(values):
                    for ct in col_set:
                        col_pairs.append((v, ct[0]))
                    col_pairs.append((v, margins_name))
                idx_set = idx_set + [(margins_name,)]
            else:
                # 主流库 3.1.1: margins（values str）→ All 列（行 aggfunc）
                # + All 行（列 aggfunc）+ 整体（全部值 aggfunc）
                col_keys = list(new_data.keys())
                nrows0 = len(idx_set)
                all_col = []
                for i in range(nrows0):
                    row_vals = [
                        new_data[ck][i] for ck in col_keys
                        if new_data[ck][i] is not None
                    ]
                    all_col.append(_agg(row_vals) if row_vals else None)
                all_row = []
                for j in range(len(col_keys)):
                    ck = col_keys[j]
                    vals = [
                        new_data[ck][i] for i in range(nrows0)
                        if new_data[ck][i] is not None
                    ]
                    all_row.append(_agg(vals) if vals else None)
                all_vals = [
                    new_data[ck][i]
                    for ck in col_keys
                    for i in range(nrows0)
                    if new_data[ck][i] is not None
                ]
                all_row.append(_agg(all_vals) if all_vals else None)
                for j, ck in enumerate(col_keys):
                    new_data[ck].append(all_row[j])
                new_data[f"__margins_{margins_name}__"] = (
                    list(all_col) + [all_row[-1]]
                )
                idx_set = idx_set + [(margins_name,)]

        df = DataFrame(new_data)
        if values_is_str:
            if col_set:
                df._col_labels_raw = [ct[0] for ct in col_set]
                if margins:
                    df._col_labels_raw.append(margins_name)
        elif col_set:
            df._mi_columns = col_pairs
        if index_cols:
            if len(index_cols) == 1:
                df._index = [t[0] for t in idx_set]
            else:
                df._index = [t if len(t) > 1 else t[0] for t in idx_set]
            if margins and not col_set:
                df._index.append(margins_name)
        elif margins:
            # All 行已计入 _nrows，RangeIndex 需排除之
            df._index = list(range(df._nrows - 1))
            df._index.append(margins_name)
        return df

    def stack(self, level: int = -1, dropna=no_default_true, sort=no_default_true, future_stack: bool = True) -> "Series":
        """将列堆叠为行，返回 Series (v1.0.0)。

        :param level: 要堆叠的层级（默认 -1，暂不支持指定层）
        :return: Series（含 MultiIndex）

        Examples:
            >>> df = DataFrame({'A': [1, 2], 'B': [3, 4]}, index=['a', 'b'])
            >>> df.stack()
            a  A    1
               B    3
            b  A    2
               B    4
            dtype: int64
        """
        from .series import Series as _Series

        # 主流库 3.1.1: 新实现不接受显式 dropna
        if dropna is not no_default_true:
            raise ValueError(
                "dropna must be unspecified as the new implementation does not "
                "introduce rows of NA values. This argument will be removed in "
                "a future version."
            )

        n = self._nrows
        # 主流库 3.1.1: MI 列 + 单层索引 → DataFrame（idx (行, col_last),
        # 上级列拼为列标签）；future_stack=True 丢弃 NA 值行
        cols_raw = list(self.columns)
        if any(isinstance(c, tuple) for c in cols_raw):
            col_cache = self._cache_columns(list(self._columns))
            col_map = dict(zip(cols_raw, self._columns))
            idx = list(self._index) if self._index is not None else list(range(n))
            # 主流库 3.1.1: 1 级 tuple 列 → Series（idx (行, 标签)）；
            # 重复列标签 → ValueError
            if all(len(c) == 1 for c in cols_raw):
                if len(set(cols_raw)) != len(cols_raw):
                    raise ValueError(
                        "Columns with duplicate values are not supported in stack"
                    )
                values = []
                idx_out = []
                for pos, r in enumerate(idx):
                    for c in cols_raw:
                        v = col_cache[col_map[c]][pos]
                        # 主流库 3.1.1: future_stack=False（旧行为）丢弃 NA 值行
                        if not future_stack and v is None:
                            continue
                        values.append(v)
                        # 主流库 3.1.1: MI 行索引展平 (row_lvl..., col_label)
                        idx_out.append(
                            tuple(r) + (c[0],)
                            if isinstance(r, tuple)
                            else (r, c[0])
                        )
                return Series(values, index=idx_out)
            # 主流库 3.1.1: 行序 = 行原序（非排序）；列末级 stack 入 idx、
            # 上级拼为列标签（2 级列 = 标量标签）
            rows_s = list(idx)
            mi_cols = [c for c in cols_raw if isinstance(c, tuple)]
            # 主流库 3.1.1: level 作用于列级（level=-1 末级、level=k 第 k 级）
            stack_idx = level
            if stack_idx < 0:
                stack_idx += len(mi_cols[0])
            last_vals = list(dict.fromkeys(c[stack_idx] for c in mi_cols))
            uppers = list(
                dict.fromkeys(
                    tuple(c[i] for i in range(len(c)) if i != stack_idx)
                    for c in mi_cols
                )
            )
            row_pos = {r: i for i, r in enumerate(idx)}
            keep = []
            for r in rows_s:
                for lv in last_vals:
                    row_vals = {}
                    for up in uppers:
                        # 原列标签 = up（去 stack 级、原序）+ lv 插回 stack_idx 位
                        key = up[:stack_idx] + (lv,) + up[stack_idx:]
                        row_vals[up] = (
                            col_cache[col_map[key]][row_pos[r]]
                            if key in col_map
                            else None
                        )
                    # 主流库 3.1.1: future_stack=False（旧行为）丢弃 NA 值行
                    if not future_stack and any(
                        v is None for v in row_vals.values()
                    ):
                        continue
                    keep.append((r, lv, row_vals))

            def _up_label(up):
                return up[0] if len(up) == 1 else up

            data = {_up_label(up): [rv[up] for _, _, rv in keep] for up in uppers}
            out_df = DataFrame(data)
            # 主流库 3.1.1: MI 行索引展平 (row_lvl1, ..., col_last)
            out_df._index = [
                (tuple(r) + (lv,)) if isinstance(r, tuple) else (r, lv)
                for r, lv, _ in keep
            ]
            return out_df
        # 构建新索引：每行索引 + 列名
        new_index = []
        values = []
        for i in range(n):
            for c in self._columns:
                v = self._inner.get_column(c).values[i]
                # 主流库 3.1.1: future_stack=True（默认）不丢 NA 行；
                # future_stack=False（旧行为）丢弃 NA 值行
                if not future_stack and v is None:
                    continue
                # 如果已有索引是 tuple（MultiIndex），展开后追加列名
                idx = self._index[i]
                if isinstance(idx, tuple):
                    new_index.append(idx + (c,))
                else:
                    new_index.append((idx, c))
                values.append(v)
        return _Series(values, index=new_index, name=None)

    @property
    def _index_name(self) -> Optional[str]:
        """返回 index 列名 (None 表示 RangeIndex)。"""
        return None

    def unstack(self, level=-1, fill_value=None, sort: bool = True) -> "DataFrame":
        """stack 的反操作：将索引指定层透视为列 (主流库 3.1.1)。

        :param level: 要 unstack 的级别 (默认 -1，即最后一级)
        :param fill_value: 缺失位置填充值 (默认 NaN)
        :param sort: 是否按余层/新列值排序 (默认 True)
        """
        idx = list(self._index) if self._index is not None else list(range(self._nrows))
        cols = list(self._columns)
        is_mi = bool(idx) and isinstance(idx[0], tuple)
        n_levels = len(idx[0]) if is_mi else 1
        pos = level % n_levels if level < 0 else level
        if not (0 <= pos < n_levels):
            # 主流库 3.1.1: 越界消息对齐（Too many levels: Index has only N levels, not M）
            raise IndexError(
                f"Too many levels: Index has only {n_levels} levels, "
                f"not {level + 1}"
            )
        # 主流库 3.1.1: 单层索引 + 单层列 unstack() → Series MI (列, 行)
        # （列外层、行内层，排序序），值 df[r, c]
        if not is_mi:
            # 列标签取原形态（self.columns 保留 MI 元组；_columns 被字符串化）
            cols_raw = list(self.columns)
            col_cache = self._cache_columns(cols)
            col_str = dict(zip(cols_raw, cols))
            # 主流库 3.1.1: 行/列原序（非排序）
            cols_s = list(cols_raw)
            rows_s = list(idx)
            row_pos = {r: i for i, r in enumerate(idx)}
            keys: list = []
            vals: list = []
            for c in cols_s:
                for r in rows_s:
                    # 主流库 3.1.1: MI 列展平为多层索引 (col_lvl1, col_lvl2, row)
                    key = c if isinstance(c, tuple) else (c,)
                    keys.append(key + (r,))
                    vals.append(col_cache[col_str[c]][row_pos[r]])
            from .series import Series as _SeriesCls

            return _SeriesCls(vals, index=keys)
        col_cache = self._cache_columns(cols)
        cells: Dict[tuple, Any] = {}
        rest_keys: list = []
        rest_seen = set()
        lv_vals: list = []
        lv_seen = set()
        for i in range(len(idx)):
            if is_mi:
                t = list(idx[i])
                rest = tuple(t[:pos] + t[pos + 1:])
                lv = t[pos]
            else:
                rest = ()
                lv = idx[i]
            if rest not in rest_seen:
                rest_seen.add(rest)
                rest_keys.append(rest)
            if lv not in lv_seen:
                lv_seen.add(lv)
                lv_vals.append(lv)
            for c in cols:
                cells[(rest, c, lv)] = col_cache[c][i]
        if sort:
            try:
                rest_keys.sort()
            except TypeError:
                pass
            try:
                lv_vals.sort()
            except TypeError:
                pass
        # 主流库 3.1.1: 列 = MultiIndex (原列外层, 新层内层)；MI 列展平
        # (col_lvl1, ..., lv)（用原形态列标签，非字符串化）
        cols_raw = list(self.columns)
        col_raw_str = dict(zip(cols_raw, cols))
        new_data: Dict[str, list] = {}
        mi_pairs: list = []
        for c_raw in cols_raw:
            c = col_raw_str[c_raw]
            for lv in lv_vals:
                new_data[f"{c}\x1f{lv}"] = [
                    cells.get((rk, c, lv), fill_value if fill_value is not None else None)
                    for rk in rest_keys
                ]
                base = c_raw if isinstance(c_raw, tuple) else (c_raw,)
                mi_pairs.append(base + (lv,))
        df = DataFrame(new_data)
        df._mi_columns = mi_pairs
        df._index = [rk[0] if len(rk) == 1 else rk for rk in rest_keys]
        return df

    # ---------- v2.0.0: compare / equals / copy ----------

    def compare(
        self,
        other: "DataFrame",
        align_axis: int = 1,
        keep_shape: bool = False,
        keep_equal: bool = False,
        result_names: tuple = ("self", "other"),
    ) -> "DataFrame":
        """与另一个 DataFrame 逐元素比较，返回差异。

        :param other: 要比较的 DataFrame
        :param align_axis: 1=列对齐, 0=行对齐
        :param keep_shape: 是否保持原始形状（用 None 填充相同位置）
        :param keep_equal: 是否保留相同值
        :param result_names: 差异列的多级列名
        :return: 差异 DataFrame
        """
        if self.shape != other.shape:
            raise ValueError(
                f"Can only compare identically-labeled DataFrame objects, "
                f"shapes: {self.shape} vs {other.shape}"
            )

        left_name, right_name = result_names
        n = self._nrows
        cols = self._columns
        other_cols = other._columns

        if cols != other_cols:
            raise ValueError("Can only compare identically-labeled DataFrame objects")

        diff_data: Dict[str, list] = {}
        diff_rows = set()
        for c in cols:
            self_vals = self._inner.get_column(c).values
            other_vals = list(other._inner.get_column(c).values)
            for i in range(n):
                sv = self_vals[i]
                ov = other_vals[i]
                if keep_equal or sv != ov:
                    diff_data.setdefault((c, left_name), []).append(sv)
                    diff_data.setdefault((c, right_name), []).append(ov)
                    diff_rows.add(i)
                elif keep_shape:
                    diff_data.setdefault((c, left_name), []).append(sv)
                    diff_data.setdefault((c, right_name), []).append(ov)
                    diff_rows.add(i)

        if not diff_data:
            return DataFrame({})

        df = DataFrame({str(k): v for k, v in diff_data.items()})
        # 主流库 3.1.1: MultiIndex 列 (col, self/other) + 差异行原索引标签
        df._mi_columns = [tuple(k) for k in diff_data.keys()]
        df._index = [
            self._index[i] if self._index is not None else i for i in sorted(diff_rows)
        ]
        return df

    def equals(self, other: "DataFrame") -> bool:
        """检查两个 DataFrame 是否完全相等。

        :param other: 另一个 DataFrame
        :return: bool
        """
        if not isinstance(other, DataFrame):
            return False
        if self.shape != other.shape:
            return False
        if self._columns != other._columns:
            return False
        # 使用 all() + 生成器表达式替代显式 for 循环（保持短路求值）
        return all(
            self._inner.get_column(c).values
            == list(other._inner.get_column(c).values)
            for c in self._columns
        )

    # ---------- v2.0.0: pop / insert ----------

    def pop(self, item: str) -> "Series":
        """删除一列并返回它。

        :param item: 列名
        :return: Series
        """
        if item not in self._columns:
            raise KeyError(f"column not found: {item}")
        ser = self._get_column_as_series(item)
        # 找到 item 在 _columns 中的位置
        col_idx = self._columns.index(item)
        new_cols = [c for c in self._columns if c != item]
        new_data = {c: self._inner.get_column(c).values for c in new_cols}
        self._reload(new_data)
        self._columns = new_cols
        # 同步更新 _raw_columns（保持与 _columns 一一对应）
        if col_idx < len(self._raw_columns):
            del self._raw_columns[col_idx]
        return ser

    def __delitem__(self, key):
        """删除一列。"""
        self.pop(key)

    def insert(
        self, loc: int, column: str, value, allow_duplicates: bool = False
    ) -> None:
        """在指定位置插入一列 (主流库 3.x 签名)。

        :param loc: 插入位置 (0-based)
        :param column: 列名
        :param value: 列数据 (list / Series / 标量)
        :param allow_duplicates: 允许重复列名 (False: 重复抛错; True: 原地替换)
        """
        exists = column in self._columns
        if exists and not allow_duplicates:
            raise ValueError(f"cannot insert {column}, already exists")

        if isinstance(value, Series):
            vals = value.values
        elif isinstance(value, _PySeries):
            vals = value.values
        else:
            try:
                vals = list(value)
            except TypeError:
                vals = [value] * self._nrows

        if len(vals) != self._nrows:
            raise ValueError(
                f"length of values {len(vals)} != length of DataFrame {self._nrows}"
            )

        new_cols = list(self._columns)
        if not exists:
            new_cols.insert(loc, column)
        new_data = {c: self._inner.get_column(c).values for c in self._columns}
        new_data[column] = vals
        self._reload(new_data)
        self._columns = new_cols
        # 同步更新 _raw_columns（保持与 _columns 一一对应）
        new_raw_cols = list(self._raw_columns)
        if not exists:
            new_raw_cols.insert(loc, column)
        self._raw_columns = new_raw_cols

    # ---------- v2.0.0: filter / select_dtypes ----------

    def filter(
        self,
        arg=None,
        /,
        like: Optional[str] = None,
        regex: Optional[str] = None,
        axis=None,
        *,
        items=None,
        cond=None,
        na: bool = False,
    ) -> "DataFrame":
        """按布尔掩码或标签过滤行/列 (主流库 3.x 语义)。

        arg / items / like / regex / cond 恰好传一个:
        - 布尔掩码 (cond/callable): axis 默认 0 (按索引对齐)
        - 标签选择 (arg/items/like/regex): axis 默认 1 (按列)
        - axis: 0=行, 1=列
        - na: 掩码中缺失值处理 (False/True/"raise")
        """
        import re
        import warnings

        from .errors import IndexingError

        def _miss(v):
            return v is None or (isinstance(v, float) and v != v)

        provided = [
            n
            for n, v in (
                ("arg", arg),
                ("items", items),
                ("like", like),
                ("regex", regex),
                ("cond", cond),
            )
            if v is not None
        ]
        if not provided:
            raise TypeError(
                "Must pass a positional argument or one of "
                "`items`, `cond`, `like`, or `regex`"
            )
        if len(provided) > 1:
            raise TypeError(
                "The positional argument and the keyword arguments "
                "`items`, `cond`, `like`, and `regex` are mutually exclusive"
            )

        src_index = (
            list(self._index) if self._index is not None else list(range(self._nrows))
        )

        # ---------- 布尔掩码 (cond / callable arg) ----------
        if cond is not None or callable(arg):
            if axis is None:
                axis = 0
            labels = src_index if axis == 0 else list(self._columns)
            mask_src = cond if cond is not None else arg(self)
            if callable(mask_src):
                mask_src = mask_src(self)
            if isinstance(mask_src, (Series, DataFrame)):
                m_idx = (
                    mask_src._index
                    if mask_src._index is not None
                    else list(range(len(mask_src)))
                )
                if list(m_idx) != labels:
                    raise IndexingError(
                        "Unalignable boolean Series provided as indexer (index "
                        "of the boolean Series and of the indexed object do "
                        "not match)."
                    )
                raw = list(mask_src.values)
            else:
                raw = list(mask_src)
                if raw and isinstance(raw[0], (list, tuple)):
                    raise ValueError(
                        "Buffer has wrong number of dimensions (expected 1, got 2)"
                    )
                if len(raw) != len(labels):
                    raise IndexError(
                        f"Boolean index has wrong length: "
                        f"{len(raw)} instead of {len(labels)}"
                    )
            if na == "raise" and any(_miss(v) for v in raw):
                raise ValueError("The mask contains missing values")

            def _b(v):
                if _miss(v):
                    return na is True
                return bool(v)

            keep = [_b(v) for v in raw]
            if axis == 0:
                indices = [i for i, k in enumerate(keep) if k]
                col_vals = {c: self._inner.get_column(c).values for c in self._columns}
                data = {c: [col_vals[c][i] for i in indices] for c in self._columns}
                return DataFrame(data, index=[src_index[i] for i in indices])
            cols = [c for c, k in zip(self._columns, keep) if k]
            data = {c: self._inner.get_column(c).values for c in cols}
            return DataFrame(data, index=src_index)

        # ---------- 标签选择 (arg/items/like/regex) ----------
        if axis is None:
            axis = 1
        target = arg if items is None else items
        if isinstance(target, str):
            raise TypeError(
                "Index(...) must be called with a collection of some kind, "
                f"{target!r} was passed"
            )
        if isinstance(target, (list, tuple)):
            if target and all(isinstance(v, bool) for v in target):
                warnings.warn(
                    "A list-like of booleans passed positionally to "
                    "DataFrame.filter selects labels. Pass cond=... to filter "
                    "with a boolean mask.",
                    UserWarning,
                )
        if axis == 0:
            if isinstance(target, (list, tuple)):
                indices = [i for i, v in enumerate(src_index) if v in target]
            elif like is not None:
                indices = [i for i, v in enumerate(src_index) if like in str(v)]
            elif regex is not None:
                pat = re.compile(regex)
                indices = [i for i, v in enumerate(src_index) if pat.search(str(v))]
            else:
                return self.copy()
            col_vals = {c: self._inner.get_column(c).values for c in self._columns}
            data = {c: [col_vals[c][i] for i in indices] for c in self._columns}
            return DataFrame(data, index=[src_index[i] for i in indices])
        if isinstance(target, (list, tuple)):
            cols = [c for c in self._columns if c in target]
        elif like is not None:
            cols = [c for c in self._columns if like in str(c)]
        elif regex is not None:
            pat = re.compile(regex)
            cols = [c for c in self._columns if pat.search(str(c))]
        else:
            return self.copy()
        data = {c: self._inner.get_column(c).values for c in cols}
        return DataFrame(data, index=src_index)

    def select(self, /, *args, **kwargs) -> "DataFrame":
        """选择列 (主流库 3.1 对齐)，始终返回 DataFrame。

        位置参数: 列标签、col(...) 表达式（保留源列名，可用 .rename() 重命名），
        或单个 list/Index 标签列表。
        关键字参数: 计算列，取值可为 callable / col 表达式 / Series / 标量 / 列表，
        按 assign 语义解析（关键字即列名）。
        各项按顺序解析，后续项可引用前面计算的列。
        注意: 本库暂不支持重复列名，同一列名被重复选取时会报错。

        Examples:
            >>> df = DataFrame({"a": [1, 2], "b": [3, 4]})
            >>> df.select("a", d=col("a") * 2)
        """
        from .indexes import Index
        from .lazyframe import _Expr

        if (
            len(args) == 1
            and not isinstance(args[0], tuple)
            and isinstance(args[0], (list, Index))
        ):
            items = list(args[0])
        else:
            items = list(args)

        if kwargs and self._columns and all(isinstance(c, tuple) for c in self._columns):
            raise ValueError(
                "computed columns must have full-length tuple names, so only "
                "positional arguments are allowed with MultiIndex columns"
            )

        work = self
        selected = []  # (name, values)，按解析顺序
        seen = set()

        def _add(name, vals):
            if name in seen:
                raise NotImplementedError(
                    f"duplicate column name {name!r} in select is not supported"
                )
            seen.add(name)
            selected.append((name, list(vals)))

        for item in items:
            if isinstance(item, _Expr):
                name = item._col
                if name is None:
                    raise ValueError(
                        "expression evaluating to an unnamed Series must be named; "
                        "use .rename(...)"
                    )
                vals = item.evaluate(work)
                work = work.assign(**{name: list(vals)})
                _add(name, work[name].values)
            else:
                if item not in list(work._columns):
                    raise KeyError(f"column {item!r} not found")
                _add(item, work._inner.get_column(item).values)

        for k, v in kwargs.items():
            if callable(v) and not isinstance(v, _Expr):
                v = v(work)
            if isinstance(v, _Expr):
                v = v.evaluate(work)
            work = work.assign(**{k: v})
            _add(k, work[k].values)

        if not selected:
            raise ValueError("select() requires at least one column or expression")
        data = {name: vals for name, vals in selected}
        return DataFrame(
            data, index=list(self._index) if self._index is not None else None
        )

    def select_dtypes(self, include=None, exclude=None) -> "DataFrame":
        """根据 dtype 选择列。

        :param include: 要包含的类型 (str / list[str] / type / rsarray dtype)
        :param exclude: 要排除的类型 (str / list[str] / type / rsarray dtype)
        :return: DataFrame

        支持的 dtype 类别（基于 rsarray dtype 层级）：

        - 精确类型: int8/int16/int32/int64, uint8/uint16/uint32/uint64,
          float16/float32/float64, bool, str, object, category,
          datetime64[us], timedelta64[us] 等
        - 泛型类别: number/numeric, integer, signedinteger, unsignedinteger,
          floating/float, complex/complexfloating, datetime/datetime64,
          timedelta/timedelta64
        - Python 类型: bool, int, float, str, complex

        注意: 主流库 3.0+ 字符串列使用 str dtype（非 object）。
        """
        if include is None and exclude is None:
            raise ValueError("at least one of include or exclude must be non-None")

        # rsarray dtype 层级中的类型集合
        _SIGNED_INT = {"int8", "int16", "int32", "int64", "longlong"}
        _UNSIGNED_INT = {"uint8", "uint16", "uint32", "uint64", "ulonglong"}
        _INTEGER = _SIGNED_INT | _UNSIGNED_INT
        _FLOAT = {"float16", "float32", "float64", "longdouble"}
        _COMPLEX = {"complex64", "complex128", "clongdouble"}
        _NUMBER = _INTEGER | _FLOAT | _COMPLEX

        # Python 类型 -> dtype 字符串
        _PY_TYPE_MAP = {
            bool: "bool",
            int: "integer",
            float: "float",
            str: "str",
            complex: "complex",
            bytes: "bytes",
            object: "object",
        }

        def _normalize_criterion(c) -> str:
            """将单个条件规范化为小写字符串。"""
            if isinstance(c, str):
                return c.lower()
            if isinstance(c, type):
                # Python 内建类型
                if c in _PY_TYPE_MAP:
                    return _PY_TYPE_MAP[c]
                # rsarray 类型对象（如 np.uint8, np.float32, np.number）
                if hasattr(c, "__name__"):
                    name = c.__name__.lower()
                    # np.bool_ -> bool
                    if name == "bool_":
                        return "bool"
                    return name
                return str(c).lower()
            # rsarray dtype 实例（如 dtype('float32')）
            if hasattr(c, "name"):
                return str(c.name).lower()
            return str(c).lower()

        def _matches(col_dtype: str, criterion) -> bool:
            """判断列 dtype 是否匹配单个条件。"""
            crit = _normalize_criterion(criterion)
            # 精确匹配
            if col_dtype == crit:
                return True
            # 泛型类别匹配
            if crit in ("number", "numeric"):
                return col_dtype in _NUMBER
            if crit == "integer":
                return col_dtype in _INTEGER
            if crit == "signedinteger":
                return col_dtype in _SIGNED_INT
            if crit == "unsignedinteger":
                return col_dtype in _UNSIGNED_INT
            if crit in ("floating", "float"):
                return col_dtype in _FLOAT
            if crit in ("complex", "complexfloating"):
                return col_dtype in _COMPLEX
            if crit in ("datetime", "datetime64"):
                return col_dtype.startswith("datetime64")
            if crit in ("timedelta", "timedelta64"):
                return col_dtype.startswith("timedelta64")
            if crit == "bool":
                return col_dtype == "bool"
            if crit == "object":
                return col_dtype == "object"
            if crit in ("str", "string"):
                return col_dtype in ("str", "string")
            if crit == "category":
                return col_dtype == "category"
            return False

        def _normalize_criteria(criteria) -> list:
            """将 include/exclude 参数规范化为列表。"""
            if criteria is None:
                return []
            if isinstance(criteria, (str, type)):
                return [criteria]
            return list(criteria)

        include_list = _normalize_criteria(include)
        exclude_list = _normalize_criteria(exclude)

        # 获取每列的实际 dtype（复用 dtypes 属性逻辑，含子类型推断）
        col_dtype_map = dict(zip(self._columns, list(self.dtypes.values)))

        def _col_matches(c: str) -> bool:
            """判断单列是否匹配 include/exclude 条件。"""
            col_dt = col_dtype_map[c]
            # include: 若指定，列必须匹配至少一个 include 条件
            if include_list and not any(
                _matches(col_dt, crit) for crit in include_list
            ):
                return False
            # exclude: 列不能匹配任何 exclude 条件
            if exclude_list and any(_matches(col_dt, crit) for crit in exclude_list):
                return False
            return True

        # 使用列表推导式 + 辅助函数筛选列
        cols = [c for c in self._columns if _col_matches(c)]

        # 构建结果 DataFrame，保留索引和 dtype 覆盖信息
        new_data = {c: self._inner.get_column(c).values for c in cols}
        new_df = DataFrame(new_data, index=self._index)
        new_df._col_dtypes = {k: v for k, v in self._col_dtypes.items() if k in cols}
        new_df._col_categories = {
            k: v for k, v in self._col_categories.items() if k in cols
        }
        return new_df

    # ---------- v2.0.0: take / xs / get / lookup ----------

    def transpose(self, *args, copy=no_default) -> "DataFrame":
        """转置 DataFrame (主流库 3.x 签名)。

        :param args: 兼容旧调用 (主流库 无位置参数)
        :param copy: 是否复制 (占位)
        """
        from datetime import datetime

        n = self._nrows
        # 批量预取列值，消除 N×M 次 PyO3 跨边界
        col_cache = self._cache_columns(self._columns)
        # 使用字典推导式替代显式 for 循环：每行变成一列
        # 列名使用原始索引值（datetime 去除 00:00:00）

        def _fmt_idx(v):
            if isinstance(v, datetime):
                if v.tzinfo is not None:
                    # 带时区的 datetime：用空格替代 'T'
                    return v.isoformat().replace("T", " ", 1)
                if (
                    v.hour == 0
                    and v.minute == 0
                    and v.second == 0
                    and v.microsecond == 0
                ):
                    return v.strftime("%Y-%m-%d")
                # 用空格替代 ISO 默认的 'T'，与 主流库 显示一致
                return v.isoformat().replace("T", " ", 1)
            # 非 datetime 索引统一 str（Rust 层列名仅 str，与构造器约定一致；
            # 主流库 保留原始标签类型属架构性差异）
            return str(v)

        new_data: Dict[str, list] = {
            _fmt_idx(self._index[i]): [col_cache[c][i] for c in self._columns]
            for i in range(n)
        }
        result = DataFrame(new_data)
        # 对齐：行索引设置为原始列名
        result._index = list(self._columns)
        # 主流库 3.1.1: 列标签保留原索引类型（Rust 存 str，_col_labels_raw 持原标签）
        result._col_labels_raw = (
            list(self._index) if self._index is not None else list(range(self._nrows))
        )
        return result

    def take(self, indices, axis: int = 0, **kwargs) -> "DataFrame":
        """返回指定索引位置的元素。

        :param indices: 索引列表
        :param axis: 0=行, 1=列
        :return: DataFrame
        """
        if axis == 0:
            if isinstance(indices, int):
                indices = [indices]
            self._validate_indices(indices)
            # 批量预取列值，消除 M×len(indices) 次 PyO3 跨边界
            col_cache = self._cache_columns(self._columns)
            new_data = {c: [col_cache[c][i] for i in indices] for c in self._columns}
            # 主流库 3.1.1: 保留原索引标签
            idx = list(self._index) if self._index is not None else list(range(self._nrows))
            return DataFrame(new_data, index=[idx[i] for i in indices])
        else:
            if isinstance(indices, int):
                indices = [indices]
            cols = [self._columns[i] for i in indices]
            new_data = {c: self._inner.get_column(c).values for c in cols}
            result = DataFrame(new_data)
            # 主流库 3.1.1: 保留原列标签（原始类型）
            result._raw_columns = [self._raw_columns[i] for i in indices]
            return result

    def _validate_indices(self, indices):
        n = self._nrows
        for i in indices:
            if i < 0:
                i += n
            if i < 0 or i >= n:
                raise IndexError(f"index {i} out of range for axis 0 with size {n}")

    def xs(self, key, axis: int = 0, level=None, drop_level: bool = True) -> "Series":
        """返回跨截面 (cross-section)。

        :param key: 标签
        :param axis: 0=行, 1=列
        :param level: 多级索引层级
        :param drop_level: 是否删除层级
        :return: Series 或 DataFrame
        """
        if axis == 0:
            if isinstance(key, int):
                if key < 0:
                    key += self._nrows
                row = {c: self._inner.get_column(c).values[key] for c in self._columns}
                return Series(row, name=str(key))
            else:
                # 按标签查找
                try:
                    idx = self._index.index(key)
                except ValueError:
                    raise KeyError(f"label {key!r} not found in index")
                row = {c: self._inner.get_column(c).values[idx] for c in self._columns}
                return Series(row, name=str(key))
        else:
            # axis == 1: 按列名取
            if key in self._columns:
                return self._get_column_as_series(key)
            raise KeyError(f"column {key!r} not found")

    def get(self, key, default=None):
        """获取列，如果不存在则返回默认值。

        :param key: 列名
        :param default: 默认值
        :return: Series 或 default
        """
        if key in self._columns:
            return self._get_column_as_series(key)
        return default

    def lookup(self, row_labels, col_labels) -> list:
        """基于标签的查找

        :param row_labels: 行标签列表
        :param col_labels: 列标签列表
        :return: 值列表
        """
        result = []
        for rl, cl in zip(row_labels, col_labels):
            try:
                idx = self._index.index(rl)
            except ValueError:
                raise KeyError(f"row label {rl!r} not found")
            if cl not in self._columns:
                raise KeyError(f"column {cl!r} not found")
            result.append(self._inner.get_column(cl).values[idx])
        return result

    # ---------- v2.0.0: first / last / truncate ----------

    def truncate(self, before=None, after=None, axis=None, copy=no_default_true) -> "DataFrame":
        """截断 DataFrame 在某个索引值之前或之后。

        :param before: 截断此日期/值之前的数据
        :param after: 截断此日期/值之后的数据
        :param axis: 0=行, 1=列
        :return: DataFrame
        """
        if axis is None:
            axis = 0
        if axis == 0:
            indices = list(range(self._nrows))
            if before is not None:
                from datetime import datetime

                if isinstance(before, str):
                    try:
                        before = datetime.fromisoformat(before)
                    except ValueError:
                        pass
                # 过滤掉 before 之前的行
                indices = [
                    i
                    for i in indices
                    if not (
                        isinstance(self._index[i], type(before))
                        and self._index[i] < before
                    )
                ]
            if after is not None:
                from datetime import datetime

                if isinstance(after, str):
                    try:
                        after = datetime.fromisoformat(after)
                    except ValueError:
                        pass
                indices = [
                    i
                    for i in indices
                    if not (
                        isinstance(self._index[i], type(after))
                        and self._index[i] > after
                    )
                ]
                col_cache = {c: self._inner.get_column(c).values for c in self._columns}
                new_data = {c: [col_cache[c][i] for i in indices] for c in self._columns}
                return DataFrame(new_data)
        else:
            # axis == 1: 截断列
            cols = list(self._columns)
            if before is not None:
                try:
                    idx = cols.index(before)
                    cols = cols[idx:]
                except ValueError:
                    pass
            if after is not None:
                try:
                    idx = cols.index(after)
                    cols = cols[: idx + 1]
                except ValueError:
                    pass
            new_data = {c: self._inner.get_column(c).values for c in cols}
            return DataFrame(new_data)

    # ---------- v2.0.0: asfreq / tz_localize / tz_convert / between_time / at_time ----------

    def asfreq(self, freq, method=None, how=None, normalize: bool = False, fill_value=None) -> "DataFrame":
        """将时间序列转换为指定频率 (主流库 3.1.1 对齐)。

        目标网格 = 首个索引点 + 目标步长；新增网格点取 fill_value 或 NaN，
        method 可指定 ffill/bfill 填充。
        """
        import re
        from datetime import datetime, timedelta

        if how is not None:
            method = how
        idx_vals = self._index
        idx = (
            list(idx_vals) if idx_vals is not None else list(range(self._nrows))
        )
        if not idx:
            raise ValueError("Only valid with DatetimeIndex")
        # 主流库 3.1.1: 非 datetime 索引（如 RangeIndex）→ 首/末值按 epoch 秒构造
        # datetime 网格；原索引非 datetime → reindex 类型不匹配 → 全 miss → NaN
        is_dt_idx = all(isinstance(v, datetime) for v in idx)
        if not is_dt_idx:
            from datetime import datetime as _dt

            _epoch = _dt(1970, 1, 1)
            idx = [
                _epoch + timedelta(seconds=v) if isinstance(v, (int, float)) else _epoch
                for v in idx
            ]
        m = re.match(r"^(\d+)\s*([A-Za-zµ]+)$", str(freq).strip())
        if not m:
            raise ValueError(f"Invalid frequency: {freq}")
        n, unit = int(m.group(1)), m.group(2)
        unit_map = {
            "s": timedelta(seconds=1),
            "sec": timedelta(seconds=1),
            "second": timedelta(seconds=1),
            "seconds": timedelta(seconds=1),
            "min": timedelta(minutes=1),
            "T": timedelta(minutes=1),
            "m": timedelta(minutes=1),
            "h": timedelta(hours=1),
            "H": timedelta(hours=1),
            "hr": timedelta(hours=1),
            "hour": timedelta(hours=1),
            "hours": timedelta(hours=1),
            "d": timedelta(days=1),
            "D": timedelta(days=1),
            "day": timedelta(days=1),
            "days": timedelta(days=1),
            "w": timedelta(weeks=1),
            "W": timedelta(weeks=1),
            "week": timedelta(weeks=1),
            "weeks": timedelta(weeks=1),
        }
        if unit not in unit_map:
            raise ValueError(f"Invalid frequency: {freq}")
        delta = unit_map[unit] * n

        # 目标网格 = 首个索引点 + 目标步长（主流库 3.1.1 语义）
        start = idx[0]
        if normalize:
            start = start.replace(hour=0, minute=0, second=0, microsecond=0)
        end = idx[-1]
        target_idx = [start]
        while target_idx[-1] + delta <= end:
            target_idx.append(target_idx[-1] + delta)

        # 对每一列，按网格位置映射值（命中原索引的网格点取原值，新点为 None）
        # 非 datetime 原索引：类型不匹配 → 无命中（主流库 3.1.1 行为）
        pos = {v: i for i, v in enumerate(idx)} if is_dt_idx else {}
        new_data: Dict[str, list] = {}
        for c in self._columns:
            col_vals = self._inner.get_column(c).values
            new_data[c] = [col_vals[pos[g]] if g in pos else None for g in target_idx]

        df = DataFrame(new_data)
        df._index = list(target_idx)
        if fill_value is not None:
            df = df.fillna(fill_value)
        if method == "ffill":
            df = df.ffill()
        elif method == "bfill":
            df = df.bfill()
        return df

    def tz_localize(
        self, tz, axis: int = 0, level=None, copy=no_default_true,
        ambiguous: str = "raise", nonexistent: str = "raise",
    ) -> "DataFrame":
        """将 tz-naive 的 datetime 索引本地化为时区感知。

        :param tz: 时区字符串 (如 'Asia/Shanghai', 'UTC', 'US/Eastern')
        :param axis: 0=行索引, 1=列索引
        :param level: 多级索引层级
        :param copy: 是否返回副本
        :return: DataFrame
        """
        from datetime import datetime

        if axis == 0:
            # 尝试解析时区
            tzinfo = self._parse_timezone(tz)

            # 检查索引是否已经是时区感知的
            if self._index and any(
                isinstance(v, datetime) and v.tzinfo is not None for v in self._index
            ):
                raise TypeError("Index is already tz-aware. Use tz_convert instead.")

            # 本地化 index
            new_index = []
            for v in self._index:
                if isinstance(v, datetime):
                    new_index.append(v.replace(tzinfo=tzinfo))
                elif isinstance(v, str):
                    try:
                        dt = datetime.fromisoformat(v)
                        new_index.append(dt.replace(tzinfo=tzinfo))
                    except (ValueError, TypeError):
                        new_index.append(v)
                else:
                    new_index.append(v)

            new_data = {
                c: self._inner.get_column(c).values for c in self._columns
            }
            df = DataFrame(new_data)
            df._index = new_index
            return df
        else:
            # axis == 1: 列索引 (不常用)
            return self.copy() if copy else self

    def tz_convert(
        self, tz, axis: int = 0, level=None, copy=no_default_true
    ) -> "DataFrame":
        """将 tz-aware 的 datetime 索引转换为另一个时区。

        :param tz: 目标时区字符串 (如 'Asia/Shanghai', 'UTC', 'US/Eastern')
        :param axis: 0=行索引, 1=列索引
        :param level: 多级索引层级
        :param copy: 是否返回副本
        :return: DataFrame
        """
        from datetime import datetime

        if axis == 0:
            # 检查索引是否是时区感知的
            has_tz = any(
                isinstance(v, datetime) and v.tzinfo is not None for v in self._index
            )
            if not has_tz:
                raise TypeError("Index is not tz-aware. Use tz_localize first.")

            tzinfo = self._parse_timezone(tz)

            # 转换时区 - 使用列表推导式替代显式 for 循环
            new_index = [
                (
                    v.astimezone(tzinfo)
                    if isinstance(v, datetime) and v.tzinfo is not None
                    else v
                )
                for v in self._index
            ]

            new_data = {
                c: self._inner.get_column(c).values for c in self._columns
            }
            df = DataFrame(new_data)
            df._index = new_index
            return df
        else:
            return self.copy() if copy else self

    @staticmethod
    def _parse_timezone(tz: str):
        """解析时区字符串为 tzinfo 对象。"""
        from datetime import timedelta as td
        from datetime import timezone

        if tz is None:
            return None

        # 尝试固定偏移量格式: +08:00, -05:00, UTC+8 等
        tz = str(tz).strip()

        if tz.upper() == "UTC":
            return timezone.utc

        # 尝试 UTC+X 或 UTC-X 格式
        if tz.upper().startswith("UTC"):
            offset_str = tz[3:].strip()
            try:
                hours = float(offset_str)
                return timezone(td(hours=hours))
            except ValueError:
                pass

        # 尝试 +HH:MM 或 -HH:MM 格式
        if tz.startswith("+") or tz.startswith("-"):
            try:
                # Parse +08:00 format
                sign = 1 if tz.startswith("+") else -1
                parts = tz[1:].split(":")
                hours = int(parts[0])
                minutes = int(parts[1]) if len(parts) > 1 else 0
                return timezone(td(hours=sign * hours, minutes=sign * minutes))
            except (ValueError, IndexError):
                pass

        # 尝试使用 pytz (如果可用)
        try:
            import pytz

            return pytz.timezone(tz)
        except ImportError:
            pass

        # 尝试使用 zoneinfo (Python 3.9+)
        try:
            from zoneinfo import ZoneInfo

            return ZoneInfo(tz)
        except (ImportError, Exception):
            pass

        raise ValueError(f"Unable to parse timezone: {tz!r}")

    def between_time(
        self,
        start_time,
        end_time,
        inclusive: str = "both",
        axis=None,
    ) -> "DataFrame":
        """选择一天中特定时间段内的值。

        :param start_time: 起始时间 (datetime.time 或 str 如 '09:00:00')
        :param end_time: 结束时间
        :param include_start: 是否包含起始时间
        :param include_end: 是否包含结束时间
        :param axis: 0=行, 1=列
        :return: DataFrame
        """
        from datetime import datetime, time

        # 解析 start_time / end_time
        if isinstance(start_time, str):
            start_time = time.fromisoformat(start_time)
        if isinstance(end_time, str):
            end_time = time.fromisoformat(end_time)
        if axis is None:
            axis = 0

        if axis == 0:
            indices = []
            for i in range(self._nrows):
                idx_val = self._index[i]

                # 提取时间部分
                if isinstance(idx_val, datetime):
                    t = idx_val.time()
                elif isinstance(idx_val, str):
                    try:
                        t = datetime.fromisoformat(idx_val).time()
                    except (ValueError, TypeError):
                        continue
                else:
                    continue

                # 判断是否在时间范围内 (主流库 inclusive: both/left/right/neither)
                if inclusive == "both":
                    in_range = start_time <= t <= end_time
                elif inclusive == "left":
                    in_range = start_time <= t < end_time
                elif inclusive == "right":
                    in_range = start_time < t <= end_time
                else:
                    in_range = start_time < t < end_time

                if in_range:
                    indices.append(i)

            col_cache = {c: self._inner.get_column(c).values for c in self._columns}
            new_data = {c: [col_cache[c][i] for i in indices] for c in self._columns}
            return DataFrame(new_data)
        else:
            # axis == 1: 不常用
            return self.copy()

    def at_time(self, time, asof: bool = False, axis=None) -> "DataFrame":
        """选择一天中特定时间点的值。

        :param time: 目标时间 (datetime.time 或 str 如 '09:00:00')
        :param axis: 0=行, 1=列
        :return: DataFrame
        """
        from datetime import datetime
        from datetime import time as dt_time

        if isinstance(time, str):
            time = dt_time.fromisoformat(time)
        if axis is None:
            axis = 0

        if axis == 0:
            indices = []
            for i in range(self._nrows):
                idx_val = self._index[i]

                if isinstance(idx_val, datetime):
                    t = idx_val.time()
                elif isinstance(idx_val, str):
                    try:
                        t = datetime.fromisoformat(idx_val).time()
                    except (ValueError, TypeError):
                        continue
                else:
                    continue

                if t == time:
                    indices.append(i)

            col_cache = {c: self._inner.get_column(c).values for c in self._columns}
            new_data = {c: [col_cache[c][i] for i in indices] for c in self._columns}
            return DataFrame(new_data)
        else:
            return self.copy()

    # ---------- v2.0.0: 累计操作 ----------

    def cumsum(
        self,
        axis: int = 0,
        skipna: bool = True,
        numeric_only: bool = False,
        **kwargs,
    ) -> "DataFrame":
        """返回每列的累计和 (主流库 3.x 签名，initial 参数已随主流库移除)。

        :param axis: 0=列方向, 1=行方向
        :param skipna: 是否跳过 NaN
        :param numeric_only: 是否仅计算数值列 (占位)
        """
        if kwargs:
            raise TypeError(
                f"cumsum() got an unexpected keyword argument '{next(iter(kwargs))}'"
            )
        if axis == 0:
            # 复用 Series.cumsum 的优化实现，避免重复循环
            new_data = {
                c: list(self[c].cumsum(skipna=skipna).values) for c in self._columns
            }
            return DataFrame(new_data)
        else:
            # 行向累加（避免双转置经 D.T 列 str 化传染索引，对齐 主流库 3.1.1）
            cols = self._columns
            new_data: Dict[str, list] = {c: [] for c in cols}
            for i in range(self._nrows):
                row = [self._inner.get_column(c).values[i] for c in cols]
                acc = None
                dead = not skipna
                out = []
                for v in row:
                    if v is None:
                        if skipna:
                            out.append(None)
                        else:
                            dead = True
                            out.append(None)
                    elif dead:
                        out.append(None)
                    else:
                        acc = v if acc is None else acc + v
                        out.append(acc)
                for j, c in enumerate(cols):
                    new_data[c].append(out[j])
            return DataFrame(new_data, index=self._index)

    def cumprod(
        self,
        axis: int = 0,
        skipna: bool = True,
        numeric_only: bool = False,
        **kwargs,
    ) -> "DataFrame":
        """返回每列的累计积 (主流库 3.x 签名)。

        :param axis: 0=列方向, 1=行方向
        :param skipna: 是否跳过 NaN
        :param numeric_only: 是否仅计算数值列 (占位)
        """
        if kwargs:
            raise TypeError(
                f"cumprod() got an unexpected keyword argument '{next(iter(kwargs))}'"
            )
        if axis == 0:
            new_data = {
                c: list(self[c].cumprod(skipna=skipna).values) for c in self._columns
            }
            return DataFrame(new_data)
        else:
            # 行向累乘（避免双转置经 D.T 列 str 化传染索引，对齐 主流库 3.1.1）
            cols = self._columns
            new_data: Dict[str, list] = {c: [] for c in cols}
            for i in range(self._nrows):
                row = [self._inner.get_column(c).values[i] for c in cols]
                acc = None
                dead = not skipna
                out = []
                for v in row:
                    if v is None:
                        if skipna:
                            out.append(None)
                        else:
                            dead = True
                            out.append(None)
                    elif dead:
                        out.append(None)
                    else:
                        acc = v if acc is None else acc * v
                        out.append(acc)
                for j, c in enumerate(cols):
                    new_data[c].append(out[j])
            return DataFrame(new_data, index=self._index)

    def cummax(
        self,
        axis: int = 0,
        skipna: bool = True,
        numeric_only: bool = False,
        **kwargs,
    ) -> "DataFrame":
        """返回每列的累计最大值 (主流库 3.x 签名)。

        :param axis: 0=列方向, 1=行方向
        :param skipna: 是否跳过 NaN
        :param numeric_only: 是否仅计算数值列 (占位)
        """
        if kwargs:
            raise TypeError(
                f"cummax() got an unexpected keyword argument '{next(iter(kwargs))}'"
            )
        if axis == 0:
            new_data = {
                c: list(self[c].cummax(skipna=skipna).values) for c in self._columns
            }
            return DataFrame(new_data)
        else:
            # 行向累计最大（避免双转置经 D.T 列 str 化传染索引，对齐 主流库 3.1.1）
            cols = self._columns
            new_data: Dict[str, list] = {c: [] for c in cols}
            for i in range(self._nrows):
                row = [self._inner.get_column(c).values[i] for c in cols]
                acc = None
                out = []
                for v in row:
                    if v is None:
                        out.append(None)
                    else:
                        acc = v if acc is None else max(acc, v)
                        out.append(acc)
                for j, c in enumerate(cols):
                    new_data[c].append(out[j])
            return DataFrame(new_data, index=self._index)

    def cummin(
        self,
        axis: int = 0,
        skipna: bool = True,
        numeric_only: bool = False,
        **kwargs,
    ) -> "DataFrame":
        """返回每列的累计最小值 (主流库 3.x 签名)。

        :param axis: 0=列方向, 1=行方向
        :param skipna: 是否跳过 NaN
        :param numeric_only: 是否仅计算数值列 (占位)
        """
        if kwargs:
            raise TypeError(
                f"cummin() got an unexpected keyword argument '{next(iter(kwargs))}'"
            )
        if axis == 0:
            new_data = {
                c: list(self[c].cummin(skipna=skipna).values) for c in self._columns
            }
            return DataFrame(new_data)
        else:
            # 行向累计最小（避免双转置经 D.T 列 str 化传染索引，对齐 主流库 3.1.1）
            cols = self._columns
            new_data: Dict[str, list] = {c: [] for c in cols}
            for i in range(self._nrows):
                row = [self._inner.get_column(c).values[i] for c in cols]
                acc = None
                out = []
                for v in row:
                    if v is None:
                        out.append(None)
                    else:
                        acc = v if acc is None else min(acc, v)
                        out.append(acc)
                for j, c in enumerate(cols):
                    new_data[c].append(out[j])
            return DataFrame(new_data, index=self._index)

    # ---------- v2.0.0: 时序操作 ----------

    def shift(
        self,
        periods: int = 1,
        freq=None,
        axis: int = 0,
        fill_value=no_default,
        suffix=None,
    ) -> "DataFrame":
        """将数据按行/列平移 (主流库 3.x 签名)。

        :param periods: 平移的步数 (正数向下/右, 负数向上/左)
        :param freq: 按频率平移索引 (datetime 索引, 未实现)
        :param axis: 0=行方向, 1=列方向
        :param fill_value: 平移空位填充值 (默认 None/NaN)
        :param suffix: axis=1 平移后缀 (占位)
        """
        if fill_value is no_default:
            fill_value = None
        if freq is not None:
            raise NotImplementedError("shift: freq is not supported")
        if axis == 0:
            new_data = {}
            for c in self._columns:
                vals = self._inner.get_column(c).values
                if periods >= 0:
                    shifted = ([fill_value] * periods) + vals[: len(vals) - periods]
                else:
                    p = -periods
                    shifted = vals[p:] + ([fill_value] * p)
                new_data[c] = shifted
            return DataFrame(new_data)
        else:
            # 主流库 3.1.1: axis=1 行向平移（直接行向实现，避免双转置经 D.T 列 str 化）
            fill = None if fill_value is no_default else fill_value
            cols = self._columns
            new_data: Dict[str, list] = {c: [] for c in cols}
            for i in range(self._nrows):
                row = [self._inner.get_column(c).values[i] for c in cols]
                if periods >= 0:
                    shifted = ([fill] * periods) + row[: len(row) - periods]
                else:
                    p = -periods
                    shifted = row[p:] + ([fill] * p)
                for j, c in enumerate(cols):
                    new_data[c].append(shifted[j])
            return DataFrame(new_data, index=self._index)

    def diff(self, periods: int = 1, axis: int = 0) -> "DataFrame":
        """计算每列的差分。

        :param periods: 差分步数
        :param axis: 0=列方向, 1=行方向
        """
        if axis == 0:
            # 复用 Series.diff 的优化实现（切片 + 列表推导式）
            new_data = {c: list(self[c].diff(periods).values) for c in self._columns}
            return DataFrame(new_data)
        else:
            # 行向差分（避免双转置经 D.T 列 str 化传染索引，对齐 主流库 3.1.1）
            cols = self._columns
            new_data: Dict[str, list] = {c: [] for c in cols}
            for i in range(self._nrows):
                row = [self._inner.get_column(c).values[i] for c in cols]
                out = []
                for j in range(len(row)):
                    src = j - periods
                    if src < 0 or row[j] is None or row[src] is None:
                        out.append(None)
                    else:
                        out.append(row[j] - row[src])
                for j, c in enumerate(cols):
                    new_data[c].append(out[j])
            return DataFrame(new_data, index=self._index)

    def pct_change(
        self,
        periods: int = 1,
        fill_method: Optional[str] = None,
        freq=None,
        **kwargs,
    ) -> "DataFrame":
        """计算每列的百分比变化 (主流库 3.x 签名)。

        :param periods: 差分步数
        :param fill_method: 预填充方法 (默认 None: 不填充, 缺失传播)
        :param freq: 占位 (传入非 None 时抛 NotImplementedError)
        """
        # 主流库 3.1.1: 额外参数透传 shift（如 limit → NDFrame.shift() TypeError）
        if kwargs:
            self.shift(periods, **kwargs)
        new_data = {
            c: list(self[c].pct_change(periods, fill_method, freq, **kwargs).values)
            for c in self._columns
        }
        return DataFrame(new_data)

    # ---------- v2.0.0: 统计方法 ----------

    def rank(
        self,
        axis: int = 0,
        method: str = "average",
        numeric_only: bool = False,
        na_option: str = "keep",
        ascending: bool = True,
        pct: bool = False,
    ) -> "DataFrame":
        """计算每列的排名 (主流库 3.x 签名)。

        :param axis: 0=列方向, 1=行方向
        :param method: 'average'/'min'/'max'/'first'/'dense'
        :param numeric_only: 是否仅计算数值列
        :param na_option: 'keep'/'drop' NA 保持 NA；'top'/'bottom' NA 给极值秩
        :param ascending: 是否升序
        :param pct: 是否返回百分比秩
        """
        if axis == 0:
            if numeric_only:
                cols = [
                    c
                    for c in self._columns
                    if self._inner.get_column(c).dtype in ("int64", "float64", "bool")
                ]
            else:
                cols = list(self._columns)
            new_data = {}
            for c in cols:
                vals = self._inner.get_column(c).values
                # 建立 (value, original_index) 对，排除 None
                indexed = [(v, i) for i, v in enumerate(vals) if v is not None]
                if not indexed:
                    new_data[c] = [None] * len(vals)
                    continue
                # 排序
                indexed.sort(key=lambda x: x[0], reverse=not ascending)
                ranks = [None] * len(vals)
                if method == "dense":
                    rank = 0
                    prev = None
                    for v, i in indexed:
                        if prev is None or v != prev:
                            rank += 1
                        ranks[i] = rank
                        prev = v
                elif method == "min":
                    rank = 0
                    for j, (v, i) in enumerate(indexed):
                        if j == 0 or v != indexed[j - 1][0]:
                            ranks[i] = j + 1
                        else:
                            ranks[i] = ranks[indexed[j - 1][1]]
                elif method == "max":
                    # 先计算 min，再按组替换
                    min_ranks = [None] * len(vals)
                    for j, (v, i) in enumerate(indexed):
                        if j == 0 or v != indexed[j - 1][0]:
                            min_ranks[i] = j + 1
                        else:
                            min_ranks[i] = min_ranks[indexed[j - 1][1]]
                    # 反向遍历替换为 max
                    for j in range(len(indexed) - 1, -1, -1):
                        v, i = indexed[j]
                        if j == len(indexed) - 1 or v != indexed[j + 1][0]:
                            ranks[i] = j + 1
                        else:
                            ranks[i] = ranks[indexed[j + 1][1]]
                elif method == "first":
                    for j, (v, i) in enumerate(indexed):
                        ranks[i] = j + 1
                else:  # average
                    group_start = 0
                    for j in range(1, len(indexed) + 1):
                        if (
                            j == len(indexed)
                            or indexed[j][0] != indexed[group_start][0]
                        ):
                            n = j - group_start
                            avg_rank = group_start + 1 + (n - 1) / 2.0
                            for k in range(group_start, j):
                                ranks[indexed[k][1]] = avg_rank
                            group_start = j
                # na_option: 'top'/'bottom' 给 NA 极值秩，'keep'/'drop' 保持 None (主流库 3.x)
                # 'top': NA 取秩 1，有效值秩 +1；'bottom': NA 取秩 n+1，有效值不变
                if na_option == "top":
                    for i, r in enumerate(ranks):
                        ranks[i] = 1 if r is None else r + 1
                elif na_option == "bottom":
                    for i, r in enumerate(ranks):
                        if r is None:
                            ranks[i] = len(indexed) + 1
                if pct:
                    n_valid = len(indexed)
                    ranks = [r / n_valid if r is not None else None for r in ranks]
                new_data[c] = ranks
            return DataFrame(new_data)
        else:
            # 主流库 3.1.1: axis=1 按行排名（直接行向实现，避免双转置经 D.T 列 str 化）
            cols = (
                [
                    c
                    for c in self._columns
                    if self._inner.get_column(c).dtype in ("int64", "float64", "bool")
                ]
                if numeric_only
                else list(self._columns)
            )
            col_cache = self._cache_columns(cols)
            new_data = {c: [] for c in cols}
            for i in range(self._nrows):
                vals = [col_cache[c][i] for c in cols]
                indexed = [(v, j) for j, v in enumerate(vals) if v is not None]
                indexed.sort(key=lambda x: x[0], reverse=not ascending)
                row_ranks = [None] * len(vals)
                if method == "dense":
                    rank = 0
                    prev = None
                    for v, j in indexed:
                        if prev is None or v != prev:
                            rank += 1
                        row_ranks[j] = rank
                        prev = v
                elif method == "min":
                    rank = 0
                    for j, (v, j2) in enumerate(indexed):
                        if j == 0 or v != indexed[j - 1][0]:
                            row_ranks[j2] = j + 1
                        else:
                            row_ranks[j2] = row_ranks[indexed[j - 1][1]]
                elif method == "max":
                    min_ranks = [None] * len(vals)
                    for j, (v, j2) in enumerate(indexed):
                        if j == 0 or v != indexed[j - 1][0]:
                            min_ranks[j2] = j + 1
                        else:
                            min_ranks[j2] = min_ranks[indexed[j - 1][1]]
                    for j in range(len(indexed) - 1, -1, -1):
                        v, j2 = indexed[j]
                        if j == len(indexed) - 1 or v != indexed[j + 1][0]:
                            row_ranks[j2] = j + 1
                        else:
                            row_ranks[j2] = row_ranks[indexed[j + 1][1]]
                elif method == "first":
                    for j, (v, j2) in enumerate(indexed):
                        row_ranks[j2] = j + 1
                else:  # average
                    group_start = 0
                    for j in range(1, len(indexed) + 1):
                        if j == len(indexed) or indexed[j][0] != indexed[group_start][0]:
                            ngrp = j - group_start
                            avg_rank = group_start + 1 + (ngrp - 1) / 2.0
                            for k in range(group_start, j):
                                row_ranks[indexed[k][1]] = avg_rank
                            group_start = j
                if na_option == "top":
                    for j, r in enumerate(row_ranks):
                        row_ranks[j] = 1 if r is None else r + 1
                elif na_option == "bottom":
                    for j, r in enumerate(row_ranks):
                        if r is None:
                            row_ranks[j] = len(indexed) + 1
                if pct:
                    n_valid = len(indexed)
                    row_ranks = [
                        r / n_valid if r is not None else None for r in row_ranks
                    ]
                for j, c in enumerate(cols):
                    new_data[c].append(row_ranks[j])
            return DataFrame(new_data, index=self._index)

    def quantile(
        self,
        q=0.5,
        axis: int = 0,
        numeric_only: bool = False,
        interpolation: str = "linear",
        method: str = "single",
    ) -> "Series":
        """计算每列的分位数 (主流库 3.x 签名)。

        :param q: 分位数 (0-1) 或 list
        :param axis: 0=列方向, 1=行方向
        :param numeric_only: 是否仅计算数值列 (占位)
        :param interpolation: 插值方法 (占位, 默认 linear)
        :param method: 执行方法 (占位)
        """
        from .series import Series

        if axis == 0 and not isinstance(q, (list, tuple)):
            # 单个分位数 + axis=0：Rust 列并行一次计算所有列
            all_vals = list(self._inner.par_quantile_all(q))
            return Series(dict(zip(self._columns, all_vals)))
        if axis == 0:
            q_list = list(q)

            def _interp(qv, vals):
                """线性插值计算单个分位数。"""
                pos = qv * (len(vals) - 1)
                lo = int(pos)
                hi = min(lo + 1, len(vals) - 1)
                return vals[lo] + (vals[hi] - vals[lo]) * (pos - lo)

            def _quantiles(vals):
                if not vals:
                    return [None] * len(q_list)
                vals.sort()
                return [_interp(qv, vals) for qv in q_list]

            new_data = {
                c: _quantiles(
                    [v for v in self._inner.get_column(c).values if v is not None]
                )
                for c in self._columns
            }
            if len(q_list) == 1:
                return Series({c: new_data[c][0] for c in self._columns})
            return DataFrame(dict((c, new_data[c]) for c in self._columns))
        else:
            return self.T.quantile(q, axis=0)

    def mode(self, axis: int = 0, numeric_only: bool = False, dropna: bool = True) -> "DataFrame":
        """计算每列的众数。

        :param axis: 0=列方向, 1=行方向
        :param dropna: 是否忽略 NaN
        """
        if axis == 0:
            if numeric_only:
                cols = [
                    c
                    for c in self._columns
                    if self._inner.get_column(c).dtype in ("int64", "float64", "bool")
                ]
            else:
                cols = list(self._columns)
            new_data = {}
            for c in cols:
                vals = self._inner.get_column(c).values
                if dropna:
                    vals = [v for v in vals if v is not None]
                from collections import Counter

                cnt = Counter(vals)
                max_count = max(cnt.values()) if cnt else 0
                # 对齐 主流库：多众数按升序排列
                modes = sorted(k for k, v in cnt.items() if v == max_count)
                new_data[c] = modes if modes else [None]
            # 对齐长度
            max_len = max(len(v) for v in new_data.values()) if new_data else 0
            for c in new_data:
                if len(new_data[c]) < max_len:
                    new_data[c].extend([None] * (max_len - len(new_data[c])))
            return DataFrame(new_data)
        else:
            # 对齐 主流库：axis=1 按行求众数，每行输出该行众数列表（升序，
            # 不足宽度补 NaN），行索引保留
            from collections import Counter

            col_vals = [self._inner.get_column(c).values for c in self._columns]
            rows_modes = []
            for i in range(len(self)):
                vals = [cv[i] for cv in col_vals]
                if dropna:
                    vals = [v for v in vals if v is not None]
                cnt = Counter(vals)
                max_count = max(cnt.values()) if cnt else 0
                modes = sorted(
                    k
                    for k, v in cnt.items()
                    if v == max_count and k is not None
                )
                rows_modes.append(modes)
            max_len = max((len(m) for m in rows_modes), default=0)
            data = {}
            for j in range(max_len):
                data[j] = [
                    m[j] if j < len(m) else float("nan") for m in rows_modes
                ]
            return DataFrame(data, index=list(self._index) if self._index else None)

    def skew(
        self,
        *,
        axis: int = 0, skipna: bool = True, numeric_only: bool = False, **kwargs
    ) -> "Series":
        """计算每列的偏度 (主流库 3.x 签名)。

        :param axis: 0=列方向, 1=行方向
        :param skipna: 是否跳过 NaN
        :param numeric_only: 是否仅计算数值列
        """
        from .series import Series

        if axis == 0:
            if numeric_only:
                cols = [
                    c
                    for c in self._columns
                    if self._inner.get_column(c).dtype in ("int64", "float64", "bool")
                ]
            else:
                cols = list(self._columns)
                # 主流库 3.1.1: 字符串列直接报错（numeric_only 默认 False）
                for c in cols:
                    if self._inner.get_column(c).dtype in ("str", "object"):
                        raise TypeError(
                            "Cannot perform reduction 'skew' with string dtype"
                        )
            result = {}
            for c in cols:
                vals = self._inner.get_column(c).values
                if skipna:
                    vals = [v for v in vals if v is not None]
                n = len(vals)
                if n < 3:
                    result[c] = None
                    continue
                mean = sum(vals) / n
                m2 = sum((v - mean) ** 2 for v in vals)
                m3 = sum((v - mean) ** 3 for v in vals)
                if m2 == 0:
                    result[c] = None
                else:
                    # 主流库 3.1.1: 调整 Fisher-Pearson G1 = n·√(n-1)/(n-2)·m3/m2^1.5
                    result[c] = (n * (n - 1) ** 0.5 / (n - 2)) * m3 / (m2**1.5)
            return Series(result)
        else:
            return self.T.skew(axis=0, skipna=skipna, numeric_only=numeric_only)

    def kurt(
        self,
        *,
        axis: int = 0, skipna: bool = True, numeric_only: bool = False, **kwargs
    ) -> "Series":
        """计算每列的峰度 (Fisher + 无偏，主流库 3.x 对齐)。

        :param axis: 0=列方向, 1=行方向
        :param skipna: 是否跳过 NaN
        :param numeric_only: 是否仅计算数值列
        """
        if kwargs:
            raise TypeError(
                f"kurt() got an unexpected keyword argument {next(iter(kwargs))!r}"
            )
        from .series import Series

        if axis != 0:
            return self.T.kurt(axis=0, skipna=skipna, numeric_only=numeric_only)
        if numeric_only:
            cols = [
                c
                for c in self._columns
                if self._inner.get_column(c).dtype in ("int64", "float64", "bool")
            ]
        else:
            cols = list(self._columns)
            # 字符串/对象列：主流库 3.x 直接报错 (numeric_only 默认 False)
            for c in cols:
                if self._inner.get_column(c).dtype in ("str", "object"):
                    raise TypeError(
                        f"Cannot perform reduction 'kurt' with "
                        f"{self._inner.get_column(c).dtype} dtype"
                    )
        result = {}
        for c in cols:
            vals = self._inner.get_column(c).values
            if skipna:
                vals = [v for v in vals if v is not None]
            result[c] = Series(vals).kurt(skipna=skipna)
        return Series(result)

    def kurtosis(
        self,
        *,
        axis: int = 0,
        skipna: bool = True,
        numeric_only: bool = False,
        **kwargs,
    ) -> "Series":
        """kurt() 的别名 (主流库 对齐)。"""
        return self.kurt(axis=axis, skipna=skipna, numeric_only=numeric_only)

    def mad(self, axis: int = 0, skipna: bool = True) -> "Series":
        """计算每列的平均绝对偏差 (Mean Absolute Deviation)。

        :param axis: 0=列方向, 1=行方向
        :param skipna: 是否跳过 NaN
        """
        from .series import Series

        if axis == 0:
            result = {}
            for c in self._columns:
                vals = self._inner.get_column(c).values
                if skipna:
                    vals = [v for v in vals if v is not None]
                if not vals:
                    result[c] = None
                    continue
                mean = sum(vals) / len(vals)
                result[c] = sum(abs(v - mean) for v in vals) / len(vals)
            return Series(result)
        else:
            return self.T.mad(axis=0, skipna=skipna)

    def idxmax(self, axis: int = 0, skipna: bool = True, numeric_only: bool = False) -> "Series":
        """返回每列最大值所在的索引。

        :param axis: 0=列方向, 1=行方向
        :param skipna: 是否跳过 NaN
        """
        from .series import Series

        if axis == 0:
            if numeric_only:
                cols = [
                    c
                    for c in self._columns
                    if self._inner.get_column(c).dtype in ("int64", "float64", "bool")
                ]
            else:
                cols = list(self._columns)
            result = {}
            for c in cols:
                vals = self._inner.get_column(c).values
                best_idx = None
                best_val = None
                for i, v in enumerate(vals):
                    if skipna and v is None:
                        continue
                    if best_val is None or v > best_val:
                        best_val = v
                        best_idx = (
                            self._index[i]
                            if self._index and i < len(self._index)
                            else i
                        )
                result[c] = best_idx
            return Series(result)
        else:
            # 主流库 3.1.1: axis=1 返回每行最大值的列名（直接行向实现，避免双转置经 D.T 列 str 化）
            cols = self._columns
            result_vals = []
            for i in range(self._nrows):
                best_col = None
                best_val = None
                for c in cols:
                    v = self._inner.get_column(c).values[i]
                    if skipna and v is None:
                        continue
                    if best_val is None or v > best_val:
                        best_val = v
                        best_col = c
                result_vals.append(best_col)
            idx = (
                list(self._index)
                if self._index and self._nrows == len(self._index)
                else list(range(self._nrows))
            )
            return Series(result_vals, index=idx)

    def idxmin(self, axis: int = 0, skipna: bool = True, numeric_only: bool = False) -> "Series":
        """返回每列最小值所在的索引。

        :param axis: 0=列方向, 1=行方向
        :param skipna: 是否跳过 NaN
        """
        from .series import Series

        if axis == 0:
            if numeric_only:
                cols = [
                    c
                    for c in self._columns
                    if self._inner.get_column(c).dtype in ("int64", "float64", "bool")
                ]
            else:
                cols = list(self._columns)
            result = {}
            for c in cols:
                vals = self._inner.get_column(c).values
                best_idx = None
                best_val = None
                for i, v in enumerate(vals):
                    if skipna and v is None:
                        continue
                    if best_val is None or v < best_val:
                        best_val = v
                        best_idx = (
                            self._index[i]
                            if self._index and i < len(self._index)
                            else i
                        )
                result[c] = best_idx
            return Series(result)
        else:
            # 主流库 3.1.1: axis=1 返回每行最小值的列名（直接行向实现，避免双转置经 D.T 列 str 化）
            cols = self._columns
            result_vals = []
            for i in range(self._nrows):
                best_col = None
                best_val = None
                for c in cols:
                    v = self._inner.get_column(c).values[i]
                    if skipna and v is None:
                        continue
                    if best_val is None or v < best_val:
                        best_val = v
                        best_col = c
                result_vals.append(best_col)
            idx = (
                list(self._index)
                if self._index and self._nrows == len(self._index)
                else list(range(self._nrows))
            )
            return Series(result_vals, index=idx)

    def value_counts(
        self,
        subset=None,
        normalize: bool = False,
        sort: bool = True,
        ascending: bool = False,
        dropna: bool = True,
    ) -> "Series":
        """统计每行组合的出现次数。

        :param subset: 要统计的列名列表 (None 表示所有列)
        :param normalize: 是否返回比例而非计数 (默认 False)
        :param sort: 是否按计数排序 (默认 True)
        :param ascending: 是否升序排序 (默认 False，即降序)
        :param dropna: 是否排除包含 NaN 的行 (默认 True)
        :return: Series，索引为每行值的 tuple
        """
        from collections import Counter

        from .series import Series

        # 确定要统计的列
        if subset is None:
            cols = list(self._columns)
        else:
            if isinstance(subset, str):
                subset = [subset]
            cols = list(subset)

        # 收集每行作为 tuple
        col_values = {c: self._inner.get_column(c).values for c in cols}
        rows: list = []
        for i in range(self._nrows):
            row_tuple = tuple(col_values[c][i] for c in cols)
            if dropna:
                # 排除包含 None 或 NaN 的行
                has_na = False
                for v in row_tuple:
                    if v is None:
                        has_na = True
                        break
                    try:
                        if v != v:  # type: ignore[operator]
                            has_na = True
                            break
                    except TypeError:
                        pass
                if has_na:
                    continue
            rows.append(row_tuple)

        # 计数
        counter = Counter(rows)
        items = list(counter.items())

        # 排序
        if sort:
            items.sort(key=lambda x: x[1], reverse=not ascending)

        # 提取索引和计数
        index_tuples = [t for t, _ in items]
        counts = [c for _, c in items]

        # 归一化
        if normalize:
            total = sum(counts)
            counts = [c / total for c in counts]

        return Series(counts, index=index_tuples, name="count")

    # ---------- v2.0.0: 排序 ----------

    def sort_columns(self) -> "DataFrame":
        """按列名排序。"""
        return self.sort_index(axis=1)

    # ---------- v2.0.0: 转换 ----------

    def clip(
        self, lower=None, upper=None, *, axis=None, inplace: bool = False, **kwargs
    ) -> "DataFrame":
        """裁剪每列的值到指定范围 (主流库 3.x 签名)。

        :param lower: 下界
        :param upper: 上界
        :param axis: 0/None=列方向, 1=行方向
        :param inplace: 是否原地修改
        """
        if axis in (None, 0):
            # 主流库 3.1.1: list/tuple 边界按列广播（lower[c] 为第 c 列边界，长度=列数）
            lower_list = list(lower) if isinstance(lower, (list, tuple)) else None
            upper_list = list(upper) if isinstance(upper, (list, tuple)) else None

            # 快路径: 标量边界 → 逐列 Rust clip 内核（零穿越）。
            # 某列内核不支持（bool/object 等返回 None）或 list 边界 → 走下方 Python 路径
            if lower_list is None and upper_list is None and all(
                b is None
                or (isinstance(b, (int, float)) and not isinstance(b, bool))
                for b in (lower, upper)
            ):
                lo_f = None if lower is None else float(lower)
                hi_f = None if upper is None else float(upper)
                lo_int = lower is not None and isinstance(lower, int) and not isinstance(lower, bool)
                hi_int = upper is not None and isinstance(upper, int) and not isinstance(upper, bool)
                inner_cols = []
                for c in self._columns:
                    col = self._inner.get_column(c)
                    # int 列 + float 边界: 内核截断保留 int（主流库提升 float64）
                    # → 放弃整帧快路径，走下方 Python 路径
                    if col.dtype == "int64" and any(isinstance(b, float) for b in (lower, upper)):
                        break
                    r = col.clip(lo_f, hi_f, lo_int, hi_int)
                    if r is None:
                        break
                    inner_cols.append(r)
                if len(inner_cols) == len(self._columns):
                    result = DataFrame._from_inner(
                        _PyDataFrame(list(self._columns), inner_cols),
                        index=list(self._index) if self._index is not None else None,
                        src=self,
                    )
                    if inplace:
                        self.__dict__.update(result.__dict__)
                        return self
                    return result

            def _clip_val(v, c_idx):
                """单值裁剪：None 保持，否则按上下界裁剪（list 边界按列）。"""
                if v is None:
                    return None
                lo = lower_list[c_idx] if lower_list is not None else lower
                hi = upper_list[c_idx] if upper_list is not None else upper
                result = v
                if lo is not None and result < lo:
                    result = lo
                if hi is not None and result > hi:
                    result = hi
                return result

            new_data = {}
            for c_idx, c in enumerate(self._columns):
                new_data[c] = [
                    _clip_val(v, c_idx)
                    for v in self._inner.get_column(c).values
                ]
            result = DataFrame(new_data)
        else:
            result = self.T.clip(lower, upper, axis=0).T
        if inplace:
            self.__dict__.update(result.__dict__)
            return self
        return result

    def where(
        self,
        cond,
        other=no_default,
        *,
        inplace: bool = False,
        axis=None,
        level=None,
    ) -> "DataFrame":
        """条件取值：cond 为 True 保留原值，否则用 other 替换 (主流库 3.x 签名)。

        :param cond: bool DataFrame，或按列对齐的 bool 值容器
        :param other: 替换值（标量、Series、DataFrame、可调用），默认 NaN
        :param inplace: 是否原地修改
        """
        if other is no_default:
            other = float("nan")
        from .series import Series

        if isinstance(cond, DataFrame):
            # cond 是 DataFrame -> 按列对齐
            cond_cols = {c: cond[c].values for c in cond._columns if c in self._columns}
        elif isinstance(cond, Series):
            if axis == 1:
                # 主流库 3.1.1: axis=1 → cond 按列标签对齐（index=列名），整列 bool
                cidx = list(cond.index)
                cvals = cond.values
                cond_cols = {}
                for c in self._columns:
                    flag = cvals[cidx.index(c)] if c in cidx else False
                    # 各列行数相同：用 O(1) _nrows，不为 len 物化整列
                    cond_cols[c] = [flag] * self._nrows
            else:
                # cond 是 Series -> 广播到所有列 (主流库 语义)
                # 只物化一次、各列共享只读 list（原为每列物化一遍，N 列 = N 次全量转换）
                cond_vals = cond.values
                cond_cols = {c: cond_vals for c in self._columns}
        elif hasattr(cond, "keys"):
            cond_cols = {c: cond[c] for c in cond if c in self._columns}
        else:
            cond_cols = None  # 全表标量条件

        # 处理 other 的 callable 情况
        other_val = other(self) if callable(other) else other

        # 零穿越快路径：cond 为等长 bool Series + 标量 other → 逐列 Rust where_scalar（rayon），
        # 免 8M 级 Python 逐元素循环（1M x 8 列实测 295ms → ~20ms）
        if (
            axis is None
            and isinstance(other_val, (bool, int, float, str))
            and isinstance(cond, Series)
            and cond._dtype_str == "bool"
            and len(cond) == self._nrows
            # 内核仅处理基本类型列：object/dt/td/category 列是"存储-str + Python 缓存"双结构，
            # 内核替换会使 _col_object_values 缓存与存储不一致（_from_inner 会清空缓存）→ 回退 Python 路径
            and all(
                self._col_dtypes.get(c) in (None, "int64", "float64", "bool", "str")
                and c not in self._col_object_values
                for c in self._columns
            )
        ):
            # 整帧零穿越：单次 PyO3 穿越 + rayon 逐列并行（免逐列 get_column 深拷贝 + N 次穿越）
            r = self._inner.where_scalar(cond._inner, other_val)
            if r is None:
                # 混合 dtype 且部分列与标量不匹配 → 逐列内核（匹配的列仍走内核）
                series_list = []
                ok = True
                for c in self._columns:
                    r2 = self._inner.get_column(c).where_scalar(cond._inner, other_val)
                    if r2 is None:
                        ok = False
                        break
                    series_list.append(r2)
                if ok:
                    r = _PyDataFrame(list(self._columns), series_list)
            if r is not None:
                result = DataFrame._from_inner(
                    r,
                    index=list(self._index),
                    src=self,
                )
                if inplace:
                    self.__dict__.update(result.__dict__)
                    return None
                return result

        # object 列优先读原始 Python 对象缓存（Rust 侧存 str，直读会把未替换位的
        # 原始非 str 对象降级为字符串）
        obj_cache = self._col_object_values

        # 按列用列表推导式替代显式 for 循环
        if isinstance(other_val, DataFrame):
            # 逐列对齐替换
            new_data: Dict[str, list] = {}
            for c in self._columns:
                self_vals = obj_cache[c] if c in obj_cache else self._inner.get_column(c).values
                if cond_cols is None:
                    # cond 是可广播的 True/False 标量 -> 保持 cond 默认 True
                    mask_col = [
                        (
                            bool(cond)
                            if not hasattr(cond, "__len__")
                            else (
                                cond[i % len(cond)]
                                if hasattr(cond, "__getitem__")
                                else True
                            )
                        )
                        for i in range(len(self_vals))
                    ]
                else:
                    mask_col = cond_cols.get(c, [True] * len(self_vals))
                other_vals = (
                    other_val[c].values
                    if c in other_val._columns
                    else [None] * len(self_vals)
                )
                new_data[c] = [
                    v if m else ov for v, m, ov in zip(self_vals, mask_col, other_vals)
                ]
            return DataFrame(new_data, index=self._index)
        elif isinstance(other_val, dict):
            new_data = {}
            for c in self._columns:
                self_vals = obj_cache[c] if c in obj_cache else self._inner.get_column(c).values
                mask_col = (
                    cond_cols.get(c, [True] * len(self_vals))
                    if cond_cols
                    else [True] * len(self_vals)
                )
                fill_val = other_val.get(c, None)
                new_data[c] = [
                    v if m else fill_val for v, m in zip(self_vals, mask_col)
                ]
            result = DataFrame(new_data, index=self._index)
        else:
            # 标量替换
            new_data = {}
            for c in self._columns:
                self_vals = obj_cache[c] if c in obj_cache else self._inner.get_column(c).values
                if cond_cols is None:
                    if isinstance(cond, (Series, DataFrame)):
                        mask_col = (
                            cond.values
                            if isinstance(cond, Series)
                            else cond._inner.get_column(cond._columns[0]).values
                        )
                    else:
                        mask_col = [True] * len(self_vals)
                else:
                    mask_col = cond_cols.get(c, [True] * len(self_vals))
                new_data[c] = [
                    v if m else other_val for v, m in zip(self_vals, mask_col)
                ]
            result = DataFrame(new_data, index=self._index)
        if inplace:
            self.__dict__.update(result.__dict__)
            return None
        return result

    def mask(
        self,
        cond,
        other=no_default,
        *,
        inplace: bool = False,
        axis=None,
        level=None,
    ) -> "DataFrame":
        """where 的反义：cond 为 True 时替换为 other，否则保留原值 (主流库 3.x 签名)。

        :param other: 替换值，默认 NaN
        :param inplace: 是否原地修改
        """
        if other is no_default:
            other = float("nan")
        from .series import Series

        # 零穿越快路径：cond 为等长 bool Series + 标量 other → 逐列 Rust mask_scalar
        # （negate=true），免 _invert 的 1M Python 取反循环 + 逐元素替换循环
        if (
            axis is None
            and isinstance(other, (bool, int, float, str))
            and isinstance(cond, Series)
            and cond._dtype_str == "bool"
            and len(cond) == self._nrows
            # 内核仅处理基本类型列：object/dt/td/category 列是"存储-str + Python 缓存"双结构，
            # 内核替换会使 _col_object_values 缓存与存储不一致（_from_inner 会清空缓存）→ 回退 Python 路径
            and all(
                self._col_dtypes.get(c) in (None, "int64", "float64", "bool", "str")
                and c not in self._col_object_values
                for c in self._columns
            )
        ):
            # 整帧零穿越：单次 PyO3 穿越 + rayon 逐列并行（免 _invert 取反循环 + 逐列深拷贝）
            r = self._inner.mask_scalar(cond._inner, other)
            if r is None:
                # 混合 dtype 且部分列与标量不匹配 → 逐列内核（匹配的列仍走内核）
                series_list = []
                ok = True
                for c in self._columns:
                    r2 = self._inner.get_column(c).mask_scalar(cond._inner, other)
                    if r2 is None:
                        ok = False
                        break
                    series_list.append(r2)
                if ok:
                    r = _PyDataFrame(list(self._columns), series_list)
            if r is not None:
                result = DataFrame._from_inner(
                    r,
                    index=list(self._index),
                    src=self,
                )
                if inplace:
                    self.__dict__.update(result.__dict__)
                    return None
                return result

        def _invert(c):
            """取反条件（支持 Series/DataFrame/list）。"""
            if isinstance(c, DataFrame):
                inv_data = {col: [not m for m in c[col].values] for col in c._columns}
                return DataFrame(inv_data, index=c._index)
            if isinstance(c, Series):
                return Series([not m for m in c.values], index=c._index)
            if isinstance(c, dict):
                return {k: [not m for m in v] for k, v in c.items()}
            return [not m for m in c]

        return self.where(
            _invert(cond),
            other,
            axis=axis,
            level=level,
            inplace=inplace,
        )

    def astype(self, dtype, copy=no_default_true, errors: str = "raise") -> "DataFrame":
        """转换每列的数据类型。

        :param dtype: 目标类型 (str/type 对象/rsarray dtype/字典 {列名: 类型})
        :param copy: 是否复制数据 (默认 True)
        :param errors: 错误处理 ('raise' 或 'ignore')
        """
        from .series import _dtype_to_str

        new_data: Dict[str, list] = {}
        # 收集每列的 dtype 覆盖（如 float32/int8/uint8 等子类型信息）
        col_dtype_overrides: Dict[str, str] = {}

        if isinstance(dtype, dict):
            # 字典形式：{列名: 目标类型}，未指定的列保持原值
            for c in self._columns:
                target = dtype.get(c)
                if target is None:
                    new_data[c] = self._inner.get_column(c).values
                else:
                    ser = self._get_column_as_series(c)
                    converted = ser.astype(target, copy=copy, errors=errors)
                    new_data[c] = list(converted.values)
                    # 保留 dtype 子类型信息（如 uint8/float32/bool）
                    target_str = _dtype_to_str(target).lower()
                    if target_str in (
                        "float32",
                        "int8",
                        "int16",
                        "int32",
                        "uint8",
                        "uint16",
                        "uint32",
                        "uint64",
                        "str",
                        "bool",
                    ):
                        col_dtype_overrides[c] = target_str
        else:
            # 标量形式：所有列统一转换
            for c in self._columns:
                ser = self._get_column_as_series(c)
                converted = ser.astype(dtype, copy=copy, errors=errors)
                new_data[c] = list(converted.values)
            # 统一 dtype 覆盖
            target_str = _dtype_to_str(dtype).lower()
            if target_str in (
                "float32",
                "int8",
                "int16",
                "int32",
                "uint8",
                "uint16",
                "uint32",
                "uint64",
                "str",
                "bool",
            ):
                for c in self._columns:
                    col_dtype_overrides[c] = target_str

        new_df = DataFrame(new_data)
        # 应用 dtype 覆盖以保留子类型信息
        if col_dtype_overrides:
            new_df._col_dtypes.update(col_dtype_overrides)
        return new_df

    # ---------- v2.0.0: 概览 ----------

    def memory_usage(self, index: bool = True, deep: bool = False) -> "Series":
        """返回每列的内存使用量 (字节)。

        :param index: 是否包含索引
        :param deep: 是否深度计算 (字符串等)
        """
        from .series import Series

        result: Dict[str, int] = {}
        if index:
            cached = getattr(self, "_cached_index_ref", None)
            if getattr(self, "_index_explicit", True):
                if cached is not None and hasattr(cached, "memory_usage"):
                    result["Index"] = cached.memory_usage(deep=deep)
                else:
                    result["Index"] = len(self._index) * 8
            else:
                # 默认 RangeIndex：主流库 RangeIndex 内存恒为 132
                result["Index"] = 132
        def _col_usage(col: str) -> int:
            inner = self._inner.get_column(col)
            # 8.82: 非 deep 或数值列 = 每元素 8 字节（O(1)，免物化）；仅 deep +
            # str/object 列需逐元素（主流库: str 内存 = 49 + len，固定基址）
            if not deep or inner.dtype not in ("str", "object"):
                return 8 * inner.size
            return sum((49 + len(v)) if isinstance(v, str) else 8 for v in inner.values)

        result.update({c: _col_usage(c) for c in self._columns})
        return Series(result)

    # ---------- v2.0.0: 数据访问 ----------

    def first_valid_index(self) -> Any:
        """返回第一个非 NaN 行所在的索引。"""
        for i in range(self._nrows):
            row = [self._inner.get_column(c).values[i] for c in self._columns]
            if any(v is not None for v in row):
                return self._index[i] if self._index and i < len(self._index) else i
        return None

    def last_valid_index(self) -> Any:
        """返回最后一个非 NaN 行所在的索引。"""
        for i in range(self._nrows - 1, -1, -1):
            row = [self._inner.get_column(c).values[i] for c in self._columns]
            if any(v is not None for v in row):
                return self._index[i] if self._index and i < len(self._index) else i
        return None

    # ---------- v2.0.0: 其他 ----------

    def rename_axis(
        self,
        mapper=no_default,
        *,
        index=no_default,
        columns=no_default,
        axis: int = 0,
        copy=no_default_true,
        inplace=no_default_false,
    ) -> "DataFrame":
        """重命名轴标签。

        Parameters
        ----------
        mapper : scalar, dict-like, or callable
            要设置的新名称。如果为 dict-like，用于重命名 MultiIndex 级别名称。
        axis : int, default 0
            0=行索引, 1=列
        index : scalar, dict-like, or callable
            重命名索引轴（等价于 axis=0）
        columns : scalar, dict-like, or callable
            重命名列轴（等价于 axis=1）

        Returns
        -------
        DataFrame
        """
        if index is no_default:
            index = None
        if columns is no_default:
            columns = None
        if mapper is no_default:
            mapper = None
        if index is None and columns is None and mapper is None:
            return self.copy() if copy else self

        df = self.copy() if copy else self

        # 主流库 3.1.1: index 与 columns 可同时指定（双轴重命名）
        idx_mapper = index if index is not None else (mapper if columns is None else None)
        col_mapper = columns if columns is not None else (mapper if index is None else None)

        if idx_mapper is not None:
            mapper = idx_mapper
            # 处理索引重命名
            if isinstance(mapper, dict):
                # dict-like: 重命名 MultiIndex 级别名称
                if df._index_names is not None:
                    new_names = list(df._index_names)
                    for old_name, new_name in mapper.items():
                        for i, n in enumerate(new_names):
                            if n == old_name:
                                new_names[i] = new_name
                                break
                    df._index_names = new_names
                else:
                    # 主流库 3.1.1: 非 MultiIndex 的 dict mapper 抛 ValueError
                    raise ValueError("Use `.rename` to alter labels with a mapper.")
            elif callable(mapper):
                # callable: 应用到每个级别名称
                if df._index_names is not None:
                    df._index_names = [mapper(n) for n in df._index_names]
                else:
                    # 主流库 3.1.1: 非 MultiIndex 的 callable mapper 抛 ValueError
                    raise ValueError("Use `.rename` to alter labels with a mapper.")
            else:
                # scalar: 设置索引名
                if df._index_names is not None:
                    # MultiIndex: 用 scalar 替换第一个级别名
                    df._index_names = [mapper] + list(df._index_names[1:])
                else:
                    df._index_name_val = mapper
        if col_mapper is not None:
            mapper = col_mapper
            # 处理列重命名
            if isinstance(mapper, dict):
                df._columns_name = mapper
            elif callable(mapper):
                df._columns_name = mapper(df._columns_name)
            else:
                df._columns_name = mapper

        if idx_mapper is not None:
            df._cached_index_ref = None

        if inplace:
            self._index_names = df._index_names
            self._index_name_val = df._index_name_val
            self._columns_name = df._columns_name
            return self
        return df

    def explode(self, column, ignore_index: bool = False) -> "DataFrame":
        """将列表类列展开为多行。

        :param column: 要展开的列名
        :param ignore_index: 是否重置索引
        """
        if isinstance(column, str):
            column = [column]

        def _to_list(v):
            # 构造器将 list 值字符串化（"[[1, 2]]" 形态），展开前还原
            if isinstance(v, str):
                t = v.strip()
                if t.startswith("[") and t.endswith("]"):
                    try:
                        import ast

                        parsed = ast.literal_eval(t)
                        if isinstance(parsed, list):
                            return parsed
                    except (ValueError, SyntaxError):
                        pass
            return v

        col_vals = {}
        for c in self._columns:
            vals = self._inner.get_column(c).values
            if c in column:
                vals = [_to_list(v) for v in vals]
            col_vals[c] = vals

        # 对每个展开列，计算展开后的行数
        new_data = {c: [] for c in self._columns}
        for i in range(self._nrows):
            # 计算展开倍数
            explode_lens = []
            for ec in column:
                v = col_vals[ec][i]
                if isinstance(v, (list, tuple)):
                    explode_lens.append(len(v))
                else:
                    explode_lens.append(1)
            max_len = max(explode_lens) if explode_lens else 1

            for j in range(max_len):
                for c in self._columns:
                    v = col_vals[c][i]
                    if c in column:
                        if isinstance(v, (list, tuple)):
                            new_data[c].append(v[j] if j < len(v) else None)
                        else:
                            new_data[c].append(v if j == 0 else None)
                    else:
                        new_data[c].append(v)

        # 展开行重复原索引（主流库 语义）；ignore_index 时重置为 RangeIndex
        base_index = self._index if self._index else list(range(self._nrows))
        new_index = []
        for i in range(self._nrows):
            rep = max(
                (
                    len(col_vals[ec][i])
                    for ec in column
                    if isinstance(col_vals[ec][i], (list, tuple))
                ),
                default=1,
            )
            new_index.extend([base_index[i]] * rep)
        if ignore_index:
            new_index = list(range(len(new_index)))
        return DataFrame(new_data, index=new_index)

    def droplevel(self, level, axis: int = 0) -> "DataFrame":
        """删除索引级别 (主流库 3.1.1)。

        :param level: 要删除的级别 (int 或 str，支持 list)
        :param axis: 0=索引, 1=列
        """
        if axis not in (0, None):
            # MI 列标签：删除指定级别
            mi = getattr(self, "_mi_columns", None)
            if not mi or not all(isinstance(v, tuple) for v in mi):
                return self.copy(deep=True)
            n = len(mi[0])
            lvls = list(level) if isinstance(level, (list, tuple)) else [level]
            pos = set()
            for lv in lvls:
                if isinstance(lv, bool) or not isinstance(lv, (int, str)):
                    raise TypeError(f"level {lv!r} must be int or str")
                pos.add(
                    lv % n
                    if (isinstance(lv, int) and lv < 0)
                    else (
                        lv
                        if isinstance(lv, int)
                        else next(i for i, x in enumerate(mi[0]) if x == lv)
                    )
                )
            keep = [i for i in range(n) if i not in pos]
            df = self.copy(deep=True)
            df._mi_columns = [
                tuple(c[i] for i in keep) for c in mi
            ]
            return df
        df = self.copy(deep=True)
        idx = df._index
        if idx is None or not (idx and isinstance(idx[0], tuple)):
            return df
        n = len(idx[0])
        lvls = list(level) if isinstance(level, (list, tuple)) else [level]
        pos = set()
        for lv in lvls:
            if isinstance(lv, bool) or not isinstance(lv, (int, str)):
                raise TypeError(f"level {lv!r} must be int or str")
            pos.add(
                lv % n
                if (isinstance(lv, int) and lv < 0)
                else (
                    lv
                    if isinstance(lv, int)
                    else next(i for i, x in enumerate(idx[0]) if x == lv)
                )
            )
        keep = [i for i in range(n) if i not in pos]
        new_idx = []
        for t in idx:
            if isinstance(t, tuple):
                kt = tuple(t[i] for i in keep)
                new_idx.append(kt[0] if len(kt) == 1 else kt)
            else:
                new_idx.append(t)
        df._index = new_idx
        df._cached_index_ref = None
        return df

    def swaplevel(self, i: int = -2, j: int = -1, axis: int = 0) -> "DataFrame":
        """交换多级索引/列的级别 (主流库 3.1.1: 实际交换 level i 与 j)。"""
        if axis not in (0, None):
            # 主流库 3.1.1: MI 列标签直接交换（读 _mi_columns；
            # 列值与 Rust 存储名（_columns str）不变，仅标签顺序变化）
            mi = getattr(self, "_mi_columns", None)
            if not mi or not all(isinstance(v, tuple) for v in mi):
                return self.copy(deep=True)
            df = self.copy(deep=True)
            n = len(mi[0])
            pi = i % n
            pj = j % n
            new_mi = []
            for c in mi:
                lc = list(c)
                lc[pi], lc[pj] = lc[pj], lc[pi]
                new_mi.append(tuple(lc))
            df._mi_columns = new_mi
            return df
        df = self.copy(deep=True)
        idx = df._index
        if idx is None or not (idx and isinstance(idx[0], tuple)):
            return df
        n = len(idx[0])
        pi = i % n
        pj = j % n
        new_idx = []
        for t in idx:
            lt = list(t)
            lt[pi], lt[pj] = lt[pj], lt[pi]
            new_idx.append(tuple(lt))
        df._index = new_idx
        df._cached_index_ref = None
        return df

    def reorder_levels(self, order, axis: int = 0) -> "DataFrame":
        """重排 MultiIndex 层级 (主流库 对齐)。

        :param order: 层级编号列表（支持负数），须覆盖全部层级且不可重复
        :param axis: 0/index=重排行索引，1/columns=重排列索引
        """
        df = self.copy(deep=True)

        def _resolve(order, n_levels, what):
            resolved = []
            for o in order:
                if isinstance(o, bool) or not isinstance(o, int):
                    raise KeyError(f"{what} level {o!r} not found (integer levels only)")
                pos = o % n_levels if o < 0 else o
                if not (0 <= pos < n_levels):
                    raise IndexError(f"{what} level {o} out of bounds")
                resolved.append(pos)
            if len(resolved) != n_levels or len(set(resolved)) != n_levels:
                raise ValueError(
                    f"order must contain each level exactly once; got {list(order)}"
                )
            return resolved

        if axis in (0, "index", None):
            idx = list(df._index) if df._index is not None else []
            if not idx or not all(isinstance(v, tuple) for v in idx):
                raise TypeError("reorder_levels is only valid for a MultiIndex")
            resolved = _resolve(order, len(idx[0]), "index")
            df.index = [tuple(v[o] for o in resolved) for v in idx]
        elif axis in (1, "columns"):
            cols = list(df._columns)
            if not cols or not all(isinstance(v, tuple) for v in cols):
                raise TypeError("reorder_levels is only valid for MultiIndex columns")
            resolved = _resolve(order, len(cols[0]), "column")
            df.columns = [tuple(v[o] for o in resolved) for v in cols]
        else:
            raise ValueError(f"No axis named {axis} for object type DataFrame")
        return df

    def join(
        self,
        other,
        on=None,
        how: str = "left",
        lsuffix=no_default,
        rsuffix=no_default,
        sort: bool = False,
        validate=None,
        *,
        suffixes=no_default,
    ) -> "DataFrame":
        """连接另一个 DataFrame。

        :param other: 另一个 DataFrame
        :param on: 连接键
        :param how: 连接方式 ('left'/'right'/'outer'/'inner')
        :param lsuffix: 左表列后缀
        :param rsuffix: 右表列后缀
        :param sort: 是否排序
        """
        if lsuffix is no_default:
            lsuffix = ""
        if rsuffix is no_default:
            rsuffix = ""
        if suffixes is no_default:
            suffixes = (lsuffix, rsuffix)
        if not isinstance(other, DataFrame):
            raise TypeError("other must be DataFrame")
        # 空后缀 → 交给 merge 用其默认值 ("_x", "_y")
        # (fallback 的 endswith("") 恒真会破坏列名映射)
        if suffixes == ("", ""):
            suffixes = None

        # 主流库 语义: join ≡ merge
        # - on 指定: merge(left_on=on, right_index=True)
        # - on 缺省: merge(left_index=True, right_index=True)

        def _restore(res):
            # 主流库 3.1.1: join 结果索引 = 左索引标签（how 决定规则），
            # 而非 merge 的 RangeIndex 重置
            left_idx = (
                list(self._index)
                if self._index is not None
                else list(range(self._nrows))
            )
            right_idx = (
                list(other._index)
                if other._index is not None
                else list(range(other._nrows))
            )
            if how == "left":
                new_idx = left_idx
            elif how == "right":
                new_idx = right_idx
            elif how == "inner":
                rset = set(right_idx)
                new_idx = [i for i in left_idx if i in rset]
            else:  # outer
                lset = set(left_idx)
                new_idx = left_idx + [i for i in right_idx if i not in lset]
            res._index = new_idx[: res._nrows]
            res._cached_index_ref = None
            return res

        if on is not None:
            left_on = on if isinstance(on, list) else [on]
            return _restore(
                self.merge(
                    other,
                    how=how,
                    left_on=left_on,
                    right_index=True,
                    sort=sort,
                    suffixes=suffixes,
                    validate=validate,
                )
            )
        return _restore(
            self.merge(
                other,
                how=how,
                left_index=True,
                right_index=True,
                sort=sort,
                suffixes=suffixes,
                validate=validate,
            )
        )

    def itertuples(self, index: bool = True, name: str = "主流库") -> list:
        """迭代行，返回 namedtuple，保留原始 dtypes。

        与 iterrows 不同，itertuples 保留原始列 dtype：
        - int 列 → Python int
        - float 列 → Python float
        - 其他类型 → 原始值

        优化：批量预取所有列的值列表（每列 1 次 FFI 调用），避免逐行 N*M 次跨 FFI 访问。

        :param index: 是否包含索引
        :param name: namedtuple 名称
        """
        from collections import namedtuple

        fields = []
        if index:
            fields.append("index")
        fields.extend([str(c) for c in self._columns])

        TupleClass = namedtuple(name, fields, rename=True)
        # 一次性预取所有列的值
        col_values = {c: self._inner.get_column(c).values for c in self._columns}
        idx = self._index if self._index else list(range(self._nrows))
        # 获取每列的 dtype 用于类型转换
        dtypes = self.dtypes

        def _convert_value(val, dtype_str):
            """根据原始 dtype 转换值以保留类型。"""
            if val is None:
                return None
            if dtype_str in ("int64", "int32", "int16", "int8"):
                return int(val)
            elif dtype_str in ("float64", "float32"):
                return float(val)
            return val

        # 使用列表推导式构建 namedtuple 列表
        return [
            TupleClass(
                *(
                    ([idx[i]] if index else [])
                    + [
                        _convert_value(col_values[c][i], dtypes[c])
                        for c in self._columns
                    ]
                )
            )
            for i in range(self._nrows)
        ]

    def to_records(self, index: bool = True, column_dtypes=None, index_dtypes=None) -> list:
        """转换为记录数组。

        :param index: 是否包含索引
        """
        # 批量预取列值，消除 N×M 次 PyO3 跨边界
        col_cache = self._cache_columns(self._columns)
        fields = (["index"] if index else []) + list(self._columns)
        recs = []
        for i in range(self._nrows):
            vals = []
            if index:
                vals.append(
                    self._index[i] if self._index and i < len(self._index) else i
                )
            vals.extend(col_cache[c][i] for c in self._columns)
            recs.append(tuple(vals))
        return _RecordsArray(fields, recs)

    def to_string(
        self,
        buf=None,
        *,
        columns=None,
        col_space=None,
        header: bool = True,
        index: bool = True,
        na_rep: str = "NaN",
        formatters=None,
        float_format=None,
        sparsify=None,
        index_names: bool = True,
        justify=None,
        max_rows=None,
        max_cols=None,
        show_dimensions: bool = False,
        decimal: str = ".",
        line_width=None,
        min_rows=None,
        max_colwidth=None,
        encoding=None,
    ) -> str:
        """转换为字符串表示 (主流库 3.x 签名)。

        :param buf: 输出目标 (file-like 或路径)，None 时返回字符串
        :param index: 是否显示索引
        :param header: 是否显示列名
        :param na_rep: 缺失值显示字符串
        """
        from datetime import datetime

        # 批量预取列值，消除 N×M 次 PyO3 跨边界
        col_cache = self._cache_columns(self._columns)

        def _fidx(v):
            # 主流库 3.1.1: 午夜 datetime 省略时间部分
            if (
                isinstance(v, datetime)
                and v.hour == 0
                and v.minute == 0
                and v.second == 0
                and v.microsecond == 0
            ):
                return f"{v.year:04d}-{v.month:02d}-{v.day:02d}"
            return str(v)

        def _fval(v):
            if v is None:
                return na_rep
            if float_format is not None and isinstance(v, float):
                return float_format(v)
            return str(v)

        idx_vals = (
            list(self._index) if self._index is not None else list(range(self._nrows))
        )
        # 主流库 3.1.1: max_cols 截断（<=5: 首 1 列 + ... + 末 1 列；否则两侧均分）
        cols_all = list(self._columns)
        if max_cols is not None and len(cols_all) > max_cols:
            if max_cols <= 5:
                _left, _right = 1, 1
            else:
                _left = (max_cols - 1) // 2
                _right = (max_cols - 2) // 2
            cols_show = cols_all[:_left] + ["..."] + cols_all[-_right:]
        else:
            cols_show = cols_all
        # 列宽 = 表头与全部数据格的最大长度；全部右对齐，2 空格分隔
        widths = []
        if index:
            widths.append(max([len(_fidx(i)) for i in idx_vals] + [1]))
        for c in cols_show:
            if c == "...":
                widths.append(3)
            else:
                cells = [_fval(v) for v in col_cache[c]]
                widths.append(max([len(str(c))] + [len(s) for s in cells]))
        lines = []
        if header:
            cells = ([""] if index else []) + [str(c) for c in cols_show]
            lines.append(
                "  ".join(s.rjust(w) for s, w in zip(cells, widths))
            )
        for i in range(self._nrows):
            cells = []
            if index:
                cells.append(_fidx(idx_vals[i]) if idx_vals[i] is not None else na_rep)
            for c in cols_show:
                cells.append("..." if c == "..." else _fval(col_cache[c][i]))
            lines.append("  ".join(s.rjust(w) for s, w in zip(cells, widths)))
        result = "\n".join(lines)
        if buf is not None:
            if hasattr(buf, "write"):
                buf.write(result)
            else:
                with open(buf, "w") as fh:
                    fh.write(result)
            return None
        return result

    def to_html(
        self,
        buf=None,
        *,
        columns=None,
        col_space=None,
        header: bool = True,
        index: bool = True,
        na_rep: str = "NaN",
        formatters=None,
        float_format=None,
        sparsify=None,
        index_names: bool = True,
        justify=None,
        max_rows: Optional[int] = None,
        max_cols: Optional[int] = None,
        show_dimensions: bool = False,
        decimal: str = ".",
        bold_rows: bool = True,
        classes=None,
        escape: bool = True,
        notebook: bool = False,
        border=None,
        table_id=None,
        render_links: bool = False,
        encoding=None,
    ) -> str:
        """转换为 HTML 表格 (主流库 3.x 签名)。

        :param buf: 输出目标 (file-like 或路径)，None 时返回字符串
        :param index: 是否包含索引
        :param header: 是否包含表头
        :param na_rep: 缺失值显示字符串
        :param float_format: 浮点格式化 callable
        """
        cols = list(self._columns) if columns is None else list(columns)

        def _fmt(v):
            if v is None:
                return na_rep
            if (
                float_format is not None
                and isinstance(v, (int, float))
                and not isinstance(v, bool)
            ):
                return float_format(v)
            return str(v)

        parts = ['<table border="1" class="dataframe">']
        if header:
            parts.append("  <thead>")
            parts.append('    <tr style="text-align: right;">')
            if index:
                parts.append("      <th></th>")
            for c in cols:
                parts.append(f"      <th>{c}</th>")
            parts.append("    </tr>")
            parts.append("  </thead>")
        parts.append("  <tbody>")
        for i in range(self._nrows):
            parts.append("    <tr>")
            if index:
                idx_val = self._index[i] if self._index and i < len(self._index) else i
                parts.append(f"      <th>{idx_val}</th>")
            for c in cols:
                v = self._inner.get_column(c).values[i]
                parts.append(f"      <td>{_fmt(v)}</td>")
            parts.append("    </tr>")
        parts.append("  </tbody>")
        parts.append("</table>")
        result = "\n".join(parts)
        if buf is not None:
            if hasattr(buf, "write"):
                buf.write(result)
            else:
                with open(buf, "w") as fh:
                    fh.write(result)
            return None
        return result

    def to_latex(
        self,
        buf=None,
        *,
        columns=None,
        header: bool = True,
        index: bool = True,
        na_rep: str = "NaN",
        formatters=None,
        float_format=None,
        sparsify=None,
        index_names: bool = True,
        bold_rows: bool = False,
        column_format=None,
        longtable=None,
        escape=None,
        encoding=None,
        decimal: str = ".",
        multicolumn=None,
        multicolumn_format=None,
        multirow=None,
        caption=None,
        label=None,
        position=None,
    ) -> str:
        """转换为 LaTeX 表格 (主流库 3.x 签名)。

        :param buf: 输出目标 (file-like 或路径)，None 时返回字符串
        :param index: 是否包含索引
        :param header: 是否包含表头
        :param na_rep: 缺失值显示字符串
        :param float_format: 浮点格式化 callable
        """
        cols = list(self._columns) if columns is None else list(columns)

        def _fmt(v):
            if v is None:
                return na_rep
            if (
                float_format is not None
                and isinstance(v, (int, float))
                and not isinstance(v, bool)
            ):
                return float_format(v)
            return str(v)

        ncols = len(cols) + (1 if index else 0)
        lines = [f"\\begin{{tabular}}{{{'l' * ncols}}}"]
        lines.append("\\hline")
        if header:
            hcols = []
            if index:
                hcols.append("")
            hcols.extend([str(c) for c in cols])
            lines.append(" & ".join(hcols) + " \\\\")
            lines.append("\\hline")
        for i in range(self._nrows):
            row = []
            if index:
                idx_val = self._index[i] if self._index and i < len(self._index) else i
                row.append(str(idx_val))
            for c in cols:
                v = self._inner.get_column(c).values[i]
                row.append(_fmt(v))
            lines.append(" & ".join(row) + " \\\\")
        lines.append("\\hline")
        lines.append("\\end{tabular}")
        result = "\n".join(lines)
        if buf is not None:
            if hasattr(buf, "write"):
                buf.write(result)
            else:
                with open(buf, "w") as fh:
                    fh.write(result)
            return None
        return result

    def to_markdown(
        self,
        buf=None,
        *,
        mode: str = "wt",
        index: bool = True,
        storage_options=None,
        **kwargs,
    ) -> str:
        """转换为 Markdown 表格。

        :param index: 是否包含索引
        """
        header = True  # 主流库 3.x 无 header 参数，保留内部兼容
        lines = []
        if header:
            cols = [""] + list(self._columns) if index else list(self._columns)
            lines.append("| " + " | ".join(str(c) for c in cols) + " |")
            lines.append("| " + " | ".join(["---"] * len(cols)) + " |")
        for i in range(self._nrows):
            row = []
            if index:
                idx_val = self._index[i] if self._index and i < len(self._index) else i
                row.append(str(idx_val))
            for c in self._columns:
                v = self._inner.get_column(c).values[i]
                row.append(str(v) if v is not None else "NaN")
            lines.append("| " + " | ".join(row) + " |")
        result = "\n".join(lines)
        if buf is not None:
            if hasattr(buf, "write"):
                buf.write(result)
            else:
                with open(buf, "w") as fh:
                    fh.write(result)
            return None
        return result

    def sem(
        self,
        *,
        axis: int = 0,
        skipna: bool = True,
        ddof: int = 1,
        numeric_only: bool = False,
        **kwargs,
    ) -> "Series":
        """返回平均值的标准误差 (主流库 3.x 签名)。

        :param axis: 0=逐行, 1=逐列
        :param skipna: 是否跳过 NaN
        :param ddof: 自由度修正值
        :param numeric_only: 是否仅计算数值列 (占位)
        """
        if axis == 0:
            if numeric_only:
                cols = [
                    c
                    for c in self._columns
                    if self._inner.get_column(c).dtype in ("int64", "float64", "bool")
                ]
            else:
                cols = list(self._columns)
                # 主流库 3.1.1: 字符串列直接报错（numeric_only 默认 False）
                for c in cols:
                    if self._inner.get_column(c).dtype in ("str", "object"):
                        raise TypeError(
                            "Cannot perform reduction 'sem' with string dtype"
                        )
            result = {}
            for c in cols:
                ser = self._get_column_as_series(c)
                result[c] = ser.sem(ddof=ddof)
            return Series(result)
        else:
            # 逐列的 sem
            return self.sem(axis=0, skipna=skipna, ddof=ddof).T

    # ---------- 填充 / 插值 ----------

    def ffill(
        self,
        *,
        axis=None, inplace: bool = False, limit=None, limit_area=None
    ) -> "DataFrame":
        """前向填充缺失值 (主流库 3.x 签名)。

        :param axis: 轴 (占位)
        :param inplace: 是否原地修改
        :param limit: 最大连续填充数量
        :param limit_area: 区域限制 (占位)
        """
        # 主流库 3.1.1: limit 必须大于 0（fillna 的 limit=0 为有效 no-op，不在此列）
        if limit is not None and limit <= 0:
            raise ValueError("Limit must be greater than 0")
        if axis is not None and axis != 0:
            # 主流库 3.1.1: axis=1 按行左→右前向填充（避免双转置经 D.T 列 str 化）
            cols = self._columns
            new_data: Dict[str, list] = {c: [] for c in cols}
            for i in range(self._nrows):
                row = [self._inner.get_column(c).values[i] for c in cols]
                # 主流库 3.1.1: limit_area (inside/expanding) → 仅填充
                # [first_valid, last_valid] 区间内（尾部缺口不填充）
                row_first = row_last = None
                for j, v in enumerate(row):
                    if v is not None:
                        if row_first is None:
                            row_first = j
                        row_last = j
                last = None
                gap = 0
                out_row = []
                for j, v in enumerate(row):
                    if v is None:
                        gap += 1
                        in_area = True
                        if limit_area in ("inside", "expanding") and (
                            row_first is None or j < row_first or j > row_last
                        ):
                            in_area = False
                        if in_area and last is not None and (
                            limit is None or gap <= limit
                        ):
                            out_row.append(last)
                        else:
                            out_row.append(None)
                    else:
                        last = v
                        gap = 0
                        out_row.append(v)
                for j, c in enumerate(cols):
                    new_data[c].append(out_row[j])
            out = DataFrame(new_data, index=self._index)
        elif limit is None and limit_area is None:
            # 无 limit/limit_area：一次 Rust 列并行调用（替代逐列 Python 循环）
            inner_df = self._inner.par_ffill_all()
            out = object.__new__(DataFrame)
            out.__dict__.update(self.__dict__)
            out._inner = inner_df
        else:
            # 有 limit：复用 Series.ffill
            new_data = {
                c: list(self[c].ffill(limit=limit, limit_area=limit_area).values)
                for c in self._columns
            }
            out = DataFrame(new_data, index=self._index)
        if inplace:
            self.__dict__.update(out.__dict__)
            return self
        return out

    def bfill(
        self,
        *,
        axis=None, inplace: bool = False, limit=None, limit_area=None
    ) -> "DataFrame":
        """后向填充缺失值 (主流库 3.x 签名)。

        :param axis: 轴 (占位)
        :param inplace: 是否原地修改
        :param limit: 最大连续填充数量
        :param limit_area: 区域限制 (占位)
        """
        # 主流库 3.1.1: limit 必须大于 0（fillna 的 limit=0 为有效 no-op，不在此列）
        if limit is not None and limit <= 0:
            raise ValueError("Limit must be greater than 0")
        if axis is not None and axis != 0:
            # 主流库 3.1.1: axis=1 按行右→左后向填充（避免双转置经 D.T 列 str 化）
            cols = self._columns
            new_data: Dict[str, list] = {c: [] for c in cols}
            for i in range(self._nrows):
                row = [self._inner.get_column(c).values[i] for c in cols]
                # 主流库 3.1.1: limit_area (inside/expanding) → 仅填充
                # [first_valid, last_valid] 区间内（头部缺口不填充）
                row_first = row_last = None
                for j, v in enumerate(row):
                    if v is not None:
                        if row_first is None:
                            row_first = j
                        row_last = j
                out_row = []
                for j in range(len(row)):
                    if row[j] is None:
                        found = None
                        gap = 0
                        for k in range(j + 1, len(row)):
                            gap += 1
                            if row[k] is not None:
                                found = row[k]
                                break
                        in_area = True
                        if limit_area in ("inside", "expanding") and (
                            row_first is None or j < row_first or j > row_last
                        ):
                            in_area = False
                        if in_area and found is not None and (
                            limit is None or gap <= limit
                        ):
                            out_row.append(found)
                        else:
                            out_row.append(None)
                    else:
                        out_row.append(row[j])
                for j, c in enumerate(cols):
                    new_data[c].append(out_row[j])
            out = DataFrame(new_data, index=self._index)
        elif limit is None and limit_area is None:
            # 无 limit/limit_area：一次 Rust 列并行调用
            inner_df = self._inner.par_bfill_all()
            out = object.__new__(DataFrame)
            out.__dict__.update(self.__dict__)
            out._inner = inner_df
        else:
            new_data = {
                c: list(self[c].bfill(limit=limit, limit_area=limit_area).values)
                for c in self._columns
            }
            out = DataFrame(new_data, index=self._index)
        if inplace:
            self.__dict__.update(out.__dict__)
            return self
        return out

    def pad(
        self, axis=None, inplace: bool = False, limit=None, limit_area=None
    ) -> "DataFrame":
        """pad 的别名，等价于 ffill (主流库 3.x 签名)。"""
        return self.ffill(axis=axis, inplace=inplace, limit=limit, limit_area=limit_area)

    def backfill(
        self, axis=None, inplace: bool = False, limit=None, limit_area=None
    ) -> "DataFrame":
        """backfill 的别名，等价于 bfill (主流库 3.x 签名)。"""
        return self.bfill(axis=axis, inplace=inplace, limit=limit, limit_area=limit_area)

    def interpolate(
        self,
        method: str = "linear",
        *,
        axis: int = 0,
        limit=None,
        inplace: bool = False,
        limit_direction: Optional[str] = None,
        limit_area=None,
        **kwargs,
    ) -> "DataFrame":
        """插值填充缺失值 (主流库 3.x 签名)。

        :param method: 插值方法 ('linear'/'pad'/'index'/'nearest')
        :param axis: 轴
        :param limit: 最大连续填充数量
        :param inplace: 是否原地修改
        :param limit_direction: 填充方向 (默认前向)
        :param limit_area: 区域限制
        :param kwargs: 兼容旧调用 (downcast 占位)
        """
        # 主流库 3.1.1: interpolate 不支持填充类方法（报错）
        if method in ("pad", "ffill", "backfill", "bfill"):
            raise ValueError(f"Can not interpolate with method={method}.")

        if axis == 1:
            # 主流库 3.1.1: axis=1 逐行插值（直接行向实现，避免双转置经 D.T 列 str 化）
            cols = self._columns
            row_results = []
            for i in range(self._nrows):
                row = [self._inner.get_column(c).values[i] for c in cols]
                tmp = Series(list(row))
                if method in ("pad", "ffill"):
                    res = tmp.ffill(limit=limit)
                elif method in ("backfill", "bfill"):
                    res = tmp.bfill(limit=limit)
                else:
                    res = tmp.interpolate(method=method, limit=limit)
                row_results.append(list(res.values))
            new_data = {
                c: [row_results[i][j] for i in range(self._nrows)]
                for j, c in enumerate(cols)
            }
            result_df = DataFrame(new_data, index=self._index)
            if inplace:
                self._reload(new_data)
                return self
            return result_df

        if method in ("pad", "ffill"):
            return self.ffill(limit=limit)
        if method in ("backfill", "bfill"):
            return self.bfill(limit=limit)

        # 复用 Series.interpolate 的实现
        new_data = {
            c: list(self[c].interpolate(method=method, limit=limit).values)
            for c in self._columns
        }

        result_df = DataFrame(new_data, index=self._index)
        if inplace:
            self._reload(new_data)
            return self
        return result_df

    # ---------- 聚合扩展 ----------

    def prod(
        self,
        *,
        axis: int = 0,
        skipna: bool = True,
        numeric_only: bool = False,
        min_count: int = 0,
        **kwargs,
    ) -> "Series":
        """返回每列的乘积 (主流库 3.x 签名)。

        :param axis: 0=列方向, 1=行方向
        :param skipna: 是否跳过 None
        :param numeric_only: 是否仅计算数值列
        :param min_count: 最少非空值数 (占位)
        """
        import math

        if axis == 0:
            result = {}
            for c in self._columns:
                vals = self._inner.get_column(c).values
                nums = [
                    v for v in vals if v is not None and isinstance(v, (int, float))
                ]
                if skipna:
                    # 使用 math.prod 替代显式循环
                    result[c] = math.prod(nums) if nums else 1
                else:
                    # 遇到 None 立即返回 None
                    if any(v is None for v in vals):
                        result[c] = None
                    else:
                        result[c] = math.prod(
                            v for v in vals if isinstance(v, (int, float))
                        )
            return Series(result)
        else:
            result = []
            for i in range(self._nrows):
                vals = [self._inner.get_column(c).values[i] for c in self._columns]
                nums = [
                    v for v in vals if v is not None and isinstance(v, (int, float))
                ]
                result.append(math.prod(nums) if nums else 1)
            return Series(result, index=self._index)

    product = prod

    def round(self, decimals: int = 0, *args, **kwargs) -> "DataFrame":
        """四舍五入所有数值列 (主流库 3.x 签名)。

        :param decimals: 小数位数
        """
        # 主流库 3.1.1 == np.round：对 x*10^decimals 的浮点结果做 half-even（与 S.round 一致）

        def _r(v):
            if not isinstance(v, (int, float)):
                return v
            if decimals >= 0:
                scale = 10.0 ** decimals
                return round(v * scale, 0) / scale
            scale = 10.0 ** (-decimals)
            return round(v / scale, 0) * scale

        new_data = {}
        for c in self._columns:
            vals = self._inner.get_column(c).values
            new_data[c] = [None if v is None else _r(v) for v in vals]
        return DataFrame(new_data, index=self._index)

    def dot(self, other) -> Any:
        """矩阵乘法。

        :param other: DataFrame / Series / list
        """
        if isinstance(other, DataFrame):
            # 主流库 3.1.1: other 的行按标签对齐 self.columns
            other_index = (
                list(other._index)
                if other._index is not None
                else list(range(other._nrows))
            )
            if sorted(map(str, self._columns)) != sorted(map(str, other_index)):
                raise ValueError("matrices are not aligned")
            si = [str(x) for x in other_index]
            perm = [si.index(str(c)) for c in self._columns]
            result = {}
            for j in other._columns:
                raw = list(other._inner.get_column(j).values)
                col_vals = [raw[k] for k in perm]
                result_col = []
                for i in range(self._nrows):
                    row_vals = [
                        self._inner.get_column(c).values[i] for c in self._columns
                    ]
                    s = sum(
                        a * b
                        for a, b in zip(row_vals, col_vals)
                        if a is not None and b is not None
                    )
                    result_col.append(s)
                result[j] = result_col
            return DataFrame(result)
        elif isinstance(other, Series):
            # 主流库 3.1.1: other 的值按标签对齐 self.columns
            other_index = (
                list(other._index)
                if other._index is not None
                else list(range(len(other)))
            )
            if sorted(map(str, self._columns)) != sorted(map(str, other_index)):
                raise ValueError("matrices are not aligned")
            si = [str(x) for x in other_index]
            perm = [si.index(str(c)) for c in self._columns]
            ov = other.values
            result = []
            for i in range(self._nrows):
                row_vals = [self._inner.get_column(c).values[i] for c in self._columns]
                s = sum(
                    a * b
                    for a, b in zip(row_vals, [ov[k] for k in perm])
                    if a is not None and b is not None
                )
                result.append(s)
            return Series(result, index=self._index)
        elif isinstance(other, (list, tuple)):
            if len(self._columns) != len(other):
                raise ValueError("shape mismatch")
            result = []
            for i in range(self._nrows):
                row_vals = [self._inner.get_column(c).values[i] for c in self._columns]
                s = sum(
                    a * b
                    for a, b in zip(row_vals, other)
                    if a is not None and b is not None
                )
                result.append(s)
            return Series(result, index=self._index)
        raise TypeError(f"unsupported type: {type(other).__name__}")

    # ---------- 迭代 / 键 ----------

    def items(self):
        """迭代 (列名, Series) 对。"""
        for c in self._columns:
            yield c, self._get_column_as_series(c)

    def iteritems(self):
        """items 的别名。"""
        return self.items()

    def iterrows(self):
        """迭代 (索引, Series) 对。

        每行返回一个 Series，dtype 根据实际值推断：
        - 纯 int 列 → int64
        - 混合 int+float → float64（int 被 upcast）
        - 含对象类型 → object

        优化：批量预取所有列的值列表，避免逐行 N*M 次跨 FFI 访问。
        """
        # 一次性预取所有列的值列表（每列 1 次 FFI 调用，共 M 次）
        col_values = {c: self._inner.get_column(c).values for c in self._columns}
        index = self._index if self._index else list(range(self._nrows))
        for i in range(self._nrows):
            row_dict = {c: col_values[c][i] for c in self._columns}
            row_series = Series(row_dict, index=self._columns)
            yield index[i], row_series

    def keys(self) -> list:
        """返回列名列表。"""
        return self.columns

    # ---------- 采样 / 压缩 ----------

    def sample(
        self,
        n: int = None,
        frac: float = None,
        replace: bool = False,
        weights=None,
        random_state=None,
        axis=None,
        ignore_index: bool = False,
    ) -> "DataFrame":
        """随机采样行。

        :param n: 采样数量
        :param frac: 采样比例
        :param replace: 是否有放回
        :param weights: 权重
        :param random_state: 随机种子
        """
        import random as _random

        if frac is not None:
            n = int(self._nrows * frac)
        elif n is None:
            n = 1

        # 主流库 3.1.1: 采样用 numpy RandomState（对齐 pd random_state 流）
        if random_state is not None or weights is not None:
            try:
                import numpy as _np

                _rs = (
                    random_state
                    if isinstance(random_state, _np.random.RandomState)
                    else _np.random.RandomState(random_state)
                )
                p = None
                if weights is not None:
                    wv = list(weights)
                    tot = sum(wv)
                    if tot > 0:
                        p = [w / tot for w in wv]
                indices = (
                    _rs.choice(self._nrows, size=n, replace=replace, p=p).tolist()
                )
                if not replace:
                    indices = indices[: self._nrows]
            except ImportError:
                _random.seed(random_state)
                if replace:
                    indices = [_random.randint(0, self._nrows - 1) for _ in range(n)]
                else:
                    indices = _random.sample(range(self._nrows), min(n, self._nrows))
        else:
            if replace:
                indices = [_random.randint(0, self._nrows - 1) for _ in range(n)]
            else:
                indices = _random.sample(range(self._nrows), min(n, self._nrows))

        col_cache = {c: self._inner.get_column(c).values for c in self._columns}
        new_data = {c: [col_cache[c][i] for i in indices] for c in self._columns}
        new_index = [self._index[i] if self._index else i for i in indices]
        if ignore_index:
            new_index = list(range(len(new_index)))
        return DataFrame(new_data, index=new_index)

    def squeeze(self, axis=None):
        """压缩维度：单列或单行返回 Series。"""
        if self._nrows == 1 and len(self._columns) == 1:
            return self._inner.get_column(self._columns[0]).values[0]
        if len(self._columns) == 1:
            return self._get_column_as_series(self._columns[0])
        if self._nrows == 1:
            return Series(
                [self._inner.get_column(c).values[0] for c in self._columns],
                index=self._columns,
            )
        return self.copy()

    # ---------- 对齐 / 组合 ----------

    def align(
        self,
        other,
        join: str = "outer",
        axis=None,
        level=None,
        copy=no_default_true,
        fill_value=None,
    ):
        """同时按索引和/或列对齐两个对象。

        - 当 other 为 DataFrame：
          - axis=None (默认)：同时对 index 和 columns 应用 join
          - axis=0/'index'：仅对 index 应用 join，columns 保持各自原样
          - axis=1/'columns'：仅对 columns 应用 join，index 保持各自原样
        - 当 other 为 Series：必须指定 axis
          - axis=0/'index'：用 other 的 index 与 self 的 index 对齐
          - axis=1/'columns'：用 other 的 index 与 self 的 columns 对齐

        :param other: 另一个 DataFrame 或 Series
        :param join: 连接方式 ('outer'/'left'/'right'/'inner')
        :param axis: 对齐轴 (None/0/'index'/1/'columns')
        :param level: 多级索引级别（未实现，仅占位）
        :param copy: 是否复制数据（未实现，仅占位）
        :param fill_value: 缺失值填充（填充所有 NaN，与 行为一致）
        :param method: 填充方法（未实现，仅占位）
        :return: (aligned_self, aligned_other)
        """

        # 计算 join 后的索引/列
        def _join_idx(self_idx, other_idx):
            if join == "outer":
                return sorted(set(self_idx) | set(other_idx))
            elif join == "inner":
                return sorted(set(self_idx) & set(other_idx))
            elif join == "left":
                return list(self_idx)
            elif join == "right":
                return list(other_idx)
            else:
                raise ValueError(f"invalid join: {join!r}")

        if isinstance(other, DataFrame):
            self_index = (
                list(self._index)
                if self._index is not None
                else list(range(self._nrows))
            )
            other_index = (
                list(other._index)
                if other._index is not None
                else list(range(other._nrows))
            )

            if axis is None:
                # 同时对 index 和 columns 对齐
                new_index = _join_idx(self_index, other_index)
                new_columns = _join_idx(self._columns, other._columns)
                self_aligned = self.reindex(index=new_index, columns=new_columns)
                other_aligned = other.reindex(index=new_index, columns=new_columns)
            elif axis in (0, "index"):
                # 仅对 index 对齐，columns 保持各自原样
                new_index = _join_idx(self_index, other_index)
                self_aligned = self.reindex(index=new_index)
                other_aligned = other.reindex(index=new_index)
            elif axis in (1, "columns"):
                # 仅对 columns 对齐，index 保持各自原样
                new_columns = _join_idx(self._columns, other._columns)
                self_aligned = self.reindex(columns=new_columns)
                other_aligned = other.reindex(columns=new_columns)
            else:
                raise ValueError(f"invalid axis: {axis!r}")
        elif isinstance(other, Series):
            # DataFrame 与 Series 对齐：必须指定 axis
            if axis is None:
                raise ValueError(
                    "Must specify axis=0 or 1 when aligning DataFrame with Series"
                )
            other_index = (
                list(other._index)
                if other._index is not None
                else list(range(len(other)))
            )

            if axis in (0, "index"):
                # 用 other.index 与 self.index 对齐
                self_index = (
                    list(self._index)
                    if self._index is not None
                    else list(range(self._nrows))
                )
                new_index = _join_idx(self_index, other_index)
                self_aligned = self.reindex(index=new_index)
                other_aligned = other.reindex(new_index)
            elif axis in (1, "columns"):
                # 用 other.index 与 self.columns 对齐
                new_columns = _join_idx(self._columns, other_index)
                self_aligned = self.reindex(columns=new_columns)
                other_aligned = other.reindex(new_columns)
            else:
                raise ValueError(f"invalid axis: {axis!r}")
        else:
            raise TypeError(
                f"align requires DataFrame or Series input, got "
                f"{type(other).__name__}"
            )

        # fill_value 填充所有 NaN（包括原有与新增的），与 行为一致
        if fill_value is not None:
            self_aligned = self_aligned.fillna(fill_value)
            other_aligned = other_aligned.fillna(fill_value)

        return _AlignmentResult((self_aligned, other_aligned))

    def combine(
        self, other: "DataFrame", func, fill_value=None, overwrite: bool = True
    ) -> "DataFrame":
        """用 func 逐列合并两个 DataFrame。

        :param other: 另一个 DataFrame
        :param func: 接受两个参数的函数，逐列调用 func(self_col, other_col)
        :param fill_value: 调用 func 前用此值填充缺失值
        :param overwrite: True 时 self 独有列被 NaN 覆盖；False 时保留 self 值
        """
        if not isinstance(other, DataFrame):
            raise TypeError("combine requires DataFrame inputs")

        import rsarray as rnp

        def _is_missing(v) -> bool:
            if v is None:
                return True
            try:
                return v != v  # type: ignore[operator]
            except TypeError:
                return False

        # 索引并集
        self_index = (
            list(self._index) if self._index is not None else list(range(self._nrows))
        )
        other_index = (
            list(other._index)
            if other._index is not None
            else list(range(other._nrows))
        )
        union_index = list(self_index)
        seen = set(self_index)
        for idx in other_index:
            if idx not in seen:
                seen.add(idx)
                union_index.append(idx)
        # 列名并集
        all_cols = list(dict.fromkeys(list(self._columns) + list(other._columns)))

        def _to_array(values):
            """将值列表转为 rsarray 数组，None → nan。"""
            float_vals = [float("nan") if _is_missing(v) else float(v) for v in values]
            return rnp.array(float_vals)

        def _from_array(arr):
            """将 rsarray 数组转回值列表，nan → None。"""
            vals = arr.tolist() if hasattr(arr, "tolist") else list(arr)
            return [None if _is_missing(v) else v for v in vals]

        new_data = {}
        for c in all_cols:
            in_self = c in self._columns
            in_other = c in other._columns
            if in_self and in_other:
                # 两方都有此列：按索引对齐后调用 func
                self_vals_raw = self._inner.get_column(c).values
                other_vals_raw = list(other._inner.get_column(c).values)
                self_map = dict(zip(self_index, self_vals_raw))
                other_map = dict(zip(other_index, other_vals_raw))
                sv = [self_map.get(idx) for idx in union_index]
                ov = [other_map.get(idx) for idx in union_index]
                # fill_value 处理
                if fill_value is not None:
                    sv = [fill_value if _is_missing(v) else v for v in sv]
                    ov = [fill_value if _is_missing(v) else v for v in ov]
                # 转为数组调用 func
                try:
                    sa = _to_array(sv)
                    oa = _to_array(ov)
                    result = func(sa, oa)
                    new_data[c] = _from_array(result)
                except (TypeError, ValueError):
                    # func 不支持数组，回退到逐元素标量调用
                    new_data[c] = [
                        (None if (_is_missing(a) or _is_missing(b)) else func(a, b))
                        for a, b in zip(sv, ov)
                    ]
            elif in_self and not in_other:
                # 仅 self 有此列
                self_vals_raw = self._inner.get_column(c).values
                self_map = dict(zip(self_index, self_vals_raw))
                sv = [self_map.get(idx) for idx in union_index]
                if overwrite:
                    new_data[c] = [None] * len(union_index)
                else:
                    new_data[c] = sv
            elif in_other and not in_self:
                # 仅 other 有此列：self 视为全缺失
                other_vals_raw = list(other._inner.get_column(c).values)
                other_map = dict(zip(other_index, other_vals_raw))
                ov = [other_map.get(idx) for idx in union_index]
                sv = [None] * len(union_index)
                if fill_value is not None:
                    sv = [fill_value] * len(union_index)
                try:
                    sa = _to_array(sv)
                    oa = _to_array(ov)
                    result = func(sa, oa)
                    new_data[c] = _from_array(result)
                except (TypeError, ValueError):
                    new_data[c] = [
                        (None if (_is_missing(a) or _is_missing(b)) else func(a, b))
                        for a, b in zip(sv, ov)
                    ]

        result_df = DataFrame(new_data, index=union_index, columns=all_cols)
        return result_df

    def combine_first(self, other: "DataFrame") -> "DataFrame":
        """用 other 的值填充 self 中的缺失值。

        按 index/column 标签对齐：self 优先，self 缺失时取 other，
        两者均缺失则结果为 NaN。结果索引/列名为两者的并集。

        :param other: 另一个 DataFrame
        """
        if not isinstance(other, DataFrame):
            raise TypeError("combine_first requires DataFrame inputs")

        def _is_missing(v) -> bool:
            if v is None:
                return True
            try:
                return v != v  # type: ignore[operator]
            except TypeError:
                return False

        # 合并索引 (主流库 3.1.1: Index outer join 排序顺序)
        self_index = (
            list(self._index) if self._index is not None else list(range(self._nrows))
        )
        other_index = (
            list(other._index)
            if other._index is not None
            else list(range(other._nrows))
        )
        union_index = sorted(set(self_index) | set(other_index))
        # 合并列名 (主流库 3.1.1: 排序顺序)
        all_cols = sorted(set(list(self._columns) + list(other._columns)))

        def _combine_col(c):
            """合并单列：self 优先，缺失用 other 填充，按标签对齐。"""
            # 获取 self 和 other 在该列的值映射
            if c in self._columns:
                self_vals = self._inner.get_column(c).values
                self_map = dict(zip(self_index, self_vals))
            else:
                self_map = {}
            if c in other._columns:
                other_vals = list(other._inner.get_column(c).values)
                other_map = dict(zip(other_index, other_vals))
            else:
                other_map = {}
            # 按并集索引逐行合并
            result = []
            for idx in union_index:
                sv = self_map.get(idx)
                if not _is_missing(sv):
                    result.append(sv)
                else:
                    ov = other_map.get(idx)
                    result.append(ov)  # other 也可能缺失 → None/NaN
            return result

        new_data = {c: _combine_col(c) for c in all_cols}
        result_df = DataFrame(new_data, index=union_index, columns=all_cols)
        return result_df

    def update(
        self,
        other: "DataFrame",
        join: str = "left",
        overwrite: bool = True,
        filter_func=None,
        errors: str = "ignore",
    ) -> None:
        """用 other 的值原地更新 self 中的对应位置。

        优化：按列处理，每列单次遍历同时考虑 other_vals/filter_func/overwrite 三种条件。

        :param other: 另一个 DataFrame
        :param join: 连接方式 ('left'/'right')，目前仅支持 'left'
        :param overwrite: 是否覆盖非 NA 值
        :param filter_func: 过滤函数（接收索引位置，返回 bool）
        :param errors: 错误处理 ('ignore'/'raise')
        """
        if not isinstance(other, DataFrame):
            raise TypeError("update requires DataFrame inputs")
        if errors not in ("ignore", "raise"):
            raise ValueError("errors must be 'ignore' or 'raise'")

        # 预计算 filter_func 的有效位置集合（仅保留通过过滤的索引）
        if filter_func is not None:
            valid_idx_set = {i for i in range(self._nrows) if filter_func(i)}
        else:
            valid_idx_set = None

        def _update_col(c):
            """合并单列：用 other 中对应位置的非空值更新 self。"""
            vals = self._inner.get_column(c).values
            if c not in other._columns:
                return vals
            other_vals = list(other._inner.get_column(c).values)
            n = min(len(vals), len(other_vals))

            def _pick(i):
                """返回位置 i 的最终值。"""
                ov = other_vals[i]
                # other 为空 → 保留原值
                if ov is None:
                    return vals[i]
                # 过滤未通过 → 保留原值
                if valid_idx_set is not None and i not in valid_idx_set:
                    return vals[i]
                # 原值非空且不覆盖 → 保留原值
                if vals[i] is not None and not overwrite:
                    return vals[i]
                return ov

            # 前 n 位走合并逻辑，超出部分保留原值
            return [_pick(i) for i in range(n)] + vals[n:]

        new_data = {c: _update_col(c) for c in self._columns}
        self._reload(new_data)

    # ---------- 重索引扩展 ----------

    def reindex_like(
        self,
        other: "DataFrame",
        method: Optional[str] = None,
        copy=no_default_true,
        limit=None,
        tolerance=None,
    ) -> "DataFrame":
        """将 self 的索引和列对齐到 other (主流库 3.x 签名)。

        :param other: 模板 DataFrame
        :param method: 填充方法 ('ffill'/'bfill'/'nearest'/None)
        :param copy: 是否复制
        :param limit: 填充限制
        :param tolerance: 容差
        """
        return self.reindex(
            index=other._index,
            columns=other._columns,
            method=method,
            limit=limit,
            tolerance=tolerance,
        )

    # ---------- 前缀 / 后缀 ----------

    def add_prefix(self, prefix: str, axis=None) -> "DataFrame":
        """给列名添加前缀。

        :param prefix: 前缀字符串
        """
        # 使用字典推导式替代显式 for 循环
        new_data = {
            f"{prefix}{c}": self._inner.get_column(c).values
            for c in self._columns
        }
        return DataFrame(new_data, index=self._index)

    def add_suffix(self, suffix: str, axis=None) -> "DataFrame":
        """给列名添加后缀。

        :param suffix: 后缀字符串
        """
        new_data = {
            f"{c}{suffix}": self._inner.get_column(c).values
            for c in self._columns
        }
        return DataFrame(new_data, index=self._index)

    # ---------- v2.1.0: 标量索引 / 类型推断 / 属性扩展 ----------

    @property
    def at(self):
        """标量标签索引访问器。"""
        return _AtIndexer(self)

    @property
    def iat(self):
        """标量位置索引访问器。"""
        return _IatIndexer(self)

    def isetitem(self, loc, value) -> None:
        """按列位置设置整列 (主流库 3.x 对齐，原地修改)。

        :param loc: 列位置 (0-based int 或 int 序列)
        :param value: 与行数等长的 list/tuple/Series，或标量 (广播)
        """
        cols = list(self._columns)
        if isinstance(loc, (list, tuple)):
            if not isinstance(value, (list, tuple)) or len(value) != len(loc):
                raise ValueError(
                    "isetitem: loc sequence requires a value list of the same length"
                )
            pairs = list(zip(loc, value))
        else:
            pairs = [(loc, value)]
        data = {}
        for p, v in pairs:
            if not isinstance(p, int) or not (0 <= p < len(cols)):
                raise IndexError(f"isetitem: loc {p} out of bounds [0, {len(cols)})")
            col = cols[p]
            if isinstance(v, Series):
                vals = list(v.values)
            elif isinstance(v, (list, tuple)):
                vals = list(v)
            else:
                vals = [v] * self._nrows
            if len(vals) != self._nrows:
                raise ValueError(
                    f"isetitem: value length {len(vals)} does not match "
                    f"number of rows {self._nrows}"
                )
            data[col] = vals
        for c in cols:
            if c not in data:
                data[c] = self._inner.get_column(c).values
        self._reload_inplace(data)

    def append(
        self,
        other,
        ignore_index: bool = False,
        verify_integrity: bool = False,
        sort: bool = False,
    ) -> "DataFrame":
        """追加行（主流库 已废弃，仍保留）。

        :param other: DataFrame 或 dict 列表
        :param ignore_index: 是否重置索引
        :param verify_integrity: 是否校验索引唯一
        :param sort: 是否排序列
        """
        if isinstance(other, dict):
            other = DataFrame([other])
        elif isinstance(other, list):
            other = DataFrame(other)
        elif not isinstance(other, DataFrame):
            raise TypeError("append requires DataFrame or dict/list")

        # 合并列
        all_cols = list(self._columns)
        for c in other._columns:
            if c not in all_cols:
                all_cols.append(c)

        # 合并数据
        new_data = {c: [] for c in all_cols}
        for c in all_cols:
            if c in self._columns:
                new_data[c].extend(self[c].values)
            else:
                new_data[c].extend([None] * self._nrows)
            if c in other._columns:
                new_data[c].extend(other[c].values)
            else:
                new_data[c].extend([None] * other._nrows)

        new_index = (
            list(range(self._nrows + other._nrows))
            if ignore_index
            else list(self._index) + list(other._index)
        )
        if verify_integrity and not ignore_index:
            seen = set()
            for i in new_index:
                if i in seen:
                    raise ValueError(f"Indexes have overlapping values: {i}")
                seen.add(i)

        if sort:
            all_cols = sorted(all_cols)
            new_data = {c: new_data[c] for c in all_cols}

        return DataFrame(new_data, index=new_index)

    def merge_asof(
        self,
        right,
        on=None,
        left_on=None,
        right_on=None,
        left_index: bool = False,
        right_index: bool = False,
        by=None,
        left_by=None,
        right_by=None,
        suffixes=("_x", "_y"),
        tolerance=None,
        allow_exact_matches: bool = True,
        direction: str = "backward",
    ) -> "DataFrame":
        """近似合并（asof join）。"""
        # 复用顶层 merge_asof 函数
        from . import merge_asof as _merge_asof

        return _merge_asof(
            self,
            right,
            on=on,
            left_on=left_on,
            right_on=right_on,
            left_index=left_index,
            right_index=right_index,
            by=by,
            left_by=left_by,
            right_by=right_by,
            suffixes=suffixes,
            tolerance=tolerance,
            allow_exact_matches=allow_exact_matches,
            direction=direction,
        )

    def wide_to_long(
        self,
        stubnames,
        i,
        j,
        sep: str = "",
        suffix: str = r"\d+",
    ) -> "DataFrame":
        """宽表转长表。"""
        from . import wide_to_long as _wide_to_long

        return _wide_to_long(self, stubnames, i, j, sep=sep, suffix=suffix)

    def infer_objects(self, copy=no_default_true) -> "DataFrame":
        """推断对象 dtype 列的类型。"""
        # 简化实现：对每列调用 Series.infer_objects
        new_data = {
            c: list(self[c].infer_objects(copy=copy).values) for c in self._columns
        }
        result = DataFrame(new_data, index=self._index)
        return result if copy else self._reload_inplace(new_data)

    def convert_dtypes(
        self,
        infer_objects=no_default_true,
        convert_string=no_default_true,
        convert_integer=no_default_true,
        convert_boolean=no_default_true,
        convert_floating=no_default_true,
        dtype_backend: str = "numpy_nullable",
    ) -> "DataFrame":
        """将列转换为最佳可能的 dtype (主流库 3.x 签名)。

        :param dtype_backend: dtype 后端 (占位)
        """
        new_data = {
            c: list(
                self[c]
                .convert_dtypes(
                    infer_objects=infer_objects,
                    convert_string=convert_string,
                    convert_integer=convert_integer,
                    convert_boolean=convert_boolean,
                    convert_floating=convert_floating,
                )
                .values
            )
            for c in self._columns
        }
        return DataFrame(new_data, index=self._index)

    def _reload_inplace(self, new_data) -> "DataFrame":
        """原地重载数据（内部辅助）。"""
        new_df = DataFrame(new_data, index=self._index)
        self._inner = new_df._inner
        self._columns = new_df._columns
        self._index = new_df._index
        self._nrows = new_df._nrows
        return self

    @property
    def attrs(self) -> dict:
        """全局属性字典。"""
        if not hasattr(self, "_attrs"):
            self._attrs = {}
        return self._attrs

    @attrs.setter
    def attrs(self, value: dict):
        if not isinstance(value, dict):
            raise TypeError("attrs must be a dict")
        self._attrs = value

    @property
    def flags(self):
        """Flags 对象 (主流库 3.x 对齐，属性/下标读写均作用于父对象)。"""
        from .dtypes import Flags

        return Flags(self)

    def set_flags(self, *, copy=no_default, allows_duplicate_labels=None) -> "DataFrame":
        """设置标志并返回新 DataFrame (主流库 3.x 对齐，CoW 语义)。

        :param copy: 已弃用参数，保留以对齐签名（主流库 3.0 起 CoW 恒开启）
        :param allows_duplicate_labels: 是否允许重复标签
        """
        if allows_duplicate_labels is not None and not isinstance(
            allows_duplicate_labels, bool
        ):
            raise TypeError("allows_duplicate_labels must be a bool or None")
        out = self.copy(deep=True)
        flags = dict(getattr(self, "_flags", {}))
        if allows_duplicate_labels is not None:
            flags["allows_duplicate_labels"] = allows_duplicate_labels
        out._flags = flags
        return out

    @property
    def sparse(self):
        """稀疏访问器（不支持，抛出 NotImplementedError）。"""
        raise NotImplementedError("DataFrame.sparse not supported")

    # ====================================================================
    # 扩展功能：数据质量 / 清洗 / 高级统计（主流库 之外的增强）
    # ====================================================================

    def profile(self) -> "DataFrame":
        """生成数据概览报告。

        返回一个 DataFrame，每行对应原 DataFrame 的一列，包含：
        - dtype: 列数据类型
        - count: 非空值数
        - missing: 缺失值数
        - missing_rate: 缺失率（0~1）
        - unique: 唯一值数
        - sample: 前三个非空值样本
        - mean / std / min / max: 数值列的统计指标（非数值列为 None）

        Returns:
            DataFrame: 概览报告

        Examples:
            >>> df = DataFrame({"a": [1, 2, None, 4], "b": ["x", "y", "z", None]})
            >>> report = df.profile()
            >>> list(report["a"].values)[0]  # dtype
            'float64'
        """
        n = len(self)
        # 利用辅助函数 + 列表推导式构建行数据
        stats: List[Dict[str, Any]] = []

        def _col_stats(col: str) -> Dict[str, Any]:
            """计算单列的统计信息。"""
            series = self._inner.get_column(col)
            values = list(series.values)
            non_null = [v for v in values if v is not None]
            count = len(non_null)
            missing = n - count
            unique = len(set(non_null))
            sample = non_null[:3]
            # 数值列才计算统计指标
            is_numeric = series.dtype in ("int64", "float64")
            if is_numeric and non_null:
                mean_v = sum(non_null) / count
                std_v = (
                    (sum((v - mean_v) ** 2 for v in non_null) / (count - 1)) ** 0.5
                    if count > 1
                    else None
                )
                min_v = min(non_null)
                max_v = max(non_null)
            else:
                mean_v = std_v = min_v = max_v = None
            return {
                "column": col,
                "dtype": series.dtype,
                "count": count,
                "missing": missing,
                "missing_rate": missing / n if n > 0 else 0.0,
                "unique": unique,
                "sample": str(sample),
                "mean": mean_v,
                "std": std_v,
                "min": min_v,
                "max": max_v,
            }

        # 使用列表推导式替代显式 for 循环
        stats = [_col_stats(c) for c in self._columns]
        return DataFrame(stats)

    def validate(self, schema: Dict[str, Dict[str, Any]]) -> List[str]:
        """按模式校验数据。

        Parameters:
            schema: {列名: {规则: 值}}，支持的规则：
                - dtype: 期望的 dtype 字符串
                - non_null: True 表示不允许缺失
                - min / max: 数值范围

        Returns:
            List[str]: 错误信息列表（空列表表示校验通过）

        Examples:
            >>> df = DataFrame({"a": [1, 2, None]})
            >>> errors = df.validate({"a": {"non_null": True, "min": 0}})
            >>> len(errors) > 0
            True
        """
        errors: List[str] = []

        def _check_one(col: str, rule: Dict[str, Any]) -> List[str]:
            """校验单列，返回错误信息列表。"""
            errs: List[str] = []
            if col not in self._columns:
                errs.append(f"列 '{col}' 不存在")
                return errs
            series = self._inner.get_column(col)
            values = list(series.values)
            # dtype 校验
            if "dtype" in rule and series.dtype != rule["dtype"]:
                errs.append(
                    f"列 '{col}' dtype 不匹配: 期望 {rule['dtype']}, 实际 {series.dtype}"
                )
            # non_null 校验
            if rule.get("non_null") and any(v is None for v in values):
                null_count = sum(1 for v in values if v is None)
                errs.append(f"列 '{col}' 存在 {null_count} 个空值，违反 non_null 规则")
            # min / max 校验
            if rule.get("min") is not None:
                bad = [v for v in values if v is not None and v < rule["min"]]
                if bad:
                    errs.append(f"列 '{col}' 有 {len(bad)} 个值小于 min={rule['min']}")
            if rule.get("max") is not None:
                bad = [v for v in values if v is not None and v > rule["max"]]
                if bad:
                    errs.append(f"列 '{col}' 有 {len(bad)} 个值大于 max={rule['max']}")
            return errs

        # 使用列表推导式 + chain 展开校验结果
        from itertools import chain

        errors = list(
            chain.from_iterable(_check_one(col, rule) for col, rule in schema.items())
        )
        return errors

    def detect_outliers(
        self, columns: Optional[List[str]] = None, method: str = "iqr"
    ) -> "DataFrame":
        """检测异常值。

        Parameters:
            columns: 要检测的列名列表，None 表示所有数值列
            method: 检测方法，'iqr' (四分位距) 或 'zscore' (Z-score)

        Returns:
            DataFrame: 布尔类型 DataFrame，True 表示该位置是异常值

        Examples:
            >>> df = DataFrame({"a": [1, 2, 3, 100]})
            >>> outliers = df.detect_outliers(method="iqr")
            >>> outliers["a"].values[-1]
            True
        """
        # 默认所有数值列
        if columns is None:
            columns = [
                c
                for c in self._columns
                if self._inner.get_column(c).dtype in ("int64", "float64")
            ]
        if not columns:
            return DataFrame({})

        def _detect_col(col: str) -> List[bool]:
            """检测单列的异常值。"""
            values = self._inner.get_column(col).values
            non_null = [v for v in values if v is not None]
            if len(non_null) < 4:
                return [False] * len(values)

            if method == "iqr":
                sorted_vals = sorted(non_null)
                q1 = sorted_vals[len(sorted_vals) // 4]
                q3 = sorted_vals[3 * len(sorted_vals) // 4]
                iqr = q3 - q1
                lower = q1 - 1.5 * iqr
                upper = q3 + 1.5 * iqr
                return [(v is not None and (v < lower or v > upper)) for v in values]
            elif method == "zscore":
                mean_v = sum(non_null) / len(non_null)
                std_v = (
                    sum((v - mean_v) ** 2 for v in non_null) / len(non_null)
                ) ** 0.5
                if std_v == 0:
                    return [False] * len(values)
                # 工业标准：|z| > 2 视为异常值
                return [
                    (v is not None and abs((v - mean_v) / std_v) > 2) for v in values
                ]
            raise ValueError(f"Unsupported method: {method}")

        # 使用字典推导式构建结果
        result = {col: _detect_col(col) for col in columns}
        return DataFrame(result)

    def compare_with(self, other: "DataFrame", show_all: bool = False) -> "DataFrame":
        """增强版对比，默认只展示差异行。

        Parameters:
            other: 另一个 DataFrame，需具有相同的列结构
            show_all: True 表示展示所有行，False 只展示有差异的行

        Returns:
            DataFrame: 差异行 DataFrame

        Examples:
            >>> df1 = DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
            >>> df2 = DataFrame({"a": [1, 2, 9], "b": [4, 5, 7]})
            >>> diff = df1.compare_with(df2)
            >>> len(diff) == 1
            True
        """
        if self._columns != other._columns:
            raise ValueError("两 DataFrame 列结构不一致")

        # 使用 zip + 列表推导式标记差异行
        n = len(self)
        diff_flags = [
            any(self[c].values[i] != other[c].values[i] for c in self._columns)
            for i in range(n)
        ]
        target_indices = (
            list(range(n)) if show_all else [i for i, f in enumerate(diff_flags) if f]
        )
        # 收集差异行：每行包含每列的 _self 和 _other 两个版本
        rows = []
        for i in target_indices:
            row = {}
            for c in self._columns:
                row[f"{c}_self"] = self[c].values[i]
                row[f"{c}_other"] = other[c].values[i]
            rows.append(row)
        return DataFrame(rows)

    def snapshot(self, path: str) -> None:
        """保存当前状态快照（含索引、列名、dtype、数据）。

        Parameters:
            path: 快照文件路径（.json 格式）

        Examples:
            >>> import tempfile, os
            >>> df = DataFrame({"a": [1, 2, 3]})
            >>> with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as f:
            ...     path = f.name
            >>> df.snapshot(path)
            >>> os.path.exists(path)
            True
        """
        import json

        state = {
            "columns": list(self._columns),
            "dtypes": {c: self._inner.get_column(c).dtype for c in self._columns},
            "index": list(self._index) if self._index else None,
            "data": [
                {c: self[c].values[i] for c in self._columns} for i in range(len(self))
            ],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, default=str)

    @classmethod
    def from_snapshot(cls, path: str) -> "DataFrame":
        """从快照恢复 DataFrame。

        Parameters:
            path: 快照文件路径

        Examples:
            >>> df = DataFrame({"a": [1, 2, 3]})
            >>> df.snapshot('/tmp/snap.json')  # doctest: +SKIP
            >>> df2 = DataFrame.from_snapshot('/tmp/snap.json')  # doctest: +SKIP
        """
        import json

        with open(path, "r", encoding="utf-8") as f:
            state = json.load(f)
        df = cls(state["data"], columns=state["columns"])
        if state.get("index"):
            df._index = list(state["index"])
        return df

    def clean(self) -> "DataFrame":
        """一键清洗：去重 / 去空行 / 类型推断 / 列名标准化。

        Returns:
            DataFrame: 清洗后的 DataFrame

        Examples:
            >>> df = DataFrame({"A ": [1, 1, None], "b": [4, None, 6]})
            >>> cleaned = df.clean()
            >>> 'A ' in cleaned.columns
            False
        """
        # 1) 列名标准化（去空格 / 小写 / 替换特殊字符）
        rename_map = {
            c: c.strip().lower().replace(" ", "_").replace("-", "_")
            for c in self._columns
        }
        df_renamed = self.rename(columns=rename_map)
        # 2) 去重行
        df_dedup = df_renamed.drop_duplicates()
        # 3) 去除全空行
        keep_indices = [
            i
            for i in range(len(df_dedup))
            if any(df_dedup[c].values[i] is not None for c in df_dedup._columns)
        ]
        # 使用 iloc 选取行
        if keep_indices:
            return df_dedup.iloc[keep_indices]
        return df_dedup

    def standardize_names(self) -> "DataFrame":
        """列名标准化（去空格 / 统一小写 / 特殊字符替换）。

        Examples:
            >>> df = DataFrame({"First Name": [1], "Last Name": [2]})
            >>> df2 = df.standardize_names()
            >>> list(df2.columns)
            ['first_name', 'last_name']
        """
        rename_map = {
            c: c.strip().lower().replace(" ", "_").replace("-", "_").replace(".", "_")
            for c in self._columns
        }
        return self.rename(columns=rename_map)

    def normalize(
        self,
        columns: Optional[List[str]] = None,
        method: str = "minmax",
    ) -> "DataFrame":
        """数值列归一化。

        Parameters:
            columns: 要归一化的列名列表，None 表示所有数值列
            method: 归一化方法，'minmax' (默认) / 'zscore' / 'robust'

        Returns:
            DataFrame: 归一化后的 DataFrame（仅含目标列）

        Examples:
            >>> df = DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
            >>> norm = df.normalize(method="minmax")
            >>> abs(norm["a"].values[0]) < 1e-9
            True
            >>> abs(norm["a"].values[2] - 1.0) < 1e-9
            True
        """
        if columns is None:
            columns = [
                c
                for c in self._columns
                if self._inner.get_column(c).dtype in ("int64", "float64")
            ]
        if not columns:
            return DataFrame({})

        def _normalize_col(col: str) -> List[Optional[float]]:
            """归一化单列。"""
            values = self._inner.get_column(col).values
            non_null = [v for v in values if v is not None]
            if not non_null:
                return values

            if method == "minmax":
                lo = min(non_null)
                hi = max(non_null)
                rng = hi - lo
                return [
                    (None if v is None else (0.0 if rng == 0 else (v - lo) / rng))
                    for v in values
                ]
            elif method == "zscore":
                mean_v = sum(non_null) / len(non_null)
                std_v = (
                    sum((v - mean_v) ** 2 for v in non_null) / len(non_null)
                ) ** 0.5
                if std_v == 0:
                    return [0.0 if v is not None else None for v in values]
                return [(None if v is None else (v - mean_v) / std_v) for v in values]
            elif method == "robust":
                sorted_vals = sorted(non_null)
                median = sorted_vals[len(sorted_vals) // 2]
                q1 = sorted_vals[len(sorted_vals) // 4]
                q3 = sorted_vals[3 * len(sorted_vals) // 4]
                iqr = q3 - q1
                if iqr == 0:
                    return [0.0 if v is not None else None for v in values]
                return [(None if v is None else (v - median) / iqr) for v in values]
            raise ValueError(f"Unsupported method: {method}")

        # 使用字典推导式构建归一化结果
        result = {col: _normalize_col(col) for col in columns}
        return DataFrame(result)

    # ------------------------------------------------------------------
    # 流式处理接口
    # ------------------------------------------------------------------

    def to_stream(self, chunk_size: int = 1000) -> "StreamDataFrame":
        """将当前 DataFrame 转为流式对象，按 chunk_size 切分。

        :param chunk_size: 每块行数（默认 1000）
        :return: StreamDataFrame 流式对象

        Examples:
            >>> sdf = df.to_stream(chunk_size=100)
            >>> result = sdf.filter(lambda c: c['x'].sum() > 0).collect()
        """
        from .io import StreamDataFrame

        nrows = self._nrows
        chunks = [
            self.iloc[i : i + chunk_size] for i in range(0, nrows, chunk_size)  # noqa
        ]  # noqa
        return StreamDataFrame(chunks)

    def pipeline(self, *funcs):
        """链式管道：依次对 DataFrame 应用 funcs 中的每个函数。

        :param funcs: 一组接受 DataFrame 并返回 DataFrame 的函数
        :return: 处理后的 DataFrame

        Examples:
            >>> result = df.pipeline(
            ...     lambda d: d[d['x'] > 0],
            ...     lambda d: d.assign(y=d['x'] * 2),
            ... )
        """
        result = self
        for func in funcs:
            result = func(result)
        return result

    def lazy(self) -> "LazyFrame":
        """将 DataFrame 包装为 LazyFrame，支持惰性求值。

        :return: LazyFrame 实例

        Examples:
            >>> from veloxframe import col
            >>> result = df.lazy().filter(col('x') > 0).select(['x', 'y']).collect()
        """
        from .lazyframe import LazyFrame

        return LazyFrame(self)

    def boxplot(
        self,
        column=None,
        by=None,
        ax=None,
        fontsize=None,
        rot: int = 0,
        grid: bool = True,
        figsize=None,
        layout=None,
        return_type=None,
        backend=None,
        **kwargs,
    ):
        """箱线图 (主流库 对齐，委托 plot(kind='box'))。

        :param column: 要画箱线图的列 (None = 所有列)
        :param by: 分组列 (签名兼容)
        :param ax: matplotlib axes
        :return: matplotlib axes
        """
        if column is not None:
            cols = [column] if isinstance(column, str) else list(column)
            return self[cols].plot(kind="box", ax=ax, **kwargs)
        return self.plot(kind="box", ax=ax, **kwargs)

    def plot(self, x=None, y=None, kind="line", **kwargs):
        """绘制 DataFrame。

        Parameters
        ----------
        x : str, optional
            x 轴列名（scatter / bar 等需要）。
        y : str, optional
            y 轴列名（scatter 需要）。
        kind : str, default "line"
            图表类型: "line" / "scatter" / "bar" / "barh" / "hist" / "box"。
        **kwargs
            传递给 rsplotlib 的其他参数。
        """
        try:
            from rsplotlib import pyplot as plt

            fig, ax = plt.subplots()

            if kind == "scatter":
                # 散点图：需要 x 和 y 指定列
                if x is None or y is None:
                    raise ValueError("scatter plot requires x and y column names")
                x_data = self._inner.get_column(x).values
                y_data = self._inner.get_column(y).values
                ax.scatter(x_data, y_data, **kwargs)
            elif kind == "bar":
                labels = list(self._index) if self._index else list(range(self._nrows))
                if y is not None:
                    cols = [y] if isinstance(y, str) else list(y)
                else:
                    cols = self._columns
                for c in cols:
                    ax.bar(
                        labels,
                        self._inner.get_column(c).values,
                        label=c,
                        **kwargs,
                    )
                ax.legend(loc="best")
            elif kind == "barh":
                labels = list(self._index) if self._index else list(range(self._nrows))
                if y is not None:
                    cols = [y] if isinstance(y, str) else list(y)
                else:
                    cols = self._columns
                for c in cols:
                    ax.barh(
                        labels,
                        self._inner.get_column(c).values,
                        label=c,
                        **kwargs,
                    )
                ax.legend(loc="best")
            elif kind == "hist":
                if y is not None:
                    cols = [y] if isinstance(y, str) else list(y)
                else:
                    cols = self._columns
                for c in cols:
                    ax.hist(self._inner.get_column(c).values, label=c, **kwargs)
                ax.legend(loc="best")
            elif kind == "box":
                if y is not None:
                    cols = [y] if isinstance(y, str) else list(y)
                else:
                    cols = self._columns
                data = [self._inner.get_column(c).values for c in cols]
                ax.boxplot(data, labels=cols, **kwargs)
            else:
                # 默认折线图
                for c in self._columns:
                    ax.plot(
                        list(self._index) if self._index else list(range(self._nrows)),
                        self._inner.get_column(c).values,
                        label=c,
                        **kwargs,
                    )
                ax.legend(loc="best")
            return ax
        except ImportError:
            raise NotImplementedError("plot requires rsplotlib")

    # ---------- 逐元素谓词 / 标量提取 (主流库 对齐) ----------

    def isin(self, values) -> "DataFrame":
        """判断每个元素是否在 values 中。

        :param values: dict | list | set | tuple | Series | DataFrame
            - dict: ``{列名: 值列表}``，逐列判断
            - list/set: 所有列判断元素是否在集合中
            - Series: 判断元素是否在该 Series 的取值中
            - DataFrame: 逐列判断元素是否在对应列的取值中
        :return: bool 型 DataFrame

        Examples:
            >>> df = DataFrame({'A': [1, 2, 3], 'B': ['x', 'y', 'x']})
            >>> df.isin([1, 'x'])
               A      B
            0  True   True
            1  False  False
            2  False  True
        """
        result: Dict[str, list] = {}
        if isinstance(values, dict):
            for c in self._columns:
                if c in values:
                    col = self._get_column_as_series(c)
                    result[c] = col.isin(values[c]).to_list()
                else:
                    result[c] = [False] * self._nrows
            return DataFrame(result, index=list(self._index))
        if isinstance(values, DataFrame):
            for c in self._columns:
                own = self._get_column_as_series(c).to_list()
                if c in values._columns:
                    other_set = set(values._get_column_as_series(c).to_list())
                else:
                    other_set = set()
                result[c] = [v in other_set for v in own]
            return DataFrame(result, index=list(self._index))
        if isinstance(values, Series):
            val_set = set(values.to_list())
        else:
            val_set = set(values)
        for c in self._columns:
            own = self._get_column_as_series(c).to_list()
            result[c] = [v in val_set for v in own]
        return DataFrame(result, index=list(self._index))

    def bool(self) -> bool:
        """当 DataFrame 只有一个元素时返回其布尔值。

        :raises ValueError: size != 1
        """
        if self.size != 1:
            raise ValueError(
                "can only call bool on a DataFrame with exactly one element"
            )
        return bool(self._get_column_as_series(self._columns[0]).to_list()[0])

    def item(self):
        """返回唯一元素作为 Python 标量 (仅 size == 1 时有效)。

        :raises ValueError: size != 1
        """
        if self.size != 1:
            raise ValueError("can only convert an array of size 1 to a Python scalar")
        return self._get_column_as_series(self._columns[0]).to_list()[0]

    def set_axis(self, labels, *, axis: int = 0, copy=no_default_true) -> "DataFrame":
        """设置轴标签。

        :param labels: 标签列表
        :param axis: 0 表示 index，1 表示 columns
        :param copy: 是否复制数据
        :return: DataFrame

        Examples:
            >>> df = DataFrame({'A': [1, 2]})
            >>> df.set_axis(['x', 'y']).index
            ['x', 'y']
        """
        # 主流库 3.1.1: labels 不接受 callable（Index 需集合输入）
        if callable(labels):
            raise TypeError(
                "Index(...) must be called with a collection of some kind, "
                f"{labels} was passed"
            )
        df = self.copy(deep=copy) if copy else self
        labels = list(labels)
        if axis == 0:
            if len(labels) != self._nrows:
                raise ValueError(
                    f"Length of labels ({len(labels)}) must match the "
                    f"size of the axis ({self._nrows})"
                )
            df._index = labels
        elif axis == 1:
            if len(labels) != len(self._columns):
                raise ValueError(
                    f"Length of labels ({len(labels)}) must match the "
                    f"number of columns ({len(self._columns)})"
                )
            # 使用 columns setter 同步 Rust 端列名（直接改 _columns 不会更新 _inner）
            df.columns = labels
        else:
            raise ValueError(f"No axis named {axis} for object type DataFrame")
        return df

    # ---------- 窗口操作 (逐列委托 Series 实现，返回 DataFrame) ----------

    def rolling(
        self,
        window,
        min_periods: Optional[int] = None,
        center: bool = False,
        win_type: Optional[str] = None,
        on=None,
        closed: Optional[str] = None,
        step: Optional[int] = None,
        method: str = "single",
    ) -> "_DataFrameRolling":
        """滚动窗口 (主流库 对齐)。

        :param window: 窗口大小
        :param min_periods: 最少非空值数 (默认 = window)
        :param center: 是否居中窗口
        :param win_type: 窗口类型 (boxcar/triang 等)
        :param on: 按指定列的时间索引滚动 (暂不支持)
        :param axis: 轴方向 (仅 0)
        :param closed: 闭合方式
        :return: _DataFrameRolling 窗口对象

        Examples:
            >>> df = DataFrame({'A': [1, 2, 3, 4]})
            >>> df.rolling(2).mean()['A'].tolist()
            [NaN, 1.5, 2.5, 3.5]
        """
        if on is not None:
            if not isinstance(window, int):
                raise NotImplementedError(
                    "time-based rolling(on=...) 暂不支持，请使用整数 window"
                )
            if on not in self._columns:
                raise ValueError(f"on column {on!r} not found")
        if not isinstance(window, str) and window < 0:
            raise ValueError("window must be an integer 0 or greater")
        return _DataFrameRolling(
            self,
            window=window,
            min_periods=min_periods,
            center=center,
            win_type=win_type,
            closed=closed,
            step=step,
            on_column=on,
        )

    def expanding(self, min_periods: int = 1, method: str = "single") -> "_DataFrameExpanding":
        """扩展窗口 (主流库 对齐)。

        :param min_periods: 最少非空值数
        :return: _DataFrameExpanding 窗口对象
        """
        if min_periods < 1:
            raise ValueError("min_periods must be >= 1")
        return _DataFrameExpanding(self, min_periods=min_periods)

    def ewm(
        self,
        com: Optional[float] = None,
        span: Optional[int] = None,
        halflife: Optional[float] = None,
        alpha: Optional[float] = None,
        min_periods: int = 0,
        adjust: bool = True,
        ignore_na: bool = False,
        times=None,
        method: str = "single",
    ) -> "_DataFrameEWM":
        """指数加权移动窗口 (主流库 对齐)。

        :param com: 质心，alpha = 1/(com+1)
        :param span: N 日跨度，alpha = 2/(span+1)
        :param halflife: 半衰期
        :param alpha: 平滑因子 (0 < alpha <= 1)
        :param min_periods: 最少非空值数
        :param adjust: 是否使用调整因子
        :param ignore_na: 是否忽略缺失权重 (签名兼容)
        :param axis: 轴方向 (仅 0)
        :param times: 时间权重 (签名兼容)
        :param method: 计算方法 (签名兼容)
        :return: _DataFrameEWM 窗口对象
        """
        return _DataFrameEWM(
            self,
            com=com,
            span=span,
            halflife=halflife,
            alpha=alpha,
            min_periods=min_periods,
            adjust=adjust,
            ignore_na=ignore_na,
        )

    def resample(
        self,
        rule,
        closed=None,
        label=None,
        convention: str = "start",
        on=None,
        level=None,
        origin="start_day",
        offset=None,
        group_keys: bool = False,
    ) -> "_DataFrameResampler":
        """时间序列重采样 (主流库 对齐)。

        :param rule: 频率字符串 ('D'日, 'W'周, 'ME'月末, 'YE'年末, 'h'时, 'min'分)
        :param on: 按指定列重采样
        :param origin: 桶网格锚点 'epoch'/'start'/'start_day'/'end'/'end_day' 或时间
        :param closed: 桶区间闭合侧 'left'/'right'
        :param label: 桶标签边 'left'/'right'
        :param offset: 桶网格位移（timedelta 或可解析字符串）
        :return: _DataFrameResampler 重采样对象，可调用 .sum()/.mean() 等
        :raises TypeError: index 非 datetime
        """
        if on is not None:
            if on not in self._columns:
                raise ValueError(f"on column {on!r} not found")
            on_vals = list(self._get_column_as_series(on).values)
            if not all(isinstance(v, datetime) for v in on_vals if v is not None):
                # datetime 列经 Rust 存储后为字符串，尝试解析还原
                from ._datetime.datetime import to_datetime as _to_datetime

                try:
                    parsed = _to_datetime(on_vals)
                    on_vals = (
                        list(parsed.values)
                        if hasattr(parsed, "values")
                        else list(parsed)
                    )
                except Exception as exc:
                    raise TypeError(
                        "resample(on=...) requires a datetime column"
                    ) from exc
                if not all(isinstance(v, datetime) for v in on_vals if v is not None):
                    raise TypeError("resample(on=...) requires a datetime column")
            return _DataFrameResampler(
                self,
                rule,
                on_vals,
                on_column=on,
                origin=origin,
                closed=closed,
                label=label,
                offset=offset,
            )
        index = self._index if self._index is not None else list(range(self._nrows))
        if not all(isinstance(i, datetime) for i in index):
            raise TypeError(
                "resample requires a datetime index; use to_datetime() to convert"
            )
        return _DataFrameResampler(
            self,
            rule,
            index,
            origin=origin,
            closed=closed,
            label=label,
            offset=offset,
        )

    def asof(self, where, subset=None):
        """返回 index <= where 的最后一行 (主流库 2.1+，要求索引单调)。

        :param where: 索引标签或标签列表
        :return: DataFrame (每个 where 一行，无匹配则整行 None)
        :raises ValueError: 索引非单调
        """
        idx = list(self._index) if self._index is not None else list(range(self._nrows))
        if not all(a <= b for a, b in zip(idx, idx[1:])):
            raise ValueError("index must be monotonic for asof")
        single = not isinstance(where, (list, tuple))
        ws = [where] if single else list(where)
        col_vals = {
            c: list(self._get_column_as_series(c).values) for c in self._columns
        }
        rows = {c: [] for c in self._columns}
        for w in ws:
            row_i = None
            for i in range(len(idx) - 1, -1, -1):
                try:
                    if idx[i] <= w:
                        row_i = i
                        break
                except TypeError:
                    continue
            for c in self._columns:
                rows[c].append(None if row_i is None else col_vals[c][row_i])
        return DataFrame(rows, index=ws)

    def reshape(self, *shape, order="C", value_index=None, columns=None, index=None):
        """二维矩阵重塑 (主流库 2.1+，C 顺序)。

        值按行优先读出，写入新形状。

        :param shape: 目标形状 (nrows, ncols)
        :param order: 读取顺序 (仅支持 C)
        :param columns: 新列名 (默认 0..ncols-1)
        :param index: 新行索引 (默认 0..nrows-1)
        :raises ValueError: 元素数量不匹配
        """
        if value_index is not None:
            raise NotImplementedError(
                "only 2D matrix reshape is supported (value_index=... not supported)"
            )
        # 支持单个 (nrows, ncols) tuple 入参 (主流库 对齐)
        if len(shape) == 1 and isinstance(shape[0], (tuple, list)):
            shape = tuple(shape[0])
        if len(shape) != 2:
            raise ValueError("reshape requires exactly 2 dimensions")
        r, c = int(shape[0]), int(shape[1])
        n = self._nrows * len(self._columns)
        if r * c != n:
            raise ValueError(f"cannot reshape array of size {n} into shape {(r, c)}")
        if order != "C":
            raise NotImplementedError("only order='C' is supported")
        col_vals = {
            cn: self._get_column_as_series(cn).to_list() for cn in self._columns
        }
        flat: list = []
        for i in range(self._nrows):
            for cn in self._columns:
                flat.append(col_vals[cn][i])
        names = list(columns) if columns is not None else [str(j) for j in range(c)]
        out = {name: [] for name in names}
        for i in range(r):
            for j in range(c):
                out[names[j]].append(flat[i * c + j])
        row_index = list(index) if index is not None else list(range(r))
        return DataFrame(out, index=row_index)

    # ---------- 访问器 ----------

    @property
    def str(self) -> "_DataFrameStrAccessor":
        """字符串访问器：对所有字符串列应用字符串方法，返回 DataFrame。"""
        return _DataFrameStrAccessor(self)

    @property
    def dt(self) -> "_DataFrameDatetimeAccessor":
        """日期时间访问器：对所有 datetime 列应用方法/属性，返回 DataFrame。"""
        return _DataFrameDatetimeAccessor(self)

    # ---------- Period / Timestamp 转换 ----------

    def to_period(self, freq=None, axis: int = 0, copy=no_default_true) -> "DataFrame":
        """将 datetime 列/index 转为 Period 类型 (主流库 对齐)。

        :param freq: 频率字符串；None 时使用列的频率 (如有)
        :return: DataFrame

        Examples:
            >>> import datetime
            >>> df = DataFrame({'A': [1, 2]},
            ...                index=[datetime.datetime(2024, 1, 15),
            ...                        datetime.datetime(2024, 3, 20)])
            >>> df.to_period('M').index[0].freq
            'M'
        """
        from ._scalars import Period

        out: Dict[str, list] = {}
        for c in self._columns:
            s = self._get_column_as_series(c)
            if str(s.dtype).startswith("datetime64"):
                out[c] = [
                    Period(v, freq) if v is not None else None for v in s.to_list()
                ]
            else:
                out[c] = list(s.to_list())
        index = list(self._index)
        if index and all(isinstance(v, datetime) for v in index):
            index = [Period(v, freq) for v in index]
        result_df = DataFrame(out, index=index)
        # Rust 层会把 Period 对象字符串化，写入对象缓存（混合类型列机制），
        # 使 _get_column_as_series 能还原出 Period 对象（含 freq）
        for c, vals in out.items():
            if any(v is not None and hasattr(v, "freq") for v in vals):
                result_df._col_dtypes[c] = "object"
                result_df._col_object_values[c] = vals
        return result_df

    def to_timestamp(self, freq=None, how: str = "start", axis: int = 0, copy=no_default_true) -> "DataFrame":
        """将 Period 类型列/index 转回 datetime (to_period 的逆操作)。

        :param freq: 频率字符串 (签名兼容)
        :param how: 'start'/'end'/'middle' (签名兼容)
        :return: DataFrame
        """
        out: Dict[str, list] = {}
        for c in self._columns:
            s = self._get_column_as_series(c)
            vals = s.to_list()
            if any(v is not None and hasattr(v, "freq") for v in vals):
                out[c] = [
                    v.to_timestamp(how)
                    if v is not None and hasattr(v, "to_timestamp")
                    else v
                    for v in vals
                ]
            else:
                out[c] = list(vals)
        index = list(self._index)
        if index and all(hasattr(v, "freq") for v in index):
            index = [
                v.to_timestamp(how) if hasattr(v, "to_timestamp") else v
                for v in index
            ]
        return DataFrame(out, index=index)

    # ---------- clip 变体 ----------

    def clip_lower(
        self, lower, axis: Optional[int] = None, inplace: bool = False, **kwargs
    ) -> "DataFrame":
        """仅按下限裁剪 (等价于 ``clip(lower=lower)``)。

        :param lower: 下限
        :param axis: 轴方向 (签名兼容)
        :param inplace: 是否原地修改 (False 时返回新 DataFrame)
        :return: DataFrame
        """
        result = self.clip(lower=lower)
        if inplace:
            self._reload(
                {c: result._get_column_as_series(c).to_list() for c in self._columns}
            )
            return self
        return result

    def clip_upper(
        self, upper, axis: Optional[int] = None, inplace: bool = False, **kwargs
    ) -> "DataFrame":
        """仅按上限裁剪 (等价于 ``clip(upper=upper)``)。

        :param upper: 上限
        :param axis: 轴方向 (签名兼容)
        :param inplace: 是否原地修改 (False 时返回新 DataFrame)
        :return: DataFrame
        """
        result = self.clip(upper=upper)
        if inplace:
            self._reload(
                {c: result._get_column_as_series(c).to_list() for c in self._columns}
            )
            return self
        return result

    # ---------- 构造 / 导出补全 ----------

    @classmethod
    def from_items(cls, items, columns=None, dtype=None) -> "DataFrame":
        """从 items 列表构造 DataFrame (主流库 对齐)。

        :param items: 标量列表，或 (索引, 值) 元组列表
        :param columns: 可选列名 (提供时每个 item 视为一行)
        :param dtype: 可选数据类型
        :return: DataFrame
        """
        items = list(items)
        if columns is None:
            if items and all(
                isinstance(it, (list, tuple)) and len(it) == 2 for it in items
            ):
                # (索引, 值) 元组对 -> 单列 + 自定义索引
                index = [it[0] for it in items]
                values = [it[1] for it in items]
                return cls({"0": values}, index=index, dtype=dtype)
            return cls({"0": items}, dtype=dtype)
        rows = [list(it) if isinstance(it, (list, tuple)) else [it] for it in items]
        return cls(rows, columns=columns, dtype=dtype)

    def to_xml(
        self,
        path_or_buffer=None,
        *,
        index: bool = True,
        root_name: str = "data",
        row_name: str = "row",
        na_rep=None,
        attr_cols=None,
        elem_cols=None,
        namespaces=None,
        prefix=None,
        encoding: str = "utf-8",
        xml_declaration: bool = True,
        pretty_print: bool = True,
        parser: str = "lxml",
        stylesheet=None,
        compression: str = "infer",
        storage_options=None,
        **kwargs,
    ):
        """写入 XML 文件或返回 XML 字符串 (主流库 对齐)。

        :param path_or_buffer: 文件路径；None 时返回字符串
        :param index: 是否写入索引
        :param root_name: 根节点名
        :param row_name: 行节点名
        :return: path_or_buffer 为 None 时返回 XML 字符串
        """
        from .io import to_xml as _to_xml

        return _to_xml(
            self,
            path_or_buffer=path_or_buffer,
            index=index,
            root_name=root_name,
            row_name=row_name,
            **kwargs,
        )

    def hist(
        self,
        data=None,
        column=None,
        by=None,
        grid: bool = True,
        xlabelsize=None,
        xrot=None,
        ylabelsize=None,
        yrot=None,
        ax=None,
        sharex: bool = False,
        sharey: bool = False,
        figsize=None,
        layout=None,
        bins=10,
        backend=None,
        legend: bool = False,
        **kwargs,
    ):
        """数值列直方图 (主流库 对齐，matplotlib 后端)。

        :param column: 指定列（默认所有数值列）
        :param layout: 子图布局 (rows, cols)，默认自动
        :return: 使用的 ax 列表
        """
        import math

        try:
            import matplotlib.pyplot as plt
        except ImportError:
            raise ImportError("matplotlib is required for hist()")

        if column is not None:
            cols = [column] if not isinstance(column, (list, tuple)) else list(column)
        else:
            cols = []
            for c in self._columns:
                vals = [v for v in self._inner.get_column(c).values if v is not None]
                if vals and all(
                    isinstance(v, (int, float)) and not isinstance(v, bool)
                    for v in vals
                ):
                    cols.append(c)
        if not cols:
            raise ValueError("no numeric columns to plot")
        n = len(cols)
        if layout is None:
            layout = (1, n) if n <= 4 else (math.ceil(n / 4), 4)
        if ax is None:
            fig, axes = plt.subplots(
                *layout, sharex=sharex, sharey=sharey, figsize=figsize
            )
            axes_iter = list(axes.flat)[:n]
        else:
            axes_iter = [ax] if n == 1 else ax
        for c, ax_i in zip(cols, axes_iter):
            vals = [v for v in self._inner.get_column(c).values if v is not None]
            ax_i.hist(vals, bins=bins, **kwargs)
            if grid:
                ax_i.grid(True)
            if xlabelsize is not None:
                ax_i.tick_params(axis="x", labelsize=xlabelsize)
            if ylabelsize is not None:
                ax_i.tick_params(axis="y", labelsize=ylabelsize)
            if xrot is not None:
                plt.setp(ax_i.get_xticklabels(), rotation=xrot)
            if yrot is not None:
                plt.setp(ax_i.get_yticklabels(), rotation=yrot)
            if legend:
                ax_i.legend([str(c)])
        return axes_iter

    def to_xarray(self):
        """转换为 xarray.Dataset (需安装 xarray)。"""
        try:
            import xarray as xr
        except ImportError:
            raise ImportError("xarray is required for to_xarray()")
        dim = self._index_name or "index"
        data_vars = {
            str(c): (dim, self._inner.get_column(c).values) for c in self._columns
        }
        return xr.Dataset(data_vars)


# ============================================================================
# DataFrame 级访问器与窗口包装器 (逐列委托 Series 实现)
# ============================================================================


class _DataFrameStrAccessor:
    """DataFrame.str 访问器：对所有字符串列应用字符串方法，返回 DataFrame。"""

    _DTYPES = ("str", "object", "string")

    def __init__(self, df: DataFrame):
        self._df = df

    def _string_cols(self) -> List[str]:
        return [
            c
            for c in self._df._columns
            if str(self._df._get_column_as_series(c).dtype) in self._DTYPES
        ]

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(f"_DataFrameStrAccessor has no attribute {name!r}")
        df = self._df

        def wrapper(*args, **kwargs):
            cols = self._string_cols()
            if not cols:
                raise AttributeError(f"no string columns to apply {name!r}")
            out: Dict[str, list] = {}
            for c in cols:
                s = df._get_column_as_series(c)
                out[c] = getattr(s.str, name)(*args, **kwargs).to_list()
            return DataFrame(out, index=list(df._index))

        wrapper.__name__ = name
        return wrapper


class _DataFrameDatetimeAccessor:
    """DataFrame.dt 访问器：对所有 datetime 列应用方法/属性，返回 DataFrame。"""

    def __init__(self, df: DataFrame):
        self._df = df

    def _datetime_cols(self) -> List[str]:
        return [
            c
            for c in self._df._columns
            if str(self._df._get_column_as_series(c).dtype).startswith("datetime64")
        ]

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(
                f"_DataFrameDatetimeAccessor has no attribute {name!r}"
            )
        df = self._df
        cols = self._datetime_cols()
        if not cols:
            raise AttributeError(f"no datetime columns to apply {name!r}")

        def _build(out_cols):
            out: Dict[str, list] = {}
            for c in out_cols:
                s = df._get_column_as_series(c)
                result = getattr(s.dt, name)
                out[c] = (
                    result.to_list()
                    if hasattr(result, "to_list")
                    else [result] * len(df)
                )
            return DataFrame(out, index=list(df._index))

        # 用样本列判断属性类型：属性 (如 year/month) 直接求值返回 DataFrame，
        # 方法 (如 strftime) 返回可调用包装器
        sample_attr = getattr(df._get_column_as_series(cols[0]).dt, name)
        if not callable(sample_attr):
            return _build(cols)

        def wrapper(*args, **kwargs):
            out: Dict[str, list] = {}
            for c in cols:
                s = df._get_column_as_series(c)
                result = getattr(s.dt, name)(*args, **kwargs)
                out[c] = (
                    result.to_list()
                    if hasattr(result, "to_list")
                    else [result] * len(df)
                )
            return DataFrame(out, index=list(df._index))

        wrapper.__name__ = name
        return wrapper


class _DataFrameWindowBase:
    """DataFrame 窗口对象基类：逐列委托 Series 窗口，结果组装为 DataFrame。"""

    _op_name: Optional[str] = None  # 对应 Series 上的窗口方法名

    def __init__(self, df: DataFrame, on_column=None, **kwargs):
        self._df = df
        self._on_column = on_column
        self._kwargs = kwargs

    _NUMERIC_DTYPES = ("int64", "float64", "bool")

    def _window_obj(self, series: Series):
        return getattr(series, self._op_name)(**self._kwargs)

    def _is_numeric_col(self, c) -> bool:
        return self._df._inner.get_column(c).dtype in self._NUMERIC_DTYPES

    def _check_numeric(self, numeric_only: bool) -> None:
        # 主流库 3.1.1: 数值聚合遇非数值列抛 DataError（count 豁免）
        if numeric_only:
            return
        from .errors import DataError

        for c in self._df._columns:
            if c == self._on_column:
                continue
            if not self._is_numeric_col(c):
                dtype_name = self._df._inner.get_column(c).dtype
                # 主流库 3.1.1: object dtype 在 DataError 消息中显示为 str
                if dtype_name == "object":
                    dtype_name = "str"
                raise DataError(f"Cannot aggregate non-numeric type: {dtype_name}")

    def _collect(self, op: str, numeric_only: bool = False, *args, **kwargs) -> DataFrame:
        self._check_numeric(numeric_only)
        out: Dict[str, list] = {}
        step = self._kwargs.get("step")
        for c in self._df._columns:
            if numeric_only and not self._is_numeric_col(c):
                continue
            s = self._df._get_column_as_series(c)
            if c == self._on_column:
                # on 列原样透传，不参与窗口计算
                out[c] = s.to_list()
            else:
                w = self._window_obj(s)
                out[c] = getattr(w, op)(*args, **kwargs).to_list()
        src_idx = list(self._df._index)
        if step:
            # 主流库 3.1.1: step 稀疏化索引（位置 0, step, 2*step, ...）
            keep = list(range(0, len(src_idx), step))
            src_idx = [src_idx[i] for i in keep]
            if self._on_column is not None and self._on_column in out:
                on_vals = out[self._on_column]
                out[self._on_column] = [on_vals[i] for i in keep]
        return DataFrame(out, index=src_idx)

    # ---------- 聚合方法 ----------

    def sum(self, numeric_only: bool = False) -> DataFrame:
        return self._collect("sum", numeric_only)

    def mean(self, numeric_only: bool = False) -> DataFrame:
        return self._collect("mean", numeric_only)

    def min(self, numeric_only: bool = False) -> DataFrame:
        return self._collect("min", numeric_only)

    def max(self, numeric_only: bool = False) -> DataFrame:
        return self._collect("max", numeric_only)

    def std(self, numeric_only: bool = False) -> DataFrame:
        return self._collect("std", numeric_only)

    def var(self, numeric_only: bool = False) -> DataFrame:
        return self._collect("var", numeric_only)

    def count(self) -> DataFrame:
        return self._collect("count")

    def median(self, numeric_only: bool = False) -> DataFrame:
        return self._collect("median", numeric_only)

    def apply(self, func, *args, **kwargs) -> DataFrame:
        return self._collect("apply", False, func, *args, **kwargs)

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}[{self._kwargs}] on {list(self._df._columns)}"


class _DataFrameRolling(_DataFrameWindowBase):
    """DataFrame.rolling 窗口对象。"""

    _op_name = "rolling"

    def __init__(
        self,
        df: DataFrame,
        window,
        min_periods: Optional[int] = None,
        center: bool = False,
        win_type: Optional[str] = None,
        closed: Optional[str] = None,
        on_column=None,
        step: Optional[int] = None,
    ):
        super().__init__(
            df,
            on_column=on_column,
            window=window,
            min_periods=min_periods,
            center=center,
            win_type=win_type,
            closed=closed,
            step=step,
        )
        self._window = window

    def quantile(self, q: float = 0.5) -> DataFrame:
        return self._collect("quantile", q)

    def skew(self) -> DataFrame:
        return self._collect("skew")

    def kurt(self) -> DataFrame:
        return self._collect("kurt")

    def sem(self) -> DataFrame:
        return self._collect("sem")


class _DataFrameExpanding(_DataFrameWindowBase):
    """DataFrame.expanding 窗口对象。"""

    _op_name = "expanding"

    def __init__(self, df: DataFrame, min_periods: int = 1):
        super().__init__(df, min_periods=min_periods)


class _DataFrameEWM(_DataFrameWindowBase):
    """DataFrame.ewm 窗口对象。"""

    _op_name = "ewm"

    def __init__(
        self,
        df: DataFrame,
        com: Optional[float] = None,
        span: Optional[float] = None,
        halflife: Optional[float] = None,
        alpha: Optional[float] = None,
        min_periods: int = 0,
        adjust: bool = True,
        ignore_na: bool = False,
    ):
        super().__init__(
            df,
            com=com,
            span=span,
            halflife=halflife,
            alpha=alpha,
            min_periods=min_periods,
            adjust=adjust,
            ignore_na=ignore_na,
        )


class _DataFrameResampler:
    """DataFrame.resample 重采样对象：逐列委托 Series.resample，结果索引取首个列。"""

    def __init__(
        self,
        df: DataFrame,
        rule: str,
        index: list,
        on_column=None,
        origin="start_day",
        closed=None,
        label=None,
        offset=None,
    ):
        self._df = df
        self._rule = rule
        self._index = index
        self._on_column = on_column
        self._origin = origin
        self._closed = closed
        self._label = label
        self._offset = offset

    def _collect(self, op: str, *args, **kwargs) -> DataFrame:
        out: Dict[str, list] = {}
        result_index: Optional[list] = None
        for c in self._df._columns:
            # on= 时 on 列仅作时间轴，不参与聚合输出
            if c == self._on_column:
                continue
            if self._on_column is not None:
                # on 路径：重建 Series，以 on 列值为时间索引
                s = Series(
                    self._df._get_column_as_series(c).to_list(),
                    index=self._index,
                )
            else:
                s = self._df._get_column_as_series(c)
            r = s.resample(
                self._rule,
                origin=self._origin,
                closed=self._closed,
                label=self._label,
                offset=self._offset,
            )
            result = getattr(r, op)(*args, **kwargs)
            out[c] = result.to_list()
            if result_index is None and result._index is not None:
                result_index = list(result._index)
        if result_index is None:
            result_index = list(self._index)
        return DataFrame(out, index=result_index)

    def sum(self) -> DataFrame:
        return self._collect("sum")

    def mean(self) -> DataFrame:
        return self._collect("mean")

    def min(self) -> DataFrame:
        return self._collect("min")

    def max(self) -> DataFrame:
        return self._collect("max")

    def median(self) -> DataFrame:
        return self._collect("median")

    def count(self) -> DataFrame:
        return self._collect("count")

    def std(self) -> DataFrame:
        return self._collect("std")

    def first(self) -> DataFrame:
        return self._collect("first")

    def last(self) -> DataFrame:
        return self._collect("last")

    def var(self) -> DataFrame:
        return self._collect("var")

    def sem(self) -> DataFrame:
        return self._collect("sem")

    def nunique(self) -> DataFrame:
        return self._collect("nunique")

    def quantile(self, q=0.5) -> DataFrame:
        return self._collect("quantile", q)

    def size(self) -> "Series":
        """每个桶的观测数 (含缺失值), 返回 Series (对齐 主流库)。"""
        s = Series([1] * len(self._index), index=list(self._index))
        r = s.resample(
            self._rule,
            origin=self._origin,
            closed=self._closed,
            label=self._label,
            offset=self._offset,
        )
        return r.count()

    def agg(self, func) -> DataFrame:
        if isinstance(func, dict):
            # 每列指定聚合函数, 输出列 = dict 键 (按原列序)
            out: Dict[str, list] = {}
            result_index: Optional[list] = None
            for c in self._df._columns:
                if c == self._on_column or c not in func:
                    continue
                s = (
                    Series(
                        self._df._get_column_as_series(c).to_list(),
                        index=self._index,
                    )
                    if self._on_column is not None
                    else self._df._get_column_as_series(c)
                )
                r = s.resample(
                    self._rule,
                    origin=self._origin,
                    closed=self._closed,
                    label=self._label,
                    offset=self._offset,
                )
                result = getattr(r, str(func[c]))()
                out[c] = result.to_list()
                if result_index is None and result._index is not None:
                    result_index = list(result._index)
            if result_index is None:
                result_index = list(self._index)
            return DataFrame(out, index=result_index)
        return self._collect("agg", func)

    def __getitem__(self, key):
        """列选择 (主流库 DataFrameResampler 语义)：返回 Series 重采样对象。"""
        if isinstance(key, str):
            cols = [key]
        elif isinstance(key, (list, tuple)):
            cols = list(key)
        else:
            raise TypeError(f"unsupported selection type: {type(key).__name__}")
        for c in cols:
            if c not in self._df._columns:
                raise KeyError(f"Column not found: {c}")
        if self._on_column is not None and self._on_column in cols:
            raise KeyError(f"Column not found: {self._on_column}")
        if len(cols) == 1:
            c = cols[0]
            if self._on_column is not None:
                s = Series(
                    self._df._get_column_as_series(c).to_list(),
                    index=list(self._index),
                )
            else:
                s = self._df._get_column_as_series(c)
            return s.resample(self._rule)
        return _DataFrameResampler(
            self._df[cols], self._rule, list(self._index), on_column=self._on_column
        )

    # ---- 主流库 3.x Resampler 表面补齐 (第 19 轮) ----

    @property
    def ndim(self) -> int:
        """主流库 Resampler.ndim (DataFrame 恒为 2)。"""
        return 2

    def _sres(self, c):
        """单列 Resampler (索引级属性不依赖列值)。"""
        s = (
            Series(
                self._df._get_column_as_series(c).to_list(),
                index=list(self._index),
            )
            if self._on_column is not None
            else self._df._get_column_as_series(c)
        )
        return s.resample(
            self._rule,
            origin=self._origin,
            closed=self._closed,
            label=self._label,
            offset=self._offset,
        )

    @property
    def ax(self):
        """原始时间索引 (主流库 Resampler.ax)。"""
        from .indexes.base import DatetimeIndex

        return DatetimeIndex(list(self._index))

    @property
    def binner(self):
        """完整桶区间 (含尾部边界, 主流库 Resampler.binner)。"""
        return self._sres(self._df._columns[0]).binner

    @property
    def ngroups(self) -> int:
        """桶数 (主流库 Resampler.ngroups)。"""
        return self._sres(self._df._columns[0]).ngroups

    @property
    def groups(self) -> dict:
        """{桶: 累计末行位置 (1-based, 空桶前向填充)}。"""
        return self._sres(self._df._columns[0]).groups

    @property
    def indices(self) -> dict:
        """{桶: [原始行位置]}, 仅非空桶。"""
        return self._sres(self._df._columns[0]).indices

    def prod(self) -> DataFrame:
        return self._collect("prod")

    def asfreq(self, fill_value=None) -> DataFrame:
        return self._collect("asfreq", fill_value)

    def ffill(self, limit=None) -> DataFrame:
        return self._collect("ffill", limit)

    def bfill(self, limit=None) -> DataFrame:
        return self._collect("bfill", limit)

    def interpolate(self, method="linear", **kwargs) -> DataFrame:
        return self._collect("interpolate", method)

    def nearest(self, limit=None) -> DataFrame:
        return self._collect("nearest", method="nearest", limit=limit)

    def apply(self, func, *args, **kwargs):
        """每桶子 DataFrame (含空桶) 传 func；全标量结果 → Series，否则按列合并 (主流库 3.x 语义)。"""
        first_r = self._sres(self._df._columns[0])
        labels = list(first_r.asfreq()._index)
        bucket_rows: dict = {}
        for i, dt in enumerate(self._index):
            bucket_rows.setdefault(first_r._bucket_key(dt), []).append(i)
        cols = [c for c in self._df._columns if c != self._on_column]
        results = []
        for k in labels:
            rows = bucket_rows.get(k, [])
            sub = DataFrame(
                {c: [self._df[c].values[i] for i in rows] for c in cols},
                index=[self._index[i] for i in rows],
                # 空桶列传原列 dtype，避免推断成 object (对齐 主流库 空列 float64)
                dtype=(self._df[cols[0]].dtype if not rows and cols else None),
            )
            results.append(func(sub, *args, **kwargs))
        if all(
            isinstance(x, (int, float)) and not isinstance(x, bool) for x in results
        ):
            return Series(results, index=labels)
        col_order: list = []
        norm: list = []
        for res in results:
            if res is None:
                items = []
            elif isinstance(res, DataFrame):
                items = [
                    (c, res._get_column_as_series(c).to_list()) for c in res._columns
                ]
            elif isinstance(res, Series):
                idx = (
                    res._index
                    if res._index is not None
                    else list(range(len(res.values)))
                )
                items = list(zip(idx, res.values))
            else:
                raise TypeError("apply func must return a scalar, Series, or DataFrame")
            for c, _ in items:
                if c not in col_order:
                    col_order.append(c)
            norm.append(dict(items))
        out = {c: [d.get(c) if d else None for d in norm] for c in col_order}
        return DataFrame(out, index=labels)

    def transform(self, func, *args, **kwargs) -> DataFrame:
        """每桶结果广播到原始行 (主流库 3.x 语义；空桶无行)。"""
        cols = [c for c in self._df._columns if c != self._on_column]
        first_r = self._sres(self._df._columns[0])
        bucket_val: dict = {}
        if callable(func):
            bucket_rows: dict = {}
            for i, dt in enumerate(self._index):
                bucket_rows.setdefault(first_r._bucket_key(dt), []).append(i)
            for k, rows in bucket_rows.items():
                sub = DataFrame(
                    {c: [self._df[c].values[i] for i in rows] for c in cols},
                    index=[self._index[i] for i in rows],
                    dtype=(self._df[cols[0]].dtype if not rows and cols else None),
                )
                res = func(sub, *args, **kwargs)
                if isinstance(res, (int, float)) and not isinstance(res, bool):
                    bucket_val[k] = {c: res for c in cols}
                elif isinstance(res, DataFrame):
                    bucket_val[k] = {
                        c: (
                            res._get_column_as_series(c).to_list()[0]
                            if c in res._columns
                            else None
                        )
                        for c in cols
                    }
                elif isinstance(res, Series):
                    # 索引为列名 → 解释为一行，广播到组内各行 (主流库 3.x)
                    ridx = res._index or []
                    if any(c in ridx for c in cols):
                        m = dict(zip(ridx, res.values))
                        bucket_val[k] = {c: m.get(c) for c in cols}
                    else:
                        missing = next((c for c in cols if c not in ridx), 0)
                        raise KeyError(missing)
                else:
                    raise TypeError("transform func must return a scalar, Series, or DataFrame")
        else:
            for c in cols:
                agg = self._sres(c)._aggregate(func)
                for idx, v in zip(agg.index, agg.values):
                    bucket_val.setdefault(idx, {})[c] = v
        out = {c: [] for c in cols}
        for i, dt in enumerate(self._index):
            bv = bucket_val.get(first_r._bucket_key(dt), {})
            for c in cols:
                out[c].append(bv.get(c))
        return DataFrame(out, index=list(self._index))

    def pipe(self, func, *args, **kwargs):
        """将 Resampler 对象传递给函数 (主流库)。"""
        return func(self, *args, **kwargs)

    def aggregate(self, func) -> DataFrame:
        """agg 别名 (主流库)。"""
        return self.agg(func)

    def __getattr__(self, name):
        """列属性访问 → 单列 Resampler (主流库 返回 SeriesGroupBy, 此处为等价 SeriesResampler)。"""
        if name.startswith("_"):
            raise AttributeError(name)
        df = self.__dict__.get("_df")
        if df is None or name not in df._columns:
            raise AttributeError(name)
        return self._sres(name)


# 主流库 3.1.1: 自动生成 TypeError 消息前缀用基类名 NDFrame（不改签名）
DataFrame.fillna.__qualname__ = "NDFrame.fillna"
DataFrame.to_csv.__qualname__ = "NDFrame.to_csv"
DataFrame.resample.__qualname__ = "NDFrame.resample"
DataFrame.shift.__qualname__ = "NDFrame.shift"


class _RecordsDtype:
    """to_records 结果的 dtype 包装 (numpy recarray 兼容: .names)。"""

    def __init__(self, names):
        self.names = list(names)


class _RecordsArray:
    """to_records 结果 (主流库 3.1.1: 结构化数组语义)。

    提供 .dtype.names 与行迭代 (每行 tuple)，兼容 recarray 基本用法。
    """

    def __init__(self, names, rows):
        self._rows = [tuple(r) for r in rows]
        self.dtype = _RecordsDtype(names)

    def __iter__(self):
        return iter(self._rows)

    def __len__(self):
        return len(self._rows)

    def __getitem__(self, i):
        return self._rows[i]

    def tolist(self):
        return [list(r) for r in self._rows]
