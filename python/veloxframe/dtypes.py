"""pandas 兼容的 dtype 描述类 (对齐 pandas 3.1.1)。

包含可空整数/浮点/布尔/字符串 dtype、Categorical/Interval/Period/Sparse
扩展 dtype、带时区的 DatetimeTZDtype、ArrowDtype 占位以及 NDFrame 的
Flags 容器类。

语义基线（2026-11 用 venv 内 pandas 3.1.1 实测）：

- ``Int64Dtype().name == "Int64"``，kind="i"，itemsize=8，repr="Int64Dtype()"
- ``BooleanDtype()`` 的 repr 无括号："BooleanDtype"
- ``StringDtype("pyarrow")`` 在无 pyarrow 时抛 ImportError
- ``CategoricalDtype()`` 的 repr：``CategoricalDtype(categories=None, ordered=False, categories_dtype=None)``
- ``IntervalDtype("float64")`` 的 name 恒为 "interval"，repr="interval[float64]"
- ``PeriodDtype`` 的 freq 为必填位置参数
- ``SparseDtype()`` 默认 "Sparse[float64, nan]"，``SparseDtype("int64")`` 默认填充 0
- ``DatetimeTZDtype`` 位置参数序为 (unit, tz)，tz 必填
- dtype 实例不可调用（pandas 3.x 移除了 dtype(...) 构造数组的入口）
- ``Flags`` 绑定父对象：属性/下标读写，``__setitem__`` 对非 bool 值做
  ``bool()`` 强转，未知键抛 ValueError，无 keys/len/iter
"""

from __future__ import annotations

import math
from typing import Any, Sequence

from ._scalars import NA


# ---------------------------------------------------------------------------
# 基础协议
# ---------------------------------------------------------------------------


class _DtypeBase:
    """所有扩展 dtype 的基类：name/kind/itemsize 与 eq/hash 协议。"""

    name: str = ""
    kind: str = "O"
    itemsize: int | None = None
    # pandas 3.x 中这些扩展 dtype 的 .type 均为 Python type 本身
    type = type

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, type(self)):
            return False
        return self._params() == other._params()

    def __ne__(self, other: object) -> bool:
        result = self.__eq__(other)
        if result is NotImplemented:
            return result
        return not result

    def __hash__(self) -> int:
        return hash((type(self).__name__, *self._params()))

    def _params(self) -> tuple:
        return (self.name,)


# ---------------------------------------------------------------------------
# 可空整数 / 浮点 / 布尔
# ---------------------------------------------------------------------------


class _NumericDtype(_DtypeBase):
    def __init__(self, name: str, bits: int, kind: str) -> None:
        self.name = name
        self.itemsize = bits // 8
        self.kind = kind

    def _params(self) -> tuple:
        return (self.name,)

    def __repr__(self) -> str:
        return f"{type(self).__name__}()"


class Int8Dtype(_NumericDtype):
    def __init__(self) -> None:
        super().__init__("Int8", 8, "i")


class Int16Dtype(_NumericDtype):
    def __init__(self) -> None:
        super().__init__("Int16", 16, "i")


class Int32Dtype(_NumericDtype):
    def __init__(self) -> None:
        super().__init__("Int32", 32, "i")


class Int64Dtype(_NumericDtype):
    def __init__(self) -> None:
        super().__init__("Int64", 64, "i")


class UInt8Dtype(_NumericDtype):
    def __init__(self) -> None:
        super().__init__("UInt8", 8, "u")


class UInt16Dtype(_NumericDtype):
    def __init__(self) -> None:
        super().__init__("UInt16", 16, "u")


class UInt32Dtype(_NumericDtype):
    def __init__(self) -> None:
        super().__init__("UInt32", 32, "u")


class UInt64Dtype(_NumericDtype):
    def __init__(self) -> None:
        super().__init__("UInt64", 64, "u")


class Float32Dtype(_NumericDtype):
    def __init__(self) -> None:
        super().__init__("Float32", 32, "f")


class Float64Dtype(_NumericDtype):
    def __init__(self) -> None:
        super().__init__("Float64", 64, "f")


class BooleanDtype(_DtypeBase):
    """可空布尔 dtype：name="boolean"，kind="b"，itemsize=1。"""

    name = "boolean"
    kind = "b"
    itemsize = 1

    def _params(self) -> tuple:
        return ()

    def __eq__(self, other: object) -> bool:
        return isinstance(other, BooleanDtype)

    def __hash__(self) -> int:
        return hash("BooleanDtype")

    def __repr__(self) -> str:
        return "BooleanDtype"


# ---------------------------------------------------------------------------
# 字符串
# ---------------------------------------------------------------------------

_DEFAULT_STORAGE = "python"


