"""audiolatcomp 核心实现：延迟估计（互相关）+ 延迟补偿（对齐 / 群延迟校正）。

仅使用 Python 标准库。

语义约定：
- ``latency(a, b)`` 返回 b 相对 a 的延迟（采样数，int）。
  若 ``b[n] == a[n - d]``（b 比 a 晚 d 个采样），则返回 ``d``；
  b 比 a 早则返回负值。
- ``compensate(x, lag)`` 消除 ``lag`` 个采样的延迟：
  ``compensate(b, latency(a, b))`` 与 ``a`` 对齐（互相关峰移到 0 附近）。
  输出长度与输入相同，平移空出的位置补 0，因此不改变信号能量
  （被移出边界的样本除外）；``lag == 0`` 时为恒等操作。
"""

import math
from itertools import islice
from operator import mul

__all__ = ["LatComp"]


class _MaxLag(int):
    """``max_lag()`` 返回值的类型（int 子类）。

    它就是一个普通的 int，可以比较、运算；但把它放进布尔上下文
    （例如 ``if lc.max_lag():``）属于非法最大延迟用法，会抛出
    可区分的 ``ValueError``。
    """

    def __bool__(self):
        raise ValueError(
            "非法最大延迟用法：max_lag() 的返回值不能用作布尔值，"
            "请显式与整数比较（例如 max_lag() > 0）"
        )


def _as_finite_floats(samples, name):
    """把输入校验并转换为有限 float 列表；非法输入抛 ValueError。"""
    try:
        vals = list(samples)
    except TypeError:
        raise ValueError("%s 必须是数值序列" % name) from None
    out = []
    for v in vals:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError("%s 含有非数值元素: %r" % (name, v))
        if not math.isfinite(v):
            raise ValueError("%s 含有非有限数值（NaN/Inf）: %r" % (name, v))
        out.append(float(v))
    return out


class LatComp:
    """延迟补偿器：估计两路信号间的延迟并对齐。"""

    def __init__(self, max_lag):
        """构造。``max_lag`` 必须是非负 int，否则抛 ValueError（可区分报错）。"""
        if isinstance(max_lag, bool) or not isinstance(max_lag, int):
            raise ValueError("非法最大延迟：max_lag 必须是非负整数, 得到 %r" % (max_lag,))
        if max_lag < 0:
            raise ValueError("非法最大延迟：max_lag 必须是非负整数, 得到 %r" % (max_lag,))
        self._max_lag = int(max_lag)

    def max_lag(self):
        """返回配置的最大延迟（int）。"""
        return _MaxLag(self._max_lag)

    def latency(self, a, b):
        """估计 b 相对 a 的延迟（int，单位：采样）。

        在 [-max_lag, max_lag] 内做互相关，取峰值对应的延迟。
        长度不一致、空信号或含 NaN/Inf 时抛 ValueError。
        """
        a = _as_finite_floats(a, "a")
        b = _as_finite_floats(b, "b")
        if len(a) != len(b):
            raise ValueError("a 与 b 长度必须一致: %d != %d" % (len(a), len(b)))
        n = len(a)
        if n == 0:
            raise ValueError("信号不能为空")
        ml = self._max_lag
        if ml > n - 1:
            ml = n - 1
        best_lag = 0
        best_val = None
        # corr(lag) = sum_n a[n] * b[n + lag]，峰值处 lag 即 b 相对 a 的延迟。
        # 内层用 map(mul, ...) + sum，全部在 C 层完成，保证大信号下的速度。
        for lag in range(-ml, ml + 1):
            if lag >= 0:
                c = sum(map(mul, a, islice(b, lag, None)))
            else:
                c = sum(map(mul, islice(a, -lag, None), b))
            if best_val is None or c > best_val:  # 严格大于 => 结果确定
                best_val = c
                best_lag = lag
        return best_lag

    def compensate(self, samples, lag):
        """补偿（消除）``lag`` 个采样的延迟，返回等长的新 list[float]。

        lag > 0：信号整体前移 lag 个采样（末尾补 0）；
        lag < 0：信号整体后移 -lag 个采样（开头补 0）；
        lag == 0：恒等（逐值相等）。
        |lag| 超过 max_lag 或 lag 非整数时抛 ValueError。
        不修改输入序列。
        """
        if isinstance(lag, bool) or not isinstance(lag, (int, float)):
            raise ValueError("lag 必须是整数, 得到 %r" % (lag,))
        if isinstance(lag, float):
            if not math.isfinite(lag) or not lag.is_integer():
                raise ValueError("lag 必须是整数, 得到 %r" % (lag,))
            lag = int(lag)
        if abs(lag) > self._max_lag:
            raise ValueError(
                "补偿延迟 %d 超出最大延迟 %d" % (lag, self._max_lag)
            )
        xs = _as_finite_floats(samples, "samples")
        n = len(xs)
        if lag == 0 or n == 0:
            return xs
        if lag > 0:
            k = lag if lag < n else n
            return xs[k:] + [0.0] * k
        k = -lag if -lag < n else n
        return [0.0] * k + xs[: n - k]
