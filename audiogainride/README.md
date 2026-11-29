# audiogainride

## 题面（可直接粘贴）

增益自动化（分段曲线 + 平滑）。约束：增益曲线分段线性且在节点处精确（≤1e-9）；节点值按 dB 插值到线性域后平滑（一阶导连续，≤1e-6）；越界按端点保持；增益变化率不超过上限（无爆音）；10 万次求值不超过 200 ms；非法节点可区分报错。 工作目录为仓库内的 audiogainride/。 验收：cd audiogainride && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd audiogainride && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
