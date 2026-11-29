"""audiotape 核心 API（仅标准库）。

磁带饱和仿真，信号链为：

    输入 -> 驱动(drive) -> 磁滞饱和曲线 -> 一阶高频滚降(LPF) -> 补偿增益 -> 输出

约束：
  * 饱和曲线为磁滞回线：上升支/下降支均严格单调、过 (0, 0)、有界于 [-1, 1]，
    且两支不重合（差值可测）；
  * 高频滚降为一阶低通，``response(f)`` 给出解析幅频响应
    ``1 / sqrt(1 + (f/hf_hz)^2)``；
  * 补偿增益使参考基频幅度保持（误差 <=1%）；
  * 全零输入精确回到剩磁 0；
  * 非法参数分别抛出可区分的 ValueError / TypeError。
"""

import math

__all__ = ["Tape"]

_tanh = math.tanh
_sqrt = math.sqrt
_isfinite = math.isfinite
_pi = math.pi
_hypot = math.hypot
_cos = math.cos
_sin = math.sin


class Tape:
    # 磁滞回线两支系数：0 < k_down < k_up <= 1，保证有界且严格单调。
    _K_UP = 0.97
    _K_DOWN = 0.91

    def __init__(self, rate, drive, hf_hz):
        """构造磁带仿真器。

        参数
        ----
        rate: int
            采样率（Hz），必须为正整数。
        drive: float
            饱和驱动量，必须为正的有限实数。
        hf_hz: float
            一阶低通截止频率（Hz），必须为正的有限实数。
        """
        if isinstance(rate, bool) or not isinstance(rate, int):
            raise TypeError("rate must be a positive integer sample rate")
        if rate <= 0:
            raise ValueError("rate must be a positive integer sample rate")

        if isinstance(drive, bool) or not isinstance(drive, (int, float)):
            raise TypeError("drive must be a positive finite number")
        if not _isfinite(drive) or drive <= 0:
            raise ValueError("drive must be a positive finite number")

        if isinstance(hf_hz, bool) or not isinstance(hf_hz, (int, float)):
            raise TypeError("hf_hz must be a positive finite number")
        if not _isfinite(hf_hz) or hf_hz <= 0:
            raise ValueError("hf_hz must be a positive finite number")

        self._rate = rate
        self._drive = float(drive)
        self._hf = float(hf_hz)

        # 一阶低通：双线性变换 + 截止频率预畸变。
        # H(s) = 1/(1 + s/wc),  w = tan(pi*hf/rate)
        # H(z) = (b0 + b1 z^-1) / (1 - a1 z^-1), b0 = b1 = w/(1+w),
        # a1 = (1-w)/(1+w)，直流增益恰为 1。
        w = math.tan(_pi * self._hf / rate)
        self._b0 = w / (1.0 + w)
        self._a1 = (1.0 - w) / (1.0 + w)

        self._gain = self._calibrate()

    # ------------------------------------------------------------------ #
    # 磁滞曲线
    # ------------------------------------------------------------------ #
    def curve(self, x, rising):
        """磁滞饱和曲线（静态，不含驱动量）。

        上升支（``rising=True``）与下降支（``rising=False``）均为严格单调
        奇函数、过原点且 |输出| < 1；同一输入下两支输出不重合。
        """
        if isinstance(x, bool) or not isinstance(x, (int, float)):
            raise TypeError("x must be a real number")
        xf = float(x)
        if not _isfinite(xf):
            raise ValueError("x must be finite")
        k = self._K_UP if rising else self._K_DOWN
        return k * _tanh(xf)

    # ------------------------------------------------------------------ #
    # 解析幅频响应
    # ------------------------------------------------------------------ #
    def response(self, f):
        """一阶低通解析幅频响应：``1 / sqrt(1 + (f/hf_hz)^2)``。"""
        if isinstance(f, bool) or not isinstance(f, (int, float)):
            raise TypeError("f must be a real number")
        if not _isfinite(f) or f < 0:
            raise ValueError("f must be a finite non-negative frequency")
        r = float(f) / self._hf
        return 1.0 / _sqrt(1.0 + r * r)

    # ------------------------------------------------------------------ #
    # 处理
    # ------------------------------------------------------------------ #
    def process(self, samples):
        """对样本序列做磁带饱和处理，返回等长 ``list[float]``。

        磁滞支路由相邻样本的变化方向（dx 符号）选择；滤波器从零状态
        启动，因此全零输入精确输出 0.0。
        """
        tanh = _tanh
        ku = self._K_UP
        kd = self._K_DOWN
        drive = self._drive
        b0 = self._b0
        a1 = self._a1
        gain = self._gain

        out = []
        append = out.append

        prev_in = 0.0    # 上一个输入（用于判断走向）
        prev_sat = 0.0   # 滤波器上一个输入
        state = 0.0      # 滤波器状态
        rising = True
        first = True

        for s in samples:
            if isinstance(s, bool) or not isinstance(s, (int, float)):
                raise TypeError("samples must contain real numbers")
            x = float(s)
            if x != x:  # NaN
                raise ValueError("samples must not contain NaN")
            if not _isfinite(x):
                raise ValueError("samples must be finite")

            if first:
                rising = x >= 0.0
                first = False
            elif x > prev_in:
                rising = True
            elif x < prev_in:
                rising = False
            prev_in = x

            sat = (ku if rising else kd) * tanh(drive * x)

            # 一阶 LPF（BLT，b1 == b0）
            v = b0 * sat + b0 * prev_sat + a1 * state
            prev_sat = sat
            state = v

            o = gain * v
            # 安全钳位：饱和曲线本身有界，正常情况下不会触发。
            if o > 1.0:
                o = 1.0
            elif o < -1.0:
                o = -1.0
            append(o)

        return out

    # ------------------------------------------------------------------ #
    # 补偿增益标定
    # ------------------------------------------------------------------ #
    def _calibrate(self):
        """用参考正弦跑完整链路，按基频 DFT 幅度反解单位增益。

        参考频率取最接近 1 kHz、且在整段信号中恰含整数个周期的频率，
        以消除 DFT 频谱泄漏；低采样率时退回奈奎斯特频率的一半。
        """
        n_per = max(8, round(self._rate / min(1000.0, self._rate * 0.25)))
        periods = 8
        skip = 4  # 跳过启动瞬态，只对稳态周期做 DFT
        n = n_per * periods
        step = 2.0 * _pi / n_per  # 每个样本的相位增量，fc = rate / n_per

        tanh = _tanh
        ku = self._K_UP
        kd = self._K_DOWN
        drive = self._drive
        b0 = self._b0
        a1 = self._a1

        prev_in = 0.0
        prev_sat = 0.0
        state = 0.0
        rising = True
        first = True

        sum_c = 0.0
        sum_s = 0.0

        for i in range(n):
            x = math.sin(step * i)
            if first:
                rising = x >= 0.0
                first = False
            elif x > prev_in:
                rising = True
            elif x < prev_in:
                rising = False
            prev_in = x

            sat = (ku if rising else kd) * tanh(drive * x)
            v = b0 * sat + b0 * prev_sat + a1 * state
            prev_sat = sat
            state = v

            if i >= skip * n_per:  # 仅累计稳态样本
                theta = step * i
                sum_c += v * _cos(theta)
                sum_s += v * _sin(theta)

        # 基频幅度（相关法 DFT，2/N 归一化）。
        n_ss = n - skip * n_per
        amplitude = (2.0 / n_ss) * _hypot(sum_c, sum_s)
        return 1.0 / amplitude
