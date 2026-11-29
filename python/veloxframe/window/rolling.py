"""Rolling 滑动窗口

由 veloxframe/series.py 拆分而来。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Union
# ---------------------------------------------------------------------------
# 懒加载代理：避免循环导入
# ---------------------------------------------------------------------------
import importlib as _importlib

import rsarray as rnp

if TYPE_CHECKING:
    from ..dataframe import DataFrame
    from ..series import Series

    _PySeries = Series


class Rolling:
    """Rolling 滚动窗口。

    Examples:
        >>> s = Series([1, 2, 3, 4, 5])
        >>> s.rolling(3).mean().values
        [None, None, 2.0, 3.0, 4.0]
    """

    def __init__(
        self,
        series: _PySeries,
        window: Union[int, str],
        min_periods: int,
        center: bool = False,
        win_type: Optional[str] = None,
        closed: Optional[str] = None,
        step: Optional[int] = None,
    ):
        if closed is not None and closed not in ("left", "right", "both", "neither"):
            raise ValueError("closed must be 'right', 'left', 'both' or 'neither'")
        if step is not None and (not isinstance(step, int) or step <= 0):
            raise ValueError("step must be a positive integer")
        self._s = series
        self._window = window
        self._min_periods = min_periods
        self._center = center
        self._win_type = win_type
        self._closed = closed or "right"
        # pandas 3.1.1: step 稀疏化输出（位置 0, step, 2*step, ...）
        self._step = step
        # 偏移量时间窗口 (字符串 window + datetime 索引, pandas 3.1.1)
        self._is_offset = isinstance(window, str)
        self._offset = 0.0
        self._ts: list = []
        if self._is_offset:
            import datetime as _dt

            idx = list(self._s._index)
            if not idx or not all(isinstance(t, (_dt.datetime, _dt.date)) for t in idx):
                raise ValueError("window must be an integer 0 or greater")
            self._offset = self._parse_offset(window)
            self._ts = [self._ts_seconds(t) for t in idx]

    @staticmethod
    def _parse_offset(window: str) -> float:
        """解析偏移量字符串为秒数 (对齐 pandas 3.1.1 window 串规则, '12H' 等非法)。"""
        import re

        m = re.match(
            r"^(\d+(?:\.\d+)?)\s*(days?|D|h|hours?|min|m|s|ms|us|µs|ns)$",
            window.strip(),
        )
        if not m:
            raise ValueError(
                f"passed window {window} is not compatible with a datetimelike index"
            )
        val, unit = float(m.group(1)), m.group(2)
        from .._datetime._common import _parse_timedelta_str

        norm = {
            "D": "D",
            "day": "D",
            "days": "D",
            "h": "h",
            "hour": "h",
            "hours": "h",
            "min": "min",
            "m": "min",
            "s": "s",
            "ms": "ms",
            "us": "us",
            "µs": "us",
            "ns": "ns",
        }[unit]
        return _parse_timedelta_str(f"{val:g}{norm}").total_seconds()

    @staticmethod
    def _ts_seconds(t) -> float:
        import datetime as _dt

        if isinstance(t, _dt.datetime):
            return (t - _dt.datetime(1970, 1, 1)).total_seconds()
        return t.toordinal() * 86400.0

    def _bounds(self, i: int, n: int):
        """整数窗口第 i 位的 (start, end) 边界 (对齐 pandas 3.1.1)。

        right: [i-w+1, i]; left: [i-w, i-1]; both: [i-w, i]; neither: [i-w+1, i-1]
        center 时边界右移 (w-1)//2 位。
        """
        w = self._window
        adj = (w - 1) // 2 if self._center else 0
        if self._closed == "left":
            start, end = i - w + adj, i + adj
        elif self._closed == "both":
            start, end = i - w + adj, i + 1 + adj
        elif self._closed == "neither":
            start, end = i - w + 1 + adj, i + adj
        else:  # right (默认)
            start, end = i - w + 1 + adj, i + 1 + adj
        return max(0, start), min(n, end)

    def _offset_bounds(self, i: int):
        """偏移量窗口第 i 位的 (lo, hi) 时间边界 (center 时各移一半)。"""
        t = self._ts[i]
        if self._center:
            return t - self._offset / 2, t + self._offset / 2
        return t - self._offset, t

    def _in_bounds(self, j: int, lo: float, hi: float) -> bool:
        t = self._ts[j]
        if self._closed == "right":
            return lo < t <= hi
        if self._closed == "left":
            return lo <= t < hi
        if self._closed == "both":
            return lo <= t <= hi
        return lo < t < hi  # neither

    def _apply(self, func, suppress_errors: bool = True) -> _PySeries:
        """应用窗口函数 func(window_values) -> scalar。"""
        from ..series import Series

        values = self._s.values
        n = len(values)

        out = []

        # 计算权重 (如果指定了 win_type)
        weights = None
        if self._win_type is not None:
            if self._win_type == "boxcar":
                weights = [1.0] * self._window
            elif self._win_type == "triang":
                w = self._window
                weights = [(i + 1) / w for i in range(w)]
            elif self._win_type == "blackman":
                import math

                w = self._window
                if w == 1:
                    weights = [1.0]
                else:
                    weights = [
                        0.42
                        - 0.5 * math.cos(2 * math.pi * i / (w - 1))
                        + 0.08 * math.cos(4 * math.pi * i / (w - 1))
                        for i in range(w)
                    ]
            else:
                raise ValueError(f"unsupported window type: {self._win_type}")

        for i in range(n):
            if self._is_offset:
                lo, hi = self._offset_bounds(i)
                win = [values[j] for j in range(n) if self._in_bounds(j, lo, hi)]
            else:
                start, end = self._bounds(i, n)
                win = values[start:end]

            non_null = [v for v in win if v is not None]
            if len(non_null) < self._min_periods:
                out.append(None)
            else:
                try:
                    if weights is not None:
                        # 加权计算
                        w = weights[: len(win)]
                        out.append(func(win, w))
                    else:
                        out.append(func(win))
                except Exception:
                    if suppress_errors:
                        out.append(None)
                    else:
                        raise
        if self._step is not None:
            src_idx = list(self._s._index)
            keep = range(0, n, self._step)
            return Series(
                [out[i] for i in keep],
                name=self._s.name,
                index=[src_idx[i] for i in keep],
            )
        return Series(out, name=self._s.name, index=self._s._index)

    def sum(self) -> _PySeries:
        # 优先调用 Rust 层（仅支持默认参数: center=False, win_type=None, closed=right）
        if (
            isinstance(self._window, int)
            and self._window > 0
            and self._step is None
            and not self._center
            and self._win_type is None
            and self._closed == "right"
        ):
            try:
                result = self._s._inner.rolling_sum(self._window, self._min_periods)
                return Series(result, name=self._s.name, index=self._s._index)
            except Exception:
                pass

        def f(win, w=None):
            return sum(v for v in win if v is not None)

        return self._apply(f)

    def mean(self) -> _PySeries:
        # 优先调用 Rust 层（仅支持默认参数: center=False, win_type=None, closed=right）
        if (
            isinstance(self._window, int)
            and self._window > 0
            and self._step is None
            and not self._center
            and self._win_type is None
            and self._closed == "right"
        ):
            try:
                result = self._s._inner.rolling_mean(self._window, self._min_periods)
                return Series(result, name=self._s.name, index=self._s._index)
            except Exception:
                pass

        def f(win, w=None):
            if w is not None:
                nums = [(v, wt) for v, wt in zip(win, w) if v is not None]
                if not nums:
                    return None
                total = sum(v * wt for v, wt in nums)
                wt_sum = sum(wt for _, wt in nums)
                return total / wt_sum if wt_sum > 0 else None
            nums = [v for v in win if v is not None]
            return sum(nums) / len(nums) if nums else None

        return self._apply(f)

    def min(self) -> _PySeries:
        # 优先调用 Rust 层（仅支持默认参数: center=False, win_type=None, closed=right）
        if (
            isinstance(self._window, int)
            and self._window > 0
            and self._step is None
            and not self._center
            and self._win_type is None
            and self._closed == "right"
        ):
            try:
                result = self._s._inner.rolling_min(self._window, self._min_periods)
                return Series(result, name=self._s.name, index=self._s._index)
            except Exception:
                pass

        def f(win, w=None):
            nums = [v for v in win if v is not None]
            return min(nums) if nums else None

        return self._apply(f)

    def max(self) -> _PySeries:
        # 优先调用 Rust 层（仅支持默认参数: center=False, win_type=None, closed=right）
        if (
            isinstance(self._window, int)
            and self._window > 0
            and self._step is None
            and not self._center
            and self._win_type is None
            and self._closed == "right"
        ):
            try:
                result = self._s._inner.rolling_max(self._window, self._min_periods)
                return Series(result, name=self._s.name, index=self._s._index)
            except Exception:
                pass

        def f(win, w=None):
            nums = [v for v in win if v is not None]
            return max(nums) if nums else None

        return self._apply(f)

    def std(self) -> _PySeries:
        # 优先调用 Rust 层（仅支持默认参数: center=False, win_type=None, closed=right）
        if (
            isinstance(self._window, int)
            and self._window > 0
            and self._step is None
            and not self._center
            and self._win_type is None
            and self._closed == "right"
        ):
            try:
                result = self._s._inner.rolling_std(self._window, self._min_periods)
                return Series(result, name=self._s.name, index=self._s._index)
            except Exception:
                pass

        def f(win, w=None):
            nums = [v for v in win if v is not None]
            if len(nums) < 2:
                return None
            m = sum(nums) / len(nums)
            var = sum((x - m) ** 2 for x in nums) / (len(nums) - 1)
            return var**0.5

        return self._apply(f)

    def var(self) -> _PySeries:
        def f(win, w=None):
            nums = [v for v in win if v is not None]
            if len(nums) < 2:
                return None
            m = sum(nums) / len(nums)
            return sum((x - m) ** 2 for x in nums) / (len(nums) - 1)

        return self._apply(f)

    def median(self) -> _PySeries:
        def f(win, w=None):
            nums = sorted([v for v in win if v is not None])
            if not nums:
                return None
            if len(nums) % 2:
                return nums[len(nums) // 2]
            return (nums[len(nums) // 2 - 1] + nums[len(nums) // 2]) / 2

        return self._apply(f)

    def count(self) -> _PySeries:
        # pandas 3.1.1: min_periods 按窗口跨度 (可用位置数) 校验, 输出非空计数
        values = self._s.values
        n = len(values)
        out = []
        for i in range(n):
            if self._is_offset:
                lo, hi = self._offset_bounds(i)
                win = [values[j] for j in range(n) if self._in_bounds(j, lo, hi)]
            else:
                start, end = self._bounds(i, n)
                win = values[start:end]
            if len(win) < self._min_periods:
                out.append(None)
            else:
                out.append(sum(1 for v in win if v is not None))
        return Series(out, name=self._s.name, index=self._s._index)

    def corr(self, other: _PySeries) -> _PySeries:
        """滚动相关系数。"""
        if len(other) != len(self._s):
            raise ValueError("lengths must match")
        values_a = self._s.values
        values_b = other.values
        n = len(values_a)
        out = []
        for i in range(n):
            start, end = self._bounds(i, n)
            wa = values_a[start:end]
            wb = values_b[start:end]
            pairs = [(a, b) for a, b in zip(wa, wb) if a is not None and b is not None]
            if len(pairs) < self._min_periods or len(pairs) < 2:
                out.append(None)
                continue
            ma = sum(a for a, b in pairs) / len(pairs)
            mb = sum(b for a, b in pairs) / len(pairs)
            num = sum((a - ma) * (b - mb) for a, b in pairs)
            da = (sum((a - ma) ** 2 for a, b in pairs)) ** 0.5
            db = (sum((b - mb) ** 2 for a, b in pairs)) ** 0.5
            if da == 0 or db == 0:
                out.append(None)
            else:
                out.append(num / (da * db))
        return Series(out, name=self._s.name, index=self._s._index)

    def cov(self, other: _PySeries) -> _PySeries:
        """滚动协方差。"""
        if len(other) != len(self._s):
            raise ValueError("lengths must match")
        values_a = self._s.values
        values_b = other.values
        n = len(values_a)
        out = []
        for i in range(n):
            start, end = self._bounds(i, n)
            wa = values_a[start:end]
            wb = values_b[start:end]
            pairs = [(a, b) for a, b in zip(wa, wb) if a is not None and b is not None]
            if len(pairs) < self._min_periods or len(pairs) < 2:
                out.append(None)
                continue
            ma = sum(a for a, b in pairs) / len(pairs)
            mb = sum(b for a, b in pairs) / len(pairs)
            cov = sum((a - ma) * (b - mb) for a, b in pairs) / len(pairs)
            out.append(cov)
        return Series(out, name=self._s.name, index=self._s._index)

    def apply(
        self,
        func,
        raw: bool = False,
        engine=None,
        engine_kwargs=None,
        *args,
    ) -> _PySeries:
        """应用自定义窗口函数 (pandas 3.1.1: raw=False 时 func 接收窗口 Series 切片)。"""
        from ..series import Series

        def wrapper(win, w=None):
            if raw:
                # pandas 3.1.1: raw=True → 数组（支持 .max()/.min()）
                arr = rnp.array(win)
                return func(arr, *args) if args else func(arr)
            s = Series(list(win))
            return func(s, *args) if args else func(s)

        return self._apply(wrapper, suppress_errors=False)

    # ---------- 滚动统计扩展 (v1.4.0) ----------

    def quantile(self, q: float = 0.5) -> _PySeries:
        """滚动分位数。"""

        def f(win, w=None):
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

    def skew(self) -> _PySeries:
        """滚动偏度。"""

        def f(win, w=None):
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
        """滚动峰度 (excess kurtosis)。"""

        def f(win, w=None):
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

    # ---------- v2.0.0: sem ----------

    def sem(self) -> _PySeries:
        """滚动标准误差 (Standard Error of Mean)。"""

        def f(win, w=None):
            nums = [v for v in win if v is not None]
            if len(nums) < 2:
                return None
            m = sum(nums) / len(nums)
            var = sum((x - m) ** 2 for x in nums) / (len(nums) - 1)
            return (var / len(nums)) ** 0.5

        return self._apply(f)

    # ---------- 第三轮补全: agg / ohlc ----------

    def agg(self, func, *args, **kwargs) -> _PySeries:
        """对每个窗口应用函数 (与 apply 等价)。"""
        return self.apply(func, *args, **kwargs)

    aggregate = agg  # pandas 别名

    def ohlc(self) -> "DataFrame":
        """滚动 OHLC (pandas 2.1): 每个窗口 open/high/low/close 四列 DataFrame。"""
        from ..dataframe import DataFrame

        rows = None
        if (
            isinstance(self._window, int)
            and self._window > 0
            and self._step is None
            and not self._center
            and self._win_type is None
            and self._closed == "right"
        ):
            try:
                rows = self._s._inner.rolling_ohlc(self._window, self._min_periods)
            except Exception:
                rows = None
        if rows is None:

            def col(kind):
                def f(win, w=None):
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


def __getattr__(name: str):
    """模块级延迟导入，避免与 dataframe.py / series.py 的循环导入。"""
    if name == "DataFrame":
        from ..dataframe import DataFrame as _DF

        return _DF
    if name == "Series":
        from ..series import Series as _S

        return _S
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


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
    DataFrame = _LazyProxy("veloxframe.dataframe", "DataFrame")  # noqa: F811
