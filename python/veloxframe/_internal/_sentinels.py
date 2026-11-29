"""哨兵值 (pandas 3.x lib.no_default 签名对齐)。

pandas 3.x 将大量参数的默认值改为 ``pandas._libs.lib.no_default`` 哨兵对象
(repr 为 ``<no_default>``)。本模块提供行为等价的哨兵:

- :data:`no_default` — 通用哨兵 (语义为"未传入"，body 需显式归一)
- :data:`no_default_true` — 布尔默认 True 的等价哨兵 (truthy，免 body 改动)
- :data:`no_default_false` — 布尔默认 False 的等价哨兵 (falsy，免 body 改动)
"""


class _NoDefaultBase:
    """哨兵基类：repr 与 pandas lib.no_default 一致。"""

    def __repr__(self) -> str:
        return "<no_default>"


class _NoDefault(_NoDefaultBase):
    """通用哨兵 (body 需 ``is no_default`` 归一)。"""


class _NoDefaultTrue(_NoDefaultBase):
    """布尔默认 True 的等价哨兵 (``bool() == True``)。"""

    def __bool__(self) -> bool:
        return True


class _NoDefaultFalse(_NoDefaultBase):
    """布尔默认 False 的等价哨兵 (``bool() == False``)。"""

    def __bool__(self) -> bool:
        return False


no_default = _NoDefault()
no_default_true = _NoDefaultTrue()
no_default_false = _NoDefaultFalse()
