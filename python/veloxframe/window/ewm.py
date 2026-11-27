"""EWM 指数加权

由 veloxframe/series.py 拆分而来。
公式对齐 pandas 3.1.1 (cython/numba 状态机 + 权重公式, 含 comass==1 哨兵分支)。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional, Union

if TYPE_CHECKING:
    from ..dataframe import DataFrame
    from ..series import Series
from typing import Any, Optional, Union


class EWM:
    """指数加权移动窗口 (pandas 3.1.1 对齐)。

    Parameters
    ----------
    series : Series
        输入序列。
    com : float, optional
        质心，alpha = 1/(com+1)。
    span : float, optional
        跨度，alpha = 2/(span+1)。
    halflife : float, optional
        半衰期，alpha = 1 - exp(-ln(2)/halflife)。
    alpha : float, optional
        平滑因子 (0 < alpha <= 1)。
    min_periods : int, default 0
        产生值所需的最少非空观测数。
    adjust : bool, default True
        是否除以衰减调整因子。
    ignore_na : bool, default False
        缺失值是否不计入权重衰减。

    Examples:
        >>> s = Series([1, 2, 3, 4, 5])
        >>> s.ewm(span=3, adjust=False).mean().values
        [1.0, 1.5, 2.25, 3.125, 4.0625]
    """

    def __init__(
        self,
        series,
        com: Optional[float] = None,
        span: Optional[float] = None,
        halflife: Optional[float] = None,
        alpha: Optional[float] = None,
        min_periods: int = 0,
        adjust: bool = True,
        ignore_na: bool = False,
    ):
        import math

        self._s = series
        self._adjust = adjust
        self._ignore_na = ignore_na
        self._min_periods = 1 if min_periods is None else max(int(min_periods), 1)

        # 解析衰减参数 (报错文案与 pandas 3.1.1 逐字一致)
        n_specified = sum(v is not None for v in (com, span, halflife, alpha))
        if n_specified > 1:
            raise ValueError(
                "comass, span, halflife, and alpha are mutually exclusive"
            )
        if com is not None:
            if com < 0:
                raise ValueError("comass must satisfy: comass >= 0")
            comass = float(com)
        elif span is not None:
            if span < 1:
                raise ValueError("span must satisfy: span >= 1")
            comass = (float(span) - 1.0) / 2.0
        elif halflife is not None:
            if halflife <= 0:
                raise ValueError("halflife must satisfy: halflife > 0")
            decay = 1.0 - math.exp(math.log(0.5) / halflife)
            comass = 1.0 / decay - 1.0
        elif alpha is not None:
            if alpha <= 0 or alpha > 1:
                raise ValueError("alpha must satisfy: 0 < alpha <= 1")
            comass = (1.0 - float(alpha)) / float(alpha)
        else:
            raise ValueError("Must pass one of comass, span, halflife, or alpha")

        self._comass = comass
        self._alpha = 1.0 / (1.0 + comass)
        self._beta = 1.0 - self._alpha
        # comass == 1 哨兵 (等价 span=3 / alpha=0.5):
        # pandas 非调整分支改用 new_wt = 1 - old_wt
        self._com_eq_1 = comass == 1.0

    # ---------- mean / sum (cython/numba 状态机) ----------

    def _mean_values(self) -> list:
        values = self._s.values
        n = len(values)
        alpha, beta = self._alpha, self._beta
        mp = self._min_periods
        adjust = self._adjust
        ignore_na = self._ignore_na
        out = [None] * n
        nobs = 0
        weighted = None
        old_wt = 1.0
        for i in range(n):
            v = values[i]
            is_obs = v is not None
            if is_obs:
                nobs += 1
            if weighted is not None:
                if is_obs or not ignore_na:
                    old_wt *= beta
                    if adjust:
                        new_wt = 1.0
                    elif self._com_eq_1:
                        new_wt = 1.0 - old_wt
                    else:
                        new_wt = alpha
                    if is_obs:
                        if weighted != v:
                            weighted = (old_wt * weighted + new_wt * float(v)) / (
                                old_wt + new_wt
                            )
                        if adjust:
                            old_wt += new_wt
                        else:
                            old_wt = 1.0
            elif is_obs:
                weighted = float(v)
            out[i] = weighted if nobs >= mp else None
        return out

    def _sum_values(self) -> list:
        values = self._s.values
        n = len(values)
        beta = self._beta
        mp = self._min_periods
        ignore_na = self._ignore_na
        out = [None] * n
        nobs = 0
        weighted = None
        for i in range(n):
            v = values[i]
            is_obs = v is not None
            if is_obs:
                nobs += 1
            if weighted is not None:
                if is_obs or not ignore_na:
                    weighted *= beta
                    if is_obs:
                        weighted += float(v)
            elif is_obs:
                weighted = float(v)
            out[i] = weighted if nobs >= mp else None
        return out

    # ---------- var / cov / corr (权重公式) ----------

    def _moment_values(self, other_values: list, bias: bool) -> list:
        """逐位置协方差 cov(x, other); other 与 x 相同时即方差。

        adjust=True:  权重 w_k = beta^(i-k) (缺失位照常衰减) 或
                      beta^(有效步数) (ignore_na=True);
                      var = S/(W - W2/W) (bias=False) 或 S/W (bias=True)。
        adjust=False: 递归权重 (旧权重每步乘 beta, 新权重 = alpha;
                      comass==1 时新权重 = 1 - old_wt);
                      权重和不为 1 (缺失间隔) 时归一化后同公式。
        """
        values = self._s.values
        n = len(values)
        beta = self._beta
        mp = self._min_periods
        ignore_na = self._ignore_na
        out = [None] * n

        if self._adjust:
            nobs = 0
            for i in range(n):
                v = values[i]
                if v is not None:
                    nobs += 1
                if nobs < mp or v is None:
                    out[i] = out[i - 1] if i > 0 else None
                    continue
                pairs: list = []
                ws: list = []
                if ignore_na:
                    pairs = [
                        (a, b)
                        for a, b in zip(values[: i + 1], other_values[: i + 1])
                        if a is not None and b is not None
                    ]
                    m = len(pairs)
                    ws = [beta ** (m - 1 - k) for k in range(m)]
                else:
                    for k in range(i + 1):
                        a = values[k]
                        b = other_values[k]
                        if a is not None and b is not None:
                            pairs.append((a, b))
                            ws.append(beta ** (i - k))
                if not pairs:
                    out[i] = out[i - 1] if i > 0 else None
                    continue
                W = sum(ws)
                W2 = sum(w * w for w in ws)
                ma = sum(w * a for w, (a, b) in zip(ws, pairs)) / W
                mb = sum(w * b for w, (a, b) in zip(ws, pairs)) / W
                S = sum(w * (a - ma) * (b - mb) for w, (a, b) in zip(ws, pairs))
                if bias:
                    out[i] = S / W
                else:
                    den = W - W2 / W
                    out[i] = S / den if den > 0 else None
        else:
            ws: list = []
            vals_a: list = []
            vals_b: list = []
            ma = mb = None
            old_wt = 1.0
            nobs = 0
            for i in range(n):
                a = values[i]
                b = other_values[i]
                is_obs = a is not None and b is not None
                if is_obs:
                    nobs += 1
                if ma is not None:
                    if is_obs or not ignore_na:
                        old_wt *= beta
                        ws = [w * beta for w in ws]
                        if is_obs:
                            new_wt = (
                                1.0 - old_wt if self._com_eq_1 else self._alpha
                            )
                            nma = (old_wt * ma + new_wt * float(a)) / (
                                old_wt + new_wt
                            )
                            nmb = (old_wt * mb + new_wt * float(b)) / (
                                old_wt + new_wt
                            )
                            ws.insert(0, new_wt)
                            vals_a.insert(0, float(a))
                            vals_b.insert(0, float(b))
                            ma, mb = nma, nmb
                            old_wt = 1.0
                elif is_obs:
                    ma, mb = float(a), float(b)
                    vals_a = [float(a)]
                    vals_b = [float(b)]
                    ws = [1.0]
                    old_wt = 1.0
                if nobs < mp or ma is None or not is_obs:
                    out[i] = out[i - 1] if i > 0 else None
                    continue
                mass = sum(ws)
                if mass <= 0:
                    out[i] = out[i - 1] if i > 0 else None
                    continue
                if mass != 1.0:
                    ws = [w / mass for w in ws]
                ma2 = sum(w * a for w, a in zip(ws, vals_a))
                mb2 = sum(w * b for w, b in zip(ws, vals_b))
                S = sum(
                    w * (a - ma2) * (b - mb2) for w, a, b in zip(ws, vals_a, vals_b)
                )
                if bias:
                    out[i] = S
                else:
                    W2 = sum(w * w for w in ws)
                    den = 1.0 - W2
                    out[i] = S / den if den > 0 else None
        return out

    # ---------- 公共方法 ----------

    def mean(self):
        """指数加权均值。"""
        return Series(self._mean_values(), name=self._s.name, index=self._s._index)

    def sum(self):
        """指数加权和 (adjust=False 未实现, 与 pandas 3.1.1 一致)。"""
        if not self._adjust:
            raise NotImplementedError(
                "sum is not implemented with adjust=False"
            )
        return Series(self._sum_values(), name=self._s.name, index=self._s._index)

    def var(self, bias: bool = False):
        """指数加权方差。"""
        values = self._s.values
        return Series(
            self._moment_values(values, bias),
            name=self._s.name,
            index=self._s._index,
        )

    def std(self, bias: bool = False):
        """指数加权标准差。"""
        v = self.var(bias=bias)
        return Series(
            [None if x is None else x**0.5 for x in v.values],
            name=self._s.name,
            index=self._s._index,
        )

    def cov(self, other, bias: bool = False):
        """指数加权协方差。

        :param other: 另一个 Series
        :param bias: 是否不做偏差修正
        """
        values_a = self._s.values
        values_b = other.values
        if len(values_a) != len(values_b):
            raise ValueError("lengths must match")
        return Series(
            self._moment_values(values_b, bias),
            name=self._s.name,
            index=self._s._index,
        )

    def corr(self, other, bias: bool = False):
        """指数加权相关系数 (内部用 bias=True 协方差, 与 pandas 3.1.1 一致)。"""
        values_a = self._s.values
        values_b = other.values
        if len(values_a) != len(values_b):
            raise ValueError("lengths must match")
        cy = self._moment_values(values_b, True)
        cx = self._moment_values(values_a, True)
        other_ewm = EWM(
            other,
            com=self._comass,
            min_periods=self._min_periods,
            adjust=self._adjust,
            ignore_na=self._ignore_na,
        )
        cyy = other_ewm._moment_values(values_b, True)
        out = []
        for i in range(len(values_a)):
            vx, vy, c = cx[i], cyy[i], cy[i]
            if vx is None or vy is None or c is None or vx <= 0 or vy <= 0:
                out.append(None)
            else:
                out.append(c / (vx * vy) ** 0.5)
        return Series(out, name=self._s.name, index=self._s._index)

    # ---------- agg ----------

    def agg(self, func, *args, **kwargs):
        """聚合 (函数名列表 -> DataFrame); 可调用对象不支持 (对齐 pandas 3.1.1)。"""
        if callable(func):
            raise NotImplementedError(
                "ExponentialMovingWindow.aggregate does not support arbitrary "
                "callables; supported aggregations are mean, sum, std, var, cov, corr."
            )
        if isinstance(func, (list, tuple)):
            from ..dataframe import DataFrame

            supported = ("mean", "sum", "std", "var", "cov", "corr")
            out = {}
            for f in func:
                if f not in supported:
                    raise NotImplementedError(
                        "ExponentialMovingWindow.aggregate does not support arbitrary "
                        "callables; supported aggregations are mean, sum, std, var, "
                        f"cov, corr. (got {f!r})"
                    )
                res = getattr(self, f)()
                out[str(f)] = res.values
            return DataFrame(out, index=self._s._index)
        raise TypeError(
            f"invalid function for {type(self).__name__}.agg: {func!r}"
        )

    aggregate = agg  # pandas 别名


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
