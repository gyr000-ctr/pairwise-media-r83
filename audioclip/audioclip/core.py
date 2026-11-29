"""audioclip 核心 API（仅使用 Python 标准库）。

提供硬削波与软削波，并支持整数倍过采样以抑制非线性引入的混叠：

- 硬削波：输出被严格限制在 ``[-ceiling, ceiling]``。
- 软削波：``ceiling * tanh(x / ceiling)``，单调且以 ``±ceiling`` 为渐近线。
- 过采样：在更高采样率上做削波，再经低通抽取，把混叠能量压回原奈奎斯特带外。
  上采样采用线性插值（零插补 + 三角抗镜像 FIR 的多相实现），
  抽取采用 2L 抽头矩形（boxcar）低通滤波器。
"""

import math

__all__ = ["Clip"]

_VALID_MODES = ("hard", "soft")


def _is_power_of_two(n):
    return isinstance(n, int) and n >= 2 and (n & (n - 1)) == 0


def _naive_dft_complex(samples):
    """纯 Python DFT（O(N^2)），仅在分析短信号时使用。"""
    n = len(samples)
    out = [0j] * n
    two_pi = 2.0 * math.pi
    for k in range(n):
        re = im = 0.0
        wk = two_pi * k / n
        for t, v in enumerate(samples):
            ang = wk * t
            re += v * math.cos(ang)
            im -= v * math.sin(ang)
        out[k] = complex(re, im)
    return out


def _fft(samples):
    """迭代基-2 FFT；长度非 2 的幂时回退到朴素 DFT。"""
    n = len(samples)
    if n == 0:
        return []
    if n & (n - 1):
        return _naive_dft_complex(samples)

    a = [complex(v) for v in samples]
    # 位逆序置换
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            a[i], a[j] = a[j], a[i]

    length = 2
    while length <= n:
        half = length >> 1
        ang = -math.pi / half
        wpr = math.cos(ang)
        wpi = math.sin(ang)
        for start in range(0, n, length):
            wr, wi = 1.0, 0.0
            for k in range(start, start + half):
                tre = wr * a[k + half].real - wi * a[k + half].imag
                tim = wr * a[k + half].imag + wi * a[k + half].real
                a[k + half] = complex(a[k].real - tre, a[k].imag - tim)
                a[k] = complex(a[k].real + tre, a[k].imag + tim)
                nwr = wr * wpr - wi * wpi
                wi = wr * wpi + wi * wpr
                wr = nwr
        length <<= 1
    return a


