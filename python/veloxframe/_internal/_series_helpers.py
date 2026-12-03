"""Series 内部辅助函数与工具类

由 veloxframe/series.py 拆分而来。
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from ..veloxframe import _Series as _PySeries
from ..veloxframe import detect_dt_types as _detect_dt_types

if TYPE_CHECKING:
    from ..series import Series  # noqa: F401  # 类型注解使用


def _is_missing(v) -> bool:
    """判断值是否为缺失 (None 或 NaN)。"""
    if v is None:
        return True
    try:
        return v != v  # type: ignore[operator]
    except TypeError:
        return False


class _AlignmentResult(tuple):
    """align() 返回结果，在 repr 中逗号后自动换行，与 主流库 格式一致。"""

    def __repr__(self) -> str:
        if len(self) != 2:
            return super().__repr__()

        left = repr(self[0])
        right = repr(self[1])

        if "\n" in left or "\n" in right:
            return f"({left},\n {right})"

        return f"({left}, {right})"


class _DtypeScalar:
    """带 dtype 属性的标量包装，模拟 rsarray 标量的行为。

    允许标量值通过 .dtype 访问类型信息，如 主流库 的 np.float64(1.0).dtype。
    """

    def __init__(self, value, dtype: str = "float64"):
        self._value = value
        self._dtype = dtype

    @property
    def dtype(self) -> str:
        return self._dtype

    def __repr__(self) -> str:
        return repr(self._value)

    def __str__(self) -> str:
        return str(self._value)

    def __float__(self) -> float:
        return float(self._value)

    def __int__(self) -> int:
        return int(self._value)

    def __eq__(self, other) -> bool:
        if isinstance(other, _DtypeScalar):
            return self._value == other._value
        return self._value == other

    def __hash__(self) -> int:
        return hash(self._value)

    def __lt__(self, other) -> bool:
        if isinstance(other, _DtypeScalar):
            return self._value < other._value
        return self._value < other

    def __gt__(self, other) -> bool:
        if isinstance(other, _DtypeScalar):
            return self._value > other._value
        return self._value > other

    def __le__(self, other) -> bool:
        if isinstance(other, _DtypeScalar):
            return self._value <= other._value
        return self._value <= other

    def __ge__(self, other) -> bool:
        if isinstance(other, _DtypeScalar):
            return self._value >= other._value
        return self._value >= other

    def __add__(self, other):
        ov = other._value if isinstance(other, _DtypeScalar) else other
        return self._value + ov

    def __sub__(self, other):
        ov = other._value if isinstance(other, _DtypeScalar) else other
        return self._value - ov

    def __mul__(self, other):
        ov = other._value if isinstance(other, _DtypeScalar) else other
        return self._value * ov

    def __truediv__(self, other):
        ov = other._value if isinstance(other, _DtypeScalar) else other
        return self._value / ov

    def __radd__(self, other):
        return other + self._value

    def __rsub__(self, other):
        return other - self._value

    def __rmul__(self, other):
        return other * self._value

    def __rtruediv__(self, other):
        return other / self._value

    def __floordiv__(self, other):
        ov = other._value if isinstance(other, _DtypeScalar) else other
        return self._value // ov

    def __rfloordiv__(self, other):
        return other // self._value

    def __mod__(self, other):
        ov = other._value if isinstance(other, _DtypeScalar) else other
        return self._value % ov

    def __rmod__(self, other):
        return other % self._value

    def __pow__(self, other):
        ov = other._value if isinstance(other, _DtypeScalar) else other
        return self._value ** ov

    def __rpow__(self, other):
        return other ** self._value

    def __neg__(self):
        return -self._value

    def __pos__(self):
        return +self._value

    def __abs__(self):
        return abs(self._value)

    def __iter__(self):
        # 代理可迭代性到包装值（如 object 序列取出的 list），与裸标量语义一致
        return iter(self._value)

    def __getattr__(self, name):
        """代理到包装的原始值，使标量可访问其属性（如 Period.freq / datetime.year）。

        仅当 _DtypeScalar 自身没有该属性时才触发（避免影响 dtype/比较等已定义行为）。
        下划线开头的私有属性不代理，防止内部字段泄漏。
        """
        if name.startswith("_"):
            raise AttributeError(f"_DtypeScalar object has no attribute {name!r}")
        return getattr(self._value, name)


def _dtype_to_str(dtype) -> str:
    """将 dtype 参数（str/type 对象/rsarray dtype 对象）规范化为字符串。

    - str 直接返回
    - Python type（如 bool/int/float/str）取 __name__
    - rsarray dtype 对象（如 np.uint8, np.float32）取对应的字符串
    """
    if isinstance(dtype, str):
        return dtype
    # rsarray dtype 对象（如 np.float32, np.uint8）有 __name__ 属性
    if hasattr(dtype, "__name__"):
        name = dtype.__name__.lower()
        # np.bool_ -> bool
        if name == "bool_":
            return "bool"
        return name
    # rsarray dtype 实例（如 dtype('float32')）
    if hasattr(dtype, "name"):
        return str(dtype.name).lower()
    return str(dtype).lower()


def _is_safe_astype(src_dtype: str, target: str) -> bool:
    """判断 astype 转换是否"安全"。

    安全的转换指 Rust 层执行时不会静默产生新的 None 值，
    行为与 Python 层 ``int(v)`` / ``float(v)`` / ``bool(v)`` / ``str(v)`` 一致。

    不安全的转换（如 string -> int / float / bool、float -> int）涉及解析或
    截断，可能在 Python 层抛出 ValueError/TypeError，而 Rust 层静默返回 None。
    为保留 Python 的 raise 行为，此类转换回退到 Python 实现。
    """
    s = src_dtype.lower()
    t = target.lower()
    if s == t:
        return True
    # int/uint 源：所有数值/bool/字符串转换都安全（不会失败）
    if s.startswith("int") or s.startswith("uint"):
        return (
            t.startswith("int")
            or t.startswith("uint")
            or t.startswith("float")
            or t == "bool"
            or t in ("object", "str", "string")
        )
    # float 源：-> float / bool / str 安全；-> int 不安全（NaN/inf 在 Python 会抛错）
    if s.startswith("float"):
        return t.startswith("float") or t == "bool" or t in ("object", "str", "string")
    # bool 源：所有目标都安全
    if s == "bool":
        return True
    # string/object 源：仅 -> string/object 安全；解析数值/bool 不安全
    if s in ("object", "str", "string"):
        return t in ("object", "str", "string")
    # 其他（category / datetime64 / timedelta64 等）：保守起见返回 False
    return False


def _infer_dtype(values: list) -> str:
    """根据数据推断 dtype（对齐 主流库 的行为）。"""
    if not values:
        return "object"

    has_non_null = False
    all_bool = True
    all_int = True
    all_float_or_int = True  # int 或 float 混合时仍视为 float64
    all_str = True

    for v in values:
        if v is None:
            continue
        has_non_null = True
        # type identity 快路径覆盖常见标量，非常见类型回落 isinstance
        t = type(v)
        if t is bool:
            kind = 0
        elif t is int:
            kind = 1
        elif t is float:
            kind = 2
        elif t is str:
            kind = 3
        elif isinstance(v, bool):
            kind = 0
        elif isinstance(v, int):
            kind = 1
        elif isinstance(v, float):
            kind = 2
        elif isinstance(v, str):
            kind = 3
        else:
            # 不支持类型 -> object
            return "object"
        if kind == 0:
            all_int = False
            all_float_or_int = False
            all_str = False
        elif kind == 1:
            all_bool = False
            all_str = False
            # all_int / all_float_or_int 保持 True（int 可被 float 兼容）
        elif kind == 2:
            all_bool = False
            all_int = False
            all_str = False
        else:
            all_bool = False
            all_int = False
            all_float_or_int = False

    # 全 None -> object
    if not has_non_null:
        return "object"
    if all_bool:
        return "bool"
    if all_int:
        return "int64"
    if all_float_or_int:
        return "float64"
    if all_str:
        return "str"
    return "object"


def _guess_dtype_sample(values: list, sample: int = 16):
    """抽样前 sample 个非 None 元素猜测 dtype（P2 快路径）。

    仅当抽样元素全部为同一种基础 kind 时返回 "bool"/"int64"/"float64"；
    其他情况（str/混合/非基础/全 None/空）返回 None → 调用方走全量推断。
    猜测可能失效（尾部出现异型元素）——调用方必须用 try/except 构造校验
    （Rust 层严格类型检查为最终验证器，异型元素构造失败自动回退）。
    """
    kinds = set()
    seen = 0
    for v in values:
        if v is None:
            continue
        t = type(v)
        if t is bool:
            kinds.add(0)
        elif t is int:
            kinds.add(1)
        elif t is float:
            kinds.add(2)
        else:
            return None
        seen += 1
        if seen >= sample:
            break
    if seen == 0:
        return None
    if kinds == {0}:
        return "bool"
    if kinds == {1}:
        return "int64"
    if kinds == {2} or kinds == {1, 2}:
        return "float64"
    return None


def _format_timedelta(td: timedelta) -> str:
    """将 timedelta 格式化为字符串显示（与 主流库 一致）。

    格式: "N days HH:MM:SS" (天数>0) 或 "HH:MM:SS" (天数为0)
    """
    if td is None:
        return None
    total_seconds = int(td.total_seconds())
    days, remainder = divmod(total_seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)
    microseconds = td.microseconds
    if days > 0:
        if microseconds > 0:
            return f"{days} days {hours:02d}:{minutes:02d}:{seconds:02d}.{microseconds:06d}"
        return f"{days} days {hours:02d}:{minutes:02d}:{seconds:02d}"
    if microseconds > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{microseconds:06d}"
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _to_python_list(data: Any) -> list:
    """将输入标准化为 Python list。

    对 datetime/date 元素转换为 ISO 字符串（Rust 端不支持 Python datetime 对象）。
    """
    from .._datetime import DatetimeSeries, _to_iso  # 延迟 import 避免循环引用

    def _convert_value(v):
        """将单个值转换为可存储的 Python 类型。

        仅 datetime/timedelta 需要转换，其他类型直接返回。
        先检查 datetime/timedelta，非此类值仅需 1 次 isinstance 即可返回。
        """
        if isinstance(v, (datetime, date, timedelta)):
            if isinstance(v, bool):
                return v
            if isinstance(v, timedelta):
                return _format_timedelta(v)
            return _to_iso(v)
        return v

    if isinstance(data, DatetimeSeries):
        return data._inner.values  # ISO 字符串
    if isinstance(data, _PySeries):
        return data.values
    if isinstance(data, (list, tuple)):
        return [_convert_value(v) for v in data]
    if isinstance(data, dict):
        # dict: 默认用 values
        return list(data.values())
    if hasattr(data, "tolist"):
        raw = data.tolist()
        return [_convert_value(v) for v in raw]
    if data is None:
        return []
    if hasattr(data, "__iter__"):
        out = list(data)
        return [_convert_value(v) for v in out]
    raise TypeError(f"Cannot convert {type(data).__name__} to Series")


def _to_python_list_with_dt(data: Any):
    """将输入标准化为 Python list，单遍完成 datetime/timedelta 检测。

    返回 (values, has_dt, td_items, tz_infos, raw_list)：
    - values: 转换后列表 (datetime/date -> ISO 字符串, timedelta -> 格式化字符串)
    - has_dt: 是否含 datetime/date 元素
    - td_items: timedelta 对象列表（按出现顺序）
    - tz_infos: tz-aware datetime 元素的 tzinfo 集合
    - raw_list: 执行检测时的原始列表 (list/tuple/其他可迭代)，否则 None

    仅 list/tuple 与 __iter__（无 tolist）输入执行检测，与 Series.__init__ 原行为一致；
    numpy 数组等 tolist 对象不执行检测。
    """
    from .._datetime import DatetimeSeries, _to_iso

    def _conv_plain(v):
        """单值转换（不检测），常见类型走 type identity 快路径。"""
        t = type(v)
        if v is None or t is int or t is float or t is str or t is bool:
            return v
        if isinstance(v, (datetime, date, timedelta)):
            if isinstance(v, timedelta):
                return _format_timedelta(v)
            return _to_iso(v)
        return v

    if isinstance(data, DatetimeSeries):
        return data._inner.values, False, [], set(), None
    if isinstance(data, _PySeries):
        return data.values, False, [], set(), None
    if isinstance(data, dict):
        return list(data.values()), False, [], set(), None
    if hasattr(data, "tolist"):
        return [_conv_plain(v) for v in data.tolist()], False, [], set(), None
    if data is None:
        return [], False, [], set(), None
    if not hasattr(data, "__iter__"):
        raise TypeError(f"Cannot convert {type(data).__name__} to Series")

    raw_list = data if isinstance(data, (list, tuple)) else list(data)
    # 快路径（R2）：Rust C 速度检测无 datetime/date/timedelta 元素 → 直接返回
    # 原 list，省掉 Python 逐元素扫描/append 复制。返回原 list 安全：
    # 下游只读（_PySeries 提取拷贝 / _infer_dtype 只读 / object 分支自行复制）。
    if type(data) is list:
        has_dt_r, has_td_r = _detect_dt_types(data)
        if not has_dt_r and not has_td_r:
            return data, False, [], set(), data
    # 内联逐元素转换（消除闭包列表推导的逐元素函数调用开销）：
    # 常见基础类型直接 append，仅 datetime/timedelta 走转换，子类经 isinstance 回落
    out = []
    append = out.append
    has_dt = False
    has_td = False
    td_items: list = []  # 位置对齐（None 占位），首个 timedelta 出现时回填前导
    tz_infos: set = set()
    for v in raw_list:
        t = type(v)
        if v is None or t is int or t is float or t is str or t is bool:
            append(v)
            if has_td:
                td_items.append(None)
        elif t is timedelta or isinstance(v, timedelta):
            if not has_td:
                has_td = True
                td_items = [None] * len(out)  # 回填前导占位
            td_items.append(v)
            append(_format_timedelta(v))
        elif t is datetime or t is date or isinstance(v, (datetime, date)):
            has_dt = True
            if isinstance(v, datetime) and v.tzinfo is not None:
                tz_infos.add(v.tzinfo)
            if has_td:
                td_items.append(None)
            append(_to_iso(v))
        else:
            append(v)
            if has_td:
                td_items.append(None)
    return out, has_dt, td_items, tz_infos, raw_list


# ---------- 默认索引共享缓存 ----------
# 默认 0..n-1 索引列表按长度缓存共享：同长度重复构造（同一 workload 内多个
# 1M Series/DF）零物化成本。安全前提：全代码库无 _index 原地修改点
# （所有"修改"均为重新赋值新列表，已审计确认）。
from collections import OrderedDict as _SharedIndexLRU

_DEFAULT_INDEX_CACHE: "_SharedIndexLRU[int, list]" = _SharedIndexLRU()
_DEFAULT_INDEX_CACHE_MAX = 8          # 最多缓存 8 个长度（1M 行时约 8 × 36MB 上限）
_DEFAULT_INDEX_CACHE_MIN = 10_000     # 小列表物化本身廉价（<0.1ms），不缓存


def shared_default_index(n: int) -> list:
    """返回默认 0..n-1 索引列表；同长度重复调用返回同一共享列表。"""
    if n < _DEFAULT_INDEX_CACHE_MIN:
        return list(range(n))
    cache = _DEFAULT_INDEX_CACHE
    hit = cache.get(n)
    if hit is not None:
        cache.move_to_end(n)
        return hit
    lst = list(range(n))
    cache[n] = lst
    while len(cache) > _DEFAULT_INDEX_CACHE_MAX:
        cache.popitem(last=False)
    return lst


def _to_python_list_and_index(data: Any, index=None):
    """将输入标准化为 (values, index)。

    当 data 是 dict 且指定了 index 时，按 index 顺序查找 dict 值，
    缺失的索引对应 None。
    """
    from .._datetime import DatetimeSeries, _to_iso

    def _conv(values):
        return [
            (
                _to_iso(v)
                if isinstance(v, (datetime, date)) and not isinstance(v, bool)
                else v
            )
            for v in values
        ]

    if isinstance(data, DatetimeSeries):
        values = data._inner.values
        idx = list(data._index) if data._index is not None else None
        return values, idx
    if isinstance(data, _PySeries):
        return data.values, None
    if isinstance(data, (list, tuple)):
        return _conv(list(data)), None
    if isinstance(data, dict):
        if index is not None:
            # 按指定 index 顺序取 dict 值，缺失的填 None
            idx_list = list(index) if not isinstance(index, list) else index
            values = [data.get(k, None) for k in idx_list]
            return _conv(values), idx_list
        return _conv(list(data.values())), list(data.keys())
    if hasattr(data, "tolist"):
        return _conv(data.tolist()), None
    if data is None:
        return [], None
    raise TypeError(f"Cannot convert {type(data).__name__} to Series")


def _is_range_index(index) -> bool:
    """判断 index 是否为默认的 RangeIndex (0, 1, 2, ...)。"""
    if not index:
        return True
    n = len(index)
    # O(1) 探针：典型非 RangeIndex（过滤/自定义索引）首尾不匹配立即返回，
    # 免去 1M 级 list 双构建 + 逐元素比较
    try:
        if index[0] != 0 or index[n - 1] != n - 1:
            return False
        if n > 1 and index[1] != 1:
            return False
    except (IndexError, TypeError):
        return False
    return list(index) == list(range(n))


# ---------------------------------------------------------------------------
# Series
# ---------------------------------------------------------------------------


def _PySeries_filter(inner: _PySeries, mask: list) -> _PySeries:
    """辅助函数：调用 Rust 端 filter。"""
    return inner.filter(mask)


# ---------------------------------------------------------------------------
# 扩展数组类 (对齐 主流库 ExtensionArray 显示)
# ---------------------------------------------------------------------------


class _ExtensionArray:
    """包装 rsarray ndarray，提供与 主流库 ExtensionArray 相同的显示格式。"""

    def __init__(self, data, dtype_str=None):
        self._data = data
        self._dtype = dtype_str or "float64"

    def __repr__(self) -> str:
        import rsarray as rnp

        arr = rnp.array(self._data)
        # 如果是二维数组 (1, n)，squeeze 成一维
        if arr.ndim > 1:
            arr = arr.squeeze()
        # 使用 rsarray 的 array2string，用逗号分隔，匹配 主流库 格式
        # 主流库 使用 float64 的完整精度（约 16 位），所以指定 precision=16
        values_str = rnp.array2string(
            arr, separator=", ", prefix=" ", suffix="", precision=16
        )
        # array2string 返回的字符串已包含方括号，直接使用
        if values_str.startswith("["):
            values_with_brackets = values_str
        else:
            values_with_brackets = f"[{values_str}]"
        return (
            f"<ExtensionArray>\n"
            f"{values_with_brackets}\n"
            f"Length: {len(arr)}, dtype: {self._dtype}"
        )

    def __len__(self):
        return len(self._data)

    def __getitem__(self, idx):
        return self._data[idx]

    def __array__(self, dtype=None):
        import rsarray as rnp

        return rnp.array(self._data, dtype=dtype)


# ---------------------------------------------------------------------------
# 窗口函数类 (v1.0.0)
# ---------------------------------------------------------------------------
