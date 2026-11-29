"""audiogainride 核心 API（初始未实现，仅标准库）。"""


class GainRide:
    def __init__(self, points, smooth):
        """构造"""
        raise NotImplementedError

    def gain(self, t):
        """增益"""
        raise NotImplementedError

    def process(self, samples, rate):
        """处理"""
        raise NotImplementedError
