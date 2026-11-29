"""audiotape 核心 API（初始未实现，仅标准库）。"""


class Tape:
    def __init__(self, rate, drive, hf_hz):
        """构造"""
        raise NotImplementedError

    def curve(self, x, rising):
        """磁滞曲线"""
        raise NotImplementedError

    def process(self, samples):
        """处理"""
        raise NotImplementedError
