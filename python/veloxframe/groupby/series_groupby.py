"""SeriesGroupBy Series 分组

由 veloxframe/series.py 拆分而来。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict
# ---------------------------------------------------------------------------
# 懒加载代理：避免循环导入
# ---------------------------------------------------------------------------
import importlib as _importlib
import os


if TYPE_CHECKING:
    from ..dataframe import DataFrame
    from ..series import Series


# 主流库 3.1.1: transform(name) 白名单（transform_kernel_allowlist
# = reduction_kernels | transformation_kernels，34 名），mad 不在其中；
# str name 不在白名单 → ValueError（与 DGB 共享基类 @final _transform）
_TRANSFORM_KERNEL_ALLOWLIST = frozenset(
    [
        "all", "any", "corrwith", "count", "first", "idxmax", "idxmin",
        "last", "max", "mean", "median", "min", "nunique", "prod",
        "quantile", "sem", "size", "skew", "kurt", "std", "sum", "var",
        "bfill", "cumcount", "cummax", "cummin", "cumprod", "cumsum",
        "diff", "ffill", "ngroup", "pct_change", "rank", "shift",
    ]
)


class SeriesGroupBy:
    """Series 的 groupby 操作。"""

    def __init__(
        self,
        series: Series,
        by=None,
        axis: int = 0,
        level=None,
        as_index: bool = True,
        sort: bool = True,
        group_keys: bool = True,
        squeeze: bool = False,
        observed: bool = False,
        dropna: bool = True,
    ):
        self._s = series
        self._by = by
        self._axis = axis
        self._level = level
        self._as_index = as_index
        self._sort = sort
        self._group_keys = group_keys
        self._squeeze = squeeze
        self._observed = observed
        self._dropna = dropna
        # 8.87: _groups 惰性构造（首次访问构造并缓存；transform 快路径等
        # 免 _by_key 循环）
        self.__dict__["_groups_cache"] = None

    def _compute_groups(self) -> dict:
        """计算分组（列表推导式优化版）。"""
        values = self._s.values
        # 8.87: by Series / 多 Series 模式提升 .values 物化（原 _by_key 每行
        # 调 .values → O(n²) 物化）；其他模式仍走 _by_key
        by = self._by
        n = len(values)
        if isinstance(by, Series):
            by_values = by.values
            keys = [by_values[i] if i < len(by_values) else None for i in range(n)]
        elif isinstance(by, list) and all(isinstance(x, Series) for x in by):
            bys_values = [x.values for x in by]
            if len(bys_values) == 1:
                bv = bys_values[0]
                keys = [bv[i] if i < len(bv) else None for i in range(n)]
            else:
                keys = [
                    tuple(bv[i] if i < len(bv) else None for bv in bys_values)
                    for i in range(n)
                ]
        else:
            keys = [self._by_key(i, v) for i, v in enumerate(values)]
        # 8.90: NaN 键 → 统一为 None（对齐 pandas 缺失值/dropna 语义；
        # 内核路径已原生处理，此归一覆盖回退路径）
        keys = [
            None if k is not None and isinstance(k, float) and k != k else k
            for k in keys
        ]
        # 使用 dict.setdefault + enumerate 一步构建分组，避免 if/else 嵌套
        groups: dict = {}
        for i, (v, key) in enumerate(zip(values, keys)):
            if key is None and self._dropna:
                continue
            groups.setdefault(key, []).append((i, v))
        return groups

    @property
    def _groups(self) -> dict:
        """8.87: 惰性分组映射（首次访问构造并缓存）。"""
        g = self.__dict__.get("_groups_cache")
        if g is None:
            g = self._compute_groups()
            self.__dict__["_groups_cache"] = g
        return g

    def _by_key(self, i: int, v) -> Any:
        """获取分组键。"""
        if self._level is not None:
            # 按 level 分组：从 Series 索引中取第 level 层
            idx = self._s._index
            if idx is None or i >= len(idx):
                return None
            return idx[i]
        if callable(self._by):
            return self._by(v)
        elif isinstance(self._by, Series):
            return self._by.values[i] if i < len(self._by.values) else None
        elif isinstance(self._by, list) and all(
            isinstance(x, Series) for x in self._by
        ):
            # by=[Series, ...]: 按各 Series 逐行取值分组
            row_keys = tuple(x.values[i] if i < len(x.values) else None for x in self._by)
            return row_keys[0] if len(row_keys) == 1 else row_keys
        elif isinstance(self._by, list):
            return self._by[i] if i < len(self._by) else None
        else:
            return self._by

    def _all_keys(self) -> list:
        """8.90: 一次生成全部键列表（O(n)；每个 by Series 只物化一次）。

        与 ``_compute_groups`` 的键构造逐分支等价；替代"逐行调 _by_key"
        （by=Series 模式下 _by_key 每行取 .values → O(n²) 物化）。
        """
        by = self._by
        n = len(self._s)
        if isinstance(by, Series):
            bv = by.values
            return [bv[i] if i < len(bv) else None for i in range(n)]
        if isinstance(by, list) and all(isinstance(x, Series) for x in by):
            bys_values = [x.values for x in by]
            if len(bys_values) == 1:
                bv = bys_values[0]
                return [bv[i] if i < len(bv) else None for i in range(n)]
            return [
                tuple(bv[i] if i < len(bv) else None for bv in bys_values)
                for i in range(n)
            ]
        if isinstance(by, list):
            return [by[i] if i < len(by) else None for i in range(n)]
        if self._level is not None or callable(by):
            values = self._s.values
            return [self._by_key(i, v) for i, v in enumerate(values)]
        return [by] * n

    def std(self, ddof: int = 1, skipna: bool = True) -> Series:
        """分组标准差。

        :param ddof: 自由度修正（默认 1）
        :param skipna: False 时含缺失的组 → 缺失（主流库 3.1.1）
        """
        return self.agg("std", ddof=ddof, skipna=skipna)

    def var(self, ddof: int = 1, skipna: bool = True) -> Series:
        """分组方差。

        :param ddof: 自由度修正（默认 1）
        :param skipna: False 时含缺失的组 → 缺失（主流库 3.1.1）
        """
        return self.agg("var", ddof=ddof, skipna=skipna)

    def median(self) -> Series:
        """分组中位数。"""
        return self.agg("median")

    def sem(self, ddof: int = 1, *, skipna: bool = True) -> Series:
        """分组标准误差。

        :param ddof: 自由度修正（默认 1）
        :param skipna: 是否跳过缺失值
        """
        return self.agg("sem", ddof=ddof, skipna=skipna)

    def prod(self) -> Series:
        """分组乘积。"""
        return self.agg("prod")

    def first(self) -> Series:
        """分组第一个值。"""
        return self.agg("first")

    def last(self) -> Series:
        """分组最后一个值。"""
        return self.agg("last")

    def _sorted_keys(self, keys: list) -> list:
        """对 keys 排序（按 self._sort 决定）。"""
        if not self._sort:
            return list(keys)
        try:
            return sorted(keys)
        except TypeError:
            return list(keys)

    def _build_grouped_series(self, compute) -> Series:
        """通用辅助：对每个分组应用 compute(key, items)，返回 Series。"""
        # 使用字典推导式构建结果，再统一排序后构造 Series
        result = {key: compute(key, items) for key, items in self._groups.items()}
        keys = self._sorted_keys(result.keys())
        return Series([result[k] for k in keys], index=keys, name=self._s.name)

    def nth(self, n: int) -> Series:
        """返回每个分组的第 n 个值。

        :param n: 位置索引（支持负数）

        主流库 3.1.1: nth 是行选择语义——结果索引 = 选中行的原始行 label
        （按组出现序），非组键聚合；n 越界的组不贡献行。
        """
        idx = self._s._index
        out_idx = []
        out_vals = []
        for _key, items in self._groups.items():
            actual_n = len(items) + n if n < 0 else n
            if 0 <= actual_n < len(items):
                i, v = items[actual_n]
                out_idx.append(idx[i] if idx is not None else i)
                out_vals.append(v)
        return Series(out_vals, name=self._s.name, index=out_idx)

    def idxmax(self, skipna: bool = True) -> Series:
        """分组最大值的位置索引。

        :param skipna: 是否跳过 None/NaN (主流库 3.1.1: 全缺失且 skipna=True 抛 ValueError)
        """

        def _idxmax(key, items):
            idx = self._s._index
            if not skipna:
                for i, v in items:
                    if v is None or (isinstance(v, float) and v != v):
                        raise ValueError(
                            "idxmax with skipna=False encountered an NA value."
                        )
            vals = [(v, i) for i, v in items if v is not None]
            if not vals:
                raise ValueError(
                    "idxmax with skipna=True encountered all NA values in a group."
                )
            # 主流库 3.1.1: 返回最大元素的原始索引 label（非行位置）
            v, i = max(vals, key=lambda x: x[0])
            return idx[i] if idx is not None else i

        return self._build_grouped_series(_idxmax)

    def idxmin(self, skipna: bool = True) -> Series:
        """分组最小值的位置索引。

        :param skipna: 是否跳过 None/NaN (主流库 3.1.1: 全缺失且 skipna=True 抛 ValueError)
        """

        def _idxmin(key, items):
            idx = self._s._index
            if not skipna:
                for i, v in items:
                    if v is None or (isinstance(v, float) and v != v):
                        raise ValueError(
                            "idxmin with skipna=False encountered an NA value."
                        )
            vals = [(v, i) for i, v in items if v is not None]
            if not vals:
                raise ValueError(
                    "idxmin with skipna=True encountered all NA values in a group."
                )
            # 主流库 3.1.1: 返回最小元素的原始索引 label（非行位置）
            v, i = min(vals, key=lambda x: x[0])
            return idx[i] if idx is not None else i

        return self._build_grouped_series(_idxmin)

    def nunique(self, dropna: bool = True) -> Series:
        """分组唯一值计数。

        :param dropna: 是否排除 None/NaN (主流库 3.1.1: False 时缺失计为一个唯一值)
        """

        def _missing(v) -> bool:
            if v is None:
                return True
            return isinstance(v, float) and v != v

        def _nunique(key, items):
            if dropna:
                vals = {v for _, v in items if not _missing(v)}
            else:
                vals = {("__missing__",) if _missing(v) else v for _, v in items}
            return len(vals)

        return self._build_grouped_series(_nunique)

    def size(self) -> Series:
        """返回每个分组的大小。"""
        return self._build_grouped_series(lambda _, items: len(items))

    def describe(self) -> "DataFrame":
        """分组描述统计。"""
        from ..dataframe import DataFrame

        # 预计算每个分组的非空值（按 self._groups.values() 顺序）
        group_vals = [
            [v for _, v in items if v is not None] for items in self._groups.values()
        ]

        def _compute_stat(vals, stat_name):
            """对单组数值计算指定统计量。"""
            if not vals:
                return None
            n = len(vals)
            m = sum(vals) / n
            if stat_name == "count":
                return n
            if stat_name == "mean":
                return m
            if stat_name == "std":
                if n > 1:
                    variance = sum((x - m) ** 2 for x in vals) / (n - 1)
                    return variance**0.5
                return None
            if stat_name == "min":
                return min(vals)
            if stat_name == "max":
                return max(vals)
            if stat_name == "50%":
                sv = sorted(vals)
                return sv[n // 2] if n % 2 == 1 else (sv[n // 2 - 1] + sv[n // 2]) / 2
            if stat_name in ("25%", "75%"):
                sv = sorted(vals)
                pos = (0.25 if stat_name == "25%" else 0.75) * (n - 1)
                lo = int(pos)
                hi = min(lo + 1, n - 1)
                return sv[lo] + (sv[hi] - sv[lo]) * (pos - lo)
            return None

        stats = ["count", "mean", "std", "min", "25%", "50%", "75%", "max"]
        # 使用字典推导式 + 嵌套列表推导式替代嵌套 for 循环
        data: dict = {
            stat: [_compute_stat(vals, stat) for vals in group_vals] for stat in stats
        }
        # 主流库 3.1.1: 宽格式（index=组键, columns=统计量）
        keys = list(self._groups.keys())
        out = DataFrame(
            data,
            index=[
                k[0] if isinstance(k, tuple) and len(k) == 1 else k for k in keys
            ],
        )
        return out

    def cumsum(self) -> Series:
        """分组累加和。"""
        result = [None] * len(self._s)
        for items in self._groups.values():
            cum = 0
            for i, v in items:
                if v is not None:
                    cum += v
                result[i] = cum
        return Series(result, name=self._s.name, index=self._s._index)

    def cumprod(self) -> Series:
        """分组累乘积。"""
        result = [None] * len(self._s)
        for items in self._groups.values():
            cum = 1
            for i, v in items:
                if v is not None:
                    cum *= v
                result[i] = cum
        return Series(result, name=self._s.name, index=self._s._index)

    def cummax(self) -> Series:
        """分组累最大值。"""
        result = [None] * len(self._s)
        for items in self._groups.values():
            cur_max = None
            for i, v in items:
                if v is not None:
                    cur_max = v if cur_max is None else max(cur_max, v)
                result[i] = cur_max
        return Series(result, name=self._s.name, index=self._s._index)

    def cummin(self) -> Series:
        """分组累最小值。"""
        result = [None] * len(self._s)
        for items in self._groups.values():
            cur_min = None
            for i, v in items:
                if v is not None:
                    cur_min = v if cur_min is None else min(cur_min, v)
                result[i] = cur_min
        return Series(result, name=self._s.name, index=self._s._index)

    def diff(self, periods: int = 1) -> Series:
        """分组差分。

        :param periods: 差分周期
        """
        result = [None] * len(self._s)
        for items in self._groups.values():
            for j, (i, v) in enumerate(items):
                if j >= periods and v is not None and items[j - periods][1] is not None:
                    result[i] = v - items[j - periods][1]
        return Series(result, name=self._s.name, index=self._s._index)

    def shift(self, periods: int = 1, fill_value=None) -> Series:
        """分组位移。

        :param periods: 位移周期
        :param fill_value: 填充值
        """
        result = [None] * len(self._s)
        for items in self._groups.values():
            m = len(items)
            for j, (i, v) in enumerate(items):
                src = j - periods
                if 0 <= src < m:
                    result[i] = items[src][1]
                elif fill_value is not None:
                    result[i] = fill_value
        return Series(result, name=self._s.name, index=self._s._index)

    def _fillna_impl(self, value=None, method=None, limit=None) -> Series:
        """分组填充缺失值（主流库 3.1.1: 公开 fillna 已移除，此为 ffill/bfill 内部实现）。

        :param value: 填充值
        :param method: 填充方法 ('ffill'/'bfill')
        :param limit: 最大填充数
        """
        result = [None] * len(self._s)
        for items in self._groups.values():
            if method == "ffill":
                last_valid = None
                fill_count = 0
                for i, v in items:
                    if v is not None:
                        result[i] = v
                        last_valid = v
                        fill_count = 0
                    elif last_valid is not None and (
                        limit is None or fill_count < limit
                    ):
                        result[i] = last_valid
                        fill_count += 1
            elif method == "bfill":
                next_valid = None
                fill_count = 0
                for i, v in reversed(items):
                    if v is not None:
                        result[i] = v
                        next_valid = v
                        fill_count = 0
                    elif next_valid is not None and (
                        limit is None or fill_count < limit
                    ):
                        result[i] = next_valid
                        fill_count += 1
            else:
                for i, v in items:
                    result[i] = value if v is None else v
        return Series(result, name=self._s.name, index=self._s._index)

    def ffill(self, limit=None) -> Series:
        """分组前向填充。"""
        return self._fillna_impl(method="ffill", limit=limit)

    def bfill(self, limit=None) -> Series:
        """分组后向填充。"""
        return self._fillna_impl(method="bfill", limit=limit)

    # 主流库 3.1.1: gb.pad/gb.backfill 已移除（AttributeError），不实现

    @property
    def as_index(self) -> bool:
        """分组键是否放入索引 (主流库对齐)。"""
        return self._as_index

    @as_index.setter
    def as_index(self, value: bool):
        self._as_index = value

    @property
    def observed(self) -> bool:
        """Categorical 分组是否仅用已观测值 (主流库对齐)。"""
        return self._observed

    @observed.setter
    def observed(self, value: bool):
        self._observed = value

    def pct_change(self, periods: int = 1, fill_method=None) -> Series:
        """分组百分比变化 (主流库对齐)。

        :param periods: 比较周期
        :param fill_method: 未实现 (签名兼容)
        """
        if fill_method is not None:
            raise NotImplementedError("fill_method not supported")
        result = [None] * len(self._s)
        for items in self._groups.values():
            for j, (i, v) in enumerate(items):
                if j >= periods and v is not None:
                    prev = items[j - periods][1]
                    if prev not in (None, 0):
                        result[i] = (v - prev) / prev
        return Series(result, name=self._s.name, index=self._s._index)

    def interpolate(self, method: str = "linear", limit=None, **kwargs) -> Series:
        """分组内插值 (主流库对齐，仅支持 linear)。

        :param method: 插值方法 (仅 'linear')
        :param limit: 未实现 (签名兼容)
        """
        if method != "linear":
            raise NotImplementedError(f"only method='linear' supported, got {method!r}")
        if limit is not None:
            raise NotImplementedError("limit not supported")
        values = list(self._s.values)
        result = list(values)
        for items in self._groups.values():
            nums = [
                (j, v)
                for j, (_, v) in enumerate(items)
                if v is not None and isinstance(v, (int, float))
            ]
            for m in range(len(nums) - 1):
                (j0, v0), (j1, v1) = nums[m], nums[m + 1]
                gap = j1 - j0
                if gap <= 1:
                    continue
                for j in range(j0 + 1, j1):
                    i = items[j][0]
                    if result[i] is None:
                        frac = (j - j0) / gap
                        result[i] = v0 + (v1 - v0) * frac
        return Series(result, name=self._s.name, index=self._s._index)

    def value_counts(
        self, normalize: bool = False, sort: bool = True, ascending: bool = False
    ) -> Series:
        """分组值计数：结果索引为 (分组键, 值) MultiIndex (主流库对齐)。

        :param normalize: True 时输出相对频率
        :param sort: 是否按计数排序
        :param ascending: 升序
        """
        from ..indexes import MultiIndex

        tuples = []
        counts = []
        keys = self._sorted_keys(self._groups.keys())
        for key in keys:
            vc = {}
            for _, v in self._groups[key]:
                vc[v] = vc.get(v, 0) + 1
            entries = list(vc.items())
            if sort:
                entries.sort(key=lambda kv: kv[1], reverse=not ascending)
            for v, c in entries:
                tuples.append((key, v))
                counts.append(c)
        if normalize:
            total = sum(counts)
            counts = [c / total if total else None for c in counts]
        group_name = self._by if isinstance(self._by, str) else None
        mi = MultiIndex.from_tuples(tuples, names=[group_name, self._s.name])
        return Series(counts, index=mi)

    def rolling(self, window, min_periods=None, center: bool = False, **kwargs):
        """分组滚动窗口 (主流库对齐)。"""

        def factory(s):
            return s.rolling(window, min_periods=min_periods, center=center, **kwargs)

        return _SeriesGroupbyWindow(self, factory)

    def expanding(self, min_periods: int = 1):
        """分组扩展窗口 (主流库对齐)。"""

        def factory(s):
            return s.expanding(min_periods=min_periods)

        return _SeriesGroupbyWindow(self, factory)

    def ewm(
        self,
        com=None,
        span=None,
        halflife=None,
        alpha=None,
        adjust: bool = True,
        **kwargs,
    ):
        """分组指数加权窗口 (主流库对齐)。"""

        def factory(s):
            return s.ewm(
                alpha=alpha, span=span, halflife=halflife, com=com, adjust=adjust
            )

        return _SeriesGroupbyWindow(self, factory)

    def head(self, n: int = 5) -> Series:
        """返回每个分组的前 n 个值。

        :param n: 值数量
        """
        keep_indices = []
        for items in self._groups.values():
            keep_indices.extend(i for i, _ in items[:n])
        return self._s.iloc[keep_indices]

    def tail(self, n: int = 5) -> Series:
        """返回每个分组的后 n 个值。

        :param n: 值数量
        """
        keep_indices = []
        for items in self._groups.values():
            if n <= len(items):
                keep_indices.extend(i for i, _ in items[-n:])
            else:
                keep_indices.extend(i for i, _ in items)
        return self._s.iloc[keep_indices]

    def get_group(self, name) -> Series:
        """获取指定分组的数据。

        :param name: 分组键
        """
        # 主流库 3.1.1: 不存在的分组抛 KeyError
        if name not in self._groups:
            raise KeyError(name)
        items = self._groups[name]
        # 主流库 3.1.1: 保留原索引
        idx = self._s._index
        index = [idx[i] for i, _ in items] if idx is not None else [i for i, _ in items]
        return Series([v for _, v in items], name=self._s.name, index=index)

    def pipe(self, func, *args, **kwargs):
        """将分组对象传递给函数（对齐 主流库）。"""
        return func(self, *args, **kwargs)

    def nlargest(self, n: int = 5, keep: str = "first") -> Series:
        """每组最大的 n 个值（降序），结果索引为 (组键, 原始索引)。"""
        return self._top_bottom(n, keep, True, "nlargest")

    def nsmallest(self, n: int = 5, keep: str = "first") -> Series:
        """每组最小的 n 个值（升序），结果索引为 (组键, 原始索引)。"""
        return self._top_bottom(n, keep, False, "nsmallest")

    def _top_bottom(self, n, keep, descending: bool, op: str) -> Series:
        if keep not in ("first", "last", "all"):
            raise ValueError('keep must be either "first", "last" or "all"')
        from ..indexes import MultiIndex

        mi_tuples: list = []
        out_vals: list = []
        for key in self._sorted_keys(list(self._groups.keys())):
            items = [(pos, v) for pos, v in self._groups[key] if v is not None]
            if any(not isinstance(v, (int, float)) for _, v in items):
                raise TypeError(
                    f"Cannot use method '{op}' with dtype {self._s.dtype}"
                )
            if not items:
                continue
            if descending:
                order = sorted(
                    range(len(items)), key=lambda k: (-items[k][1], items[k][0])
                )
            else:
                order = sorted(
                    range(len(items)), key=lambda k: (items[k][1], items[k][0])
                )
            if n >= len(order):
                sel = order
            else:
                bv = items[order[n - 1]][1]
                if descending:
                    above = [k for k in order if items[k][1] > bv]
                else:
                    above = [k for k in order if items[k][1] < bv]
                block = [k for k in order if items[k][1] == bv]
                need = n - len(above)
                if keep == "first":
                    sel = above + block[:need]
                elif keep == "last":
                    sel = above + block[-need:]
                else:  # "all"
                    sel = above + block
            for k in sel:
                pos, v = items[k]
                mi_tuples.append((key, self._s._index[pos]))
                out_vals.append(v)
        return Series(
            out_vals, name=self._s.name, index=MultiIndex.from_tuples(mi_tuples)
        )

    def unique(self) -> Series:
        """每组唯一值（首次出现顺序，含 NaN），结果索引为组键（对齐 主流库）。"""
        keys: list = []
        out: list = []
        for key in self._sorted_keys(list(self._groups.keys())):
            seen: list = []
            for _, v in self._groups[key]:
                if v is None:
                    if None not in seen:
                        seen.append(None)
                elif not any(x is not None and x == v for x in seen):
                    seen.append(v)
            keys.append(key)
            out.append(seen)
        return Series(out, name=self._s.name, index=keys, dtype="object")

    def sample(
        self,
        n=None,
        frac=None,
        replace: bool = False,
        random_state=None,
        axis: int = 0,
    ) -> Series:
        """每组随机抽样（对齐 主流库 语义；随机流内部实现与 主流库 不同）。"""
        import random as _random

        if n is None and frac is None:
            n = 1
        if n is not None and frac is not None:
            raise ValueError("Please enter a value for `frac` OR `n`, not both")
        if n is not None and n < 0:
            raise ValueError(
                "A negative number of rows requested. Please provide `n` >= 0."
            )
        if frac is not None and frac < 0:
            raise ValueError(
                "A negative number of rows requested. Please provide `frac` >= 0."
            )
        if frac is not None and frac > 1 and not replace:
            raise ValueError(
                "Replace has to be set to `True` when upsampling the population "
                "`frac` > 1."
            )
        rng = _random.Random(random_state)
        out_idx: list = []
        out_vals: list = []
        for _key in self._sorted_keys(list(self._groups.keys())):
            items = self._groups[_key]
            size = len(items)
            k = n if n is not None else int(round(frac * size))
            if k > size and not replace:
                raise ValueError(
                    "Cannot take a larger sample than population when 'replace=False'"
                )
            if replace:
                picks = rng.choices(range(size), k=k)
            else:
                picks = sorted(rng.sample(range(size), k))
            for p in picks:
                pos, v = items[p]
                out_idx.append(self._s._index[pos])
                out_vals.append(v)
        return Series(out_vals, name=self._s.name, index=out_idx)

    @property
    def groups(self) -> dict:
        """返回 {分组键: [位置索引]} 字典 (主流库 3.1.1: 单键 groupby 键为标量)。"""

        def _k(k):
            return k[0] if isinstance(k, tuple) and len(k) == 1 else k

        return {_k(k): v for k, v in self._groups.items()}

    @property
    def indices(self) -> dict:
        """返回 {分组键: [位置索引]} 字典 (主流库 3.1.1: 单键 groupby 键为标量)。"""

        def _k(k):
            return k[0] if isinstance(k, tuple) and len(k) == 1 else k

        return {_k(k): [i for i, _ in v] for k, v in self._groups.items()}

    @property
    def ngroups(self) -> int:
        """组数 (主流库 3.x)。"""
        return len(self._groups)

    @property
    def ndim(self) -> int:
        """主流库 3.x: SeriesGroupBy 恒为 1。"""
        return 1

    @property
    def dtype(self) -> Series:
        """每组 dtype (主流库 3.x 返回按组 Series)。"""
        d = self._s.dtype
        return Series({k: d for k in self._sorted_keys(list(self._groups))})

    @staticmethod
    def _monotonic(vals, increasing: bool) -> bool:
        nums = []
        for v in vals:
            if v is None:
                return False
            nums.append(v)
        if increasing:
            return all(a <= b for a, b in zip(nums, nums[1:]))
        return all(a >= b for a, b in zip(nums, nums[1:]))

    @property
    def is_monotonic_increasing(self) -> Series:
        """每组单调递增 (主流库 3.x 返回按组 bool Series)。"""
        return Series(
            {
                k: self._monotonic([v for _, v in self._groups[k]], True)
                for k in self._sorted_keys(list(self._groups))
            }
        )

    @property
    def is_monotonic_decreasing(self) -> Series:
        """每组单调递减 (主流库 3.x 返回按组 bool Series)。"""
        return Series(
            {
                k: self._monotonic([v for _, v in self._groups[k]], False)
                for k in self._sorted_keys(list(self._groups))
            }
        )

    def rank(self, method: str = "average", ascending: bool = True, pct: bool = False) -> Series:
        """分组内排名。

        :param method: 'average'/'min'/'max'/'first'/'dense'
        :param ascending: 是否升序
        :param pct: 是否返回百分比 (rank / 组内非 None 数)
        """
        result = [None] * len(self._s)
        for items in self._groups.values():
            vals = [(v, i) for i, v in items if v is not None]
            if not vals:
                continue
            vals.sort(key=lambda x: x[0], reverse=not ascending)
            if method == "first":
                for j, (v, i) in enumerate(vals):
                    result[i] = j + 1
            elif method == "dense":
                rank = 0
                prev = None
                for v, i in vals:
                    if prev is None or v != prev:
                        rank += 1
                    result[i] = rank
                    prev = v
            else:
                grouped = {}
                for v, i in vals:
                    grouped.setdefault(v, []).append(i)
                if method == "min":
                    for rank, (v, idxs) in enumerate(grouped.items(), 1):
                        for i in idxs:
                            result[i] = rank
                elif method == "max":
                    rank = 0
                    for v, idxs in grouped.items():
                        rank += len(idxs)
                        for i in idxs:
                            result[i] = rank
                else:
                    pos = 1
                    for v, idxs in grouped.items():
                        avg = pos + (len(idxs) - 1) / 2.0
                        for i in idxs:
                            result[i] = avg
                        pos += len(idxs)
            # 主流库 3.1.1: pct=True → rank / 组内非 None 数
            if pct:
                cnt = len(vals)
                if cnt:
                    for v, i in vals:
                        result[i] = result[i] / cnt
        return Series(result, name=self._s.name, index=self._s._index)

    def corr(self, other: Series) -> Series:
        """计算每个分组内与另一个 Series 的相关系数。

        :param other: 另一个 Series
        """
        result = {}
        for key, items in self._groups.items():
            pairs = [
                (v, other.values[i])
                for i, v in items
                if v is not None
                and i < len(other.values)
                and other.values[i] is not None
            ]
            if len(pairs) < 2:
                result[key] = None
                continue
            ma = sum(a for a, b in pairs) / len(pairs)
            mb = sum(b for a, b in pairs) / len(pairs)
            num = sum((a - ma) * (b - mb) for a, b in pairs)
            da = (sum((a - ma) ** 2 for a, b in pairs)) ** 0.5
            db = (sum((b - mb) ** 2 for a, b in pairs)) ** 0.5
            result[key] = num / (da * db) if da > 0 and db > 0 else None
        keys = list(result.keys())
        if self._sort:
            try:
                keys.sort()
            except TypeError:
                pass
        return Series([result[k] for k in keys], index=keys, name=self._s.name)

    def cov(self, other: Series) -> Series:
        """计算每个分组内与另一个 Series 的协方差。

        :param other: 另一个 Series
        """
        result = {}
        for key, items in self._groups.items():
            pairs = [
                (v, other.values[i])
                for i, v in items
                if v is not None
                and i < len(other.values)
                and other.values[i] is not None
            ]
            if len(pairs) < 2:
                result[key] = None
                continue
            ma = sum(a for a, b in pairs) / len(pairs)
            mb = sum(b for a, b in pairs) / len(pairs)
            result[key] = sum((a - ma) * (b - mb) for a, b in pairs) / (len(pairs) - 1)
        keys = list(result.keys())
        if self._sort:
            try:
                keys.sort()
            except TypeError:
                pass
        return Series([result[k] for k in keys], index=keys, name=self._s.name)

    def filter(self, func, *args, **kwargs) -> Series:
        """过滤分组，保留满足条件的组。

        :param func: 接收 Series 返回 bool 的函数
        """
        keep_indices = []
        for key, items in self._groups.items():
            group_series = Series([v for _, v in items], name=self._s.name)
            if func(group_series, *args, **kwargs):
                keep_indices.extend(i for i, _ in items)
        return self._s.iloc[keep_indices]

    def _agg_single(self, func, axis: int = 0, *args, **kwargs) -> Series:
        """单函数聚合（原始 agg 逻辑）。"""
        import math

        # 8.90 快路径①：by=Series + 五类聚合 → Rust typed 单列内核
        # （免键/值字符串化；None/NaN 键内核原生处理：dropna → 不入组 /
        # 否则合成一组且排序置末；值列仅 int64/float64，其他 dtype → Err 回退）
        if (
            isinstance(func, str)
            and func in ("sum", "mean", "count", "min", "max")
            and not args
            and not kwargs
            and self._sort
            and isinstance(self._by, Series)
        ):
            try:
                rust_keys, rust_vals = self._s._inner.groupby_agg_series_typed(
                    self._by._inner, func, self._dropna, True
                )
                # typed 内核输出已是正确类型（int 列 sum/min/max/count → int，
                # mean → float），免旧字符串内核的 f64→int 还原扫描
                return Series(
                    list(rust_vals), index=list(rust_keys), name=self._s.name
                )
            except Exception:
                pass

        # 8.91: std/var → Rust typed Welford 内核（快路径① 同款门控；
        # ddof/skipna 语义对齐主流库 3.1.1；非 int ddof / 负 ddof /
        # 额外 kwargs → Python 回退）
        if (
            isinstance(func, str)
            and func in ("std", "var")
            and not args
            and self._sort
            and isinstance(self._by, Series)
        ):
            ddof = kwargs.get("ddof", 1)
            skipna = kwargs.get("skipna", True)
            if (
                set(kwargs) <= {"ddof", "skipna"}
                and isinstance(ddof, int)
                and not isinstance(ddof, bool)
                and ddof >= 0
                and isinstance(skipna, bool)
            ):
                try:
                    rust_keys, rust_vals = (
                        self._s._inner.groupby_agg_series_std_var(
                            self._by._inner,
                            func,
                            ddof,
                            skipna,
                            self._dropna,
                            True,
                        )
                    )
                    return Series(
                        list(rust_vals), index=list(rust_keys), name=self._s.name
                    )
                except Exception:
                    pass

        # 快路径②：其他 by 模式（callable/level/list/标量）→ 旧字符串内核
        # （仅支持内置聚合名，不支持 callable）。键构造走 _all_keys O(n)
        # （原逐行 _by_key 在 by=Series 模式下每行物化整列 = O(n²)）
        if isinstance(func, str) and func not in ("quantile", "all", "any") and not args and not kwargs and self._sort:
            try:
                values = self._s.values
                keys_list = self._all_keys()
                if all(k is not None for k in keys_list):
                    rust_keys, rust_vals = self._s._inner.groupby_agg_series(
                        list(keys_list), func
                    )
                    # Rust 返回 f64：输入全 int 且聚合保持 int 时还原 int（对齐 主流库 dtype）
                    all_int = all(
                        isinstance(v, int) and not isinstance(v, bool)
                        for v in values
                        if v is not None
                    )
                    keep_int = func in (
                        "sum", "min", "max", "first", "last", "count", "prod", "size",
                    )
                    rust_keys_list = list(rust_keys)
                    rust_vals_list = []
                    for v in rust_vals:
                        if v is None:
                            rust_vals_list.append(None)
                        elif (
                            all_int
                            and keep_int
                            and isinstance(v, float)
                            and v == int(v)
                        ):
                            rust_vals_list.append(int(v))
                        else:
                            rust_vals_list.append(v)
                    return Series(
                        rust_vals_list, index=rust_keys_list, name=self._s.name
                    )
            except Exception:
                pass

        result = {}
        # 主流库 3.1.1: ddof/skipna 在组循环前统一读取（循环内 pop 会导致第二组起丢失）
        ddof_kw = kwargs.pop("ddof", 1)
        # 主流库 3.1.1: quantile 默认 q=0.5（组循环前统一读取）
        q_kw = kwargs.pop("q", 0.5)
        # 主流库 3.1.1: skipna=False → 含缺失的组 → 缺失（所有内置 str 聚合）
        skipna_kw = kwargs.pop("skipna", True)
        # 主流库 3.1.1: count 无 skipna 参数面（调用级 TypeError）
        if not skipna_kw and isinstance(func, str) and func == "count":
            raise TypeError(
                "GroupBy.count() got an unexpected keyword argument 'skipna'"
            )
        for key, items in self._groups.items():
            # 主流库 3.1.1: size = 组行数（含缺失），不受 skipna/vals 影响
            if isinstance(func, str) and func == "size":
                result[key] = len(items)
                continue
            # 主流库 3.1.1: nunique = 组内唯一非缺失值数（全缺失组返回 0），不受 skipna 影响
            if isinstance(func, str) and func == "nunique":
                result[key] = len(set(v for _, v in items if v is not None))
                continue
            # 主流库 3.1.1: idxmin/idxmax = 组内最小/最大非缺失值的索引标签（并列取首个、全缺失组返回 None），不受 skipna 影响
            if isinstance(func, str) and func in ("idxmin", "idxmax"):
                cand = [(pos, v) for pos, v in items if v is not None]
                if not cand:
                    result[key] = None
                else:
                    target = min(cand, key=lambda pv: pv[1]) if func == "idxmin" else max(cand, key=lambda pv: pv[1])
                    result[key] = target[0]
                continue
            # 主流库 3.1.1: quantile = 组内 q 分位数（默认 q=0.5、线性插值、非缺失值、无 skipna 参数）
            if isinstance(func, str) and func == "quantile":
                sv = sorted(v for _, v in items if v is not None)
                if not sv:
                    result[key] = None
                else:
                    n = len(sv)
                    if n == 1:
                        result[key] = sv[0]
                    else:
                        q = q_kw
                        pos = q * (n - 1)
                        lo = int(math.floor(pos))
                        hi = min(lo + 1, n - 1)
                        frac = pos - lo
                        result[key] = sv[lo] + (sv[hi] - sv[lo]) * frac
                continue
            # 主流库 3.1.1: all/any = 组内非缺失值是否全/任一非零（bool 广播、全缺失组 all→True any→False）
            if isinstance(func, str) and func in ("all", "any"):
                bvals = [v for _, v in items if v is not None]
                if func == "all":
                    result[key] = all(v != 0 for v in bvals)
                else:
                    result[key] = any(v != 0 for v in bvals)
                continue
            # 主流库 3.1.1: first/last(skipna=False) = 首/末原始值（含缺失）
            if not skipna_kw and isinstance(func, str):
                if func == "first":
                    result[key] = items[0][1] if items else None
                    continue
                if func == "last":
                    result[key] = items[-1][1] if items else None
                    continue
                if any(v is None for _, v in items):
                    result[key] = None
                    continue
            vals = [v for _, v in items if v is not None]
            if vals:
                if callable(func):
                    # 主流库 3.1.1: callable 接收分组 Series（保留组内 None 与原行索引）
                    from ..series import Series as _Ser

                    sub = _Ser(
                        [v for _, v in items],
                        name=self._s.name,
                        index=[i for i, _ in items],
                    )
                    result[key] = func(sub, *args, **kwargs)
                elif func == "sum":
                    result[key] = sum(vals)
                elif func == "mean":
                    result[key] = sum(vals) / len(vals)
                elif func == "min":
                    result[key] = min(vals)
                elif func == "max":
                    result[key] = max(vals)
                elif func == "count":
                    result[key] = len(vals)
                elif func == "std":
                    ddof = ddof_kw
                    n = len(vals)
                    if n > ddof:
                        m = sum(vals) / n
                        variance = sum((x - m) ** 2 for x in vals) / (n - ddof)
                        result[key] = variance**0.5
                    else:
                        result[key] = None
                elif func == "var":
                    ddof = ddof_kw
                    n = len(vals)
                    if n > ddof:
                        m = sum(vals) / n
                        variance = sum((x - m) ** 2 for x in vals) / (n - ddof)
                        result[key] = variance
                    else:
                        result[key] = None
                elif func == "sem":
                    ddof = ddof_kw
                    n = len(vals)
                    if n > ddof:
                        m = sum(vals) / n
                        variance = sum((x - m) ** 2 for x in vals) / (n - ddof)
                        result[key] = (variance / n) ** 0.5
                    else:
                        result[key] = None
                elif func == "median":
                    sv = sorted(vals)
                    n = len(sv)
                    result[key] = (
                        sv[n // 2] if n % 2 == 1 else (sv[n // 2 - 1] + sv[n // 2]) / 2
                    )
                elif func == "prod":
                    result[key] = math.prod(vals)
                elif func == "first":
                    result[key] = vals[0]
                elif func == "last":
                    result[key] = vals[-1]
                else:
                    result[key] = None
            else:
                result[key] = None

        keys = list(result.keys())
        if self._sort:
            try:
                keys.sort()
            except TypeError:
                pass
        values_list = [result[k] for k in keys]
        return Series(values_list, index=keys, name=self._s.name)

    def apply(self, func, *args, **kwargs) -> Series:
        """应用函数到每个分组。"""
        result = {}
        for key, items in self._groups.items():
            group_series = Series([v for _, v in items], name=self._s.name)
            result[key] = func(group_series, *args, **kwargs)
        keys = list(result.keys())
        if self._sort:
            try:
                keys.sort()
            except TypeError:
                pass
        values_list = [result[k] for k in keys]
        return Series(values_list, index=keys, name=self._s.name)

    def all(self) -> Series:
        """分组逻辑与: 组内所有值均为真时 True (空组为 True)。"""
        return self._agg_bool("all")

    def any(self) -> Series:
        """分组逻辑或: 组内任一值为真时 True (空组为 False)。"""
        return self._agg_bool("any")

    def _agg_bool(self, how: str) -> Series:
        """分组 all/any: 对组内非缺失值做 bool 聚合。"""
        result = {}
        for key, items in self._groups.items():
            vals = [
                v
                for _, v in items
                if v is not None and not (isinstance(v, float) and v != v)
            ]
            if not vals:
                result[key] = how == "all"
            elif how == "all":
                result[key] = all(bool(v) for v in vals)
            else:
                result[key] = any(bool(v) for v in vals)
        keys = list(result.keys())
        if self._sort:
            try:
                keys.sort()
            except TypeError:
                pass
        values_list = [result[k] for k in keys]
        return Series(values_list, index=keys, name=self._s.name)

    def ohlc(self) -> "DataFrame":
        """每组 OHLC: 返回 open/high/low/close 四列 DataFrame (index=组键)。

        主流库 3.1.1: 仅数值列；非数值 (datetime/str) 抛 DataError。
        """
        from ..dataframe import DataFrame
        from ..errors import DataError

        sdt = str(self._s.dtype)
        if sdt not in ("int64", "float64", "bool"):
            raise DataError("No numeric types to aggregate")
        group_keys = list(self._groups.keys())
        open_v, high_v, low_v, close_v = [], [], [], []
        for key in group_keys:
            vals = [v for _, v in self._groups[key] if v is not None]
            if not vals:
                open_v.append(None)
                high_v.append(None)
                low_v.append(None)
                close_v.append(None)
            else:
                open_v.append(vals[0])
                high_v.append(max(vals))
                low_v.append(min(vals))
                close_v.append(vals[-1])
        return DataFrame(
            {"open": open_v, "high": high_v, "low": low_v, "close": close_v},
            index=group_keys,
        )

    def sum(self) -> Series:
        """分组求和。"""
        return self._agg_single("sum")

    def mean(self) -> Series:
        """分组求均值。"""
        return self._agg_single("mean")

    def min(self) -> Series:
        """分组求最小值。"""
        return self._agg_single("min")

    def max(self) -> Series:
        """分组求最大值。"""
        return self._agg_single("max")

    def count(self) -> Series:
        """分组计数。"""
        return self._agg_single("count")

    def transform(self, func, *args, **kwargs) -> Series:
        """对每个分组应用函数并返回原始长度的 Series (主流库 3.1.1 签名，无 axis)。

        :param func: 可调用函数，或聚合函数名字符串 ('sum'/'mean' 等)
        :param args: 传递给 func 的额外位置参数 (如 transform('diff', 2))
        :param kwargs: 传递给 func 的额外关键字参数
        """
        if isinstance(func, (list, tuple)):
            # 主流库 3.1.1: SeriesGroupBy.transform 尚不支持 list
            raise NotImplementedError(
                "Passing a list to SeriesGroupBy.transform is not yet supported "
                "and is intended to be implemented in a future release."
            )
        # 字符串形式：映射到 _agg_single 的内置聚合名，取聚合结果做广播
        if isinstance(func, str):
            # 主流库 3.1.1: str name 不在 transform 白名单 → ValueError（mad 不在白名单）
            if func not in _TRANSFORM_KERNEL_ALLOWLIST:
                raise ValueError(
                    f"'{func}' is not a valid function name for transform(name)"
                )
            if func == "cumcount":
                # 主流库 3.1.1: transform('cumcount') 返回 Series（组内 0 起始计数、含缺失行）
                result = [None] * len(self._s)
                for key, items in self._groups.items():
                    for j, (pos, v) in enumerate(items):
                        result[pos] = j
                return Series(result, name=self._s.name, index=self._s._index)
            if func in ("cumsum", "cumprod", "cummin", "cummax", "diff", "shift", "pct_change"):
                # 8.87: Rust 单趟分组状态内核（8.86 DGB 同内核；语义镜像逐组
                # S 内核）。门控：无 args/kwargs（periods=1）+ 目标 Series
                # int64/float64 + by Series（或 scalar by 单组）；不满足回退
                # 下方逐组路径；env VF_DISABLE_GROUP_TRANSFORM_KERNEL 供电池
                # A/B 差分
                if (
                    not args
                    and not kwargs
                    and self._s._dtype_str in ("int64", "float64")
                    and not os.environ.get("VF_DISABLE_GROUP_TRANSFORM_KERNEL")
                ):
                    r = None
                    if (
                        isinstance(self._by, Series)
                        and len(self._by) == len(self._s)
                    ):
                        try:
                            r = self._s._inner.group_transform(
                                self._by._inner, func, self._dropna
                            )
                        except ValueError:
                            r = None
                    elif (
                        self._by is not None
                        and not callable(self._by)
                        and not isinstance(self._by, (list, tuple, Series))
                    ):
                        # scalar by = 单组 → 与整列操作等价
                        if func == "cumsum":
                            r = self._s.cumsum()._inner
                        elif func == "cumprod":
                            r = self._s.cumprod()._inner
                        elif func == "cummin":
                            r = self._s.cummin()._inner
                        elif func == "cummax":
                            r = self._s.cummax()._inner
                        elif func == "diff":
                            r = self._s.diff()._inner
                        elif func == "shift":
                            r = self._s.shift()._inner
                        else:  # pct_change
                            r = self._s.pct_change()._inner
                    if r is not None:
                        dtype_str = (
                            "float64" if func == "pct_change" else self._s._dtype_str
                        )
                        return Series._from_inner(
                            r, self._s._index, dtype_str=dtype_str
                        )
                # 主流库 3.1.1: transformation_kernel（per-row 变换、结果长度=组长度、非 reduce+广播）
                result = [None] * len(self._s)
                for key, items in self._groups.items():
                    sub_vals = [v for _, v in items]
                    sub_idx = [pos for pos, _ in items]
                    sub_s = Series(sub_vals, index=sub_idx, name=self._s.name)
                    if func == "cumsum":
                        rvals = sub_s.cumsum().values
                    elif func == "cumprod":
                        rvals = sub_s.cumprod().values
                    elif func == "cummin":
                        rvals = sub_s.cummin().values
                    elif func == "cummax":
                        rvals = sub_s.cummax().values
                    elif func == "diff":
                        rvals = sub_s.diff(*args, **kwargs).values
                    elif func == "shift":
                        rvals = sub_s.shift(*args, **kwargs).values
                    else:  # pct_change
                        rvals = sub_s.pct_change(*args, **kwargs).values
                    for j, pos in enumerate(sub_idx):
                        result[pos] = rvals[j] if j < len(rvals) else None
                return Series(result, name=self._s.name, index=self._s._index)
            agg_result = self._agg_single(func, *args, **kwargs)
            agg_map = dict(zip(agg_result._index or [], agg_result.values))
            result = [None] * len(self._s)
            for key, items in self._groups.items():
                val = agg_map.get(key, None)
                for i, _ in items:
                    result[i] = val
            return Series(result, name=self._s.name, index=self._s._index)

        result = [None] * len(self._s)
        for key, items in self._groups.items():
            group_series = Series([v for _, v in items], name=self._s.name)
            transformed = func(group_series, *args, **kwargs)
            if isinstance(transformed, Series):
                for (i, _), tv in zip(items, transformed.values):
                    result[i] = tv
            elif isinstance(transformed, (list, tuple)):
                # 主流库 3.1.1: list/tuple 返回（长度 == 组大小）→ 逐元素放置；
                # 长度 ≠ 组大小 → ValueError
                if len(transformed) != len(items):
                    raise ValueError(
                        f"Length of values ({len(transformed)}) does not "
                        f"match length of index ({len(items)})"
                    )
                for (i, _), tv in zip(items, transformed):
                    result[i] = tv
            else:
                for i, _ in items:
                    result[i] = transformed
        return Series(result, name=self._s.name, index=self._s._index)

    def quantile(self, q=0.5) -> Series:
        """分组分位数。

        :param q: 分位数值 (0.0-1.0) 或列表
        """
        from ..dataframe import DataFrame

        if isinstance(q, (list, tuple)):
            # 多分位数 -> 返回 Series（主流库 3.1.1: MultiIndex 索引 (组键, 分位值)，
            # 组键外层、分位值内层，组键排序序）
            keys = self._sorted_keys(self._groups.keys())
            idx = [(k, qv) for k in keys for qv in q]
            vals = [self._quantile_for_group(self._groups[k], qv) for k in keys for qv in q]
            return Series(vals, name=self._s.name, index=idx)
        return self._build_grouped_series(
            lambda _, items: self._quantile_for_group(items, q)
        )

    @staticmethod
    def _quantile_for_group(items, q):
        """单组分位数计算。"""
        vals = sorted(v for _, v in items if v is not None)
        if not vals:
            return None
        n = len(vals)
        if n == 1:
            return vals[0]
        pos = q * (n - 1)
        lo = int(pos)
        hi = min(lo + 1, n - 1)
        frac = pos - lo
        return vals[lo] + (vals[hi] - vals[lo]) * frac

    def skew(self) -> Series:
        """分组偏度。"""

        def _skew(key, items):
            vals = [v for _, v in items if v is not None]
            n = len(vals)
            if n < 3:
                return None
            m = sum(vals) / n
            s = (sum((x - m) ** 2 for x in vals) / (n - 1)) ** 0.5
            if s == 0:
                return None
            return sum((x - m) ** 3 for x in vals) / ((n - 1) * s**3)

        return self._build_grouped_series(_skew)

    def kurt(self) -> Series:
        """分组峰度（excess kurtosis）。"""

        def _kurt(key, items):
            vals = [v for _, v in items if v is not None]
            n = len(vals)
            if n < 4:
                return None
            m = sum(vals) / n
            s2 = sum((x - m) ** 2 for x in vals) / (n - 1)
            if s2 == 0:
                return None
            s4 = sum((x - m) ** 4 for x in vals) / (n - 1)
            return s4 / (s2**2) - 3

        return self._build_grouped_series(_kurt)

    def mad(self) -> Series:
        """分组平均绝对偏差。"""

        def _mad(key, items):
            vals = [v for _, v in items if v is not None]
            if not vals:
                return None
            m = sum(vals) / len(vals)
            return sum(abs(x - m) for x in vals) / len(vals)

        return self._build_grouped_series(_mad)

    def ngroup(self, ascending: bool = True) -> Series:
        """返回每个元素所属的分组编号 (0-based)。"""
        n = len(self._s)
        result = [None] * n
        if ascending:
            id_map = {
                k: i for i, k in enumerate(self._sorted_keys(self._groups.keys()))
            }
        else:
            id_map = {
                k: i
                for i, k in enumerate(reversed(self._sorted_keys(self._groups.keys())))
            }
        for key, items in self._groups.items():
            gid = id_map[key]
            for i, _ in items:
                result[i] = gid
        return Series(result, name=self._s.name, index=self._s._index, dtype="int64")

    def cumcount(self, ascending: bool = True) -> Series:
        """返回每个分组内的累计计数 (0-based)。"""
        n = len(self._s)
        result = [None] * n
        for items in self._groups.values():
            if ascending:
                for j, (i, _) in enumerate(items):
                    result[i] = j
            else:
                m = len(items)
                for j, (i, _) in enumerate(items):
                    result[i] = m - j - 1
        return Series(result, name=self._s.name, index=self._s._index, dtype="int64")

    def agg(self, func, axis: int = 0, *args, **kwargs) -> Series:
        """聚合操作（扩展支持 list/dict 多函数）。

        :param func: 聚合函数/名，或函数名列表，或 {新列名: 函数} 字典
        :param axis: 轴 (未使用，保持兼容性)
        """
        from ..dataframe import DataFrame
        from ..errors import SpecificationError

        # 单函数/名单函数调用 -> 保持原始行为，返回 Series
        if (
            isinstance(func, (str,))
            or callable(func)
            and not isinstance(func, (list, tuple, dict))
        ):
            return self._agg_single(func, *args, **kwargs)
        if isinstance(func, dict):
            # 主流库 3.1.1: SeriesGroupBy 不支持 dict 聚合 (nested renamer)
            raise SpecificationError("nested renamer is not supported")
        if isinstance(func, (list, tuple)):
            # 主流库 3.1.1: list 中嵌套 dict → nested renamer 不支持
            if any(isinstance(f, dict) for f in func):
                raise SpecificationError("nested renamer is not supported")
            # list: [函数名1, 函数名2] -> 返回 MultiIndex 风格 DataFrame
            # 主流库 3.1.1: 列标签 = 函数名；lambda → <lambda_N>（出现次序）
            lambda_count = 0
            result: Dict[str, list] = {}
            keys = self._sorted_keys(self._groups.keys())
            for fname in func:
                if isinstance(fname, str):
                    col_name = fname
                elif callable(fname):
                    if getattr(fname, "__name__", "") == "<lambda>":
                        col_name = f"<lambda_{lambda_count}>"
                        lambda_count += 1
                    else:
                        col_name = getattr(fname, "__name__", str(fname))
                else:
                    col_name = str(fname)
                result[col_name] = self._agg_values(fname, keys, *args, **kwargs)
            df = DataFrame(result)
            df._index = list(keys)
            return df
        raise TypeError(f"agg: unsupported func type {type(func).__name__}")

    def _agg_values(self, f, keys, *args, **kwargs) -> list:
        """取聚合结果与 keys 对齐的原始值。

        避免经 ``Series.__getitem__`` 返回的标量包装（存入 DataFrame 时
        会被转成字符串）。
        """
        sr = self._agg_single(f, *args, **kwargs)
        vals = sr.values
        sr_index = list(sr._index or [])
        if sr_index == list(keys):
            return vals
        pos = {k: i for i, k in enumerate(sr_index)}
        return [vals[pos[k]] if k in pos else None for k in keys]

    aggregate = agg


class _SeriesGroupbyWindow:
    """SeriesGroupBy rolling/expanding/ewm 的窗口结果对象 (主流库对齐)。

    每个分组内独立做窗口计算，结果按原 Series 索引顺序重组。
    """

    def __init__(self, groupby, window_factory):
        self._gb = groupby
        self._window_factory = window_factory

    def _collect(self, op: str, *args) -> Series:
        from ..indexes import MultiIndex

        result = [None] * len(self._gb._s)
        for items in self._gb._groups.values():
            sub = Series([v for _, v in items], name=self._gb._s.name)
            w = self._window_factory(sub)
            res = list(getattr(w, op)(*args).values)
            for (i, _), r in zip(items, res):
                result[i] = r
        # 主流库 3.1.1: 结果索引 = (组键各级, 原索引标签)，组按排序序
        s_idx = self._gb._s._index
        mi_tuples: list = []
        out_vals: list = []
        for key in self._gb._sorted_keys(list(self._gb._groups.keys())):
            k = key[0] if isinstance(key, tuple) and len(key) == 1 else key
            k_parts = list(k) if isinstance(k, tuple) else [k]
            for i, _ in self._gb._groups[key]:
                lab = s_idx[i] if s_idx is not None else i
                mi_tuples.append(tuple(k_parts + [lab]))
                out_vals.append(result[i])
        if not mi_tuples:
            return Series(out_vals, name=self._gb._s.name, index=self._gb._s._index)
        if isinstance(self._gb._by, str):
            names = [self._gb._by]
        elif isinstance(self._gb._by, (list, tuple)):
            names = list(self._gb._by)
        else:
            names = [None]
        if len(names) < len(k_parts):
            names = names + [None] * (len(k_parts) - len(names))
        names = names[: len(k_parts)] + [self._gb._s.name]
        mi = MultiIndex.from_tuples(mi_tuples, names=names)
        return Series(out_vals, name=self._gb._s.name, index=mi)

    def sum(self) -> Series:
        return self._collect("sum")

    def mean(self) -> Series:
        return self._collect("mean")

    def min(self) -> Series:
        return self._collect("min")

    def max(self) -> Series:
        return self._collect("max")

    def std(self) -> Series:
        return self._collect("std")

    def var(self) -> Series:
        return self._collect("var")

    def count(self) -> Series:
        return self._collect("count")

    def median(self) -> Series:
        return self._collect("median")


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
    Series = _LazyProxy("veloxframe.series", "Series")  # noqa: F811
if "DataFrame" not in globals() or not callable(globals().get("DataFrame", None)):
    DataFrame = _LazyProxy("veloxframe.dataframe", "DataFrame")  # noqa: F811


# 主流库 3.1.1: unexpected kwarg 消息前缀对齐 GroupBy 基类名（51 轮 __qualname__ 技巧）
SeriesGroupBy.first.__qualname__ = "GroupBy.first"
SeriesGroupBy.last.__qualname__ = "GroupBy.last"
