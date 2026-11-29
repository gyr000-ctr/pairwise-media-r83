"""audiolatcomp 核心 API（初始未实现，仅标准库）。"""


class LatComp:
    def __init__(self, max_lag):
        """构造"""
        raise NotImplementedError

    def latency(self, a, b):
        """估计延迟"""
        raise NotImplementedError

    def compensate(self, samples, lag):
        """补偿"""
        raise NotImplementedError
