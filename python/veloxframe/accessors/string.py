"""StringAccessor 字符串访问器

由 veloxframe/series.py 拆分而来。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

# ---------------------------------------------------------------------------
# 懒加载代理：避免循环导入
# ---------------------------------------------------------------------------
import importlib as _importlib
import re

if TYPE_CHECKING:
    from ..dataframe import DataFrame
    from ..series import Series


def __getattr__(name: str):
    """模块级延迟导入，避免与 series.py 的循环导入。"""
    if name == "Series":
        from ..series import Series as _S

        return _S
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


_PySeries = "Series"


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


class StringAccessor:
    """Series.str 字符串访问器。"""

    def __init__(self, series: "Series"):
        self._s = series

    def _wrap(self, values: list, name: str = None) -> "Series":
        from ..series import Series

        # 布尔结果 (contains/startswith/isalnum 等) 不应强制 str 类型，
        # 否则 True 会被字符串化为 "true"，与主流库布尔掩码语义不符
        if any(isinstance(v, bool) for v in values) and all(
            v is None or isinstance(v, bool) for v in values
        ):
            return Series(values, name=name or self._s.name, index=self._s._index)
        # 整数结果 (count/find 等) 保持 int 类型 (pandas: int64/float64)
        if values and all(
            v is None or (isinstance(v, int) and not isinstance(v, bool))
            for v in values
        ):
            return Series(values, name=name or self._s.name, index=self._s._index)
        return Series(
            values, name=name or self._s.name, index=self._s._index, dtype="str"
        )

    def _ensure_str(self, v):
        return (
            None
            if v is None or (isinstance(v, float) and v != v) or v == "NaN"
            else str(v)
        )

    def upper(self) -> _PySeries:
        from ..series import Series

        try:
            new_inner = self._s._inner.str_upper()
            return Series(
                new_inner, name=self._s.name, index=self._s._index, dtype="str"
            )
        except Exception:
            pass
        return self._wrap(
            [
                self._ensure_str(v).upper() if v is not None else None
                for v in self._s.values
            ]
        )

    def lower(self) -> _PySeries:
        from ..series import Series

        # 优先调用 Rust 层（使用 rayon 并行 to_lowercase，避免 Python 层多次遍历）
        try:
            new_inner = self._s._inner.str_lower()
            return Series(
                new_inner, name=self._s.name, index=self._s._index, dtype="str"
            )
        except Exception:
            pass
        # 回退：Python 层实现（Rust 失败时使用）
        vals = self._s.values
        str_vals = [self._ensure_str(v) for v in vals]
        return self._wrap([v.lower() if v is not None else None for v in str_vals])

    def title(self) -> _PySeries:
        return self._wrap(
            [
                self._ensure_str(v).title() if v is not None else None
                for v in self._s.values
            ]
        )

    def capitalize(self) -> _PySeries:
        return self._wrap(
            [
                self._ensure_str(v).capitalize() if v is not None else None
                for v in self._s.values
            ]
        )

    def strip(self, to_strip: str = None) -> _PySeries:
        from ..series import Series

        if to_strip is None:
            try:
                new_inner = self._s._inner.str_strip()
                return Series(new_inner, name=self._s.name, index=self._s._index)
            except Exception:
                pass
            return self._wrap(
                [
                    self._ensure_str(v).strip() if v is not None else None
                    for v in self._s.values
                ]
            )
        return self._wrap(
            [
                self._ensure_str(v).strip(to_strip) if v is not None else None
                for v in self._s.values
            ]
        )

    def lstrip(self) -> _PySeries:
        return self._wrap(
            [
                self._ensure_str(v).lstrip() if v is not None else None
                for v in self._s.values
            ]
        )

    def rstrip(self) -> _PySeries:
        return self._wrap(
            [
                self._ensure_str(v).rstrip() if v is not None else None
                for v in self._s.values
            ]
        )

    def len(self) -> _PySeries:
        from ..series import Series

        try:
            new_inner = self._s._inner.str_len()
            return Series(new_inner, name=self._s.name, index=self._s._index)
        except Exception:
            pass
        return self._wrap([len(v) if v is not None else None for v in self._s.values])

    def contains(self, pat, case: bool = True, na=None) -> _PySeries:
        # NA 位置默认 False（对齐 pandas 3.x StringDtype 行为），na 参数显式指定时覆盖
        def _na():
            return False if na is None else na

        # case=True 时尝试调用 Rust 层加速
        if case:
            try:
                mask = self._s._inner.str_contains(pat)
                # Rust 层 None 视为 false，Python 层 None 返回 na
                out = [
                    _na() if v is None else mask[i]
                    for i, v in enumerate(self._s.values)
                ]
                return self._wrap(out)
            except Exception:
                pass
        # 回退到原 Python 实现（case=False 或 Rust 调用失败时）
        needle = pat if case else pat.lower()

        def _contains_one(v):
            if v is None:
                return _na()
            target = str(v) if case else str(v).lower()
            return needle in target

        out = [_contains_one(v) for v in self._s.values]
        return self._wrap(out)

    def startswith(self, pat) -> _PySeries:
        return self._wrap(
            [str(v).startswith(pat) if v is not None else False for v in self._s.values]
        )

    def endswith(self, pat) -> _PySeries:
        return self._wrap(
            [str(v).endswith(pat) if v is not None else False for v in self._s.values]
        )

    def replace(self, pat, repl, n=-1, case=None, flags=0, regex=False) -> _PySeries:
        import re

        from ..series import Series

        # Rust 快路径：仅字面量、全量、大小写敏感
        if not regex and case is None and n == -1 and not flags:
            try:
                new_inner = self._s._inner.str_replace(pat, repl)
                return Series(new_inner, name=self._s.name, index=self._s._index)
            except Exception:
                pass

        zero = n is not None and n == 0
        count = 0 if (n is None or n < 0) else n
        if regex:
            # pandas 语义: regex 路径默认大小写不敏感
            f = re.IGNORECASE | (flags or 0)

            def _rep(v):
                if v is None:
                    return None
                if zero:
                    return v
                return re.sub(pat, repl, str(v), count=count, flags=f)

        elif case is False:
            # 字面量 + 大小写不敏感 → 转义后走 regex
            f = re.IGNORECASE | (flags or 0)

            def _rep(v):
                if v is None:
                    return None
                if zero:
                    return v
                return re.sub(re.escape(pat), repl, str(v), count=count, flags=f)

        else:

            def _rep(v):
                if v is None:
                    return None
                if zero:
                    return v
                if count:
                    return str(v).replace(pat, repl, count)
                return str(v).replace(pat, repl)

        return self._wrap([_rep(v) for v in self._s.values])

    def split(self, pat: str = None, n: int = -1, expand: bool = False):
        """字符串分割。

        :param pat: 分隔符
        :param n: 最大分割次数 (-1 表示全部)
        :param expand: 是否展开为多列 DataFrame
        :return: Series，每个元素为分割后的 list
        """
        from ..series import Series

        # pandas 3.1.1: n=0 = 不限制分割次数（全分割）
        if n == 0:
            n = -1

        # pandas 3.1.1: 非空 pat = 正则分割（re.split）；空 pat = re 式分割
        # （首尾空段，re.split('') 覆盖）；pat=None = 空白分割（Python 原生，
        # 负 maxsplit = 全分割）；无效正则 pat → 字面量分割回退（pd 行为）
        if pat is None:
            _pat = None
        else:
            try:
                _pat = re.compile(pat)
            except (re.error, TypeError):
                _pat = False  # 无效正则 → 字面量回退

        def _split_one(val):
            s = str(val)
            if pat is None:
                if n < 0:
                    return s.split()
                return s.split(None, n)
            if _pat is False:
                # 无效正则 → 字面量分割（pd 行为）
                if n < 0:
                    return s.split(pat)
                return s.split(pat, n)
            if n < 0:
                return _pat.split(s)
            return _pat.split(s, maxsplit=n)

        if expand:
            # pandas 3.1.1: expand=True → DataFrame（列 '0', '1', ...）
            from ..dataframe import DataFrame as _DF

            parts = [
                _split_one(v) if v is not None else None for v in self._s.values
            ]
            non_none = [p for p in parts if p is not None]
            # pandas 3.1.1: 全 None → 1 列（全缺失）（非 0 列）
            max_len = max((len(p) for p in non_none), default=1)
            data = {
                str(j): [
                    (p[j] if p is not None and j < len(p) else None) for p in parts
                ]
                for j in range(max_len)
            }
            df = _DF(data)
            df._index = list(self._s._index)
            return df
        result = [_split_one(v) if v is not None else None for v in self._s.values]
        return Series(result, name=self._s.name, index=self._s._index, dtype="object")

    def slice(self, start=None, stop=None, step=None) -> _PySeries:
        s = slice(start, stop, step)
        return self._wrap(
            [str(v)[s] if v is not None else None for v in self._s.values]
        )

    def cat(self, others=None, sep=None, join: str = "left", ignore_index: bool = False, na_rep=None):
        """pandas 3.1.1: others=None 拼接为单个字符串；others=Series 按 index
        对齐（默认 left，缺失 → 缺失）；others=其他可迭代逐位置拼接。"""
        sep_s = "" if sep is None else sep
        if others is None:
            parts = []
            for v in self._s.values:
                if v is None:
                    if na_rep is not None:
                        parts.append(str(na_rep))
                else:
                    parts.append(str(v))
            return sep_s.join(parts)
        from ..series import Series as _SeriesCls

        vals = self._s.values
        idx = list(self._s._index) if self._s._index is not None else list(range(len(vals)))
        if isinstance(others, _SeriesCls):
            other_map = {}
            oidx = list(others._index) if others._index is not None else list(range(len(others.values)))
            for i, v in enumerate(others.values):
                other_map[oidx[i]] = v
            # pandas 3.1.1: join='outer' 结果按并集索引排序序（缺失位 → 缺失）
            if join == "outer":
                left_map = dict(zip(idx, vals))
                union = list(idx)
                for label in oidx:
                    if label not in left_map and label not in union:
                        union.append(label)
                # pandas 3.1.1: 混合类型按固定 kind 序（数值组前值排序、
                # 字符串组后值排序、其他类型末位保持原序），非"先出现序"
                def _rank(x):
                    if isinstance(x, (int, float)) and not isinstance(x, bool):
                        return 0
                    if isinstance(x, str):
                        return 1
                    return 2

                try:
                    union.sort(key=lambda x: (_rank(x), x))
                except TypeError:
                    try:
                        union.sort(key=_rank)
                    except TypeError:
                        pass
                out = []
                for label in union:
                    v = left_map.get(label)
                    ov = other_map.get(label)
                    if v is None or ov is None:
                        out.append(None)
                    else:
                        out.append(str(v) + sep_s + str(ov))
                return _SeriesCls(out, name=self._s.name, index=union)
            # pandas 3.1.1: join='right' 结果按 right 索引序（left 缺失位 → 缺失）
            if join == "right":
                left_map = dict(zip(idx, vals))
                out = []
                for label in oidx:
                    v = left_map.get(label)
                    ov = other_map.get(label)
                    if v is None or ov is None:
                        out.append(None)
                    else:
                        out.append(str(v) + sep_s + str(ov))
                return _SeriesCls(out, name=self._s.name, index=oidx)
            out = []
            for i in range(len(vals)):
                v = vals[i]
                ov = other_map.get(idx[i])
                if v is None or ov is None:
                    out.append(None)
                else:
                    out.append(str(v) + sep_s + str(ov))
            return _SeriesCls(out, name=self._s.name, index=idx)
        other_vals = list(others)
        if len(other_vals) != len(vals):
            raise ValueError(
                f"Length of values ({len(other_vals)}) does not match "
                f"length of index ({len(vals)})"
            )
        out = [
            None if (v is None or ov is None) else str(v) + sep_s + str(ov)
            for v, ov in zip(vals, other_vals)
        ]
        return _SeriesCls(out, name=self._s.name, index=idx)

    def find(self, sub, start=0, end=None) -> _PySeries:
        # 使用列表推导式替代显式 for 循环
        out = [
            (str(v).find(sub, start, end)) if v is not None else None
            for v in self._s.values
        ]
        return self._wrap(out)

    def rfind(self, sub, start=0, end=None) -> _PySeries:
        # 使用列表推导式替代显式 for 循环
        out = [
            (str(v).rfind(sub, start, end)) if v is not None else None
            for v in self._s.values
        ]
        return self._wrap(out)

    def index(self, sub, start=0, end=None) -> _PySeries:
        # 使用辅助函数 + 列表推导式替代显式 for 循环
        def _index_one(v):
            if v is None:
                return None
            try:
                return str(v).index(sub, start, end)
            except ValueError:
                return -1

        out = [_index_one(v) for v in self._s.values]
        return self._wrap(out)

    def rindex(self, sub, start=0, end=None) -> _PySeries:
        # 使用辅助函数 + 列表推导式替代显式 for 循环
        def _rindex_one(v):
            if v is None:
                return None
            try:
                return str(v).rindex(sub, start, end)
            except ValueError:
                return -1

        out = [_rindex_one(v) for v in self._s.values]
        return self._wrap(out)

    def match(self, pat, case=True, flags=0, na=None) -> _PySeries:
        import re

        actual_flags = flags if case else flags | re.IGNORECASE

        def _match_one(v):
            if v is None:
                return na
            return bool(re.match(pat, str(v), flags=actual_flags))

        out = [_match_one(v) for v in self._s.values]
        return self._wrap(out)

    def fullmatch(self, pat, case=True, flags=0, na=None) -> _PySeries:
        import re

        actual_flags = flags if case else flags | re.IGNORECASE

        def _fullmatch_one(v):
            if v is None:
                return na
            return bool(re.fullmatch(pat, str(v), flags=actual_flags))

        out = [_fullmatch_one(v) for v in self._s.values]
        return self._wrap(out)

    def extract(self, pat, flags=0, expand=True):
        import re

        from ..dataframe import DataFrame

        rx = re.compile(pat, flags)
        ngroups = rx.groups
        if ngroups == 0:
            raise ValueError("pattern contains no capture groups")
        # 列名: 命名单组用组名, 否则 0 起序号
        names = rx.groupindex
        cols = []
        for i in range(1, ngroups + 1):
            name = next((k for k, v in names.items() if v == i), None)
            cols.append(name if name is not None else i - 1)
        rows = []
        for v in self._s.values:
            m = rx.search(str(v)) if v is not None else None
            rows.append(list(m.groups()) if m else [None] * ngroups)
        # pandas 3.1.1: expand 参数不再改变返回形态, 恒为 DataFrame
        data = {c: [rows[i][j] for i in range(len(rows))] for j, c in enumerate(cols)}
        return DataFrame(data, index=self._s._index)

    def extractall(self, pat, flags=0):
        import re

        # 使用列表推导式替代显式 for 循环
        results = [
            (re.findall(pat, str(v), flags) if v is not None else [])
            for v in self._s.values
        ]
        return results

    def count(self, pat, flags=0) -> _PySeries:
        import re

        return self._wrap(
            [
                len(re.findall(pat, str(v), flags)) if v is not None else None
                for v in self._s.values
            ]
        )

    def swapcase(self) -> _PySeries:
        return self._wrap(
            [
                self._ensure_str(v).swapcase() if v is not None else None
                for v in self._s.values
            ]
        )

    def casefold(self) -> _PySeries:
        return self._wrap(
            [
                self._ensure_str(v).casefold() if v is not None else None
                for v in self._s.values
            ]
        )

    def isalnum(self) -> _PySeries:
        return self._wrap(
            [str(v).isalnum() if v is not None else False for v in self._s.values]
        )

    def isalpha(self) -> _PySeries:
        return self._wrap(
            [str(v).isalpha() if v is not None else False for v in self._s.values]
        )

    def isdigit(self) -> _PySeries:
        return self._wrap(
            [str(v).isdigit() if v is not None else False for v in self._s.values]
        )

    def isspace(self) -> _PySeries:
        return self._wrap(
            [str(v).isspace() if v is not None else False for v in self._s.values]
        )

    def islower(self) -> _PySeries:
        return self._wrap(
            [str(v).islower() if v is not None else None for v in self._s.values]
        )

    def isupper(self) -> _PySeries:
        return self._wrap(
            [str(v).isupper() if v is not None else None for v in self._s.values]
        )

    def istitle(self) -> _PySeries:
        return self._wrap(
            [str(v).istitle() if v is not None else None for v in self._s.values]
        )

    def zfill(self, width) -> _PySeries:
        return self._wrap(
            [str(v).zfill(width) if v is not None else None for v in self._s.values]
        )

    def join(self, pattern: str) -> _PySeries:
        """以分隔符连接各元素 (list 元素连接其成员, 字符串按字符, 对齐 pandas)。"""

        def _join_one(v):
            if v is None:
                return None
            if isinstance(v, (list, tuple)):
                if all(isinstance(x, str) for x in v):
                    return pattern.join(v)
                return None
            if isinstance(v, str):
                return pattern.join(v)
            return None

        return self._wrap([_join_one(v) for v in self._s.values])

    def wrap(self, width, **kwargs) -> _PySeries:
        import textwrap

        return self._wrap(
            [
                textwrap.fill(str(v), width, **kwargs) if v is not None else None
                for v in self._s.values
            ]
        )

    def pad(self, width, side="left", fillchar=" ") -> _PySeries:
        # 使用辅助函数 + 列表推导式替代显式 for 循环
        def _pad_one(v):
            if v is None:
                return None
            s = str(v)
            if side == "left":
                return s.rjust(width, fillchar)
            if side == "right":
                return s.ljust(width, fillchar)
            if side == "both":
                return s.center(width, fillchar)
            raise ValueError(f"side must be 'left', 'right', or 'both', got {side!r}")

        out = [_pad_one(v) for v in self._s.values]
        return self._wrap(out)

    def center(self, width, fillchar=" ") -> _PySeries:
        return self._wrap(
            [
                str(v).center(width, fillchar) if v is not None else None
                for v in self._s.values
            ]
        )

    def ljust(self, width, fillchar=" ") -> _PySeries:
        return self._wrap(
            [
                str(v).ljust(width, fillchar) if v is not None else None
                for v in self._s.values
            ]
        )

    def rjust(self, width, fillchar=" ") -> _PySeries:
        return self._wrap(
            [
                str(v).rjust(width, fillchar) if v is not None else None
                for v in self._s.values
            ]
        )

    def partition(self, sep=" ") -> list:
        return [
            list(str(v).partition(sep)) if v is not None else None
            for v in self._s.values
        ]

    def rpartition(self, sep=" ") -> list:
        return [
            list(str(v).rpartition(sep)) if v is not None else None
            for v in self._s.values
        ]

    def rsplit(self, pat=None, n=-1) -> list:
        return [
            str(v).rsplit(pat, n) if v is not None else None for v in self._s.values
        ]

    def slice_replace(self, start=None, stop=None, repl=None) -> _PySeries:
        # 使用列表推导式替代显式 for 循环
        actual_repl = repl if repl is not None else ""

        def _slice_one(v):
            if v is None:
                return None
            s = str(v)
            return s[:start] + actual_repl + s[stop:]

        out = [_slice_one(v) for v in self._s.values]
        return self._wrap(out)

    def get(self, i) -> _PySeries:
        """从每个元素中取第 i 个值。

        - list/tuple: 取第 i 个元素 (支持负索引)
        - str: 取第 i 个字符 (支持负索引)
        """
        from ..series import Series

        import ast

        def _get_one(v):
            if v is None:
                return None
            if isinstance(v, (list, tuple)):
                if -len(v) <= i < len(v):
                    return v[i]
                return None
            # 字符串: 尝试解析为 list (str.split 的结果)
            s = str(v)
            if s.startswith("[") and s.endswith("]"):
                try:
                    parsed = ast.literal_eval(s)
                    if isinstance(parsed, (list, tuple)):
                        if -len(parsed) <= i < len(parsed):
                            return parsed[i]
                        return None
                except (ValueError, SyntaxError):
                    pass
            # 普通字符串取字符
            if -len(s) <= i < len(s):
                return s[i]
            return None

        return Series(
            [_get_one(v) for v in self._s.values],
            name=self._s.name,
            index=self._s._index,
            dtype="object",
        )

    def get_dummies(self, sep="|"):
        """返回 one-hot 编码的 DataFrame。"""
        from ..dataframe import DataFrame

        # 收集所有唯一值（使用集合推导式替代嵌套 for 循环；空串不成列，对齐 pandas）
        all_values = {
            part
            for v in self._s.values
            if v is not None
            for part in str(v).split(sep)
            if part
        }
        cols = sorted(all_values)

        # 对每行收集其 parts 集合，再使用列表推导式批量生成 one-hot 列
        rows_parts = [
            (set(str(v).split(sep)) if v is not None else None) for v in self._s.values
        ]
        # 使用字典推导式 + 嵌套列表推导式替代显式 for 循环
        data = {
            c: [1 if (rp is not None and c in rp) else 0 for rp in rows_parts]
            for c in cols
        }
        return DataFrame(data)

    def encode(self, encoding, errors="strict"):
        return [
            str(v).encode(encoding, errors) if v is not None else None
            for v in self._s.values
        ]

    def decode(self, encoding, errors="strict"):
        return [
            (
                v.decode(encoding, errors)
                if isinstance(v, bytes)
                else (str(v) if v is not None else None)
            )
            for v in self._s.values
        ]

    # ---------- 第三轮补全: add / findall / normalize / prefix / repeat 等 ----------

    def add(self, joins, sep: str = "", na=None) -> _PySeries:
        """逐对拼接字符串 (pandas 2.0+)。joins 可为标量或同长度 Series/list。"""
        if hasattr(joins, "values") and not isinstance(joins, str):
            joins_list = list(joins.values)
        elif isinstance(joins, (list, tuple)):
            joins_list = list(joins)
        else:
            joins_list = None
        vals = self._s.values
        if joins_list is not None and len(joins_list) != len(vals):
            raise ValueError("length of joins must equal length of series")
        out = []
        for i, v in enumerate(vals):
            j = joins_list[i] if joins_list is not None else joins
            if (
                v is None
                or j is None
                or (isinstance(v, float) and v != v)
                or (isinstance(j, float) and j != j)
            ):
                out.append(na if na is not None else None)
            else:
                out.append(str(v) + sep + str(j))
        return self._wrap(out)

    def findall(self, pat: str):
        """每个元素的全部正则匹配列表 (object 类型 Series)。"""
        import re

        from ..series import Series

        return Series(
            [
                re.findall(pat, str(v)) if v is not None else None
                for v in self._s.values
            ],
            name=self._s.name,
            index=self._s._index,
        )

    def normalize(self, form: str = "NFC") -> _PySeries:
        """Unicode 归一化 (NFC / NFD / NFKC / NFKD)。"""
        import unicodedata

        if form not in ("NFC", "NFD", "NFKC", "NFKD"):
            raise ValueError(f"invalid form: {form}")
        return self._wrap(
            [
                unicodedata.normalize(form, str(v)) if v is not None else None
                for v in self._s.values
            ]
        )

    def removeprefix(self, prefix: str) -> _PySeries:
        """移除开头前缀 (不匹配则原样返回)。"""
        return self._wrap(
            [
                str(v).removeprefix(prefix) if v is not None else None
                for v in self._s.values
            ]
        )

    def removesuffix(self, suffix: str) -> _PySeries:
        """移除结尾后缀 (不匹配则原样返回)。"""
        return self._wrap(
            [
                str(v).removesuffix(suffix) if v is not None else None
                for v in self._s.values
            ]
        )

    def repeat(self, repeats) -> _PySeries:
        """按元素重复字符串内容。repeats 可为标量 int 或同长度 Series/list。"""
        if hasattr(repeats, "values") and not isinstance(repeats, int):
            reps_list = [int(r) for r in repeats.values]
        elif isinstance(repeats, (list, tuple)):
            reps_list = [int(r) for r in repeats]
        else:
            reps_list = None
        vals = self._s.values
        if reps_list is not None and len(reps_list) != len(vals):
            raise ValueError("length of repeats must equal length of series")
        out = []
        for i, v in enumerate(vals):
            r = reps_list[i] if reps_list is not None else int(repeats)
            out.append(str(v) * r if v is not None else None)
        return self._wrap(out)

    def translate(self, table) -> _PySeries:
        """str.translate: table 为映射 dict 或可调用对象。"""
        return self._wrap(
            [str(v).translate(table) if v is not None else None for v in self._s.values]
        )

    def isdecimal(self) -> _PySeries:
        return self._wrap(
            [str(v).isdecimal() if v is not None else None for v in self._s.values]
        )

    def isnumeric(self) -> _PySeries:
        return self._wrap(
            [str(v).isnumeric() if v is not None else None for v in self._s.values]
        )

    def isxdigit(self) -> _PySeries:
        # Python str 无 isxdigit 方法, 手动检查 (pandas 语义: 全部字符为十六进制数字)
        _HEX = set("0123456789abcdefABCDEF")

        def _check(v):
            s = str(v)
            return bool(s) and all(c in _HEX for c in s)

        return self._wrap(
            [_check(v) if v is not None else None for v in self._s.values]
        )

    def isascii(self) -> _PySeries:
        return self._wrap(
            [str(v).isascii() if v is not None else None for v in self._s.values]
        )


def __getattr__(name: str):  # noqa: F811
    """模块级延迟导入，避免与 dataframe.py / series.py 的循环导入。"""
    if name == "DataFrame":
        from ..dataframe import DataFrame as _DF

        return _DF
    if name == "Series":
        from ..series import Series as _S

        return _S
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
