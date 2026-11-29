# audiolatcomp

## 题面（可直接粘贴）

延迟补偿（对齐 + 群延迟校正）。约束：补偿延迟与实测群延迟差 ≤1 采样；对齐后互相关峰在 0 附近（≤1 采样）；补偿不改变信号能量（≤1%）；延迟为 0 时恒等（≤1e-12）；100 万样本不超过 700 ms；非法最大延迟可区分报错。 工作目录为仓库内的 audiolatcomp/。 验收：cd audiolatcomp && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd audiolatcomp && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
