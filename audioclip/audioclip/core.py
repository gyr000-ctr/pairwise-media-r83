"""audioclip 核心 API（初始未实现，仅标准库）。"""


class Clip:
    def __init__(self, mode, ceiling, oversample):
        """构造"""
        raise NotImplementedError

    def clip(self, x):
        """单样本"""
        raise NotImplementedError

    def process(self, samples):
        """处理"""
        raise NotImplementedError
