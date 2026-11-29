"""audiowarmth: 低频搁架 + 偶次谐波 + 去直流的“温暖感”处理（仅标准库）。

设计
----
* 低频搁架：标准二阶（RBJ）低搁架 biquad，拐点 ``freq``、斜率参数
  Q = 1/√2（Butterworth，无峰值），传递函数
      H(z) = (b0 + b1·z⁻¹ + b2·z⁻²) / (1 + a1·z⁻¹ + a2·z⁻²)
  直流增益为 A² = 10^(gain_db/20)（3 dB → 1.4125…），高频渐近为 1，
  中高频几乎透明。``response(f)`` 返回 |H(e^{jω})|，解析式与逐样本
  滤波使用同一组系数，二者一致到浮点舍入。
* 偶次谐波：对低通后的信号取平方 ``h·u²`` 注入，平方产生直流与二次
  （及更高偶次）谐波，不含基频，故不改变线性幅频。平方项带来的直流随
  整段湿信号均值一并减去，输出直流严格为 0（受浮点舍入限制）。
* 干湿等功率：cd = cos(π/2·mix), cw = sin(π/2·mix)，cd² + cw² = 1。
* mix == 0 时直接返回输入副本（逐位一致，不改变样本）。

所有参数校验失败均抛出 ``ValueError`` 的子类，便于区分具体错误。
"""

import math

_TWO_PI = 2.0 * math.pi
_HALF_PI = 0.5 * math.pi


class WarmthError(ValueError):
    """参数或输入非法（ValueError 子类）。"""


class InvalidRate(WarmthError):
    """采样率非法。"""


class InvalidGain(WarmthError):
    """增益非法。"""


class InvalidFreq(WarmthError):
    """频率非法。"""


class InvalidMix(WarmthError):
    """干湿比非法。"""


class InvalidSamples(WarmthError):
    """样本序列非法。"""


def _real(value, name, exc):
    """校验并返回有限实数。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise exc("%s 必须是实数" % name)
    v = float(value)
    if not math.isfinite(v):
        raise exc("%s 必须是有限值" % name)
    return v


class Warmth:
    def __init__(self, rate, gain_db, freq):
        """构造。

        rate    : 采样率（> 0）
        gain_db : 低频搁架增益（dB，非 0，|gain_db| <= 60）
        freq    : 搁架拐点频率（Hz，0 < freq < rate/2）
        """
        rate_v = _real(rate, "rate", InvalidRate)
        if rate_v <= 0.0:
            raise InvalidRate("rate 必须为正")

        gain_v = _real(gain_db, "gain_db", InvalidGain)
        if gain_v == 0.0:
            raise InvalidGain("gain_db 不能为 0（无效果且无法定义搁架）")

        freq_v = _real(freq, "freq", InvalidFreq)
        if not (0.0 < freq_v < 0.5 * rate_v):
            raise InvalidFreq("freq 必须位于 (0, rate/2)")

        self.rate = rate_v
        self.gain_db = gain_v
        self.freq = freq_v

        # 二阶低搁架（RBJ cookbook），Q = 1/√2。
        a_amp = 10.0 ** (gain_v / 40.0)
        w0 = _TWO_PI * freq_v / rate_v
        cw = math.cos(w0)
        sw = math.sin(w0)
        alpha = sw / (2.0 * (1.0 / math.sqrt(2.0)))
        r = math.sqrt(a_amp)
        b0 = a_amp * ((a_amp + 1.0) - (a_amp - 1.0) * cw + 2.0 * r * alpha)
        b1 = 2.0 * a_amp * ((a_amp - 1.0) - (a_amp + 1.0) * cw)
        b2 = a_amp * ((a_amp + 1.0) - (a_amp - 1.0) * cw - 2.0 * r * alpha)
        a0 = (a_amp + 1.0) + (a_amp - 1.0) * cw + 2.0 * r * alpha
        a1 = -2.0 * ((a_amp - 1.0) + (a_amp + 1.0) * cw)
        a2 = (a_amp + 1.0) + (a_amp - 1.0) * cw - 2.0 * r * alpha
        self._b0 = b0 / a0
        self._b1 = b1 / a0
        self._b2 = b2 / a0
        self._a1 = a1 / a0
        self._a2 = a2 / a0

        # 偶次谐波系数（相对线性增益的较小比例）。
        self._h = 0.1 * (10.0 ** (gain_v / 20.0) - 1.0)

        # 非线性支路的一阶低通系数。
        self._na = -math.expm1(-_TWO_PI * freq_v / rate_v)
        self._nb = 1.0 - self._na

    def response(self, f):
        """线性通路的解析幅频响应 |H(e^{jω})|（返回 float）。"""
        fv = _real(f, "f", InvalidFreq)
        w = _TWO_PI * fv / self.rate
        # z^-1 = e^{-jw}
        c1 = math.cos(w)
        s1 = -math.sin(w)
        c2 = math.cos(2.0 * w)
        s2 = -math.sin(2.0 * w)
        nr = self._b0 + self._b1 * c1 + self._b2 * c2
        ni = self._b1 * s1 + self._b2 * s2
        dr = 1.0 + self._a1 * c1 + self._a2 * c2
        di = self._a1 * s1 + self._a2 * s2
        return math.hypot(nr, ni) / math.hypot(dr, di)

    def process(self, samples, mix):
        """处理样本序列并返回新 list（不修改输入）。

        samples : 实数序列；mix : 干湿比，位于 [0, 1]。
        mix=0 时返回与输入逐位一致的副本；mix=1 时为全湿信号。
        """
        mix_v = _real(mix, "mix", InvalidMix)
        if not (0.0 <= mix_v <= 1.0):
            raise InvalidMix("mix 必须位于 [0, 1]")

        try:
            xs = [float(v) for v in samples]
        except (TypeError, ValueError):
            raise InvalidSamples("samples 必须为实数序列") from None
        if not all(map(math.isfinite, xs)):
            raise InvalidSamples("samples 必须为有限值")

        n = len(xs)
        if n == 0:
            return []
        if mix_v == 0.0:
            # 逐位返回输入副本。
            return xs

        b0 = self._b0
        b1 = self._b1
        b2 = self._b2
        a1 = self._a1
        a2 = self._a2
        na = self._na
        nb = self._nb
        h = self._h

        # 直写 II 型 biquad 状态 + 非线性支路低通状态。
        x1 = x2 = 0.0
        y1 = y2 = 0.0
        u = 0.0
        wet = [0.0] * n
        i = 0
        for x in xs:
            y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            x2 = x1
            x1 = x
            y2 = y1
            y1 = y
            u = nb * u + na * x
            # 线性搁架输出 + 平方项（生成偶次谐波）。
            wet[i] = y + h * u * u
            i += 1

        # 去直流：平方项引入的直流在此被一并移除。
        mean = math.fsum(wet) / n

        cd = math.cos(_HALF_PI * mix_v)
        cw = math.sin(_HALF_PI * mix_v)
        return [cd * x + cw * (w - mean) for x, w in zip(xs, wet)]
