"""Grouper：groupby 分组键描述符 (对齐 pandas 3.x 签名)。

pandas 3.1.1 实测语义（2026-11）：

- 签名简化为 ``(key=None, level=None, freq=None, sort=False, dropna=True)``
- ``Grouper(key='k')`` → 按列 k 的值分组；列缺失抛 ``KeyError: The grouper name k is not found``
- ``Grouper(freq='D')`` → 按时间频率分组（内部为 TimeGrouper，需 datetime 索引）
- ``repr`` 形如 ``Grouper(key='k', sort=False, dropna=True)``
"""

from __future__ import annotations

from typing import Any


class Grouper:
    """分组键描述符，作为 ``groupby(by=...)`` 的元素使用。"""

    def __init__(
        self,
        key: Any = None,
        level: Any = None,
        freq: Any = None,
        sort: bool = False,
        dropna: bool = True,
    ) -> None:
        self.key = key
        self.level = level
        self.freq = freq
        self.sort = sort
        self.dropna = dropna

    def __repr__(self) -> str:
        parts: list[str] = []
        if self.key is not None:
            parts.append(f"key={self.key!r}")
        if self.level is not None:
            parts.append(f"level={self.level!r}")
        if self.freq is not None:
            parts.append(f"freq={self.freq!r}")
        parts.append(f"sort={self.sort}")
        parts.append(f"dropna={self.dropna}")
        return f"Grouper({', '.join(parts)})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Grouper):
            return NotImplemented
        return (self.key, self.level, self.freq, self.sort, self.dropna) == (
            other.key,
            other.level,
            other.freq,
            other.sort,
            other.dropna,
        )

    def __hash__(self) -> int:
        k = self.key
        if k is not None and not isinstance(k, (str, int, float, tuple)):
            k = tuple(k)
        return hash((k, self.level, self.freq, self.sort, self.dropna))


def _check_grouper_level(g: "Grouper") -> None:
    """校验 Grouper(level=...)（对齐 pandas 3.1.1 实测语义）。

    - pandas 3.x 不再允许 level=None（空 Grouper 无效）；
    - level 必须是非负整数；
    - veloxframe 只有单级索引（无 MultiIndex），仅 level=0 有效。
    """
    level = g.level
    if not isinstance(level, int) or isinstance(level, bool):
        raise ValueError(f"The level {level} is not valid")
    if level != 0:
        raise ValueError(f"The level {level} is not valid")


def _split_items(by) -> list:
    """把 by 参数拆成元素列表（str/Grouper/Series 视为单元素）。"""
    if by is None:
        return []
    if isinstance(by, (str, Grouper)) or not isinstance(by, (list, tuple)):
        return [by]
    return list(by)


def _resolve_one(g: Any, has_column: Any) -> list:
    """解析单个 Grouper 元素为普通列名列表。

    :param has_column: 列存在性检查回调 (name) -> bool；Series 侧传名字匹配回调
    """
    if g.freq is not None:
        raise NotImplementedError(
            "Grouper(freq=...) 时间频率分组仅支持单个 Grouper（不含 level、不与其他键混合）"
        )
    if g.key is not None:
        keys = [g.key] if isinstance(g.key, str) else list(g.key)
        for k in keys:
            if not has_column(k):
                raise KeyError(f"The grouper name {k} is not found")
        return keys
    if g.level is not None:
        raise NotImplementedError("Grouper(level=...) 索引层级分组尚未实现")
    raise NotImplementedError("Grouper() 无 key/level/freq 的索引分组尚未实现")


def resolve_groupers(df: Any, by: Any) -> Any:
    """解析 ``DataFrame.groupby(by=...)`` 中的 Grouper 元素为普通列名。"""
    if by is None:
        return None
    columns = getattr(df, "_columns", None)
    resolved: list = []
    for g in _split_items(by):
        if isinstance(g, Grouper):
            resolved.extend(_resolve_one(g, lambda k: k in columns))
        else:
            resolved.append(g)
    return resolved


def resolve_series_groupers(s: Any, by: Any) -> Any:
    """解析 ``Series.groupby(by=...)`` 中的 Grouper 元素。

    Series 无列上下文：``Grouper(key=...)`` 仅在 key 等于 Series 自身名时
    有效（按自身值分组，返回逐行键值列表）。
    """
    if by is None:
        return None
    name = getattr(s, "name", None)
    values = list(getattr(s, "values", []))
    for g in _split_items(by):
        if not isinstance(g, Grouper):
            continue
        if g.freq is not None:
            raise NotImplementedError(
                "Grouper(freq=...) 时间频率分组需要 resample 支持，尚未实现"
            )
        if g.key is not None:
            keys = [g.key] if isinstance(g.key, str) else list(g.key)
            for k in keys:
                if k != name:
                    raise KeyError(f"The grouper name {k} is not found")
            return values
        if g.level is not None:
            raise NotImplementedError("Grouper(level=...) 索引层级分组尚未实现")
        raise NotImplementedError("Grouper() 无 key/level/freq 的索引分组尚未实现")
    return by
