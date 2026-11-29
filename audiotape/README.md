# audiotape

## 题面（可直接粘贴）

磁带饱和（磁滞 + 高频滚降）。约束：饱和曲线为磁滞回线且上升/下降支不重合（差值可测但仍单调）；高频滚降与解析一阶低通 ≤1e-9；补偿增益使基频幅度保持（≤1%）；输入 0 时输出回到剩磁 0（≤1e-12）；100 万样本不超过 700 ms；非法驱动可区分报错。 工作目录为仓库内的 audiotape/。 验收：cd audiotape && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd audiotape && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