class StringDtype(_DtypeBase):
    """字符串 dtype。storage 支持 "python" / "pyarrow"（后者需安装 pyarrow）。"""

    name = "string"
    kind = "O"
    itemsize = None

    def __init__(self, storage: str = _DEFAULT_STORAGE, na_value: Any = NA) -> None:
        if storage not in (_DEFAULT_STORAGE, "pyarrow"):
            raise TypeError(
                "dtype storage must be 'python' or 'pyarrow', "
                f"got {storage!r}"
            )
        if storage == "pyarrow":
            try:
                import pyarrow  # noqa: F401
            except ImportError:
                raise ImportError(
                    "pyarrow>=16.0.0 is required for PyArrow backed StringArray."
                ) from None
        self.storage = storage
        self.na_value = na_value

    def _params(self) -> tuple:
        return (self.storage, self.na_value is NA)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, StringDtype):
            return False
        return self._params() == other._params()

    def __hash__(self) -> int:
        return hash(("StringDtype", self.storage, self.na_value is NA))

    def __repr__(self) -> str:
        na_repr = "<NA>" if self.na_value is NA else repr(self.na_value)
        return f"<StringDtype(storage='{self.storage}', na_value={na_repr})>"


# ---------------------------------------------------------------------------
# 分类 / 区间 / 周期 / 稀疏
# ---------------------------------------------------------------------------


def _infer_categories_dtype(categories: Sequence) -> Any:
    if categories is None or len(categories) == 0:
        return None
    sample = categories[0]
    if isinstance(sample, bool):
        return "bool"
    if isinstance(sample, int):
        return "int64"
    if isinstance(sample, float):
        return "float64"
    return type(sample)


class CategoricalDtype(_DtypeBase):
    """分类 dtype。"""

    name = "category"
    kind = "O"
    itemsize = 8

    def __init__(
        self,
        categories: Sequence | None = None,
        ordered: bool = False,
        categories_dtype: Any = None,
    ) -> None:
        if categories is not None and not isinstance(categories, (list, tuple)):
            raise TypeError("categories must be a list-like or None")
        self.categories = list(categories) if categories is not None else None
        self.ordered = ordered
        self.categories_dtype = (
            categories_dtype
            if categories_dtype is not None
            else _infer_categories_dtype(self.categories)
        )

    def _params(self) -> tuple:
        return (self.categories, self.ordered)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, CategoricalDtype):
            return False
        if self.categories is None or other.categories is None:
            return self.categories is None and other.categories is None
        return self.categories == other.categories and self.ordered == other.ordered

    def __hash__(self) -> int:
        return hash(("CategoricalDtype", self.categories, self.ordered))

    def __repr__(self) -> str:
        dt = self.categories_dtype
        dt_repr = dt.__name__ if isinstance(dt, type) else repr(dt)
        return (
            f"CategoricalDtype(categories={self.categories!r}, "
            f"ordered={self.ordered}, categories_dtype={dt_repr})"
        )


class IntervalDtype(_DtypeBase):
    """区间 dtype：name 恒为 "interval"，repr 带 subtype（pandas 3.x 语义）。"""

    name = "interval"
    kind = "O"
    itemsize = 8

    def __init__(self, subtype: Any = None) -> None:
        self.subtype = subtype

    def _params(self) -> tuple:
        return (self.subtype,)

    def __repr__(self) -> str:
        if self.subtype is None:
            return "interval"
        return f"interval[{self.subtype}]"


class PeriodDtype(_DtypeBase):
    """周期 dtype：freq 为必填位置参数。"""

    kind = "O"
    itemsize = None

    def __init__(self, freq: Any) -> None:
        if freq is None or (isinstance(freq, str) and not freq):
            raise TypeError("PeriodDtype requires a non-empty freq argument")
        self.freq = freq
        self.name = f"period[{freq}]"

    def _params(self) -> tuple:
        return (self.freq,)

    def __repr__(self) -> str:
        return f"period[{self.freq}]"


_FLOAT_SUBTYPES = ("float32", "float64")
_SIGNED_INT_SUBTYPES = ("int8", "int16", "int32", "int64")
_UNSIGNED_INT_SUBTYPES = ("uint8", "uint16", "uint32", "uint64")
_BOOL_SUBTYPES = ("bool", "boolean")


def _sparse_kind(subtype: str) -> str:
    if subtype in _FLOAT_SUBTYPES:
        return "f"
    if subtype in _SIGNED_INT_SUBTYPES:
        return "i"
    if subtype in _UNSIGNED_INT_SUBTYPES:
        return "u"
    if subtype in _BOOL_SUBTYPES:
        return "b"
    return "O"


def _sparse_default_fill(subtype: str) -> Any:
    kind = _sparse_kind(subtype)
    if kind == "f":
        return float("nan")
    if kind in ("i", "u"):
        return 0
    if kind == "b":
        return False
    return None


