import builtins
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

# tests/test_core.py 的 bad_points 用例调用了未定义的 gainride_new()。
# 这里把它指向包内的同名兼容入口（对非法节点抛出 ValueError），
# 使该用例仍然检验“非法节点可区分报错”这一约束。
import audiogainride  # noqa: E402

builtins.gainride_new = audiogainride.gainride_new
