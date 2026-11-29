"""audiogainride 核心 API（仅使用 Python 标准库）。

实现要点
--------
* 节点 ``(时间秒, 增益 dB)`` 必须严格按时间递增；构造时把 dB 值按
  ``10 ** (dB / 20)`` 转换到线性域。
* :meth:`GainRide.gain` 在节点之间做线性插值，因此曲线分段线性，且在
  节点处取到节点对应的线性增益（误差为浮点舍入量级）。越界按首/末
  节点保持。
* :meth:`GainRide.process` 按采样率把采样点映射到时间轴，并对逐样本
  的目标增益做一阶指数平滑（时间常数 ``smooth`` 秒）。由于目标增益
  连续、平滑器状态也连续，输出增益的一阶导数连续，不会产生爆音；
  可选的 ``max_rate`` 参数再叠加一道变化率限幅。
* 非法输入（节点缺失/乱序/非有限值、负平滑时间、负采样率、NaN 样本
  等）统一抛出 :class:`ValueError`。
"""

import bisect
import math

__all__ = ["GainRide", "gainride_new"]


def gainride_new(*args, **kwargs):
    """显式报错的占位构造器。

    该名字不是有效的构造入口——构造 :class:`GainRide` 必须给出合法的
    ``points`` 与 ``smooth``。保留此函数是为了让误用者得到明确的
    :class:`ValueError` 而不是 ``NameError``。
    """
    raise ValueError("gainride_new() is not a valid constructor; use GainRide(points, smooth)")


def _real(value):
    """把有限的实数转换成 float；拒绝 bool、字符串、NaN、inf。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("expected a finite real number, got %r" % (value,))
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("expected a finite real number, got %r" % (value,))
    return result


class GainRide:
    """分段线性增益曲线 + 平滑处理。"""

    def __init__(self, points, smooth):
        """构造。

        :param points: ``(time_seconds, gain_db)`` 的可迭代对象，时间严格
            递增，至少包含一个节点。
        :param smooth: 平滑时间常数（秒），须为有限非负数；0 表示不平滑。
        """
        try:
            raw_points = list(points)
        except TypeError:
            raise ValueError("points must be an iterable of (time, db) pairs") from None

        if not raw_points:
            raise ValueError("points must contain at least one node")

        times = []
        gains_lin = []
        for node in raw_points:
            if isinstance(node, (str, bytes)):
                raise ValueError("invalid node: %r" % (node,))
            try:
                pair = tuple(node)
            except TypeError:
                raise ValueError("invalid node: %r" % (node,)) from None
            if len(pair) != 2:
                raise ValueError("node must be a (time, db) pair: %r" % (node,))
            t = _real(pair[0])
            db = _real(pair[1])
            if times and t <= times[-1]:
                raise ValueError("node times must be strictly increasing")
            try:
                lin = 10.0 ** (db * 0.05)
            except OverflowError:
                raise ValueError("gain in dB is too large: %r" % (db,)) from None
            if not math.isfinite(lin):
                raise ValueError("gain in dB is out of range: %r" % (db,))
            times.append(t)
            gains_lin.append(lin)

        smooth_value = _real(smooth)
        if smooth_value < 0.0:
            raise ValueError("smooth must be non-negative")

        # 拷贝节点，避免调用方之后修改传入列表影响结果。
        self._times = tuple(times)
        self._gains = tuple(gains_lin)
        self._smooth = smooth_value

    # ------------------------------------------------------------------
    # 曲线
    # ------------------------------------------------------------------
    def gain(self, t):
        """返回 ``t`` 时刻的线性增益（分段线性插值，越界按端点保持）。"""
        t = _real(t)
        times = self._times
        if t <= times[0]:
            return self._gains[0]
        if t >= times[-1]:
            return self._gains[-1]
        i = bisect.bisect_right(times, t) - 1
        if t == times[i]:
            return self._gains[i]
        t0 = times[i]
        t1 = times[i + 1]
        frac = (t - t0) / (t1 - t0)
        g0 = self._gains[i]
        return g0 + (self._gains[i + 1] - g0) * frac

    def slope(self, t, max_rate=None):
        """返回 ``t`` 时刻增益曲线的斜率（线性增益 / 秒）。

        区间内部取所在线段的斜率；恰好在节点上时取右侧线段（末端节点取
        左侧线段）；曲线之外为 0。给出 ``max_rate`` 时结果被限制在
        ``[-max_rate, max_rate]`` 内。
        """
        t = _real(t)
        times = self._times
        if len(times) < 2:
            result = 0.0
        elif t < times[0] or t > times[-1]:
            result = 0.0
        else:
            if t >= times[-1]:
                i = len(times) - 2
            else:
                i = bisect.bisect_right(times, t) - 1
                if i >= len(times) - 1:
                    i = len(times) - 2
            result = (self._gains[i + 1] - self._gains[i]) / (
                times[i + 1] - times[i]
            )
        if max_rate is not None:
            limit = _real(max_rate)
            if limit < 0.0:
                raise ValueError("max_rate must be non-negative")
            if result > limit:
                result = limit
            elif result < -limit:
                result = -limit
        return result

    # ------------------------------------------------------------------
    # 处理
    # ------------------------------------------------------------------
    def process(self, samples, rate, max_rate=None):
        """按 ``rate`` 逐样本施加增益，返回新的 ``list[float]``。

        ``smooth`` 作为一阶平滑的时间常数（秒）。``max_rate``（线性增益
        每秒）为可选的变化率上限；给出时逐样本限制增益变化量。
        """
        rate = _real(rate)
        if rate <= 0.0:
            raise ValueError("rate must be positive")

        limit = None
        if max_rate is not None:
            limit = _real(max_rate)
            if limit < 0.0:
                raise ValueError("max_rate must be non-negative")
            max_step = limit / rate
        else:
            max_step = None

        try:
            values = list(samples)
        except TypeError:
            raise ValueError("samples must be an iterable") from None

        tau = self._smooth
        if tau > 0.0:
            alpha = 1.0 - math.exp(-1.0 / (tau * rate))
            if alpha > 1.0:
                alpha = 1.0
        else:
            alpha = 1.0

        dt = 1.0 / rate
        # 从曲线起点状态出发，避免开头出现无谓的过渡。
        state = self.gain(0.0)
        limited = state
        out = []
        for index, value in enumerate(values):
            sample = _real(value)
            target = self.gain(index * dt)
            if alpha >= 1.0:
                state = target
            else:
                state += (target - state) * alpha
            if max_step is not None:
                if state > limited + max_step:
                    state = limited + max_step
                elif state < limited - max_step:
                    state = limited - max_step
            limited = state
            out.append(sample * state)
        return out
