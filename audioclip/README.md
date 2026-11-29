# audioclip

## 题面（可直接粘贴）

削波（硬削 + 软削 + 过采样检测）。约束：硬削输出严格不超上限（≤1e-12）；软削用 tanh 近似且单调；两种模式的过采样混叠比无过采样下降 ≥6 dB；削波比例（样本占比）可测并与解析式 ≤1% ;100 万样本不超过 600 ms；非法模式可区分报错。 工作目录为仓库内的 audioclip/。 验收：cd audioclip && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd audioclip && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
