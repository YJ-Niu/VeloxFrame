"""DataFrameGroupBy DataFrame 分组

由 veloxframe/dataframe.py 拆分而来。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Dict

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
# str name 不在白名单 → ValueError
_TRANSFORM_KERNEL_ALLOWLIST = frozenset(
    [
        "all", "any", "corrwith", "count", "first", "idxmax", "idxmin",
        "last", "max", "mean", "median", "min", "nunique", "prod",
        "quantile", "sem", "size", "skew", "kurt", "std", "sum", "var",
        "bfill", "cumcount", "cummax", "cummin", "cumprod", "cumsum",
        "diff", "ffill", "ngroup", "pct_change", "rank", "shift",
    ]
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


def _unstringify_key(k):
    """还原被构造器字符串化的组键 (str tuple → 真 tuple)。

    构造器将 tuple 值字符串化为 ``str(tuple)`` 形式（元素无引号，
    如 ``(a, x)``），``ast.literal_eval`` 无法解析，需按顶层逗号回退拆分。
    """
    if isinstance(k, str) and k.startswith("(") and k.endswith(")"):
        try:
            import ast

            v = ast.literal_eval(k)
            if isinstance(v, tuple):
                return v
        except Exception:
            pass
        inner = k[1:-1]
        if "," in inner or " " in inner:
            parts = [p.strip() for p in inner.split(",")]
            vals = []
            for p in parts:
                if len(p) >= 2 and p[0] == p[-1] and p[0] in ("'", '"'):
                    vals.append(p[1:-1])
                else:
                    vals.append(p)
            return tuple(vals)
    return k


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


def _key_label(key):
    """单元素 tuple 分组键 -> 标量 label (对齐 主流库 3.x 单键输出)。"""
    if isinstance(key, tuple) and len(key) == 1:
        return key[0]
    return key


class DataFrameGroupBy:
    """DataFrame 分组结果 (极简版)。"""

    def __init__(
        self,
        df: "DataFrame",
        by,
        as_index: bool = True,
        sort: bool = True,
        dropna: bool = True,
        observed: bool = False,
    ):
        if isinstance(by, str):
            self._by = [by]
        else:
            by_list = list(by) if by is not None else []
            # 主流库 3.1.1: list by 元素不全是列名（或可调用）时整体作为
            # 单个键数组（array-like by，单分组维度，与单列名模式同形态）
            if by_list and not all(
                (isinstance(c, str) and c in df._columns) or callable(c)
                for c in by_list
            ):
                self._by = [by_list]
            else:
                self._by = by_list
        self._df = df
        self._as_index = as_index
        self._sort = sort
        self._dropna = dropna
        self._observed = observed

        # 8.86: _groups 惰性构造 —— 键列校验/物化保留在构造时（错误时机与
        # 快照语义不变），组映射首次访问才建（transform 快路径等不需要
        # _groups 的调用方免 1M Python 循环）
        n = df._nrows
        # 键数组模式: self._by[0] 是键数组（单分组维度）；否则为列名
        if self._by and isinstance(self._by[0], (list, tuple)):
            self._by_cols = [self._by[0]]
        else:
            self._by_cols = [df._inner.get_column(c).values for c in self._by]
        self._groups_n = n
        self.__dict__["_groups_cache"] = None

    @property
    def _groups(self) -> Dict[tuple, list]:
        """惰性分组映射 { key_tuple: [row_indices] }（首次访问构造并缓存）。"""
        g = self.__dict__.get("_groups_cache")
        if g is None:
            by_cols = self._by_cols
            groups: Dict[tuple, list] = {}
            for i in range(self._groups_n):
                key = tuple(col[i] for col in by_cols)
                # dropna=True 时丢弃含 None 的键；dropna=False 保留所有键
                if self._dropna and any(v is None for v in key):
                    continue
                groups.setdefault(key, []).append(i)
            # 排序组
            if self._sort:
                try:
                    groups = dict(sorted(groups.items()))
                except TypeError:
                    # 不可排序键类型（含 None/混合类型）保持原顺序
                    pass
            self.__dict__["_groups_cache"] = groups
            g = groups
        return g

    def __getitem__(self, key):
        """按列名或列名列表选择分组后的列。"""
        if isinstance(key, str):
            # 返回 SeriesGroupBy：第一个参数必须是目标列的 Series，
            # by 传各行的分组键值（单列为值列表，多列为 tuple 值列表）
            from ..series import SeriesGroupBy

            n = self._df._nrows
            if len(self._by) == 1 and not isinstance(self._by[0], (list, tuple)):
                by = list(self._df[self._by[0]].values)
            elif len(self._by) == 1:
                by = list(self._by[0])
            else:
                by_cols = [self._df[c].values for c in self._by]
                by = [tuple(col[i] for col in by_cols) for i in range(n)]
            return SeriesGroupBy(
                self._df[key],
                by,
                as_index=self._as_index,
                sort=self._sort,
                dropna=self._dropna,
            )
        elif isinstance(key, list):
            # 返回仅包含指定列的新 DataFrameGroupBy
            # 需要包含分组键列，因为它们需要用于分组
            all_cols = self._by + [c for c in key if c not in self._by]
            new_df = self._df[all_cols]
            return DataFrameGroupBy(
                new_df,
                self._by,
                self._as_index,
                self._sort,
                self._dropna,
                observed=self._observed,
            )
        else:
            raise TypeError(f"GroupBy 不支持的 key 类型: {type(key).__name__}")

    @property
    def ngroups(self) -> int:
        """组数 (主流库 3.x)。"""
        return len(self._groups)

    @property
    def ndim(self) -> int:
        """主流库 3.x: DataFrameGroupBy 恒为 2。"""
        return 2

    def __getattr__(self, name):
        """列属性访问 → SeriesGroupBy (主流库 3.x)。"""
        if name.startswith("_"):
            raise AttributeError(name)
        df = self.__dict__.get("_df")
        if df is None or name not in df._columns:
            raise AttributeError(name)
        return self[name]

    def _agg(self, agg_funcs: Dict[str, str]) -> "DataFrame":
        """对每列应用聚合函数。

        :param agg_funcs: {列名: 'sum' | 'mean' | 'min' | 'max' | 'count' | 'std' | 'var' | 'median' | 'first' | 'last'}

        分组键作为 index 输出
        """
        agg_cols = list(agg_funcs.keys())

        # 8.88: typed 单趟分组聚合内核（免键/值字符串化；内核直接输出最终
        # 序，Python 端免 _groups 构建与重排）。门控：单 str 列 by + 全列同
        # agg + agg ∈ 五类 + 聚合列全数值（int64/float64；bool/str 列走旧
        # 路径）+ by 不在聚合列。env VF_DISABLE_GROUP_AGG_KERNEL 供电池 A/B
        # 差分。
        if (
            agg_cols
            and len(self._by) == 1
            and not isinstance(self._by[0], (list, tuple))
            and len(set(agg_funcs.values())) == 1
            and not os.environ.get("VF_DISABLE_GROUP_AGG_KERNEL")
        ):
            single_agg = agg_funcs[agg_cols[0]]
            if single_agg in ("sum", "mean", "count", "min", "max"):
                by_col = self._by[0]
                # level 分组物化的哨兵列（__grouper_level__*，存字符串化元组
                # 键）不走 typed 内核——旧路径的 _unstringify_key 负责还原真实
                # 元组/MultiIndex，内核返回的 str 键会绕过还原（round57 教训）。
                if (
                    not by_col.startswith("__grouper_level__")
                    and by_col not in agg_funcs
                    and all(
                        self._df[c]._dtype_str in ("int64", "float64") for c in agg_cols
                    )
                ):
                    by_idx = self._df._columns.index(by_col)
                    try:
                        rust_keys, rust_df = self._df._inner.groupby_agg_typed(
                            by_idx, single_agg, self._dropna, self._sort
                        )
                    except (ValueError, RuntimeError):
                        rust_keys = None
                    if rust_keys is not None:
                        new_data = {c: [] for c in agg_cols}
                        for c in agg_cols:
                            col_vals = rust_df.get_column(c).values
                            # int 还原（镜像旧逻辑；int 列内核输出已是 int）
                            src_int = self._df[c]._dtype_str == "int64"
                            keep_int = single_agg == "count" or (
                                single_agg in ("sum", "min", "max") and src_int
                            )
                            new_data[c] = [
                                (
                                    int(v)
                                    if keep_int and isinstance(v, float) and v == int(v)
                                    else v
                                )
                                for v in col_vals
                            ]
                        if self._as_index:
                            out = DataFrame(new_data)
                            out._index = list(rust_keys)
                            return out
                        # 主流库 3.1.1: as_index=False → 组键为常规列（前置）+ 索引重置
                        data = {by_col: list(rust_keys)}
                        data.update(new_data)
                        return DataFrame(data)

        group_keys = list(self._groups.keys())
        # 优先调用 Rust 层（仅支持单列 by、所有列同一 agg 且在 Rust 支持列表中）
        # 键数组模式（self._by[0] 为 list/tuple）非列名，不能走 Rust 单列快路径
        if (
            len(self._by) == 1
            and not isinstance(self._by[0], (list, tuple))
            and len(set(agg_funcs.values())) == 1
        ):
            single_agg = agg_funcs[agg_cols[0]]
            if single_agg in ("sum", "mean", "count", "min", "max"):
                by_col = self._by[0]
                by_idx = self._df._columns.index(by_col)
                # 检查 by 列是否有 None 值（Rust 层 None 处理为空字符串，行为不一致）
                by_values = self._df._inner.get_column(by_col).values
                has_none = any(v is None for v in by_values)
                if not has_none:
                    try:
                        rust_keys, rust_df = self._df._inner.groupby_agg(
                            by_idx, single_agg
                        )
                        # 构建 {rust_key: row_idx} 映射
                        rust_key_to_idx = {k: i for i, k in enumerate(rust_keys)}
                        # 按 self._groups 的顺序提取行（保持 sort/dropna 行为一致）
                        ordered_indices = []
                        for key_tuple in group_keys:
                            key_str = str(key_tuple[0])
                            if key_str in rust_key_to_idx:
                                ordered_indices.append(rust_key_to_idx[key_str])
                        # 所有组都找到时按顺序提取结果
                        if len(ordered_indices) == len(group_keys):
                            new_data = {
                                **{c: [] for c in agg_cols},
                            }
                            for c in agg_cols:
                                col_vals = rust_df.get_column(c).values
                                # Rust 返回 f64：还原 int dtype（对齐 主流库）：
                                # count 恒为 int；sum/min/max 源列全 int 时为 int
                                src_vals = self._df._inner.get_column(c).values
                                src_int = all(
                                    isinstance(v, int) and not isinstance(v, bool)
                                    for v in src_vals
                                    if v is not None
                                )
                                keep_int = single_agg == "count" or (
                                    single_agg in ("sum", "min", "max") and src_int
                                )
                                new_data[c] = [
                                    (
                                        int(col_vals[i])
                                        if (
                                            keep_int
                                            and isinstance(col_vals[i], float)
                                            and col_vals[i] == int(col_vals[i])
                                        )
                                        else col_vals[i]
                                    )
                                    for i in ordered_indices
                                ]
                            if self._as_index:
                                out = DataFrame(new_data)
                                out._index = [
                                    _unstringify_key(k[0]) for k in group_keys
                                ]
                                return out
                            # 主流库 3.1.1: as_index=False → 组键为常规列（前置）+ 索引重置
                            data = {
                                self._by[0]: [
                                    _unstringify_key(k[0]) if isinstance(k, tuple) else _unstringify_key(k) for k in group_keys
                                ]
                            }
                            data.update(new_data)
                            return DataFrame(data)
                    except Exception:
                        pass

        # 回退到 Python 实现
        result: Dict[str, list] = {c: [] for c in agg_cols}
        if not self._as_index:
            for i, by_col in enumerate(self._by):
                result[by_col] = []

        # 8.82: 每列只包装+物化一次（原逐组 self._df[c] 克隆 + ser.iloc 整列
        # 物化 = O(n_groups×n)）；逐组从物化列表构造子 Series
        col_meta = {c: self._df[c] for c in agg_cols}
        col_vals = {c: col_meta[c].values for c in agg_cols}
        for key in group_keys:
            idxs = self._groups[key]
            if not self._as_index:
                if isinstance(key, tuple):
                    for i, by_col in enumerate(self._by):
                        result[by_col].append(key[i])
                else:
                    result[self._by[0]].append(key)
            for c in agg_cols:
                cv = col_vals[c]
                sub = Series(
                    [cv[i] for i in idxs],
                    name=col_meta[c].name,
                    dtype=col_meta[c]._dtype_str,
                )
                func = agg_funcs[c]
                if func == "sum":
                    result[c].append(sub.sum())
                elif func == "mean":
                    result[c].append(sub.mean())
                elif func == "min":
                    result[c].append(sub.min())
                elif func == "max":
                    result[c].append(sub.max())
                elif func == "count":
                    result[c].append(sub.count())
                elif func == "std":
                    result[c].append(sub.std())
                elif func == "var":
                    result[c].append(sub.var())
                elif func == "median":
                    result[c].append(sub.median())
                elif func == "first":
                    result[c].append(sub.values[0] if len(sub) > 0 else None)
                elif func == "last":
                    result[c].append(sub.values[-1] if len(sub) > 0 else None)
                else:
                    raise ValueError(f"unsupported agg: {func}")
        out = DataFrame(result)
        if self._as_index and len(self._by) > 0:
            if len(self._by) == 1:
                out._index = [_unstringify_key(k[0]) if isinstance(k, tuple) else _unstringify_key(k) for k in group_keys]
            else:
                out._index = [_unstringify_key(k) for k in group_keys]
        return out

    def all(self) -> "DataFrame":
        """分组逻辑与: 每个非分组列返回 bool DataFrame (空组为 True)。"""
        return self._agg_bool("all")

    def any(self) -> "DataFrame":
        """分组逻辑或: 每个非分组列返回 bool DataFrame (空组为 False)。"""
        return self._agg_bool("any")

    def _agg_bool(self, how: str) -> "DataFrame":
        """分组 all/any: 对每组各非分组列的非缺失值做 bool 聚合。"""
        agg_cols = [c for c in self._df._columns if c not in self._by]
        group_keys = list(self._groups.keys())
        result: Dict[str, list] = {c: [] for c in agg_cols}
        for key in group_keys:
            idxs = self._groups[key]
            for c in agg_cols:
                col_vals = self._df[c].values
                vals = [
                    col_vals[i]
                    for i in idxs
                    if col_vals[i] is not None
                    and not (
                        isinstance(col_vals[i], float) and col_vals[i] != col_vals[i]
                    )
                ]
                if not vals:
                    result[c].append(how == "all")
                elif how == "all":
                    result[c].append(all(bool(v) for v in vals))
                else:
                    result[c].append(any(bool(v) for v in vals))
        out = DataFrame(result)
        if self._as_index and len(self._by) > 0:
            if len(self._by) == 1:
                out._index = [_unstringify_key(k[0]) if isinstance(k, tuple) else _unstringify_key(k) for k in group_keys]
            else:
                out._index = [_unstringify_key(k) for k in group_keys]
        return out

    def boxplot(self, column=None, by=None, ax=None, subplots: bool = True, **kwargs):
        """每组箱线图 (主流库 语义: subplots=True 时返回 {组键: axes})。"""
        cols = [c for c in self._df._columns if c not in self._by]
        if subplots:
            result = {}
            for key, idxs in self._groups.items():
                k = key[0] if isinstance(key, tuple) and len(key) == 1 else key
                sub = DataFrame(
                    {c: [self._df[c].values[i] for i in idxs] for c in cols}
                )
                result[k] = sub.boxplot(column=column, ax=ax, **kwargs)
            return result
        all_idxs = [i for idxs in self._groups.values() for i in idxs]
        sub = DataFrame({c: [self._df[c].values[i] for i in all_idxs] for c in cols})
        return sub.boxplot(column=column, ax=ax, **kwargs)

    def ohlc(self) -> "DataFrame":
        """每组 OHLC (主流库 2.1 语义): 每个非分组列计算 open/high/low/close。

        列名扁平化为 ``{列名}_{open|high|low|close}`` (主流库 MultiIndex 列形式的简化)。
        """
        cols = [c for c in self._df._columns if c not in self._by]
        group_keys = list(self._groups.keys())
        data: Dict[str, list] = {}
        for c in cols:
            col_vals = self._df[c].values
            for level in ("open", "high", "low", "close"):
                data[f"{c}_{level}"] = []
                for key in group_keys:
                    vals = [
                        col_vals[i]
                        for i in self._groups[key]
                        if col_vals[i] is not None
                    ]
                    if not vals:
                        data[f"{c}_{level}"].append(None)
                    elif level == "open":
                        data[f"{c}_{level}"].append(vals[0])
                    elif level == "high":
                        data[f"{c}_{level}"].append(max(vals))
                    elif level == "low":
                        data[f"{c}_{level}"].append(min(vals))
                    else:
                        data[f"{c}_{level}"].append(vals[-1])
        out = DataFrame(data)
        # 主流库 3.1.1: columns = MI (原列, open/high/low/close)，列外层
        out._mi_columns = [
            (c, level) for c in cols for level in ("open", "high", "low", "close")
        ]
        if self._as_index and len(self._by) > 0:
            if len(self._by) == 1:
                out._index = [_unstringify_key(k[0]) if isinstance(k, tuple) else _unstringify_key(k) for k in group_keys]
            else:
                out._index = [_unstringify_key(k) for k in group_keys]
        return out

    def sum(self) -> "DataFrame":
        return self._agg({c: "sum" for c in self._df._columns if c not in self._by})

    def mean(self) -> "DataFrame":
        numeric_cols = [
            c
            for c in self._df._columns
            if c not in self._by
            and self._df._inner.get_column(c).dtype in ("int64", "float64")
        ]
        return self._agg({c: "mean" for c in numeric_cols})

    def min(self) -> "DataFrame":
        return self._agg({c: "min" for c in self._df._columns if c not in self._by})

    def max(self) -> "DataFrame":
        return self._agg({c: "max" for c in self._df._columns if c not in self._by})

    def count(self) -> "DataFrame":
        return self._agg({c: "count" for c in self._df._columns if c not in self._by})

    def agg(self, func=None, *args, **kwargs) -> "DataFrame":
        """通用聚合: 支持 str / callable / dict[列名->str] / list[func] / named agg。

        主流库 3.1.1: callable 接收分组 Series；named agg 形如
        ``agg(new_name=(src_col, func), ...)``。
        """
        if func is None and kwargs:
            # named agg: {新列名: (源列, 函数)}
            keys = list(self._groups.keys())
            result: Dict[str, list] = {}
            for new_name, spec in kwargs.items():
                src, f = spec
                sr = self[src].agg(f, *args)
                sr_index = list(sr._index or [])
                sr_vals = sr.values
                pos = {k: i for i, k in enumerate(sr_index)}
                result[str(new_name)] = [
                    sr_vals[pos[_key_label(k)]] if _key_label(k) in pos else None
                    for k in keys
                ]
            df = DataFrame(result)
            df._index = [_key_label(k) for k in keys]
            return df
        if func is None:
            raise TypeError("agg must be str, callable, dict or list")
        if callable(func):
            other_cols = [c for c in self._df._columns if c not in self._by]
            col_data: Dict[str, list] = {c: [] for c in other_cols}
            for _key, idxs in self._groups.items():
                for c in other_cols:
                    sub = self._df[c].iloc[idxs]
                    col_data[c].append(func(sub, *args, **kwargs))
            df = DataFrame(col_data)
            df._index = [_key_label(k) for k in self._groups.keys()]
            return df
        if isinstance(func, str):
            if kwargs:
                # 主流库 3.1.1: kwargs 转发到对应聚合方法
                # (3.x 已移除 as_index 参数 → 签名不匹配抛 TypeError)
                method = getattr(self, func, None)
                if callable(method):
                    return method(*args, **kwargs)
            return self._agg({c: func for c in self._df._columns if c not in self._by})
        if isinstance(func, dict):
            # 主流库 3.1.1: dict 值为元组 (新名, 函数) = 命名聚合已不支持
            # （list 值 [f1, f2] 仍为有效多函数聚合）
            for _col, _spec in func.items():
                if isinstance(_spec, tuple):
                    raise AttributeError(
                        f"'SeriesGroupBy' object has no attribute '{_spec[0]}'"
                    )
            has_multi = any(isinstance(f, (list, tuple)) for f in func.values())
            if not has_multi:
                return self._agg(func)
            # {col: [f1, f2]} / 混合 {col: f} -> MultiIndex 风格列 (主流库 3.1.1)
            keys = list(self._groups.keys())
            col_data: Dict[str, list] = {}
            col_pairs: list = []
            for col, f in func.items():
                funcs = list(f) if isinstance(f, (list, tuple)) else [f]
                for single_f in funcs:
                    sub = self._agg({col: single_f})
                    col_data[f"{col}_{single_f}"] = list(sub[col].values)
                    col_pairs.append((col, str(single_f)))
            df = DataFrame(col_data)
            df._index = [_key_label(k) for k in keys]
            df._mi_columns = col_pairs
            return df
        if isinstance(func, (list, tuple)):
            # 所有列都应用这些函数 (主流库 3.1.1: MultiIndex 列，外层=列名、内层=函数)
            other_cols = [c for c in self._df._columns if c not in self._by]
            keys = list(self._groups.keys())
            col_data: Dict[str, list] = {}
            col_pairs: list = []
            for c in other_cols:
                for fname in func:
                    sub = self._agg({c: fname})
                    col_data[f"{c}_{fname}"] = list(sub[c].values)
                    col_pairs.append((c, str(fname)))
            df = DataFrame(col_data)
            df._index = [_key_label(k) for k in keys]
            df._mi_columns = col_pairs
            return df
        raise TypeError("agg must be str, dict or list")

    aggregate = agg

    # ---------- 分组取值扩展 (v1.4.0) ----------

    def first(self) -> "DataFrame":
        """返回每个分组的第一行。"""
        return self._agg({c: "first" for c in self._df._columns if c not in self._by})

    def last(self) -> "DataFrame":
        """返回每个分组的最后一行。"""
        return self._agg({c: "last" for c in self._df._columns if c not in self._by})

    def nth(self, n: int) -> "DataFrame":
        """返回每个分组的第 n 行 (主流库 3.1.1: 保留含分组键列的完整行；
        索引为原始索引；行数不足的组跳过)。

        :param n: 行索引 (0-based, 支持负数)
        """
        all_cols = self._df._columns
        col_cache = self._df._cache_columns(all_cols)
        result: Dict[str, list] = {c: [] for c in all_cols}
        out_index = []
        for _key, idxs in self._groups.items():
            m = len(idxs)
            pos = n if n >= 0 else m + n
            if not (0 <= pos < m):
                continue
            row_i = idxs[pos]
            for c in all_cols:
                result[c].append(col_cache[c][row_i])
            out_index.append(
                self._df._index[row_i] if self._df._index is not None else row_i
            )
        df = DataFrame(result)
        if out_index:
            df._index = out_index
        return df

    # ---------- v2.0.0: GroupBy 扩展 ----------

    def ngroup(self) -> "Series":
        """返回每个分组的编号 (0-based)。"""
        from ..series import Series

        group_ids = {}
        for i, key in enumerate(self._groups):
            group_ids[key] = i
        # 为每行分配组号
        n = self._df._nrows
        group_nums = [None] * n
        for key, idxs in self._groups.items():
            gid = group_ids[key]
            for idx in idxs:
                group_nums[idx] = gid
        return Series(group_nums)

    def cumcount(self, ascending: bool = True) -> "Series":
        """返回每个分组内的累计计数 (0-based)。"""
        from ..series import Series

        n = self._df._nrows
        result = [None] * n
        for idxs in self._groups.values():
            if ascending:
                for i, idx in enumerate(idxs):
                    result[idx] = i
            else:
                for i, idx in enumerate(reversed(idxs)):
                    result[idx] = i
        return Series(result)

    def rank(self, method: str = "average", ascending: bool = True) -> "DataFrame":
        """返回每个分组内的排名。

        :param method: 'average'/'min'/'max'/'first'/'dense'
        :param ascending: 是否升序
        """
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {c: [None] * self._df._nrows for c in other_cols}

        for idxs in self._groups.values():
            for c in other_cols:
                ser = self._df[c]
                sub_vals = [ser.values[i] for i in idxs]
                # 在每个组内排名
                indexed = [(v, i) for i, v in enumerate(sub_vals) if v is not None]
                if not indexed:
                    for i in idxs:
                        result[c][i] = None
                    continue
                indexed.sort(key=lambda x: x[0], reverse=not ascending)
                ranks = [None] * len(sub_vals)
                if method == "dense":
                    rank = 0
                    prev = None
                    for v, i in indexed:
                        if prev is None or v != prev:
                            rank += 1
                        ranks[i] = rank
                        prev = v
                elif method == "min":
                    for j, (v, i) in enumerate(indexed):
                        if j == 0 or v != indexed[j - 1][0]:
                            ranks[i] = j + 1
                        else:
                            ranks[i] = ranks[indexed[j - 1][1]]
                elif method == "max":
                    min_ranks = [None] * len(sub_vals)
                    for j, (v, i) in enumerate(indexed):
                        if j == 0 or v != indexed[j - 1][0]:
                            min_ranks[i] = j + 1
                        else:
                            min_ranks[i] = min_ranks[indexed[j - 1][1]]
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
                            n_g = j - group_start
                            avg_rank = group_start + 1 + (n_g - 1) / 2.0
                            for k in range(group_start, j):
                                ranks[indexed[k][1]] = avg_rank
                            group_start = j
                for j, idx in enumerate(idxs):
                    result[c][idx] = ranks[j]

        return DataFrame(result)

    def quantile(self, q=0.5) -> "DataFrame":
        """返回每个分组内的分位数。

        :param q: 分位数 (0-1) 或其列表
        """
        # 主流库 3.1.1: q 列表 → 长格式 (MI 索引 (组键, 分位数), 列=原列)
        if isinstance(q, (list, tuple)):
            from ..indexes import MultiIndex

            other_cols = [c for c in self._df._columns if c not in self._by]
            data: Dict[str, list] = {c: [] for c in other_cols}
            mi_tuples: list = []
            for key in sorted(self._groups.keys()):
                idxs = self._groups[key]
                k = key[0] if isinstance(key, tuple) and len(key) == 1 else key
                for c in other_cols:
                    vals = sorted(
                        v for v in self._df[c].iloc[idxs].values if v is not None
                    )
                    for qv in q:
                        if not vals:
                            data[c].append(None)
                        else:
                            pos = qv * (len(vals) - 1)
                            lo = int(pos)
                            hi = min(lo + 1, len(vals) - 1)
                            frac = pos - lo
                            data[c].append(vals[lo] + (vals[hi] - vals[lo]) * frac)
                        mi_tuples.append((k, qv))
            if isinstance(self._by, (list, tuple)):
                gname = self._by[0]
            elif isinstance(self._by, str):
                gname = self._by
            else:
                gname = None
            mi = MultiIndex.from_tuples(mi_tuples, names=[gname, None])
            return DataFrame(data, index=mi)
        result: Dict[str, list] = {}
        other_cols = [c for c in self._df._columns if c not in self._by]
        for c in other_cols:
            result[c] = []

        for key, idxs in self._groups.items():
            for c in other_cols:
                vals = [v for v in self._df[c].iloc[idxs].values if v is not None]
                if not vals:
                    result[c].append(None)
                    continue
                vals.sort()
                pos = q * (len(vals) - 1)
                lo = int(pos)
                hi = min(lo + 1, len(vals) - 1)
                frac = pos - lo
                result[c].append(vals[lo] + (vals[hi] - vals[lo]) * frac)

        # 主流库 3.1.1: 结果索引为分组键（多键 → MultiIndex）
        keys = list(self._groups.keys())
        if len(self._by) == 1:
            df_index = [k[0] for k in keys]
        else:
            df_index = list(keys)
        return DataFrame(result, index=df_index)

    def corr(self, numeric_only: bool = False, min_periods: int = 1) -> "DataFrame":
        """每个分组内数值列的两两相关系数 (主流库 3.1.1 无参签名)。

        结果行索引为 (分组键, 列名)，列为各数值列。
        """
        cols = sorted(c for c in self._df._columns if c not in self._by)
        result: Dict[str, list] = {c: [] for c in cols}
        for key, idxs in self._groups.items():
            col_vals = {
                c: [self._df._inner.get_column(c).values[i] for i in idxs] for c in cols
            }
            for a in cols:
                for b in cols:
                    if a == b:
                        result[b].append(1.0)
                        continue
                    pairs = [
                        (x, y)
                        for x, y in zip(col_vals[a], col_vals[b])
                        if x is not None and y is not None
                    ]
                    if len(pairs) < 2:
                        result[b].append(None)
                        continue
                    ma = sum(p[0] for p in pairs) / len(pairs)
                    mb = sum(p[1] for p in pairs) / len(pairs)
                    num = sum((x - ma) * (y - mb) for x, y in pairs)
                    da = (sum((x - ma) ** 2 for x, _ in pairs)) ** 0.5
                    db = (sum((y - mb) ** 2 for _, y in pairs)) ** 0.5
                    result[b].append(num / (da * db) if da and db else None)
        df_index = [
            (key if len(self._by) > 1 else key[0], c) for key in self._groups for c in cols
        ]
        return DataFrame(result, index=df_index)

    def cov(
        self, ddof: int = 1, numeric_only: bool = False, min_periods: int = 1
    ) -> "DataFrame":
        """每个分组内数值列的两两协方差 (主流库 3.1.1 无参签名)。

        结果行索引为 (分组键, 列名)，列为各数值列。
        """
        cols = sorted(c for c in self._df._columns if c not in self._by)
        result: Dict[str, list] = {c: [] for c in cols}
        for key, idxs in self._groups.items():
            col_vals = {
                c: [self._df._inner.get_column(c).values[i] for i in idxs] for c in cols
            }
            for a in cols:
                for b in cols:
                    pairs = [
                        (x, y)
                        for x, y in zip(col_vals[a], col_vals[b])
                        if x is not None and y is not None
                    ]
                    n = len(pairs)
                    if n < 2 or n - ddof < 1:
                        result[b].append(None)
                        continue
                    ma = sum(p[0] for p in pairs) / n
                    mb = sum(p[1] for p in pairs) / n
                    result[b].append(
                        sum((x - ma) * (y - mb) for x, y in pairs) / (n - ddof)
                    )
        df_index = [
            (key if len(self._by) > 1 else key[0], c) for key in self._groups for c in cols
        ]
        return DataFrame(result, index=df_index)

    def corrwith(self, other) -> "DataFrame":
        """计算每个分组内各列与 other 的相关系数。

        :param other: 另一个 Series（按位置对齐）或 DataFrame
        """
        from ..series import Series

        # 主流库 3.1.1: other 可为 Series（各列与该 Series 逐组相关）
        if isinstance(other, Series):
            other_get = {c: list(other.values) for c in self._df._columns}
        else:
            other_get = {
                c: other._inner.get_column(c).values for c in other._columns
            }

        agg_cols = [
            c for c in self._df._columns if c not in self._by and c in other_get
        ]
        group_keys = list(self._groups.keys())

        def _corr(a, b):
            pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
            if len(pairs) < 2:
                return None
            ma = sum(x for x, _ in pairs) / len(pairs)
            mb = sum(y for _, y in pairs) / len(pairs)
            num = sum((x - ma) * (y - mb) for x, y in pairs)
            da = sum((x - ma) ** 2 for x, _ in pairs) ** 0.5
            db = sum((y - mb) ** 2 for _, y in pairs) ** 0.5
            return num / (da * db) if da > 0 and db > 0 else None

        result: Dict[str, list] = {}
        for c in agg_cols:
            col_a = self._df._inner.get_column(c).values
            result[c] = [
                _corr(
                    [col_a[i] for i in self._groups[key]],
                    [other_get[c][i] for i in self._groups[key]],
                )
                for key in group_keys
            ]
        idx = [
            _unstringify_key(k[0])
            if isinstance(k, tuple) and len(k) == 1
            else _unstringify_key(k)
            for k in group_keys
        ]
        # 主流库 3.1.1: 结果恒为 DataFrame（单列亦然）
        out = DataFrame(result)
        out._index = idx
        return out

    def pct_change(self, periods: int = 1) -> "DataFrame":
        """返回每个分组内的百分比变化。"""
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {}
        for c in other_cols:
            result[c] = [None] * self._df._nrows

        for idxs in self._groups.values():
            for c in self._df._columns:
                if c in self._by:
                    continue
                vals = [self._df._inner.get_column(c).values[i] for i in idxs]
                for j, idx in enumerate(idxs):
                    if j < periods:
                        result[c][idx] = None
                    elif (
                        vals[j - periods] is None
                        or vals[j - periods] == 0
                        or vals[j] is None
                    ):
                        result[c][idx] = None
                    else:
                        # 主流库 3.1.1 公式: cur / prev - 1
                        result[c][idx] = vals[j] / vals[j - periods] - 1

        df = DataFrame(result)
        df._index = list(self._df._index)
        return df

    def rolling(self, window: int, min_periods=None) -> "DataFrame":
        """返回每个分组内的滚动窗口聚合结果 (按组应用 rolling)。"""
        from ..series import Rolling

        if min_periods is None:
            min_periods = window
        result: Dict[str, list] = {}
        for c in self._df._columns:
            result[c] = [None] * self._df._nrows

        for idxs in self._groups.values():
            for c in self._df._columns:
                if c in self._by:
                    continue
                vals = [self._df._inner.get_column(c).values[i] for i in idxs]
                r = Rolling(Series(vals), window, min_periods)
                means = r.mean().values
                for j, idx in enumerate(idxs):
                    result[c][idx] = means[j]

        return DataFrame(result)

    def expanding(self, min_periods: int = 1) -> "DataFrame":
        """返回每个分组内的扩展窗口聚合结果 (按组应用 expanding)。"""
        from ..series import Expanding

        result: Dict[str, list] = {}
        for c in self._df._columns:
            result[c] = [None] * self._df._nrows

        for idxs in self._groups.values():
            for c in self._df._columns:
                if c in self._by:
                    continue
                vals = [self._df._inner.get_column(c).values[i] for i in idxs]
                e = Expanding(Series(vals), min_periods)
                means = e.mean().values
                for j, idx in enumerate(idxs):
                    result[c][idx] = means[j]

        return DataFrame(result)

    def ewm(self, **kwargs) -> "DataFrame":
        """返回每个分组内的指数加权移动窗口 (按组应用 ewm)。"""
        from ..series import EWM

        result: Dict[str, list] = {}
        for c in self._df._columns:
            result[c] = [None] * self._df._nrows

        for idxs in self._groups.values():
            for c in self._df._columns:
                if c in self._by:
                    continue
                vals = [self._df._inner.get_column(c).values[i] for i in idxs]
                ew = EWM(Series(vals), **kwargs)
                means = ew.mean().values
                for j, idx in enumerate(idxs):
                    result[c][idx] = means[j]

        return DataFrame(result)

    def resample(self, freq: str) -> "DataFrame":
        """返回每个分组内的重采样聚合结果 (按组应用 resample)。"""
        from ..series import Resampler

        result: Dict[str, list] = {}
        for c in self._df._columns:
            result[c] = [None] * self._df._nrows

        for idxs in self._groups.values():
            for c in self._df._columns:
                if c in self._by:
                    continue
                vals = [self._df._inner.get_column(c).values[i] for i in idxs]
                r = Resampler(Series(vals), freq)
                sums = r.sum().values
                for j, idx in enumerate(idxs):
                    result[c][idx] = sums[j]

        return DataFrame(result)

    # ---------- v2.1.0: GroupBy 补全 ----------

    def std(self, ddof: int = 1) -> "DataFrame":
        """分组标准差。

        :param ddof: 自由度修正（默认 1）
        """
        return self._agg_with_ddof("std", ddof)

    def var(self, ddof: int = 1) -> "DataFrame":
        """分组方差。

        :param ddof: 自由度修正（默认 1）
        """
        return self._agg_with_ddof("var", ddof)

    def median(self) -> "DataFrame":
        """分组中位数。"""
        return self._agg({c: "median" for c in self._df._columns if c not in self._by})

    def sem(self, ddof: int = 1) -> "DataFrame":
        """分组标准误差。

        :param ddof: 自由度修正（默认 1）
        """
        return self._agg_with_ddof("sem", ddof)

    def mad(self) -> "DataFrame":
        """分组平均绝对偏差。"""
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {}
        for c in other_cols:
            result[c] = []

        for key, idxs in self._groups.items():
            for c in other_cols:
                vals = [v for v in self._df[c].iloc[idxs].values if v is not None]
                if not vals:
                    result[c].append(None)
                    continue
                m = sum(vals) / len(vals)
                result[c].append(sum(abs(x - m) for x in vals) / len(vals))
        return DataFrame(result)

    def prod(self) -> "DataFrame":
        """分组乘积（math.prod 优化版）。"""
        import math

        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {c: [] for c in other_cols}

        for key, idxs in self._groups.items():
            for c in other_cols:
                vals = [v for v in self._df[c].iloc[idxs].values if v is not None]
                result[c].append(math.prod(vals) if vals else None)
        return DataFrame(result)

    def skew(self) -> "DataFrame":
        """分组偏度。"""
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {}
        for c in other_cols:
            result[c] = []

        for key, idxs in self._groups.items():
            for c in other_cols:
                vals = [v for v in self._df[c].iloc[idxs].values if v is not None]
                if len(vals) < 3:
                    result[c].append(None)
                    continue
                n = len(vals)
                m = sum(vals) / n
                s = (sum((x - m) ** 2 for x in vals) / (n - 1)) ** 0.5
                if s == 0:
                    result[c].append(None)
                else:
                    result[c].append(sum((x - m) ** 3 for x in vals) / ((n - 1) * s**3))
        return DataFrame(result)

    def kurt(self) -> "DataFrame":
        """分组峰度。"""
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {}
        for c in other_cols:
            result[c] = []

        for key, idxs in self._groups.items():
            for c in other_cols:
                vals = [v for v in self._df[c].iloc[idxs].values if v is not None]
                if len(vals) < 4:
                    result[c].append(None)
                    continue
                n = len(vals)
                m = sum(vals) / n
                s2 = sum((x - m) ** 2 for x in vals) / (n - 1)
                if s2 == 0:
                    result[c].append(None)
                    continue
                s4 = sum((x - m) ** 4 for x in vals) / (n - 1)
                result[c].append(s4 / (s2**2) - 3)
        return DataFrame(result)

    def nunique(self, dropna: bool = True) -> "DataFrame":
        """分组唯一值计数。

        :param dropna: 是否排除 None/NaN (主流库 3.1.1: False 时缺失计为一个唯一值)
        """

        def _missing(v) -> bool:
            if v is None:
                return True
            return isinstance(v, float) and v != v

        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {}
        for c in other_cols:
            result[c] = []

        for key, idxs in self._groups.items():
            for c in other_cols:
                raw = list(self._df[c].iloc[idxs].values)
                if dropna:
                    vals = {v for v in raw if not _missing(v)}
                else:
                    vals = {("__missing__",) if _missing(v) else v for v in raw}
                result[c].append(len(vals))
        df = DataFrame(result)
        df._index = [_key_label(k) for k in self._groups.keys()]
        return df

    def size(self) -> "Series":
        """返回每个分组的大小。"""
        from ..series import Series

        keys = list(self._groups.keys())
        sizes = [len(idxs) for idxs in self._groups.values()]

        # 当 observed=False 时，包含所有类别（即使计数为 0）
        if not self._observed:
            for by_col in self._by:
                # 检查 by 列是否为 category 类型
                if (
                    by_col in self._df._col_dtypes
                    and self._df._col_dtypes[by_col] == "category"
                ):
                    # 获取所有 categories
                    if (
                        by_col in self._df._col_categories
                        and self._df._col_categories[by_col]
                    ):
                        all_cats = self._df._col_categories[by_col]
                        # 为缺失的类别添加 0 计数
                        existing_keys = set(
                            k[0] if isinstance(k, tuple) else k for k in keys
                        )
                        for cat in all_cats:
                            if cat not in existing_keys:
                                keys.append((cat,) if len(self._by) > 1 else cat)
                                sizes.append(0)
                        # 排序
                        if self._sort:
                            sorted_pairs = sorted(
                                zip(keys, sizes),
                                key=lambda x: (
                                    (
                                        all_cats.index(x[0])
                                        if x[0] in all_cats
                                        else len(all_cats)
                                    ),
                                    str(x[0]),
                                ),
                            )
                            keys = [p[0] for p in sorted_pairs]
                            sizes = [p[1] for p in sorted_pairs]
                        break

        # 单列分组：键为标量（主流库 语义）；多列分组保持元组键
        if len(self._by) == 1:
            keys = [k[0] if isinstance(k, tuple) else k for k in keys]
        return Series(sizes, index=keys)

    def describe(self) -> "DataFrame":
        """分组描述统计 (主流库 3.1.1: index=分组键, 列=MultiIndex(数值列外层/统计量内层))。"""
        stats = ["count", "mean", "std", "min", "25%", "50%", "75%", "max"]
        other_cols = [c for c in self._df._columns if c not in self._by]
        numeric_cols = [
            c
            for c in other_cols
            if self._df._inner.get_column(c).dtype in ("int64", "float64", "bool")
        ]
        try:
            group_keys = sorted(self._groups.keys())
        except TypeError:
            group_keys = list(self._groups.keys())

        def _stat(s, vals):
            n = len(vals)
            if n == 0:
                return None
            if s == "count":
                return float(n)
            if s == "mean":
                return sum(vals) / n
            if s == "std":
                if n < 2:
                    return None
                m = sum(vals) / n
                return (sum((x - m) ** 2 for x in vals) / (n - 1)) ** 0.5
            if s == "min":
                return min(vals)
            if s == "max":
                return max(vals)
            # 25%/50%/75%: 线性插值分位数 (主流库 quantile 默认)
            sv = sorted(vals)
            pos = float(s.rstrip("%")) / 100.0 * (n - 1)
            lo = int(pos)
            hi = min(lo + 1, n - 1)
            return sv[lo] + (sv[hi] - sv[lo]) * (pos - lo)

        new_data = {}
        for c in numeric_cols:
            col_values = [
                self._df._inner.get_column(c).values[i] for i in range(self._df._nrows)
            ]
            for s in stats:
                col_data = []
                for key in group_keys:
                    sub_vals = [
                        v for v in (col_values[i] for i in self._groups[key]) if v is not None
                    ]
                    col_data.append(_stat(s, sub_vals))
                new_data[f"{c}\x1f{s}"] = col_data
        result_df = DataFrame(new_data)
        result_df._mi_columns = [(c, s) for c in numeric_cols for s in stats]
        # 单分组键: 1 元 tuple → 标量索引 (主流库 3.1.1)；多键: 保留 tuple (MultiIndex)
        result_df._index = [
            k[0] if isinstance(k, tuple) and len(k) == 1 else k for k in group_keys
        ]
        return result_df

    def apply(self, func, *args, **kwargs) -> "DataFrame":
        """对每个分组应用函数 (主流库 3.1.1: include_groups 默认 False)。

        :param func: 接收 DataFrame 的函数（默认不含分组键列）
        :return: 拼接结果，索引为 (分组键, 原始行索引) 的 MultiIndex
        """
        kwargs.pop("include_groups", None)
        drop_cols = [c for c in self._by if c in self._df._columns]
        cols = [c for c in self._df._columns if c not in drop_cols]
        parts = []
        part_index = []
        for key, idxs in self._groups.items():
            sub_df = self._df[cols].iloc[idxs]
            result = func(sub_df, *args, **kwargs)
            if isinstance(result, DataFrame):
                parts.append(result)
            elif isinstance(result, dict):
                parts.append(DataFrame(result))
            else:
                continue
            label = key[0] if len(key) == 1 else key
            part_index.extend((label, i) for i in idxs)
        if not parts:
            return DataFrame()
        out = DataFrame.concat(parts, axis=0)
        out._index = part_index
        return out

    def transform(self, func, *args, **kwargs) -> "DataFrame":
        """对每个分组应用变换函数，返回与原 DataFrame 等长的结果。

        :param func: 函数名 (str)、{列: 函数} dict 或接收 DataFrame 的函数
        """
        if isinstance(func, (list, tuple)):
            # 主流库 3.1.1: list of 函数名 → 逐函数变换，列 MI (var, func)，var 外层
            # str name 不在 transform 白名单 → ValueError（mad 不在白名单）
            for f in func:
                if isinstance(f, str) and f not in _TRANSFORM_KERNEL_ALLOWLIST:
                    raise ValueError(
                        f"'{f}' is not a valid function name for transform(name)"
                    )
            other_cols = [c for c in self._df._columns if c not in self._by]
            mi_cols: list = []
            merged: Dict[str, list] = {}
            for c in other_cols:
                for f in func:
                    sr = self[c].agg(f, *args, **kwargs)
                    sr_index = list(sr._index) if sr._index is not None else []
                    key_map = dict(zip(sr_index, sr.values))
                    col_vals = [None] * self._df._nrows
                    for key, idxs in self._groups.items():
                        val = key_map.get(_key_label(key))
                        for i in idxs:
                            col_vals[i] = val
                    mk = (c, f)
                    mi_cols.append(mk)
                    merged[str(mk)] = col_vals
            out = DataFrame(merged)
            out._index = list(self._df._index)
            out._mi_columns = mi_cols
            return out
        if isinstance(func, dict):
            # 主流库 3.1.1: {列: 函数} 逐列变换，结果仅含 dict 的列（原索引）
            result: Dict[str, list] = {c: [None] * self._df._nrows for c in func}
            for c, f in func.items():
                sr = self[c].agg(f)
                sr_index = list(sr._index) if sr._index is not None else []
                key_map = dict(zip(sr_index, sr.values))
                for key, idxs in self._groups.items():
                    val = key_map.get(_key_label(key))
                    for i in idxs:
                        result[c][i] = val
            out = DataFrame(result)
            out._index = list(self._df._index)
            return out
        if isinstance(func, str):
            # 主流库 3.1.1: str name 不在 transform 白名单 → ValueError（mad 不在白名单）
            if func not in _TRANSFORM_KERNEL_ALLOWLIST:
                raise ValueError(
                    f"'{func}' is not a valid function name for transform(name)"
                )
            if func == "cumcount":
                # 主流库 3.1.1: transform('cumcount') 返回 Series（组内 0 起始计数、含缺失行），非 DataFrame
                vals = [None] * self._df._nrows
                for key, idxs in self._groups.items():
                    for j, idx in enumerate(idxs):
                        vals[idx] = j
                return Series(vals, index=list(self._df._index))
            other_cols = [c for c in self._df._columns if c not in self._by]
            result: Dict[str, list] = {
                c: [None] * self._df._nrows for c in other_cols
            }
            if func in ("cumsum", "cumprod", "cummin", "cummax", "diff", "shift", "pct_change"):
                # 8.86: Rust 单趟分组状态内核（语义镜像逐组 S 内核；门控：无
                # args/kwargs（periods=1）+ 单 str 列键 + 目标列全
                # int64/float64；不满足回退下方逐组路径；env
                # VF_DISABLE_GROUP_TRANSFORM_KERNEL 供电池 A/B 差分）
                if (
                    not args
                    and not kwargs
                    and len(self._by) == 1
                    and isinstance(self._by[0], str)
                    and all(
                        self._df._inner.get_column(c).dtype in ("int64", "float64")
                        for c in other_cols
                    )
                    and not os.environ.get("VF_DISABLE_GROUP_TRANSFORM_KERNEL")
                ):
                    try:
                        r = self._df._inner.group_transform(
                            self._df._inner.get_column(self._by[0]),
                            other_cols,
                            func,
                            self._dropna,
                        )
                    except ValueError:
                        r = None
                    if r is not None:
                        return DataFrame._from_inner(r, index=list(self._df._index))
                # 主流库 3.1.1: transformation_kernel（per-row 变换、结果长度=组长度、非 reduce+广播）
                # 8.82: 每列物化一次、逐组从列表建子 Series（原逐组 df.iloc 每次
                # 重新物化全部列 = O(n_groups×n×k)，1M×1000 组曾 109s）
                col_vals = {c: self._df._inner.get_column(c).values for c in other_cols}
                for c in other_cols:
                    cv = col_vals[c]
                    for key, idxs in self._groups.items():
                        sub_s = Series([cv[i] for i in idxs], name=c)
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
                        for j, idx in enumerate(idxs):
                            result[c][idx] = rvals[j] if j < len(rvals) else None
            else:
                # 函数名 → 逐列聚合结果广播到组内各行（排除键列）
                for c in other_cols:
                    sr = self[c].agg(func, *args, **kwargs)
                    sr_index = list(sr._index) if sr._index is not None else []
                    key_map = dict(zip(sr_index, sr.values))
                    for key, idxs in self._groups.items():
                        val = key_map.get(_key_label(key))
                        for i in idxs:
                            result[c][i] = val
            out = DataFrame(result)
            out._index = list(self._df._index)
            return out
        all_cols = list(self._df._columns)
        result: Dict[str, list] = {
            c: [None] * self._df._nrows for c in all_cols
        }
        # 8.82: 每列物化一次、逐组从列表建子 DataFrame（原逐组 df.iloc 每次
        # 重新物化全部列 = O(n_groups×n×k)）
        col_vals = {c: self._df._inner.get_column(c).values for c in all_cols}
        df_index = self._df._index
        for key, idxs in self._groups.items():
            sub_df = DataFrame(
                {c: [col_vals[c][i] for i in idxs] for c in all_cols},
                index=[df_index[i] for i in idxs] if df_index is not None else None,
            )
            transformed = func(sub_df, *args, **kwargs)
            if isinstance(transformed, DataFrame):
                for c in self._df._columns:
                    if c in transformed._columns:
                        for j, idx in enumerate(idxs):
                            result[c][idx] = transformed._inner.get_column(c).values[j]
            elif isinstance(transformed, dict):
                for c, vals in transformed.items():
                    for j, idx in enumerate(idxs):
                        result[c][idx] = vals[j] if j < len(vals) else None
        return DataFrame(result)

    def filter(self, func, *args, **kwargs) -> "DataFrame":
        """过滤分组，保留满足条件的组。

        :param func: 接收 DataFrame 返回 bool 的函数
        """
        keep_indices = []
        # 8.82: 每列物化一次、逐组从列表建子 DataFrame（原逐组 df.iloc 每次
        # 重新物化全部列 = O(n_groups×n×k)）
        col_vals = {c: self._df._inner.get_column(c).values for c in self._df._columns}
        df_index = self._df._index
        for key, idxs in self._groups.items():
            sub_df = DataFrame(
                {c: [col_vals[c][i] for i in idxs] for c in self._df._columns},
                index=[df_index[i] for i in idxs] if df_index is not None else None,
            )
            if func(sub_df, *args, **kwargs):
                keep_indices.extend(idxs)
        return self._df.iloc[keep_indices]

    def cumsum(self) -> "DataFrame":
        """分组累加和。"""
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {
            c: [None] * self._df._nrows for c in other_cols
        }
        # 8.82: 每列物化一次（原逐组 get_column 深拷贝+整列物化 = O(n_groups×n)）
        col_vals = {c: self._df._inner.get_column(c).values for c in other_cols}
        for idxs in self._groups.values():
            for c in other_cols:
                cv = col_vals[c]
                vals = [cv[i] for i in idxs]
                cum = 0
                for j, idx in enumerate(idxs):
                    if vals[j] is not None:
                        cum += vals[j]
                    result[c][idx] = cum
        df = DataFrame(result)
        df._index = list(self._df._index)
        return df

    def cumprod(self) -> "DataFrame":
        """分组累乘积。"""
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {
            c: [None] * self._df._nrows for c in other_cols
        }
        # 8.82: 每列物化一次（原逐组 get_column 深拷贝+整列物化 = O(n_groups×n)）
        col_vals = {c: self._df._inner.get_column(c).values for c in other_cols}
        for idxs in self._groups.values():
            for c in other_cols:
                cv = col_vals[c]
                vals = [cv[i] for i in idxs]
                cum = 1
                for j, idx in enumerate(idxs):
                    if vals[j] is not None:
                        cum *= vals[j]
                    result[c][idx] = cum
        df = DataFrame(result)
        df._index = list(self._df._index)
        return df

    def cummax(self) -> "DataFrame":
        """分组累最大值。"""
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {
            c: [None] * self._df._nrows for c in other_cols
        }
        # 8.82: 每列物化一次（原逐组 get_column 深拷贝+整列物化 = O(n_groups×n)）
        col_vals = {c: self._df._inner.get_column(c).values for c in other_cols}
        for idxs in self._groups.values():
            for c in other_cols:
                cv = col_vals[c]
                vals = [cv[i] for i in idxs]
                cur_max = None
                for j, idx in enumerate(idxs):
                    if vals[j] is not None:
                        cur_max = vals[j] if cur_max is None else max(cur_max, vals[j])
                    result[c][idx] = cur_max
        df = DataFrame(result)
        df._index = list(self._df._index)
        return df

    def cummin(self) -> "DataFrame":
        """分组累最小值。"""
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {
            c: [None] * self._df._nrows for c in other_cols
        }
        # 8.82: 每列物化一次（原逐组 get_column 深拷贝+整列物化 = O(n_groups×n)）
        col_vals = {c: self._df._inner.get_column(c).values for c in other_cols}
        for idxs in self._groups.values():
            for c in other_cols:
                cv = col_vals[c]
                vals = [cv[i] for i in idxs]
                cur_min = None
                for j, idx in enumerate(idxs):
                    if vals[j] is not None:
                        cur_min = vals[j] if cur_min is None else min(cur_min, vals[j])
                    result[c][idx] = cur_min
        df = DataFrame(result)
        df._index = list(self._df._index)
        return df

    def diff(self, periods: int = 1) -> "DataFrame":
        """分组差分。

        :param periods: 差分周期
        """
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {
            c: [None] * self._df._nrows for c in other_cols
        }
        # 8.82: 每列物化一次（原逐组 get_column 深拷贝+整列物化 = O(n_groups×n)）
        col_vals = {c: self._df._inner.get_column(c).values for c in other_cols}
        for idxs in self._groups.values():
            for c in other_cols:
                cv = col_vals[c]
                vals = [cv[i] for i in idxs]
                for j, idx in enumerate(idxs):
                    if (
                        j >= periods
                        and vals[j] is not None
                        and vals[j - periods] is not None
                    ):
                        result[c][idx] = vals[j] - vals[j - periods]
        df = DataFrame(result)
        df._index = list(self._df._index)
        return df

    def shift(self, periods: int = 1, fill_value=None) -> "DataFrame":
        """分组位移。

        :param periods: 位移周期
        :param fill_value: 填充值
        """
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {
            c: [None] * self._df._nrows for c in other_cols
        }
        # 8.82: 每列物化一次（原逐组 get_column 深拷贝+整列物化 = O(n_groups×n)）
        col_vals = {c: self._df._inner.get_column(c).values for c in other_cols}
        for idxs in self._groups.values():
            for c in other_cols:
                cv = col_vals[c]
                vals = [cv[i] for i in idxs]
                for j, idx in enumerate(idxs):
                    if j >= periods:
                        result[c][idx] = vals[j - periods]
                    elif fill_value is not None:
                        result[c][idx] = fill_value
        df = DataFrame(result)
        df._index = list(self._df._index)
        return df

    def _fillna_impl(self, value=None, method=None, limit=None) -> "DataFrame":
        """分组填充缺失值（主流库 3.1.1: 公开 fillna 已移除，此为 ffill/bfill 内部实现）。

        :param value: 填充值
        :param method: 填充方法 ('ffill'/'bfill')
        :param limit: 最大填充数
        """
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {
            c: [None] * self._df._nrows for c in other_cols
        }
        # 8.82: 每列物化一次（原逐组 get_column 深拷贝+整列物化 = O(n_groups×n)）
        col_vals = {c: self._df._inner.get_column(c).values for c in other_cols}
        for idxs in self._groups.values():
            for c in other_cols:
                cv = col_vals[c]
                vals = [cv[i] for i in idxs]
                if method == "ffill":
                    last_valid = None
                    fill_count = 0
                    for j, idx in enumerate(idxs):
                        if vals[j] is not None:
                            result[c][idx] = vals[j]
                            last_valid = vals[j]
                            fill_count = 0
                        elif last_valid is not None and (
                            limit is None or fill_count < limit
                        ):
                            result[c][idx] = last_valid
                            fill_count += 1
                        else:
                            result[c][idx] = None
                elif method == "bfill":
                    next_valid = None
                    fill_count = 0
                    for j in range(len(idxs) - 1, -1, -1):
                        if vals[j] is not None:
                            result[c][idxs[j]] = vals[j]
                            next_valid = vals[j]
                            fill_count = 0
                        elif next_valid is not None and (
                            limit is None or fill_count < limit
                        ):
                            result[c][idxs[j]] = next_valid
                            fill_count += 1
                        else:
                            result[c][idxs[j]] = None
                else:
                    for j, idx in enumerate(idxs):
                        result[c][idx] = value if vals[j] is None else vals[j]
        df = DataFrame(result)
        df._index = list(self._df._index)
        return df

    def ffill(self, limit=None) -> "DataFrame":
        """分组前向填充。"""
        return self._fillna_impl(method="ffill", limit=limit)

    def bfill(self, limit=None) -> "DataFrame":
        """分组后向填充。"""
        return self._fillna_impl(method="bfill", limit=limit)

    def head(self, n: int = 5) -> "DataFrame":
        """返回每个分组的前 n 行。

        :param n: 行数
        """
        keep_indices = []
        for idxs in self._groups.values():
            keep_indices.extend(idxs[:n])
        return self._df.iloc[keep_indices]

    def tail(self, n: int = 5) -> "DataFrame":
        """返回每个分组的后 n 行。

        :param n: 行数
        """
        keep_indices = []
        for idxs in self._groups.values():
            keep_indices.extend(idxs[-n:] if n <= len(idxs) else idxs)
        return self._df.iloc[keep_indices]

    def pipe(self, func, *args, **kwargs):
        """将分组对象传递给函数（对齐 主流库）。"""
        return func(self, *args, **kwargs)

    def sample(
        self,
        n=None,
        frac=None,
        replace: bool = False,
        random_state=None,
        axis: int = 0,
    ) -> "DataFrame":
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
        rows: list = []
        for _key, idxs in self._groups.items():
            size = len(idxs)
            k = n if n is not None else int(round(frac * size))
            if k > size and not replace:
                raise ValueError(
                    "Cannot take a larger sample than population when 'replace=False'"
                )
            if replace:
                picks = rng.choices(range(size), k=k)
            else:
                picks = sorted(rng.sample(range(size), k))
            rows.extend(idxs[p] for p in picks)
        return self._df.iloc[rows]

    def idxmax(self) -> "DataFrame":
        """分组最大值索引。"""
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {}
        for c in other_cols:
            result[c] = []
        for key, idxs in self._groups.items():
            for c in other_cols:
                vals = [
                    (v, i)
                    for i, v in enumerate(self._df[c].iloc[idxs].values)
                    if v is not None
                ]
                if vals:
                    result[c].append(max(vals, key=lambda x: x[0])[1])
                else:
                    result[c].append(None)
        return DataFrame(result)

    def idxmin(self) -> "DataFrame":
        """分组最小值索引。"""
        other_cols = [c for c in self._df._columns if c not in self._by]
        result: Dict[str, list] = {}
        for c in other_cols:
            result[c] = []
        for key, idxs in self._groups.items():
            for c in other_cols:
                vals = [
                    (v, i)
                    for i, v in enumerate(self._df[c].iloc[idxs].values)
                    if v is not None
                ]
                if vals:
                    result[c].append(min(vals, key=lambda x: x[0])[1])
                else:
                    result[c].append(None)
        return DataFrame(result)

    def get_group(self, name) -> "DataFrame":
        """获取指定分组的数据。

        :param name: 分组键
        """
        if isinstance(name, tuple):
            key = name
        else:
            key = (name,)
        idxs = self._groups.get(key, [])
        return self._df.iloc[idxs]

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

        return {_k(k): v for k, v in self._groups.items()}

    def _agg_with_ddof(self, func_name: str, ddof: int) -> "DataFrame":
        """支持 ddof 参数的聚合方法。

        :param func_name: 'std'/'var'/'sem'
        :param ddof: 自由度修正
        """
        other_cols = [
            c
            for c in self._df._columns
            if c not in self._by
            and self._df._inner.get_column(c).dtype in ("int64", "float64")
        ]
        result: Dict[str, list] = {}
        for c in other_cols:
            result[c] = []

        for key, idxs in self._groups.items():
            for c in other_cols:
                vals = [v for v in self._df[c].iloc[idxs].values if v is not None]
                n = len(vals)
                if n <= ddof:
                    result[c].append(None)
                    continue
                m = sum(vals) / n
                variance = sum((x - m) ** 2 for x in vals) / (n - ddof)
                if func_name == "std":
                    result[c].append(variance**0.5)
                elif func_name == "var":
                    result[c].append(variance)
                elif func_name == "sem":
                    result[c].append((variance / n) ** 0.5)
        return DataFrame(result)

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

    def value_counts(
        self, normalize: bool = False, sort: bool = True, ascending: bool = False
    ) -> "DataFrame":
        """逐列分组值计数：结果为 (分组键..., 值) MultiIndex 的 DataFrame (主流库 2.1+ 对齐)。

        :param normalize: True 时输出相对频率
        :param sort: 是否排序
        :param ascending: 升序
        """
        from ..indexes import MultiIndex

        cols = [c for c in self._df._columns if c not in self._by]
        n = self._df._nrows
        vals_all = {c: list(self._df[c].values) for c in cols}
        if len(self._by) == 1:
            if isinstance(self._by[0], (list, tuple)):
                by_vals = list(self._by[0])
            else:
                by_vals = list(self._df[self._by[0]].values)

            def key_fn(i):
                return by_vals[i]
        else:
            by_cols = [list(self._df[c].values) for c in self._by]

            def key_fn(i):
                return tuple(col[i] for col in by_cols)

        per_col = {}
        for c in cols:
            vc = {}
            for i in range(n):
                key = key_fn(i)
                parts = key if isinstance(key, tuple) else (key,)
                if self._dropna and any(p is None for p in parts):
                    continue
                v = vals_all[c][i]
                row = parts + (v is None, v)
                vc[row] = vc.get(row, 0) + 1
            per_col[c] = vc

        all_keys = set()
        for vc in per_col.values():
            all_keys.update(vc.keys())
        if sort and all_keys:
            all_keys = list(all_keys)
            # 稳定排序逐层倒序排，最终首层优先级最高 (字典序)
            for level in range(len(all_keys[0]) - 1, -1, -1):
                try:
                    all_keys.sort(key=lambda t, lv=level: t[lv])
                except TypeError:
                    # 该层类型不可比较时退化为字符串排序
                    all_keys.sort(key=lambda t, lv=level: str(t[lv]))
        else:
            all_keys = list(all_keys)

        if normalize:
            scale = {c: sum(vc.values()) for c, vc in per_col.items()}
            out = {
                c: [(vc.get(t) or 0) / scale[c] if scale[c] else None for t in all_keys]
                for c, vc in per_col.items()
            }
        else:
            out = {c: [vc.get(t) for t in all_keys] for c, vc in per_col.items()}
        names = list(self._by) + [None]
        mi = MultiIndex.from_tuples(all_keys, names=names)
        return DataFrame(out, index=mi)

    def interpolate(self, method: str = "linear", limit=None, **kwargs) -> "DataFrame":
        """分组逐列线性插值 (主流库对齐，仅支持 linear)。

        :param method: 插值方法 (仅 'linear')
        :param limit: 未实现 (签名兼容)
        """
        if method != "linear":
            raise NotImplementedError(f"only method='linear' supported, got {method!r}")
        if limit is not None:
            raise NotImplementedError("limit not supported")
        cols = [c for c in self._df._columns if c not in self._by]
        out = {}
        for c in cols:
            vals = list(self._df[c].values)
            result = list(vals)
            for idxs in self._groups.values():
                nums = [
                    (j, i)
                    for j, i in enumerate(idxs)
                    if vals[i] is not None and isinstance(vals[i], (int, float))
                ]
                for m in range(len(nums) - 1):
                    (j0, i0), (j1, i1) = nums[m], nums[m + 1]
                    gap = j1 - j0
                    if gap <= 1:
                        continue
                    v0, v1 = vals[i0], vals[i1]
                    for j in range(j0 + 1, j1):
                        i = idxs[j]
                        if result[i] is None:
                            frac = (j - j0) / gap
                            result[i] = v0 + (v1 - v0) * frac
            out[c] = result
        return DataFrame(out, index=self._df._index)


# ---------------------------------------------------------------------------
# 索引器
# ---------------------------------------------------------------------------
