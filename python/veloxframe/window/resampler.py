"""Resampler 重采样

由 veloxframe/series.py 拆分而来。
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, Optional, Union

if TYPE_CHECKING:
    from ..dataframe import DataFrame
    from ..series import Series
from typing import Any, Optional, Union


def _bucket_range(first, last, unit):
    """生成 [first, last] 内全部桶 key（pandas resample 完整区间语义）。"""
    import calendar

    keys = [first]
    cur = first
    guard = 0
    while cur < last and guard < 100000:
        guard += 1
        if unit == "D":
            cur = cur + timedelta(days=1)
        elif unit == "W" or unit == "w" or unit.startswith(("W-", "w-")):
            cur = cur + timedelta(days=7)
        elif unit == "ME":
            y, m = cur.year, cur.month + 1
            if m > 12:
                y, m = y + 1, 1
            cur = cur.replace(year=y, month=m, day=calendar.monthrange(y, m)[1])
        elif unit == "YE":
            cur = cur.replace(year=cur.year + 1)
        else:
            break
        keys.append(cur)
    return keys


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

    def __init__(self, series: _PySeries, freq: str, index: list):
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
        self._s = series
        self._freq = self._freq_unit
        self._index = index
        self._values = series.values

    def _bucket_key(self, dt):
        """生成桶 key。"""
        # 根据频率单位和倍数计算桶
        if self._freq_unit == "D":
            return dt.replace(hour=0, minute=0, second=0, microsecond=0)
        if self._freq_unit[:1] in ("W", "w"):
            # pandas 3.x 'W' == 'W-SUN'：以指定星期结尾的一周，标签为该星期 00:00
            end_dow = self._week_end if self._week_end is not None else 6
            delta = (end_dow - dt.weekday()) % 7
            return (dt + timedelta(days=delta)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
        if self._freq_unit == "ME":
            # pandas 3.x 'ME'：月末 00:00
            import calendar

            last_day = calendar.monthrange(dt.year, dt.month)[1]
            return dt.replace(
                day=last_day, hour=0, minute=0, second=0, microsecond=0
            )
        if self._freq_unit == "YE":
            # pandas 3.x 'YE'：年末 00:00
            return dt.replace(month=12, day=31, hour=0, minute=0, second=0, microsecond=0)
        if self._freq_unit in ("H", "h"):
            # 小时桶，支持倍数
            hour_bucket = (dt.hour // self._freq_num) * self._freq_num
            return dt.replace(hour=hour_bucket, minute=0, second=0, microsecond=0)
        if self._freq_unit in ("T", "min", "Min", "m"):
            # 分钟桶，支持倍数如 "5Min"
            minute_bucket = (dt.minute // self._freq_num) * self._freq_num
            return dt.replace(minute=minute_bucket, second=0, microsecond=0)
        if self._freq_unit in ("S", "s"):
            # 秒桶，支持倍数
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
            # 将索引转为 epoch 秒
            timestamps = []
            for dt in self._index:
                if isinstance(dt, datetime):
                    timestamps.append(dt.timestamp())
                elif isinstance(dt, (int, float)):
                    timestamps.append(float(dt))
                else:
                    timestamps.append(0.0)
            # 计算 freq_seconds，支持倍数
            freq_map = {
                "h": 3600.0,
                "min": 60.0,
                "Min": 60.0,
                "m": 60.0,
                "s": 1.0,
            }
            if self._freq_unit not in freq_map:
                raise ValueError(f"unsupported freq for Rust: {self._freq_unit}")
            freq_seconds = freq_map[self._freq_unit] * self._freq_num
            ts_list, val_list = self._s._inner.resample(
                timestamps, freq_seconds, aggfunc
            )
            # pandas 语义：补齐完整桶区间（加和类聚合空桶填 0，其余填 None）
            if ts_list:
                default = 0.0 if aggfunc in ("sum", "count") else None
                n = int(round((ts_list[-1] - ts_list[0]) / freq_seconds)) + 1
                full = [ts_list[0] + i * freq_seconds for i in range(n)]
                m = dict(zip(ts_list, val_list))
                ts_list = full
                val_list = [m.get(t, default) for t in full]
            # 将 epoch 秒转回 datetime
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
                return (sum((x - m) ** 2 for x in nums) / len(nums)) ** 0.5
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
        if self._is_wallclock:
            # pandas 语义：补齐完整桶区间（加和类聚合空桶填 0，其余填 None）
            if bucket_order:
                agg_map = dict(agg_pairs)
                default = 0 if aggfunc in ("sum", "count") else None
                filled = _bucket_range(bucket_order[0], bucket_order[-1], self._freq_unit)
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

    def agg(self, func: str) -> _PySeries:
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

    def _apply_bucket(self, fn) -> _PySeries:
        """对每个桶的非空值列表应用函数, 返回 Series (空结果桶剔除)。"""
        buckets, bucket_order = self._bucketed()
        pairs = []
        for k in bucket_order:
            vals = [v for v in buckets[k] if v is not None]
            if not vals:
                continue
            try:
                r = fn(vals)
            except Exception:
                r = None
            if r is not None:
                pairs.append((k, r))
        if not pairs:
            raise ValueError("没有非空桶")
        result = Series(
            [p[1] for p in pairs], name=self._s.name, index=[p[0] for p in pairs]
        )
        result._freq = (
            f"{self._freq_num}{self._freq_unit}" if self._freq_num > 1 else self._freq_unit
        )
        return result

    def apply(self, func) -> _PySeries:
        """对每个桶的非空值列表应用函数。"""
        return self._apply_bucket(func)

    def prod(self) -> _PySeries:
        def f(nums):
            r = 1
            for v in nums:
                r *= v
            return r

        return self._apply_bucket(f)

    def nunique(self) -> _PySeries:
        return self._apply_bucket(lambda nums: len(set(nums)))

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
            return sum((x - m) ** 2 for x in nums) / len(nums)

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

    def ffill(self):
        """桶内前向填充。"""
        buckets, bucket_order = self._bucketed()
        out = list(self._values)
        for k in bucket_order:
            last = None
            for i, dt in enumerate(self._index):
                if self._bucket_key(dt) != k:
                    continue
                v = out[i]
                if v is not None:
                    last = v
                elif last is not None:
                    out[i] = last
        return Series(out, name=self._s.name, index=list(self._index))

    def bfill(self):
        """桶内后向填充。"""
        buckets, bucket_order = self._bucketed()
        out = list(self._values)
        for k in bucket_order:
            nxt = None
            for i in reversed([i for i, dt in enumerate(self._index) if self._bucket_key(dt) == k]):
                v = out[i]
                if v is not None:
                    nxt = v
                elif nxt is not None:
                    out[i] = nxt
        return Series(out, name=self._s.name, index=list(self._index))

    def pad(self):
        """ffill 别名 (pandas)。"""
        return self.ffill()

    def interpolate(self, method: str = "linear", **kwargs):
        """桶内线性插值。"""
        if method != "linear":
            raise ValueError(f"unsupported method: {method}")
        buckets, bucket_order = self._bucketed()
        out = list(self._values)
        for k in bucket_order:
            idxs = [i for i, dt in enumerate(self._index) if self._bucket_key(dt) == k]
            for j in range(len(idxs)):
                i = idxs[j]
                if out[i] is not None:
                    continue
                # 找左右最近已知值
                left = right = None
                for j2 in range(j - 1, -1, -1):
                    if out[idxs[j2]] is not None:
                        left = (j2, out[idxs[j2]])
                        break
                for j2 in range(j + 1, len(idxs)):
                    if out[idxs[j2]] is not None:
                        right = (j2, out[idxs[j2]])
                        break
                if left is not None and right is not None:
                    span = right[0] - left[0]
                    frac = (j - left[0]) / span
                    out[i] = left[1] + (right[1] - left[1]) * frac
                elif left is not None:
                    out[i] = left[1]
                elif right is not None:
                    out[i] = right[1]
        return Series(out, name=self._s.name, index=list(self._index))

    def asfreq(self) -> _PySeries:
        """转换到指定频率 (每桶取首个非空值, 等价 first)。"""
        return self.first()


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
