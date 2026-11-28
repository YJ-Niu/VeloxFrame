"""Resampler 重采样

由 veloxframe/series.py 拆分而来。
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Optional, Union

if TYPE_CHECKING:
    from ..dataframe import DataFrame
    from ..series import Series
from typing import Any, Optional, Union


def _bucket_range(first, last, unit, num=1):
    """生成 [first, last] 内全部桶 key（pandas resample 完整区间语义）。"""
    import calendar

    keys = [first]
    cur = first
    guard = 0
    while cur < last and guard < 100000:
        guard += 1
        if unit == "D":
            cur = cur + timedelta(days=num)
        elif unit == "W" or unit == "w" or unit.startswith(("W-", "w-")):
            cur = cur + timedelta(days=7 * num)
        elif unit == "ME":
            y, m = cur.year, cur.month + num
            while m > 12:
                y, m = y + 1, m - 12
            cur = cur.replace(year=y, month=m, day=calendar.monthrange(y, m)[1])
        elif unit == "YE":
            cur = cur.replace(year=cur.year + num)
        elif unit in ("H", "h"):
            cur = cur + timedelta(hours=num)
        elif unit in ("T", "min", "Min", "m"):
            cur = cur + timedelta(minutes=num)
        elif unit in ("S", "s"):
            cur = cur + timedelta(seconds=num)
        else:
            break
        keys.append(cur)
    return keys


def _step_bucket(key, unit, num=1, backward=False):
    """将 key 推进/回退 num 个周期 (binner 边界用)。"""
    import calendar

    if backward:
        return _step_bucket(key, unit, -num)

    if unit == "D":
        return key + timedelta(days=num)
    if unit[:1] in ("W", "w"):
        return key + timedelta(days=7 * num)
    if unit == "ME":
        y, m = key.year, key.month + num
        while m > 12:
            y, m = y + 1, m - 12
        return key.replace(year=y, month=m, day=calendar.monthrange(y, m)[1])
    if unit == "YE":
        return key.replace(year=key.year + num)
    if unit in ("H", "h"):
        return key + timedelta(hours=num)
    if unit in ("T", "min", "Min", "m"):
        return key + timedelta(minutes=num)
    if unit in ("S", "s"):
        return key + timedelta(seconds=num)
    return None


class Resampler:
    """时间序列重采样 (v1.0.0)。

    Examples:
        >>> import veloxframe as rpd
        >>> from datetime import datetime
        >>> idx = [datetime(2024, 1, 1), datetime(2024, 1, 2), datetime(2024, 1, 3)]
        >>> s = rpd.Series([1, 2, 3], index=idx)
        >>> s.resample('D').sum().values
        [1, 2, 3]
    """

    _FREQ_MAP = {
        "D": "day",
        "W": "week",
        "w": "week",
        "W-MON": "week",
        "W-TUE": "week",
        "W-WED": "week",
        "W-THU": "week",
        "W-FRI": "week",
        "W-SAT": "week",
        "W-SUN": "week",
        "w-mon": "week",
        "w-tue": "week",
        "w-wed": "week",
        "w-thu": "week",
        "w-fri": "week",
        "w-sat": "week",
        "w-sun": "week",
        "ME": "month_end",
        "YE": "year_end",
        "h": "hour",
        "s": "second",
        "min": "minute",
        "Min": "minute",
        "m": "minute",
    }

    # pandas 3.x 已移除的旧别名，报错文案与 pandas 一致
    _REMOVED_ALIASES = {
        "H": "Invalid frequency: H. Did you mean h?",
        "T": "Invalid frequency: T. Did you mean min?",
        "S": "Invalid frequency: S. Did you mean s?",
        "M": (
            'Invalid frequency: M. Failed to parse with error message: '
            "ValueError(\"'M' is no longer supported for offsets. "
            "Please use 'ME' instead.\")"
        ),
        "Y": (
            'Invalid frequency: Y. Failed to parse with error message: '
            "ValueError(\"'Y' is no longer supported for offsets. "
            "Please use 'YE' instead.\")"
        ),
    }

    def __init__(
        self,
        series: _PySeries,
        freq: str,
        index: list,
        origin: Any = "start_day",
        closed: Any = None,
        label: Any = None,
        offset: Any = None,
    ):
        # 解析频率字符串，支持数字前缀如 "5Min"
        self._freq_num = 1
        self._freq_unit = freq

        # 尝试解析数字前缀
        import re

        match = re.match(r"^(\d+)(.*)", freq)
        if match:
            self._freq_num = int(match.group(1))
            self._freq_unit = match.group(2)

        if self._freq_unit in self._REMOVED_ALIASES:
            raise ValueError(self._REMOVED_ALIASES[self._freq_unit])
        # W-DOW：桶结尾星期（0=周一..6=周日）；W/W-SUN 默认周日
        _WEEK_DOW = {
            "MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4, "SAT": 5, "SUN": 6,
        }
        self._week_end = None
        if self._freq_unit.startswith(("W-", "w-")):
            dow = self._freq_unit[2:].upper()
            if dow not in _WEEK_DOW:
                raise ValueError(f"Invalid frequency: {freq}")
            self._week_end = _WEEK_DOW[dow]
        if self._freq_unit not in self._FREQ_MAP:
            raise ValueError(f"unsupported freq: {freq!r}")
        self._is_wallclock = (
            self._freq_unit in ("D", "ME", "YE") or self._freq_unit[:1] in ("W", "w")
        )
        self._is_tick = self._freq_unit in ("H", "h", "T", "min", "Min", "m", "S", "s")
        # origin 参数（对齐 pandas 3.x）：对 D 与子天 Tick 生效；
        # W/ME/YE 不生效（pandas 发同类 RuntimeWarning）
        if self._is_wallclock and self._freq_unit != "D" and origin != "start_day":
            import warnings

            warnings.warn(
                "The 'origin' keyword does not take effect when resampling "
                "with a 'freq' that is not Tick-like (h, m, s, ms, us, ns)",
                RuntimeWarning,
            )
        # offset 参数（对齐 pandas 3.x）：对 D 与子天 Tick 生效；
        # W/ME/YE 不生效（pandas 发同类 RuntimeWarning）
        if self._is_wallclock and self._freq_unit != "D" and offset is not None:
            import warnings

            warnings.warn(
                "The 'offset' keyword does not take effect when resampling "
                "with a 'freq' that is not Tick-like (h, m, s, ms, us, ns)",
                RuntimeWarning,
            )
        offset_eff = self._normalize_offset(offset)
        # closed / label（对齐 pandas 3.x）：区间闭合侧 / 标签边。
        # 默认：D 与子天 Tick 在 origin 为 end 侧时为 'right'，否则 'left'；
        # W/ME/YE 恒为 'right'
        _default_side = "right" if (
            origin in ("end", "end_day")
            or (self._is_wallclock and self._freq_unit != "D")
        ) else "left"
        self._closed = self._normalize_side(closed, "closed", _default_side)
        self._label = self._normalize_side(label, "label", _default_side)
        self._right_closed = self._closed == "right"
        # 桶的边界侧（pandas binner 以左边界为基元：
        # left-closed = [label, label+N)，right-closed = (label-N, label]）
        self._left_closed = self._closed == "left"
        self._anchor = None
        self._tick_anchor = None
        if index and (self._freq_unit == "D" or self._is_tick):
            if origin == "start_day":
                d0 = index[0].replace(hour=0, minute=0, second=0, microsecond=0)
            else:
                d0 = self._resolve_origin(origin, index)
            d0 = d0 + offset_eff
            if self._freq_unit == "D":
                self._anchor = d0
            else:
                self._tick_anchor = d0
        elif self._freq_num > 1 and self._is_wallclock and index:
            # 多倍数墙钟频率：pandas 默认 origin "start_day"——网格锚定到
            # 第一个数据点所在周期的起点/终点
            t0 = index[0]
            if self._freq_unit[:1] in ("W", "w"):
                end_dow = self._week_end if self._week_end is not None else 6
                delta = (end_dow - t0.weekday()) % 7
                self._anchor = (t0 + timedelta(days=delta)).replace(
                    hour=0, minute=0, second=0, microsecond=0
                )
            elif self._freq_unit == "ME":
                import calendar

                self._anchor = t0.replace(
                    day=calendar.monthrange(t0.year, t0.month)[1],
                    hour=0, minute=0, second=0, microsecond=0,
                )
            elif self._freq_unit == "YE":
                self._anchor = t0.replace(
                    month=12, day=31, hour=0, minute=0, second=0, microsecond=0
                )
        self._s = series
        self._freq = self._freq_unit
        self._index = index
        self._values = series.values

    def _resolve_origin(self, origin, index):
        """解析 origin 为具体锚点时间（pandas 3.x 语义）。

        - epoch: 1970-01-01 00:00
        - start / end: 第一个 / 最后一个数据点（保留时间分量）
        - start_day / end_day: 首 / 末数据日的起点 / 结束边界
          （最后数据点恰为午夜时 end_day 即该点本身）
        - datetime / 时间字符串: 该点本身
        """
        first, last = index[0], index[-1]
        if origin == "epoch":
            return datetime(1970, 1, 1)
        if origin == "start":
            return first
        if origin == "start_day":
            return first.replace(hour=0, minute=0, second=0, microsecond=0)
        if origin == "end":
            return last
        if origin == "end_day":
            d = last.replace(hour=0, minute=0, second=0, microsecond=0)
            return d if d == last else d + timedelta(days=1)
        if isinstance(origin, datetime):
            return origin
        if isinstance(origin, str):
            try:
                return datetime.fromisoformat(origin)
            except ValueError as exc:
                raise ValueError(
                    "'origin' should be equal to 'epoch', 'start', 'start_day', "
                    "'end', 'end_day' or should be a Timestamp convertible type. "
                    f"Got {origin!r} instead."
                ) from exc
        raise ValueError(
            "'origin' should be equal to 'epoch', 'start', 'start_day', "
            "'end', 'end_day' or should be a Timestamp convertible type. "
            f"Got {origin!r} instead."
        )

    @staticmethod
    def _normalize_side(value, name, default):
        if value is None:
            return default
        if value not in ("left", "right"):
            raise ValueError(f"Unsupported value {value} for `{name}`")
        return value

    @staticmethod
    def _normalize_offset(offset):
        if offset is None:
            return timedelta(0)
        if isinstance(offset, timedelta):
            return offset
        if isinstance(offset, str):
            from .._datetime.timedelta import to_timedelta

            return to_timedelta(offset)
        raise ValueError(f"Unsupported offset type: {type(offset).__name__}")

    def _bucket_key(self, dt):
        """生成桶 key。"""
        # 根据频率单位和倍数计算桶
        if self._freq_unit == "D":
            # N 天桶：网格 {anchor + kN 天}；closed 控闭合侧，label 控标签边
            anchor = self._anchor
            diff = (dt - anchor).total_seconds() / 86400.0 / self._freq_num
            if self._closed == "left":
                left = anchor + timedelta(days=math.floor(diff) * self._freq_num)
            else:
                left = anchor + timedelta(
                    days=(math.ceil(diff) - 1) * self._freq_num
                )
            if self._label == "right":
                left = left + timedelta(days=self._freq_num)
            return left
        if self._freq_unit[:1] in ("W", "w"):
            # pandas 3.x 'W' == 'W-SUN'：以指定星期结尾的 7 天窗口；
            # closed 控闭合侧（恰在 DOW 00:00 的点归该天结束的桶），
            # label 控标签边（right=DOW 00:00，left=上一周期 DOW）
            end_dow = self._week_end if self._week_end is not None else 6
            delta = (end_dow - dt.weekday()) % 7
            first_end = (dt + timedelta(days=delta)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            period_days = self._freq_num * 7
            if self._closed == "left" and dt == first_end:
                # 左闭：恰在边界的点归该天开始的桶
                first_end = first_end + timedelta(days=7)
            if self._freq_num == 1:
                right = first_end
            else:
                # N 周桶：网格锚定第一个数据点（右端点）
                weeks = (first_end - self._anchor).days // 7
                k = -(-weeks // self._freq_num)
                right = self._anchor + timedelta(days=k * self._freq_num * 7)
            if self._label == "left":
                right = right - timedelta(days=period_days)
            return right
        if self._freq_unit == "ME":
            # pandas 3.x 'ME'：月末 00:00；closed 控闭合侧
            # （恰在月末 00:00 的点归该天开始的桶），
            # label 控标签边（right=月末，left=上月末）
            import calendar

            last_day = calendar.monthrange(dt.year, dt.month)[1]
            base = dt.replace(
                day=last_day, hour=0, minute=0, second=0, microsecond=0
            )
            if self._closed == "left" and dt == base:
                nxt = base + timedelta(days=1)
                base = nxt.replace(
                    day=calendar.monthrange(nxt.year, nxt.month)[1]
                )
            if self._freq_num == 1:
                right = base
            else:
                # N 月桶：右端点，网格锚定第一个数据点
                months = (base.year - self._anchor.year) * 12 + (
                    base.month - self._anchor.month
                )
                k = -(-months // self._freq_num)
                y, m = self._anchor.year, self._anchor.month + k * self._freq_num
                while m > 12:
                    y, m = y + 1, m - 12
                right = datetime(y, m, calendar.monthrange(y, m)[1])
            if self._label == "left":
                lm = right.month - 1
                ly = right.year - 1 if lm == 0 else right.year
                if lm == 0:
                    lm = 12
                right = datetime(ly, lm, calendar.monthrange(ly, lm)[1])
            return right
        if self._freq_unit == "YE":
            # pandas 3.x 'YE'：年末 00:00；closed/label 规则同 ME
            base = dt.replace(month=12, day=31, hour=0, minute=0, second=0, microsecond=0)
            if self._closed == "left" and dt == base:
                base = base.replace(year=base.year + 1)
            if self._freq_num == 1:
                right = base
            else:
                # N 年桶：右端点，网格锚定第一个数据点
                years = base.year - self._anchor.year
                k = -(-years // self._freq_num)
                right = base.replace(year=self._anchor.year + k * self._freq_num)
            if self._label == "left":
                right = right.replace(year=right.year - self._freq_num)
            return right
        if self._freq_unit in ("H", "h"):
            # 小时桶：网格锚定 origin（pandas 默认 origin="start_day" 为首日午夜）
            anchor = self._tick_anchor
            if anchor is not None:
                diff = (dt - anchor).total_seconds() / 3600.0 / self._freq_num
                if self._closed == "left":
                    left = anchor + timedelta(
                        hours=math.floor(diff) * self._freq_num
                    )
                else:
                    left = anchor + timedelta(
                        hours=(math.ceil(diff) - 1) * self._freq_num
                    )
                if self._label == "right":
                    left = left + timedelta(hours=self._freq_num)
                return left
            hour_bucket = (dt.hour // self._freq_num) * self._freq_num
            return dt.replace(hour=hour_bucket, minute=0, second=0, microsecond=0)
        if self._freq_unit in ("T", "min", "Min", "m"):
            # 分钟桶：网格锚定 origin，支持倍数如 "5Min"
            anchor = self._tick_anchor
            if anchor is not None:
                diff = (dt - anchor).total_seconds() / 60.0 / self._freq_num
                if self._closed == "left":
                    left = anchor + timedelta(
                        minutes=math.floor(diff) * self._freq_num
                    )
                else:
                    left = anchor + timedelta(
                        minutes=(math.ceil(diff) - 1) * self._freq_num
                    )
                if self._label == "right":
                    left = left + timedelta(minutes=self._freq_num)
                return left
            minute_bucket = (dt.minute // self._freq_num) * self._freq_num
            return dt.replace(minute=minute_bucket, second=0, microsecond=0)
        if self._freq_unit in ("S", "s"):
            # 秒桶：网格锚定 origin
            anchor = self._tick_anchor
            if anchor is not None:
                diff = (dt - anchor).total_seconds() / self._freq_num
                if self._closed == "left":
                    left = anchor + timedelta(
                        seconds=math.floor(diff) * self._freq_num
                    )
                else:
                    left = anchor + timedelta(
                        seconds=(math.ceil(diff) - 1) * self._freq_num
                    )
                if self._label == "right":
                    left = left + timedelta(seconds=self._freq_num)
                return left
            second_bucket = (dt.second // self._freq_num) * self._freq_num
            return dt.replace(second=second_bucket, microsecond=0)
        return dt

    def _aggregate(self, aggfunc: str) -> _PySeries:
        # 优先调用 Rust 层 resample
        try:
            from datetime import datetime

            # 天及以上频率走 Python 墙钟分桶：Rust 的 epoch 近似对 D/W/ME/YE
            # 会因时区偏移错桶（epoch 按 UTC 午夜对齐）
            if self._is_wallclock:
                raise ValueError("wall-clock freq: use python fallback")
            # 计算 freq_seconds，支持倍数
            freq_map = {
                "h": 3600.0,
                "min": 60.0,
                "Min": 60.0,
                "m": 60.0,
                "s": 1.0,
            }
            if aggfunc == "std" or self._freq_unit not in freq_map:
                raise ValueError(f"unsupported freq for Rust: {self._freq_unit}")
            freq_seconds = freq_map[self._freq_unit] * self._freq_num
            # 子天 Tick：锚点网格（pandas 默认 origin="start_day" 为首日午夜），
            # 统一墙钟秒避免时区/epoch 近似误差；右闭桶 (g-N, g]：
            # 取锚点相对坐标的相反数让 Rust floor，等价 ceil
            ref = datetime(1970, 1, 1)
            anchor = self._tick_anchor
            anchor_secs = (
                (anchor - ref).total_seconds() if anchor is not None else 0.0
            )
            timestamps = []
            for dt in self._index:
                if isinstance(dt, datetime):
                    wall = (dt - ref).total_seconds()
                    timestamps.append(
                        anchor_secs - wall
                        if self._closed == "right"
                        else wall - anchor_secs
                    )
                elif isinstance(dt, (int, float)):
                    timestamps.append(float(dt))
                else:
                    timestamps.append(0.0)
            ts_list, val_list = self._s._inner.resample(
                timestamps, freq_seconds, aggfunc
            )
            # 右闭：取反坐标是"桶右端"，换算到标签坐标
            # （label 左 = 右端 - N，label 右 = 右端）
            if self._closed == "right" and ts_list:
                ts_list = [
                    -b - (0.0 if self._label == "right" else freq_seconds)
                    for b in reversed(ts_list)
                ]
                val_list = list(reversed(val_list))
            elif self._label == "right" and ts_list:
                # 左闭 + 右标签：标签是桶右端
                ts_list = [b + freq_seconds for b in ts_list]
            # pandas 语义：补齐完整桶区间（加和类聚合空桶填 0，其余填 None）
            if ts_list:
                default = 0.0 if aggfunc in ("sum", "count") else None
                n = int(round((ts_list[-1] - ts_list[0]) / freq_seconds)) + 1
                full = [ts_list[0] + i * freq_seconds for i in range(n)]
                m = dict(zip(ts_list, val_list))
                ts_list = full
                val_list = [m.get(t, default) for t in full]
            # 转回锚点网格 datetime（纯墙钟）
            if anchor is not None:
                out_index = [anchor + timedelta(seconds=ts) for ts in ts_list]
            else:
                from datetime import datetime as _dt

                out_index = [_dt.fromtimestamp(ts) for ts in ts_list]
            out_values = [v for v in val_list]
            # 推断 dtype（count 和 sum 对整数输入应返回 int）
            result = Series(out_values, name=self._s.name, index=out_index)
            # 如果原始值全是整数，且聚合函数为 sum/count，转换为 int64
            if aggfunc in ("sum", "count") and self._s._inner is not None:
                raw_vals = list(self._s._inner.values)
                if all(
                    isinstance(v, int) and not isinstance(v, bool)
                    for v in raw_vals
                    if v is not None
                ):
                    int_vals = [int(v) if v is not None else None for v in out_values]
                    result = Series(
                        int_vals, name=self._s.name, index=out_index, dtype="int64"
                    )
            # 设置频率信息
            result._freq = (
                f"{self._freq_num}{self._freq_unit}"
                if self._freq_num > 1
                else self._freq_unit
            )
            return result
        except Exception:
            pass

        # 回退到 Python 实现
        # 按桶分组 - 使用 dict.setdefault 简化分组逻辑
        buckets: dict = {}
        bucket_order: list = []
        for i, dt in enumerate(self._index):
            key = self._bucket_key(dt)
            if key not in buckets:
                buckets[key] = []
                bucket_order.append(key)
            buckets[key].append(self._values[i])

        def _agg_bucket(nums):
            """对单个桶内的非空值执行聚合。"""
            if not nums:
                return None
            if aggfunc == "sum":
                return sum(nums)
            if aggfunc == "mean":
                return sum(nums) / len(nums)
            if aggfunc == "count":
                return len(nums)
            if aggfunc == "min":
                return min(nums)
            if aggfunc == "max":
                return max(nums)
            if aggfunc == "median":
                s = sorted(nums)
                return (
                    s[len(s) // 2]
                    if len(s) % 2
                    else (s[len(s) // 2 - 1] + s[len(s) // 2]) / 2
                )
            if aggfunc == "std":
                if len(nums) < 2:
                    return None
                m = sum(nums) / len(nums)
                return (
                    sum((x - m) ** 2 for x in nums) / (len(nums) - 1)
                ) ** 0.5
            if aggfunc == "first":
                return nums[0]
            if aggfunc == "last":
                return nums[-1]
            raise ValueError(f"unsupported aggfunc: {aggfunc}")

        # 对每个桶计算聚合值
        agg_pairs = [
            (k, _agg_bucket([v for v in buckets[k] if v is not None]))
            for k in bucket_order
        ]
        if self._is_wallclock or self._is_tick:
            # pandas 语义：补齐完整桶区间（加和类聚合空桶填 0，其余填 None）
            if bucket_order:
                agg_map = dict(agg_pairs)
                default = 0 if aggfunc in ("sum", "count") else None
                filled = _bucket_range(
                    bucket_order[0], bucket_order[-1], self._freq_unit, self._freq_num
                )
                agg_pairs = [(k, agg_map.get(k, default)) for k in filled]
        else:
            agg_pairs = [(k, v) for k, v in agg_pairs if v is not None]
        out_values = [v for _, v in agg_pairs]
        out_index = [k for k, _ in agg_pairs]
        result = Series(out_values, name=self._s.name, index=out_index)
        # 设置频率信息
        result._freq = (
            f"{self._freq_num}{self._freq_unit}"
            if self._freq_num > 1
            else self._freq_unit
        )
        return result

    def sum(self) -> _PySeries:
        return self._aggregate("sum")

    def mean(self) -> _PySeries:
        return self._aggregate("mean")

    def count(self) -> _PySeries:
        return self._aggregate("count")

    def min(self) -> _PySeries:
        return self._aggregate("min")

    def max(self) -> _PySeries:
        return self._aggregate("max")

    def median(self) -> _PySeries:
        return self._aggregate("median")

    def std(self) -> _PySeries:
        return self._aggregate("std")

    def first(self) -> _PySeries:
        return self._aggregate("first")

    def last(self) -> _PySeries:
        return self._aggregate("last")

    def agg(self, func) -> _PySeries:
        from ..dataframe import DataFrame as _DF

        if isinstance(func, (list, tuple)):
            # pandas 语义: list 结果 → 每函数一列的 DataFrame
            data = {}
            idx = None
            for f in func:
                if callable(f):
                    name = getattr(f, "__name__", "lambda")
                    r = self.apply(f)
                else:
                    name = str(f)
                    r = self._aggregate(f)
                data[name] = list(r.values)
                if idx is None:
                    idx = list(r.index)
            return _DF(data, index=idx)
        if callable(func):
            return self.apply(func)
        return self._aggregate(func)

    def ohlc(self) -> "DataFrame":
        """OHLC 聚合: 每桶计算 open/high/low/close，返回四列 DataFrame。"""
        from ..dataframe import DataFrame

        buckets: dict = {}
        bucket_order: list = []
        for i, dt in enumerate(self._index):
            key = self._bucket_key(dt)
            if key not in buckets:
                buckets[key] = []
                bucket_order.append(key)
            buckets[key].append(self._values[i])

        def _ohlc(nums):
            vals = [v for v in nums if v is not None]
            if not vals:
                return None
            return (vals[0], max(vals), min(vals), vals[-1])

        pairs = []
        for k in bucket_order:
            row = _ohlc(buckets[k])
            if row is not None:
                pairs.append((k, row[0], row[1], row[2], row[3]))
        if not pairs:
            raise ValueError("ohlc: 没有非空桶")
        return DataFrame(
            {
                "open": [p[1] for p in pairs],
                "high": [p[2] for p in pairs],
                "low": [p[3] for p in pairs],
                "close": [p[4] for p in pairs],
            },
            index=[p[0] for p in pairs],
        )

    # ---------- 第三轮补全: apply / 统计 / 填充 / asfreq ----------

    aggregate = agg  # pandas 别名

    def _bucketed(self):
        """按桶分组, 返回 (buckets, bucket_order)。"""
        buckets: dict = {}
        bucket_order: list = []
        for i, dt in enumerate(self._index):
            key = self._bucket_key(dt)
            if key not in buckets:
                buckets[key] = []
                bucket_order.append(key)
            buckets[key].append(self._values[i])
        return buckets, bucket_order

    def _apply_bucket(self, fn, empty_default=None) -> _PySeries:
        """对每个桶的非空值列表应用函数, 返回 Series。

        pandas 语义：结果为 None 的桶保留 (NaN)，空桶填 empty_default，
        墙钟/tick 频率补齐完整桶区间。
        """
        buckets, bucket_order = self._bucketed()
        pairs = []
        for k in bucket_order:
            vals = [v for v in buckets[k] if v is not None]
            if not vals:
                pairs.append((k, empty_default))
                continue
            try:
                r = fn(vals)
            except Exception:
                r = None
            pairs.append((k, r))
        if not pairs:
            raise ValueError("没有非空桶")
        if self._is_wallclock or self._is_tick:
            agg_map = dict(pairs)
            filled = _bucket_range(
                bucket_order[0], bucket_order[-1], self._freq_unit, self._freq_num
            )
            pairs = [(k, agg_map.get(k, empty_default)) for k in filled]
        result = Series(
            [p[1] for p in pairs], name=self._s.name, index=[p[0] for p in pairs]
        )
        result._freq = (
            f"{self._freq_num}{self._freq_unit}" if self._freq_num > 1 else self._freq_unit
        )
        return result

    def apply(self, func) -> _PySeries:
        """对每个桶应用函数 (pandas 语义: 传入桶内完整组 Series, 含缺失值)。"""
        buckets: dict = {}
        order: list = []
        for i, dt in enumerate(self._index):
            k = self._bucket_key(dt)
            if k not in buckets:
                buckets[k] = []
                order.append(k)
            buckets[k].append(i)
        pairs = []
        for k in order:
            idxs = buckets[k]
            group = Series(
                [self._values[i] for i in idxs],
                index=[self._index[i] for i in idxs],
                name=self._s.name,
            )
            pairs.append((k, func(group)))
        if not pairs:
            raise ValueError("没有非空桶")
        if self._is_wallclock or self._is_tick:
            agg_map = dict(pairs)
            filled = _bucket_range(
                order[0], order[-1], self._freq_unit, self._freq_num
            )
            pairs = [(k, agg_map.get(k)) for k in filled]
        result = Series(
            [p[1] for p in pairs], name=self._s.name, index=[p[0] for p in pairs]
        )
        result._freq = (
            f"{self._freq_num}{self._freq_unit}" if self._freq_num > 1 else self._freq_unit
        )
        return result

    def prod(self) -> _PySeries:
        """桶乘积：空桶 1.0 (乘法单位元, pandas 语义)，全缺失桶 NaN。"""
        buckets, bucket_order = self._bucketed()
        pairs = []
        for k in bucket_order:
            raw = buckets[k]
            vals = [v for v in raw if v is not None]
            if raw and not vals:
                pairs.append((k, None))  # 全缺失桶 → NaN
            else:
                r = 1
                for v in vals:
                    r *= v
                pairs.append((k, r))
        if not pairs:
            raise ValueError("没有非空桶")
        if self._is_wallclock or self._is_tick:
            agg_map = dict(pairs)
            filled = _bucket_range(
                bucket_order[0], bucket_order[-1], self._freq_unit, self._freq_num
            )
            pairs = [(k, agg_map.get(k, 1.0)) for k in filled]
        result = Series(
            [p[1] for p in pairs], name=self._s.name, index=[p[0] for p in pairs]
        )
        result._freq = (
            f"{self._freq_num}{self._freq_unit}" if self._freq_num > 1 else self._freq_unit
        )
        return result

    def nunique(self) -> _PySeries:
        return self._apply_bucket(lambda nums: len(set(nums)), empty_default=0)

    def size(self) -> _PySeries:
        """每个桶的观测数 (含缺失值, 与 pandas 一致)。"""
        buckets, bucket_order = self._bucketed()
        pairs = [(k, len(buckets[k])) for k in bucket_order if buckets[k]]
        if not pairs:
            raise ValueError("没有非空桶")
        result = Series(
            [p[1] for p in pairs], name=self._s.name, index=[p[0] for p in pairs]
        )
        result._freq = (
            f"{self._freq_num}{self._freq_unit}" if self._freq_num > 1 else self._freq_unit
        )
        return result

    def quantile(self, q: float = 0.5) -> _PySeries:
        def f(nums):
            s = sorted([float(v) for v in nums])
            n = len(s)
            if n == 1:
                return s[0]
            pos = q * (n - 1)
            lo = int(pos)
            hi = min(lo + 1, n - 1)
            frac = pos - lo
            return s[lo] * (1 - frac) + s[hi] * frac

        return self._apply_bucket(f)

    def var(self) -> _PySeries:
        def f(nums):
            if len(nums) < 2:
                return None
            m = sum(nums) / len(nums)
            return sum((x - m) ** 2 for x in nums) / (len(nums) - 1)

        return self._apply_bucket(f)

    def sem(self) -> _PySeries:
        def f(nums):
            if len(nums) < 2:
                return None
            m = sum(nums) / len(nums)
            var = sum((x - m) ** 2 for x in nums) / (len(nums) - 1)
            return (var / len(nums)) ** 0.5

        return self._apply_bucket(f)

    def skew(self) -> _PySeries:
        def f(nums):
            n = len(nums)
            if n < 3:
                return None
            m = sum(nums) / n
            var = sum((x - m) ** 2 for x in nums) / n
            if var == 0:
                return 0.0
            m3 = sum((x - m) ** 3 for x in nums) / n
            return m3 / (var**1.5)

        return self._apply_bucket(f)

    def fillna(self, value):
        """填充缺失值 (逐位置)。"""
        return self._s.fillna(value)

    def ffill(self, limit: int | None = None) -> _PySeries:
        """网格前向填充：桶起点精确行取自身值 (缺失原样保留)，否则取之前最后一个观测 (pandas 3.x 语义)。"""
        return self._grid_fill(limit, forward=True)

    def bfill(self, limit: int | None = None) -> _PySeries:
        """网格后向填充：桶起点精确行取自身值 (缺失原样保留)，否则取之后第一个观测 (pandas 3.x 语义)。"""
        return self._grid_fill(limit, forward=False)

    def _grid_fill(self, limit, forward=True) -> _PySeries:
        import bisect

        if limit is not None and limit <= 0:
            raise ValueError("Limit must be greater than 0")
        if not self._index:
            return Series([], name=self._s.name)
        first_key = self._bucket_key(self._index[0])
        last_key = self._bucket_key(self._index[-1])
        labels = _bucket_range(first_key, last_key, self._freq_unit, self._freq_num)
        order = sorted(range(len(self._index)), key=lambda i: self._index[i])
        ts = [self._index[i] for i in order]
        out = []
        for gi, lab in enumerate(labels):
            j = bisect.bisect_left(ts, lab)
            if j < len(ts) and ts[j] == lab:
                # 桶起点精确行 (含缺失值)
                out.append(self._values[order[j]])
            elif forward:
                src = j - 1  # 之前最后一个观测
                if src >= 0:
                    # 距离 = 网格标签步数 (pandas get_indexer limit 语义)
                    dist = gi - (bisect.bisect_right(labels, ts[src]) - 1)
                    out.append(
                        self._values[order[src]]
                        if (limit is None or dist <= limit)
                        else None
                    )
                else:
                    out.append(None)
            else:
                src = j  # 之后第一个观测
                if src < len(ts):
                    dist = bisect.bisect_left(labels, ts[src]) - gi
                    out.append(
                        self._values[order[src]]
                        if (limit is None or dist <= limit)
                        else None
                    )
                else:
                    out.append(None)
        return Series(out, name=self._s.name, index=labels)

    def pad(self, limit: int | None = None):
        """ffill 别名 (pandas)。"""
        return self.ffill(limit)

    def interpolate(self, method: str = "linear", **kwargs) -> _PySeries:
        """asfreq + 回插非网格原始行 + 按位置线性插值 (尾端外推, 首端不填) + 取回网格行 (pandas 3.x 语义)。"""
        if method != "linear":
            raise ValueError(f"unsupported method: {method}")
        if not self._index:
            return Series([], name=self._s.name)
        import bisect

        first_key = self._bucket_key(self._index[0])
        last_key = self._bucket_key(self._index[-1])
        labels = _bucket_range(first_key, last_key, self._freq_unit, self._freq_num)
        # 网格行：每个桶起点的精确行 (含缺失值)
        order = sorted(range(len(self._index)), key=lambda i: self._index[i])
        ts = [self._index[i] for i in order]
        grid_rows = set()
        entries = []  # (time, is_grid, slot)
        vals = []
        for lab in labels:
            entries.append((lab, True, len(vals)))
            j = bisect.bisect_left(ts, lab)
            if j < len(ts) and ts[j] == lab:
                grid_rows.add(order[j])
                vals.append(self._values[order[j]])
            else:
                vals.append(None)
        for i in range(len(self._index)):
            if i in grid_rows:
                continue  # 桶起点精确行已在网格上
            entries.append((self._index[i], False, len(vals)))
            vals.append(self._values[i])
        entries.sort(key=lambda e: e[0])
        # 按时间排序后的位置做线性插值 (pandas forward 语义：中间线性，
        # 尾端缺失按最后有效值常数填充，首端缺失不填)
        svals = [vals[e[2]] for e in entries]
        valid = [j for j, v in enumerate(svals) if v is not None]
        for i in range(len(svals)):
            if svals[i] is not None:
                continue
            left = max((j for j in valid if j < i), default=None)
            right = min((j for j in valid if j > i), default=None)
            if left is not None and right is not None:
                svals[i] = svals[left] + (
                    svals[right] - svals[left]
                ) * (i - left) / (right - left)
            elif left is not None:
                svals[i] = svals[left]
            # left 为 None → 首端缺失, 不填 (limit_direction="forward")
        return Series(
            [v for v, e in zip(svals, entries) if e[1]],
            name=self._s.name,
            index=labels,
        )

    def asfreq(self, fill_value=None) -> _PySeries:
        """转换到指定频率：网格 = 完整桶区间，桶起点取精确行值 (含缺失值)，
        空桶为 None 或 fill_value (pandas 3.x 语义, 等价 reindex)。"""
        import bisect

        if not self._index:
            return Series([], name=self._s.name)
        first_key = self._bucket_key(self._index[0])
        last_key = self._bucket_key(self._index[-1])
        labels = _bucket_range(first_key, last_key, self._freq_unit, self._freq_num)
        order = sorted(range(len(self._index)), key=lambda i: self._index[i])
        ts = [self._index[i] for i in order]
        out = []
        for lab in labels:
            j = bisect.bisect_left(ts, lab)
            if j < len(ts) and ts[j] == lab:
                out.append(self._values[order[j]])
            else:
                out.append(None if fill_value is None else fill_value)
        return Series(out, name=self._s.name, index=labels)

    def pipe(self, func, *args, **kwargs):
        """将 Resampler 对象传递给函数（对齐 pandas）。"""
        return func(self, *args, **kwargs)

    def get_group(self, name) -> _PySeries:
        """获取指定桶的原始数据（对齐 pandas）。

        :param name: 桶标签（datetime 或可解析的字符串）
        """
        from datetime import datetime as _dt

        target = name
        if isinstance(name, str):
            try:
                target = _dt.fromisoformat(name)
            except ValueError:
                pass
        idxs = [
            i for i, dt in enumerate(self._index) if self._bucket_key(dt) == target
        ]
        if not idxs:
            raise KeyError(name)
        return self._s.iloc[idxs]

    def transform(self, func, *args, **kwargs) -> _PySeries:
        """每行映射到所在桶的聚合值，结果索引为原始索引（对齐 pandas）。"""
        if callable(func):
            buckets: dict = {}
            order: list = []
            for i, dt in enumerate(self._index):
                k = self._bucket_key(dt)
                if k not in buckets:
                    buckets[k] = []
                    order.append(k)
                buckets[k].append(i)
            bucket_val = {}
            for k in order:
                idxs = buckets[k]
                group = Series(
                    [self._values[i] for i in idxs],
                    index=[self._index[i] for i in idxs],
                    name=self._s.name,
                )
                bucket_val[k] = func(group, *args, **kwargs)
        else:
            agg = self._aggregate(func)
            bucket_val = {idx: v for idx, v in zip(agg.index, agg.values)}
        out = [bucket_val.get(self._bucket_key(dt)) for dt in self._index]
        return Series(out, name=self._s.name, index=list(self._index))

    def nearest(self, method: str = "nearest", limit=None) -> _PySeries:
        """对齐桶标签取最近原始值（对齐 pandas；平局取较早者）。"""
        import bisect

        if not self._index:
            return Series([], name=self._s.name)
        first_key = self._bucket_key(self._index[0])
        last_key = self._bucket_key(self._index[-1])
        labels = _bucket_range(first_key, last_key, self._freq_unit, self._freq_num)
        order = sorted(range(len(self._index)), key=lambda i: self._index[i])
        ts = [self._index[i] for i in order]
        out = []
        for lab in labels:
            j = bisect.bisect_left(ts, lab)
            cands = ([j - 1] if j > 0 else []) + ([j] if j < len(ts) else [])
            best_c, best_d = None, None
            for c in cands:
                d = abs((ts[c] - lab).total_seconds())
                # 平局取较晚者（与 pandas libalgos.nearest 一致）
                if best_d is None or d <= best_d:
                    best_d, best_c = d, c
            out.append(self._values[order[best_c]])
        return Series(out, name=self._s.name, index=labels)

    # ---- pandas 3.x Resampler 表面属性 (第 19 轮) ----

    @property
    def ax(self):
        """原始时间索引 (pandas Resampler.ax)。"""
        from ..indexes.base import DatetimeIndex

        return DatetimeIndex(list(self._index))

    @property
    def ndim(self) -> int:
        """pandas Resampler.ndim (Series 恒为 1)。"""
        return 1

    @property
    def _bucket_labels(self) -> list:
        """完整桶标签区间 (含数据跨度内无数据的空桶)。"""
        if not self._index:
            return []
        first_key = self._bucket_key(self._index[0])
        last_key = self._bucket_key(self._index[-1])
        return _bucket_range(first_key, last_key, self._freq_unit, self._freq_num)

    @property
    def binner(self) -> list:
        """桶左边界列表 (pandas Resampler.binner)。

        left-closed = [label, label+N) → 左边界 = 桶标签；
        right-closed (W/ME/YE 等) = (label-N, label] → 左边界 = 标签回退一步。
        """
        full = self._bucket_labels
        if not full:
            return []
        if self._left_closed:
            nxt = _step_bucket(full[-1], self._freq_unit, self._freq_num)
            return full + ([nxt] if nxt is not None else [])
        first_left = _step_bucket(full[0], self._freq_unit, self._freq_num, backward=True)
        if first_left is None:
            return full
        return [first_left] + full

    @property
    def ngroups(self) -> int:
        """桶数 (pandas Resampler.ngroups = 完整桶标签区间)。"""
        return len(self._bucket_labels)

    @property
    def groups(self) -> dict:
        """{桶标签: 累计末行位置 (1-based, 空桶前向填充)} (pandas Resampler.groups)。"""
        full = self._bucket_labels
        out: dict = {}
        last = 0
        for k in full:
            idxs = [i for i, dt in enumerate(self._index) if self._bucket_key(dt) == k]
            if idxs:
                last = max(idxs) + 1
            out[k] = last
        return out

    @property
    def indices(self) -> dict:
        """{桶: [原始行位置]}, 仅非空桶 (pandas Resampler.indices)。"""
        out: dict = {}
        for i, dt in enumerate(self._index):
            out.setdefault(self._bucket_key(dt), []).append(i)
        return out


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
