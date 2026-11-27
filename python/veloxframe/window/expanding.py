"""Expanding 扩展窗口

由 veloxframe/series.py 拆分而来。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional, Union

if TYPE_CHECKING:
    from ..dataframe import DataFrame
    from ..series import Series
from typing import Any, Optional, Union


class Expanding:
    """Expanding 扩展窗口 (从开始到当前位置)。"""

    def __init__(self, series: _PySeries, min_periods: int):
        self._s = series
        self._min_periods = min_periods

    def _apply(self, func) -> _PySeries:
        values = self._s.values
        n = len(values)
        out = []
        for i in range(n):
            win = values[: i + 1]
            non_null = [v for v in win if v is not None]
            if len(non_null) < self._min_periods:
                out.append(None)
            else:
                try:
                    out.append(func(win))
                except Exception:
                    out.append(None)
        return Series(out, name=self._s.name, index=self._s._index)

    def sum(self) -> _PySeries:
        # 优先调用 Rust 层
        try:
            result = self._s._inner.expanding_sum(self._min_periods)
            return Series(result, name=self._s.name, index=self._s._index)
        except Exception:
            pass
        return self._apply(lambda win: sum(v for v in win if v is not None))

    def mean(self) -> _PySeries:
        # 优先调用 Rust 层
        try:
            result = self._s._inner.expanding_mean(self._min_periods)
            return Series(result, name=self._s.name, index=self._s._index)
        except Exception:
            pass

        def f(win):
            nums = [v for v in win if v is not None]
            return sum(nums) / len(nums) if nums else None

        return self._apply(f)

    def min(self) -> _PySeries:
        def f(win):
            nums = [v for v in win if v is not None]
            return min(nums) if nums else None

        return self._apply(f)

    def max(self) -> _PySeries:
        def f(win):
            nums = [v for v in win if v is not None]
            return max(nums) if nums else None

        return self._apply(f)

    def std(self) -> _PySeries:
        def f(win):
            nums = [v for v in win if v is not None]
            if len(nums) < 2:
                return None
            m = sum(nums) / len(nums)
            return (sum((x - m) ** 2 for x in nums) / (len(nums) - 1)) ** 0.5

        return self._apply(f)

    def var(self) -> _PySeries:
        def f(win):
            nums = [v for v in win if v is not None]
            if len(nums) < 2:
                return None
            m = sum(nums) / len(nums)
            return sum((x - m) ** 2 for x in nums) / (len(nums) - 1)

        return self._apply(f)

    def count(self) -> _PySeries:
        values = self._s.values
        min_periods = self._min_periods

        def _count_one(i):
            """统计窗口 [0, i+1) 中非空值数量。"""
            cnt = sum(1 for v in values[: i + 1] if v is not None)
            return cnt if cnt >= min_periods else None

        # 使用列表推导式替代显式 for 循环
        out = [_count_one(i) for i in range(len(values))]
        return Series(out, name=self._s.name, index=self._s._index)

    # ---------- 第三轮补全: apply / 统计 / ohlc ----------

    def apply(self, func) -> _PySeries:
        """对每个前缀窗口应用自定义函数。"""
        return self._apply(func)

    def agg(self, func, *args, **kwargs) -> _PySeries:
        """对每个前缀窗口应用函数 (与 apply 等价)。"""
        return self.apply(func, *args, **kwargs)

    aggregate = agg  # pandas 别名

    def median(self) -> _PySeries:
        # 优先调用 Rust 层 (median = quantile 0.5)
        try:
            result = self._s._inner.expanding_quantile(self._min_periods, 0.5)
            return Series(result, name=self._s.name, index=self._s._index)
        except Exception:
            pass

        def f(win):
            nums = sorted([v for v in win if v is not None])
            if not nums:
                return None
            if len(nums) % 2:
                return nums[len(nums) // 2]
            return (nums[len(nums) // 2 - 1] + nums[len(nums) // 2]) / 2

        return self._apply(f)

    def quantile(self, q: float = 0.5) -> _PySeries:
        # 优先调用 Rust 层
        try:
            result = self._s._inner.expanding_quantile(self._min_periods, q)
            return Series(result, name=self._s.name, index=self._s._index)
        except Exception:
            pass

        def f(win):
            nums = sorted([float(v) for v in win if v is not None])
            if not nums:
                return None
            n = len(nums)
            if n == 1:
                return nums[0]
            pos = q * (n - 1)
            lo = int(pos)
            hi = min(lo + 1, n - 1)
            frac = pos - lo
            return nums[lo] * (1 - frac) + nums[hi] * frac

        return self._apply(f)

    def sem(self) -> _PySeries:
        # 优先调用 Rust 层
        try:
            result = self._s._inner.expanding_sem(self._min_periods)
            return Series(result, name=self._s.name, index=self._s._index)
        except Exception:
            pass

        def f(win):
            nums = [v for v in win if v is not None]
            if len(nums) < 2:
                return None
            m = sum(nums) / len(nums)
            var = sum((x - m) ** 2 for x in nums) / (len(nums) - 1)
            return (var / len(nums)) ** 0.5

        return self._apply(f)

    def skew(self) -> _PySeries:
        def f(win):
            nums = [v for v in win if v is not None]
            n = len(nums)
            if n < 3:
                return None
            m = sum(nums) / n
            var = sum((x - m) ** 2 for x in nums) / n
            if var == 0:
                return 0.0
            m3 = sum((x - m) ** 3 for x in nums) / n
            return m3 / (var**1.5)

        return self._apply(f)

    def kurt(self) -> _PySeries:
        def f(win):
            nums = [v for v in win if v is not None]
            n = len(nums)
            if n < 4:
                return None
            m = sum(nums) / n
            var = sum((x - m) ** 2 for x in nums) / n
            if var == 0:
                return None
            m4 = sum((x - m) ** 4 for x in nums) / n
            return m4 / (var**2) - 3.0

        return self._apply(f)

    def corr(self, other: _PySeries) -> _PySeries:
        """扩展窗口相关系数 (缺失配对剔除)。"""
        if len(other) != len(self._s):
            raise ValueError("lengths must match")
        # 优先调用 Rust 层
        try:
            result = self._s._inner.expanding_corr(other._inner, self._min_periods)
            return Series(result, name=self._s.name, index=self._s._index)
        except Exception:
            pass
        values_a = self._s.values
        values_b = other.values
        n = len(values_a)
        out = []
        for i in range(n):
            pairs = [
                (a, b)
                for a, b in zip(values_a[: i + 1], values_b[: i + 1])
                if a is not None and b is not None
            ]
            if len(pairs) < max(self._min_periods, 2):
                out.append(None)
                continue
            ma = sum(a for a, b in pairs) / len(pairs)
            mb = sum(b for a, b in pairs) / len(pairs)
            num = sum((a - ma) * (b - mb) for a, b in pairs)
            da = (sum((a - ma) ** 2 for a, b in pairs)) ** 0.5
            db = (sum((b - mb) ** 2 for a, b in pairs)) ** 0.5
            out.append(None if da == 0 or db == 0 else num / (da * db))
        return Series(out, name=self._s.name, index=self._s._index)

    def cov(self, other: _PySeries) -> _PySeries:
        """扩展窗口协方差 (缺失配对剔除)。"""
        if len(other) != len(self._s):
            raise ValueError("lengths must match")
        # 优先调用 Rust 层
        try:
            result = self._s._inner.expanding_cov(other._inner, self._min_periods)
            return Series(result, name=self._s.name, index=self._s._index)
        except Exception:
            pass
        values_a = self._s.values
        values_b = other.values
        n = len(values_a)
        out = []
        for i in range(n):
            pairs = [
                (a, b)
                for a, b in zip(values_a[: i + 1], values_b[: i + 1])
                if a is not None and b is not None
            ]
            if len(pairs) < max(self._min_periods, 2):
                out.append(None)
                continue
            ma = sum(a for a, b in pairs) / len(pairs)
            mb = sum(b for a, b in pairs) / len(pairs)
            out.append(sum((a - ma) * (b - mb) for a, b in pairs) / len(pairs))
        return Series(out, name=self._s.name, index=self._s._index)

    def ohlc(self) -> "DataFrame":
        """扩展窗口 OHLC (pandas 2.1): 每个前缀窗口 open/high/low/close 四列 DataFrame。"""
        from ..dataframe import DataFrame

        rows = None
        try:
            rows = self._s._inner.expanding_ohlc(self._min_periods)
        except Exception:
            rows = None
        if rows is None:

            def col(kind):
                def f(win):
                    nums = [v for v in win if v is not None]
                    if not nums:
                        return None
                    if kind == "open":
                        return nums[0]
                    if kind == "high":
                        return max(nums)
                    if kind == "low":
                        return min(nums)
                    return nums[-1]

                return self._apply(f).values

            rows = list(zip(col("open"), col("high"), col("low"), col("close")))
        open_v = [r[0] if r is not None else None for r in rows]
        high_v = [r[1] if r is not None else None for r in rows]
        low_v = [r[2] if r is not None else None for r in rows]
        close_v = [r[3] if r is not None else None for r in rows]
        return DataFrame(
            {"open": open_v, "high": high_v, "low": low_v, "close": close_v},
            index=self._s._index,
        )


# ---------------------------------------------------------------------------
# EWM 指数加权移动窗口 (v1.4.0)
# ---------------------------------------------------------------------------


def __getattr__(name: str):
    """模块级延迟导入，避免与 dataframe.py / series.py 的循环导入。"""
    if name == "DataFrame":
        from ..dataframe import DataFrame as _DF

        return _DF
    if name == "Series":
        from ..series import Series as _S

        return _S
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# ---------------------------------------------------------------------------
# 懒加载代理：避免循环导入
# ---------------------------------------------------------------------------
import importlib as _importlib


class _LazyProxy:
    """延迟导入代理，支持 __call__（构造）和 __getattr__（属性访问）。"""

    def __init__(self, mod_path: str, attr_name: str):
        self._mod_path = mod_path
        self._attr_name = attr_name
        self._obj = None

    def _load(self):
        if self._obj is None:
            mod = _importlib.import_module(self._mod_path)
            self._obj = getattr(mod, self._attr_name)
        return self._obj

    def __call__(self, *args, **kwargs):
        return self._load()(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._load(), name)

    def __instancecheck__(self, instance):
        return isinstance(instance, self._load())


# 安装懒加载代理
if "Series" not in globals() or not callable(globals().get("Series", None)):
    Series = _LazyProxy("veloxframe.series", "Series")
if "DataFrame" not in globals() or not callable(globals().get("DataFrame", None)):
    DataFrame = _LazyProxy("veloxframe.dataframe", "DataFrame")