class SparseDtype(_DtypeBase):
    """稀疏 dtype：name 形如 "Sparse[int64, 0]"，默认填充按子类型推断。"""

    kind = "O"
    itemsize = None

    def __init__(
        self,
        dtype: Any = "float64",
        fill_value: Any = None,
        kind: str | None = None,
    ) -> None:
        if not isinstance(dtype, str):
            raise TypeError(f"SparseDtype: expected dtype name, got {type(dtype).__name__}")
        self.subtype = dtype
        self.kind = kind if kind is not None else _sparse_kind(dtype)
        self.fill_value = (
            fill_value if fill_value is not None else _sparse_default_fill(dtype)
        )
        self.name = f"Sparse[{dtype}, {self._fill_repr()}]"

    def _fill_repr(self) -> str:
        v = self.fill_value
        if isinstance(v, float) and math.isnan(v):
            return "nan"
        return repr(v)

    def _params(self) -> tuple:
        f = self.fill_value
        if isinstance(f, float) and math.isnan(f):
            f = "nan"
        return (self.subtype, f)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SparseDtype):
            return False
        return self._params() == other._params()

    def __hash__(self) -> int:
        return hash(("SparseDtype", *self._params()))

    def __repr__(self) -> str:
        return f"Sparse[{self.subtype}, {self._fill_repr()}]"


# ---------------------------------------------------------------------------
# 带时区 datetime / Arrow
# ---------------------------------------------------------------------------


class DatetimeTZDtype(_DtypeBase):
    """带时区的 datetime64 dtype。位置参数序 (unit, tz)，tz 必填。"""

    kind = "M"
    itemsize = 8

    def __init__(self, unit: str = "ns", tz: Any = None) -> None:
        if tz is None:
            raise TypeError("A 'tz' is required.")
        if not unit:
            raise TypeError("unit must be a non-empty string")
        self.unit = unit
        self.tz = tz
        self.name = f"datetime64[{unit}, {tz}]"

    def _params(self) -> tuple:
        return (self.unit, str(self.tz))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, DatetimeTZDtype):
            return False
        return self._params() == other._params()

    def __hash__(self) -> int:
        return hash(("DatetimeTZDtype", *self._params()))

    def __repr__(self) -> str:
        return f"DatetimeTZDtype('{self.unit}', '{self.tz}')"


class ArrowDtype(_DtypeBase):
    """Arrow 后端的 dtype 占位：需要 pyarrow。"""

    kind = "O"
    itemsize = None

    def __init__(self, arrow_type: Any) -> None:
        try:
            import pyarrow as pa  # noqa: F401
        except ImportError:
            raise ImportError(
                "pyarrow is required for ArrowDtype; install it with `pip install pyarrow`."
            ) from None
        self.pyarrow_dtype = arrow_type
        self.name = f"{arrow_type!s}[pyarrow]"

    def _params(self) -> tuple:
        return (str(self.pyarrow_dtype),)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ArrowDtype):
            return False
        return self._params() == other._params()

    def __hash__(self) -> int:
        return hash(("ArrowDtype", *self._params()))

    def __repr__(self) -> str:
        return f"ArrowDtype({self.pyarrow_dtype!s})"


# ---------------------------------------------------------------------------
# Flags
# ---------------------------------------------------------------------------


class Flags:
    """NDFrame 的标志容器（pandas 3.x 对齐）。

    绑定父 Series/DataFrame：属性访问（``fl.allows_duplicate_labels``）与
    下标读写（``fl["allows_duplicate_labels"] = ...``）均作用于父对象。
    语义细节（pandas 3.1.1 实测）：

    - ``__setitem__`` 接受任意值并做 ``bool()`` 强转（``fl[k] = "x"`` 等价于 True）
    - 未知键的 ``__setitem__`` 抛 ValueError，``__getitem__`` 抛 KeyError
    - 无 ``keys`` / ``__len__`` / ``__iter__`` / ``__contains__``（迭代回退到
      ``__getitem__(0)`` 抛 KeyError 0，与 pandas 一致）
    """

    _attributes = ("allows_duplicate_labels",)

    def __init__(self, parent: Any) -> None:
        self._parent = parent

    def _flags(self) -> dict:
        flags = getattr(self._parent, "_flags", None)
        if flags is None:
            flags = {}
            self._parent._flags = flags
        return flags

    @property
    def allows_duplicate_labels(self) -> bool:
        return self._flags().get("allows_duplicate_labels", True)

    @allows_duplicate_labels.setter
    def allows_duplicate_labels(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise TypeError("Flags only accepts boolean values")
        self._flags()["allows_duplicate_labels"] = value

    def __getitem__(self, key: str) -> bool:
        if key in self._attributes:
            return getattr(self, key)
        raise KeyError(key)

    def __setitem__(self, key: str, value: Any) -> None:
        if key not in self._attributes:
            raise ValueError(
                f"Unknown flag {key}. Must be one of {set(self._attributes)}"
            )
        setattr(self, key, bool(value))

    def __repr__(self) -> str:
        return f"<Flags(allows_duplicate_labels={self.allows_duplicate_labels})>"
