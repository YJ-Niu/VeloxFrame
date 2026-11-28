"""DatetimeAccessor 时间访问器

由 veloxframe/series.py 拆分而来。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional, Union

if TYPE_CHECKING:
    from ..dataframe import DataFrame
    from ..series import Series
from typing import Any, Optional, Union


class DatetimeAccessor:
    """Series 的 dt 访问器，提供日期时间操作。"""

    def __init__(self, series: Series):
        self._s = series

    def _get_dt_values(self) -> list:
        """获取 datetime 对象列表，优先使用 _dt_values 缓存。

        若无缓存，尝试将 ISO 字符串解析为 datetime。
        """
        # 优先使用缓存的 datetime 对象
        dt_vals = getattr(self._s, "_dt_values", None)
        if dt_vals is not None and len(dt_vals) > 0:
            return dt_vals
        # 回退：尝试解析 ISO 字符串为 datetime
        from datetime import datetime
        from .._datetime import _parse_iso

        out = []
        for v in self._s.values:
            if isinstance(v, datetime):
                out.append(v)
            elif isinstance(v, str):
                try:
                    out.append(_parse_iso(v))
                except (ValueError, TypeError):
                    out.append(None)
            else:
                out.append(None)
        return out

    def _apply_dt(self, fn) -> Series:
        """对 datetime 值应用函数，返回新 Series。"""
        dt_vals = self._get_dt_values()
        results = [fn(v) if v is not None else None for v in dt_vals]
        return Series(
            results,
            index=self._s._index,
            name=self._s.name,
        )

    @property
    def year(self) -> Series:
        """返回年份。"""
        return self._apply_dt(lambda x: x.year)

    @property
    def month(self) -> Series:
        """返回月份。"""
        return self._apply_dt(lambda x: x.month)

    @property
    def day(self) -> Series:
        """返回日期。"""
        return self._apply_dt(lambda x: x.day)

    @property
    def hour(self) -> Series:
        """返回小时。"""
        return self._apply_dt(lambda x: x.hour)

    @property
    def minute(self) -> Series:
        """返回分钟。"""
        return self._apply_dt(lambda x: x.minute)

    @property
    def second(self) -> Series:
        """返回秒。"""
        return self._apply_dt(lambda x: x.second)

    @property
    def date(self) -> Series:
        """返回日期部分。"""
        return self._apply_dt(lambda x: x.date())

    @property
    def time(self) -> Series:
        """返回时间部分。"""
        return self._apply_dt(lambda x: x.time())

    def day_name(self) -> Series:
        """返回星期名称 (pandas 3.1.1 为方法)。"""
        return self._apply_dt(lambda x: x.strftime("%A"))

    def month_name(self) -> Series:
        """返回月份名称 (pandas 3.1.1 为方法)。"""
        return self._apply_dt(lambda x: x.strftime("%B"))

    def strftime(self, fmt: str) -> Series:
        """使用指定格式字符串格式化 datetime。

        Parameters
        ----------
        fmt : str
            strftime 格式字符串，例如 "%Y/%m/%d"。

        Returns
        -------
        Series
            格式化后的字符串 Series。
        """
        return self._apply_dt(lambda x: x.strftime(fmt) if x is not None else None)

    # ---------- 第三轮补全: 组件属性 / floor/ceil/round / isocalendar 等 ----------

    # freq → timedelta 映射 (floor/ceil/round 用)
    _FREQ_DELTA = None

    @classmethod
    def _freq_delta(cls, freq: str):
        if cls._FREQ_DELTA is None:
            from datetime import timedelta

            cls._FREQ_DELTA = {
                "W": timedelta(weeks=1),
                "D": timedelta(days=1),
                "d": timedelta(days=1),
                "h": timedelta(hours=1),
                "H": timedelta(hours=1),
                "min": timedelta(minutes=1),
                "T": timedelta(minutes=1),
                "s": timedelta(seconds=1),
                "S": timedelta(seconds=1),
                "ms": timedelta(milliseconds=1),
                "us": timedelta(microseconds=1),
                "ns": timedelta(microseconds=1),
            }
        if freq not in cls._FREQ_DELTA:
            raise ValueError(f"unsupported freq: {freq}")
        return cls._FREQ_DELTA[freq]

    @staticmethod
    def _floor_one(x, freq: str):
        """单个 datetime 向下取整到 freq 边界。"""
        from datetime import timedelta

        if freq == "W":
            # pandas W 以周日为边界
            days_since_sunday = (x.weekday() + 1) % 7
            return (x - timedelta(days=days_since_sunday)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
        d = DatetimeAccessor._freq_delta(freq)
        if d >= timedelta(days=1):
            return x.replace(hour=0, minute=0, second=0, microsecond=0)
        if d >= timedelta(hours=1):
            return x.replace(minute=0, second=0, microsecond=0)
        if d >= timedelta(minutes=1):
            return x.replace(second=0, microsecond=0)
        if d >= timedelta(seconds=1):
            return x.replace(microsecond=0)
        if d >= timedelta(milliseconds=1):
            return x.replace(microsecond=(x.microsecond // 1000) * 1000)
        return x

    @staticmethod
    def _ceil_one(x, freq: str):
        f = DatetimeAccessor._floor_one(x, freq)
        if f == x:
            return x
        return f + DatetimeAccessor._freq_delta(freq)

    @staticmethod
    def _infer_unit(dts: list) -> str:
        """推断序列的最小精确单位 (naive: 取首个非空值的精度)。"""
        valid = [x for x in dts if x is not None]
        if not valid:
            return "D"
        if any(x.microsecond % 1000 != 0 for x in valid):
            return "us"
        if any(x.microsecond != 0 for x in valid):
            return "ms"
        if any(x.second != 0 for x in valid):
            return "s"
        if any(x.minute != 0 for x in valid):
            return "min"
        if any(x.hour != 0 for x in valid):
            return "h"
        return "D"

    def floor(self, freq: Optional[str] = None) -> Series:
        """向下取整到 freq 边界 (freq 缺省用序列单位)。"""
        if freq is None:
            freq = self._infer_unit(self._get_dt_values())
        return self._apply_dt(lambda x: self._floor_one(x, freq))

    def ceil(self, freq: Optional[str] = None) -> Series:
        """向上取整到 freq 边界 (freq 缺省用序列单位)。"""
        if freq is None:
            freq = self._infer_unit(self._get_dt_values())
        return self._apply_dt(lambda x: self._ceil_one(x, freq))

    def round(self, freq: Optional[str] = None) -> Series:
        """四舍五入到 freq 边界 (freq 缺省用序列单位；平局银行家舍入，对齐 pandas)。"""
        if freq is None:
            freq = self._infer_unit(self._get_dt_values())

        from datetime import datetime as _dt, timedelta as _td

        delta = self._freq_delta(freq)
        epoch = _dt(1970, 1, 1)

        def f(x):
            fl = self._floor_one(x, freq)
            cl = self._ceil_one(x, freq)
            if cl == fl:
                return fl
            # 恰在中间点 → 银行家舍入：floor 周期序号偶 → floor，奇 → ceil
            if (x - fl).total_seconds() * 2 == (cl - fl).total_seconds():
                n = int((fl - epoch).total_seconds() // delta.total_seconds())
                return fl if n % 2 == 0 else cl
            return fl if (x - fl) < (cl - x) else cl

        return self._apply_dt(f)

    def normalize(self) -> Series:
        """时间部分归零 (00:00:00)。"""
        return self._apply_dt(
            lambda x: x.replace(hour=0, minute=0, second=0, microsecond=0)
        )

    @property
    def weekday(self) -> Series:
        """星期 (0=周一 ... 6=周日)。"""
        return self._apply_dt(lambda x: x.weekday())

    @property
    def day_of_week(self) -> Series:
        """星期 (0=周一 ... 6=周日)。"""
        return self._apply_dt(lambda x: x.weekday())

    @property
    def dayofweek(self) -> Series:
        """星期 (0=周一 ... 6=周日)。"""
        return self._apply_dt(lambda x: x.weekday())

    @property
    def weekday_name(self) -> Series:
        """星期名称。"""
        return self._apply_dt(lambda x: x.strftime("%A"))

    @property
    def day_of_year(self) -> Series:
        """年内第几天 (1-366)。"""
        return self._apply_dt(lambda x: x.timetuple().tm_yday)

    @property
    def dayofyear(self) -> Series:
        """年内第几天 (1-366)。"""
        return self._apply_dt(lambda x: x.timetuple().tm_yday)

    @property
    def is_leap_year(self) -> Series:
        """是否闰年。"""
        return self._apply_dt(
            lambda x: x.year % 4 == 0 and (x.year % 100 != 0 or x.year % 400 == 0)
        )

    @property
    def microsecond(self) -> Series:
        return self._apply_dt(lambda x: x.microsecond)

    @property
    def millisecond(self) -> Series:
        return self._apply_dt(lambda x: x.microsecond // 1000)

    @property
    def nanosecond(self) -> Series:
        """Python datetime 无纳秒精度，恒为 0。"""
        return self._apply_dt(lambda x: 0)

    @property
    def quarter(self) -> Series:
        """季度 (1-4)。"""
        return self._apply_dt(lambda x: (x.month - 1) // 3 + 1)

    @property
    def days_in_month(self) -> Series:
        """所在月份的天数。"""
        import calendar

        return self._apply_dt(lambda x: calendar.monthrange(x.year, x.month)[1])

    @property
    def daysinmonth(self) -> Series:
        """所在月份的天数 (pandas 别名)。"""
        return self.days_in_month

    @property
    def is_month_start(self) -> Series:
        """是否为当月第一天。"""
        return self._apply_dt(lambda x: x.day == 1)

    @property
    def is_month_end(self) -> Series:
        """是否为当月最后一天。"""
        import calendar

        return self._apply_dt(
            lambda x: x.day == calendar.monthrange(x.year, x.month)[1]
        )

    @property
    def is_quarter_start(self) -> Series:
        """是否为当季第一天。"""
        return self._apply_dt(lambda x: x.day == 1 and x.month in (1, 4, 7, 10))

    @property
    def is_quarter_end(self) -> Series:
        """是否为当季最后一天。"""
        import calendar

        return self._apply_dt(
            lambda x: x.day == calendar.monthrange(x.year, x.month)[1]
            and x.month in (3, 6, 9, 12)
        )

    @property
    def is_year_start(self) -> Series:
        """是否为 1 月 1 日。"""
        return self._apply_dt(lambda x: x.month == 1 and x.day == 1)

    @property
    def is_year_end(self) -> Series:
        """是否为 12 月 31 日。"""
        return self._apply_dt(lambda x: x.month == 12 and x.day == 31)

    @property
    def freq(self):
        """Series 索引的频率 (未知时 None, 对齐 pandas)。"""
        return getattr(self._s._index, "_freq", None)

    @property
    def unit(self) -> Series:
        """序列的最小精确单位 (D/h/min/s/ms/us)。"""
        u = self._infer_unit(self._get_dt_values())
        return Series([u] * len(self._s.values), name=self._s.name, index=self._s._index)

    def component(self, component: str) -> Series:
        """返回指定组件的 Series。

        支持: year/month/day/hour/minute/second/microsecond/millisecond/
        nanosecond/weekday/dayofweek/dayofyear/quarter/days_in_month/weekofyear
        """
        import calendar

        def f(x):
            if component in ("dayofweek", "weekday", "day_of_week"):
                return x.weekday()
            if component in ("dayofyear", "day_of_year"):
                return x.timetuple().tm_yday
            if component == "quarter":
                return (x.month - 1) // 3 + 1
            if component == "days_in_month":
                return calendar.monthrange(x.year, x.month)[1]
            if component == "millisecond":
                return x.microsecond // 1000
            if component == "nanosecond":
                return 0
            if component == "weekofyear":
                return x.isocalendar()[1]
            try:
                return getattr(x, component)
            except AttributeError:
                raise ValueError(f"unknown component: {component}")

        return self._apply_dt(f)

    def isocalendar(self) -> "DataFrame":
        """ISO 日历: 返回 year/week/day 三列 DataFrame。"""
        from ..dataframe import DataFrame

        rows = [x.isocalendar() if x is not None else None for x in self._get_dt_values()]
        return DataFrame(
            {
                "year": [r[0] if r else None for r in rows],
                "week": [r[1] if r else None for r in rows],
                "day": [r[2] if r else None for r in rows],
            },
            index=self._s._index,
        )

    @staticmethod
    def _truncate_to_period(x, freq):
        """截断到 freq 周期起点 (to_period / as_unit 共用)。"""
        from datetime import timedelta

        if freq in ("D", "d"):
            return x.replace(hour=0, minute=0, second=0, microsecond=0)
        if freq in ("H", "h"):
            return x.replace(minute=0, second=0, microsecond=0)
        if freq in ("T", "min", "Min", "m"):
            return x.replace(second=0, microsecond=0)
        if freq in ("S", "s"):
            return x.replace(microsecond=0)
        if freq in ("ms",):
            return x.replace(microsecond=(x.microsecond // 1000) * 1000)
        if freq[:1] in ("W", "w"):
            days_since_sunday = (x.weekday() + 1) % 7
            return (x - timedelta(days=days_since_sunday)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
        if freq in ("M", "ME"):
            return x.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if freq in ("Y", "YE"):
            return x.replace(
                month=1, day=1, hour=0, minute=0, second=0, microsecond=0
            )
        # us/ns 及以下精度无需截断
        return x

    def to_period(self, freq: str = "D") -> Series:
        """转换为 Period 对象 Series (截断到周期起点, 对齐 pandas)。"""
        from .._scalars import Period

        return self._apply_dt(
            lambda x: Period(self._truncate_to_period(x, freq), freq)
        )

    def as_unit(self, unit: str) -> Series:
        """转换到指定精度的 datetime Series (pandas 3.x 语义, 截断到单位)。"""
        unit_map = {"s": "s", "ms": "ms", "us": "us", "ns": "ns"}
        if unit not in unit_map:
            raise ValueError("Supported units are 's', 'ms', 'us', 'ns'")
        return self._apply_dt(lambda x: self._truncate_to_period(x, unit_map[unit]))

    @property
    def timetz(self) -> Series:
        """返回时间部分 (pandas 3.x: 带时区值附 tzinfo; 我方 naive 语义等价 time)。"""
        return self.time

    def to_pydatetime(self) -> list:
        """转换为 Python datetime 对象列表 (对齐 pandas 返回对象数组)。"""
        return self._get_dt_values()

    def astype(self, dtype):
        """转换底层 Series 的 dtype。"""
        return self._s.astype(dtype)

    def to_julian_date(self) -> Series:
        """儒略日 (naive 按 UTC 处理)。"""
        import calendar

        def f(x):
            return (
                calendar.timegm(x.timetuple()) / 86400.0
                + 2440587.5
                + x.microsecond / 1e6
            )

        return self._apply_dt(f)

    # ---------- timedelta 相关 ----------

    def _get_td_values(self) -> list:
        """获取 timedelta 对象列表。"""
        td_vals = getattr(self._s, "_td_values", None)
        if td_vals is not None and len(td_vals) > 0:
            return td_vals
        return []

    @property
    def days(self) -> Series:
        """返回 timedelta 的天数部分。"""
        td_vals = self._get_td_values()
        if td_vals:
            results = [td.days if td is not None else None for td in td_vals]
            return Series(results, index=self._s._index, name=self._s.name)
        # 回退到 datetime 的 day
        return self._apply_dt(lambda x: x.day)

    @property
    def seconds(self) -> Series:
        """返回 timedelta 的秒数部分（不含天数）。"""
        td_vals = self._get_td_values()
        if td_vals:
            results = [td.seconds if td is not None else None for td in td_vals]
            return Series(results, index=self._s._index, name=self._s.name)
        # 回退到 datetime 的 second
        return self._apply_dt(lambda x: x.second)

    @property
    def components(self):
        """返回 timedelta 的各组成部分 DataFrame。

        包含列: days, hours, minutes, seconds, milliseconds, microseconds, nanoseconds
        """
        from ..dataframe import DataFrame

        td_vals = self._get_td_values()
        if not td_vals:
            raise AttributeError("Can only use .dt.components with timedelta values")
        data = {
            "days": [],
            "hours": [],
            "minutes": [],
            "seconds": [],
            "milliseconds": [],
            "microseconds": [],
            "nanoseconds": [],
        }
        for td in td_vals:
            if td is None:
                for k in data:
                    data[k].append(None)
                continue
            total_sec = td.total_seconds()
            days = int(total_sec // 86400)
            remainder = int(total_sec % 86400)
            hours = remainder // 3600
            remainder %= 3600
            minutes = remainder // 60
            seconds = remainder % 60
            microseconds = td.microseconds
            milliseconds = microseconds // 1000
            microseconds %= 1000
            data["days"].append(days)
            data["hours"].append(hours)
            data["minutes"].append(minutes)
            data["seconds"].append(seconds)
            data["milliseconds"].append(milliseconds)
            data["microseconds"].append(microseconds)
            data["nanoseconds"].append(0)
        return DataFrame(data, index=self._s._index)

    # ---------- 时区相关 ----------

    @property
    def tz(self):
        """返回时区信息。"""
        dt_vals = self._get_dt_values()
        for v in dt_vals:
            if v is not None and v.tzinfo is not None:
                return v.tzinfo
        return None

    def tz_localize(self, tz) -> Series:
        """将 naive datetime 本地化为指定时区。

        Parameters
        ----------
        tz : str or tzinfo
            时区名称或时区对象。

        Returns
        -------
        Series
            带时区的 datetime Series。
        """
        from .._datetime import _normalize_tz, _localize

        tzobj = _normalize_tz(tz)
        dt_vals = self._get_dt_values()
        localized = [_localize(v, tzobj) if v is not None else None for v in dt_vals]
        # 使用新的 datetime 值创建 Series
        new_series = Series(
            localized,
            index=self._s._index,
            name=self._s.name,
        )
        # 同步 dt 缓存
        new_series._dt_values = localized
        new_series._dt_tz = tzobj
        return new_series

    def tz_convert(self, tz) -> Series:
        """将带时区的 datetime 转换到另一个时区。

        Parameters
        ----------
        tz : str or tzinfo
            目标时区。

        Returns
        -------
        Series
            转换时区后的 datetime Series。
        """
        from .._datetime import _normalize_tz

        tzobj = _normalize_tz(tz)
        dt_vals = self._get_dt_values()
        converted = []
        for v in dt_vals:
            if v is None:
                converted.append(None)
            elif v.tzinfo is None:
                # naive datetime: 先假设是 UTC，再转换
                from datetime import timezone

                converted.append(v.replace(tzinfo=timezone.utc).astimezone(tzobj))
            else:
                converted.append(v.astimezone(tzobj))
        # 使用新的 datetime 值创建 Series
        new_series = Series(
            converted,
            index=self._s._index,
            name=self._s.name,
        )
        # 同步 dt 缓存
        new_series._dt_values = converted
        new_series._dt_tz = tzobj
        return new_series


# ==============================================================================
# SeriesGroupBy  - Series 分组操作
# ==============================================================================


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