class Clip:
    """削波器。

    参数:
        mode: ``"hard"`` 或 ``"soft"``。
        ceiling: 削波上限，满足 ``0 < ceiling <= 1``。
        oversample: 过采样倍率，2 的整数次幂且 >= 2（如 2、4、8）。
    """

    def __init__(self, mode, ceiling, oversample):
        if not isinstance(mode, str) or mode not in _VALID_MODES:
            raise ValueError(
                "mode 必须是 'hard' 或 'soft'，收到: %r" % (mode,)
            )
        if isinstance(ceiling, bool) or not isinstance(ceiling, (int, float)):
            raise ValueError("ceiling 必须是数值类型，收到: %r" % (ceiling,))
        if not math.isfinite(ceiling) or not (0.0 < ceiling <= 1.0):
            raise ValueError(
                "ceiling 必须满足 0 < ceiling <= 1，收到: %r" % (ceiling,)
            )
        if not _is_power_of_two(oversample):
            raise ValueError(
                "oversample 必须是 >=2 的 2 的整数次幂，收到: %r" % (oversample,)
            )

        self.mode = mode
        self.ceiling = float(ceiling)
        self.oversample = oversample

    # ------------------------------------------------------------------ #
    # 单样本削波
    # ------------------------------------------------------------------ #
    def clip(self, x):
        """对单个样本削波，返回 float。"""
        if isinstance(x, bool) or not isinstance(x, (int, float)):
            raise ValueError("样本必须是数值类型，收到: %r" % (x,))
        xf = float(x)
        if math.isnan(xf):
            raise ValueError("样本不能为 NaN")
        c = self.ceiling
        if self.mode == "hard":
            if xf > c:
                return c
            if xf < -c:
                return -c
            return xf
        # 软削波：tanh 天然单调、有界；inf 会被 tanh 映射到 ±1
        return c * math.tanh(xf / c)

    # ------------------------------------------------------------------ #
    # 批量处理
    # ------------------------------------------------------------------ #
    def _validate_samples(self, samples):
        """类型 / NaN 校验，返回是否含有 inf。"""
        if not isinstance(samples, (list, tuple)):
            raise ValueError("samples 必须是 list 或 tuple")
        has_inf = False
        for v in samples:
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError("样本必须是数值类型，收到: %r" % (v,))
            fv = float(v)
            if math.isnan(fv):
                raise ValueError("样本不能为 NaN")
            if math.isinf(fv):
                has_inf = True
        return has_inf

    def _clip_value(self, xf):
        c = self.ceiling
        if self.mode == "hard":
            if xf > c:
                return c
            if xf < -c:
                return -c
            return xf
        return c * math.tanh(xf / c)

    def process(self, samples):
        """对整段样本削波，返回等长的新 list（不修改输入）。"""
        has_inf = self._validate_samples(samples)
        n = len(samples)
        if n == 0:
            return []
        L = self.oversample  # 构造器已保证 L >= 2 且为 2 的幂
        c = self.ceiling

        # inf 在线性插值里会产生 0*inf=NaN；仅在确有 inf 时映射为有限大值。
        if has_inf:
            big = 1e100
            x = [big if v == float("inf") else (-big if v == float("-inf") else float(v))
                 for v in samples]
        else:
            x = samples  # 只读使用，不修改输入；与浮点系数相乘后自然得到 float
        # 右移一位的邻居（末端保持），供线性插值使用；只读，不修改输入。
        xp = list(x[1:]) + [x[-1]]

        # 直接构造各多相相位并就地削波，避免分配 NL 长度的交错缓冲。
        # 常用倍率用列表推导（CPython 比手写索引循环更快），其余走通用循环。
        soft = self.mode == "soft"
        tanh = math.tanh
        invc = 1.0 / c
        if soft:
            if L == 4:
                phases = [
                    [c * tanh(a * invc) for a in x],
                    [c * tanh((0.75 * a + 0.25 * b) * invc) for a, b in zip(x, xp)],
                    [c * tanh((0.50 * a + 0.50 * b) * invc) for a, b in zip(x, xp)],
                    [c * tanh((0.25 * a + 0.75 * b) * invc) for a, b in zip(x, xp)],
                ]
            elif L == 2:
                phases = [
                    [c * tanh(a * invc) for a in x],
                    [c * tanh((0.5 * a + 0.5 * b) * invc) for a, b in zip(x, xp)],
                ]
            else:
                phases = [[0.0] * n for _ in range(L)]
                for r in range(L):
                    f = r / L
                    g = 1.0 - f
                    pr = phases[r]
                    for i, (a, b) in enumerate(zip(x, xp)):
                        pr[i] = c * tanh((g * a + f * b) * invc)
        else:
            def hc(v):
                return c if v > c else (-c if v < -c else v)
            if L == 4:
                # 相位 0 直通分支可能保留 int，加类型守卫确保输出 float
                phases = [
                    [c if a > c else (-c if a < -c else (a if type(a) is float else float(a)))
                     for a in x],
                    [hc(0.75 * a + 0.25 * b) for a, b in zip(x, xp)],
                    [hc(0.50 * a + 0.50 * b) for a, b in zip(x, xp)],
                    [hc(0.25 * a + 0.75 * b) for a, b in zip(x, xp)],
                ]
            elif L == 2:
                phases = [
                    [c if a > c else (-c if a < -c else (a if type(a) is float else float(a)))
                     for a in x],
                    [hc(0.5 * a + 0.5 * b) for a, b in zip(x, xp)],
                ]
            else:
                phases = [[0.0] * n for _ in range(L)]
                for r in range(L):
                    f = r / L
                    g = 1.0 - f
                    pr = phases[r]
                    for i, (a, b) in enumerate(zip(x, xp)):
                        pr[i] = hc(g * a + f * b)

        # 2L 抽头矩形低通 + 抽取，窗口 [nL-1, nL+2L-2]，与上采样群延迟对齐。
        out = self._decimate_phases(phases, L)

        if not soft:
            # 数值安全：硬削输出严格不超过上限
            out = [c if v > c else (-c if v < -c else v) for v in out]
        return out

    @staticmethod
    def _decimate_phases(phases, L):
        """对已削波的多相相位做矩形低通 + 抽取，返回低速率长度的 list。"""
        n = len(phases[0])
        if n == 0:
            return []
        # 常用倍率展开（消除内层循环开销），其余倍率走通用路径。
        if L == 2:
            p0, p1 = phases
            out = [0.0] * n
            out[0] = (p0[0] + p1[0] + (p0[1] if n > 1 else 0.0)) / 4.0
            for i in range(1, n - 1):
                out[i] = (p1[i - 1] + p0[i] + p1[i] + p0[i + 1]) / 4.0
            if n > 1:
                i = n - 1
                out[i] = (p1[i - 1] + p0[i] + p1[i]) / 4.0
            return out
        if L == 4:
            p0, p1, p2, p3 = phases
            out = [0.0] * n
            v = p0[0] + p1[0] + p2[0] + p3[0]
            if n > 1:
                v += p0[1] + p1[1] + p2[1]
            out[0] = v / 8.0
            for i in range(1, n - 1):
                out[i] = (p3[i - 1] + p0[i] + p1[i] + p2[i] + p3[i]
                          + p0[i + 1] + p1[i + 1] + p2[i + 1]) / 8.0
            if n > 1:
                i = n - 1
                out[i] = (p3[i - 1] + p0[i] + p1[i] + p2[i] + p3[i]) / 8.0
            return out

        # 通用：窗口 = 上一块相位 L-1 + 本块全部 L 相 + 下一块相位 0..L-2
        prev = [0.0] + phases[L - 1][:-1]
        nxt = [phases[r][1:] + [0.0] for r in range(L - 1)]
        columns = [prev] + phases + nxt
        norm = 1.0 / (2 * L)
        return [sum(row) * norm for row in zip(*columns)]

    # ------------------------------------------------------------------ #
    # 削波比例
    # ------------------------------------------------------------------ #
    def clip_ratio(self, samples):
        """返回样本中超过削波上限的比例（float, [0, 1]）。"""
        self._validate_samples(samples)
        if not samples:
            return 0.0
        c = self.ceiling
        count = 0
        for v in samples:
            if abs(float(v)) > c:
                count += 1
        return count / len(samples)

    @staticmethod
    def analytic_clip_ratio(sigma, ceiling):
        """零均值高斯信号 ``N(0, sigma^2)`` 的理论削波比例。

        ``P(|x| > c) = erfc(c / (sqrt(2) sigma))``。
        """
        if sigma <= 0 or ceiling <= 0:
            raise ValueError("sigma 与 ceiling 必须为正数")
        return math.erfc(ceiling / (math.sqrt(2.0) * sigma))

    # ------------------------------------------------------------------ #
    # 过采样混叠分析（周期/循环滤波，消除块边缘瞬态）
    # ------------------------------------------------------------------ #
    def _circular_upsample(self, x, L):
        n = len(x)
        u = [0.0] * (n * L)
        for i in range(n):
            a = x[i]
            b = x[(i + 1) % n]
            base = i * L
            for r in range(L):
                f = r / L
                u[base + r] = (1.0 - f) * a + f * b
        return u

    def _circular_decimate(self, w, L):
        m = len(w)
        n = m // L
        norm = 1.0 / (2 * L)
        out = [0.0] * n
        for i in range(n):
            start = i * L - 1
            acc = 0.0
            for k in range(2 * L):
                acc += w[(start + k) % m]
            out[i] = acc * norm
        return out

    def aliasing(self, samples=None):
        """过采样相对无过采样的混叠能量比（dB，负值表示过采样更优）。

        对一段整数周期正弦做 DFT，剔除基波的各次奇次谐波所在频点后，
        比较两种处理在基带内的剩余能量::

            10 * log10(E_alias_oversampled / E_alias_no_oversampling)
        """
        if samples is None:
            # 默认强驱动测试信号，保证两种模式都有可测的高次谐波（即可测混叠）：
            # 硬削用 2 倍上限；软削 tanh 需大驱动（取 50 倍上限）才会显著硬饱和。
            size = 2048
            bin_index = 5  # 与 size 互质，折叠频点不会落到谐波格点上
            c = self.ceiling
            drive = 50.0 if self.mode == "soft" else 2.0
            samples = [
                drive * c * math.sin(2.0 * math.pi * bin_index * i / size)
                for i in range(size)
            ]
        else:
            self._validate_samples(samples)
            samples = [float(v) for v in samples]

        n = len(samples)
        if n < 8:
            raise ValueError("混叠分析至少需要 8 个样本")

        # 取不超过 n 的最大 2 的幂，保证基-2 FFT
        size = 1
        while size * 2 <= n:
            size *= 2
        x = samples[:size]

        no_os = [self._clip_value(v) for v in x]

        L = self.oversample
        up = self._circular_upsample(x, L)
        clipped = [self._clip_value(v) for v in up]
        os_path = self._circular_decimate(clipped, L)

        spec_no = _fft(no_os)
        spec_os = _fft(os_path)

        half = size // 2
        # 估计基波频点：取输入谱中最强的非直流分量
        spec_in = _fft(x)
        fund = 1
        best = -1.0
        for k in range(1, half):
            mag = abs(spec_in[k])
            if mag > best:
                best = mag
                fund = k

        harmonics = set()
        h = 1
        while h * fund < half:
            harmonics.add(h * fund)
            h += 2  # 对称削波只产生奇次谐波

        eps = 1e-300
        e_no = 0.0
        e_os = 0.0
        for k in range(1, half):
            if k in harmonics:
                continue
            e_no += abs(spec_no[k]) ** 2
            e_os += abs(spec_os[k]) ** 2

        return 10.0 * math.log10((e_os + eps) / (e_no + eps))
