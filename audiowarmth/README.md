# audiowarmth

## 题面（可直接粘贴）

温暖感（低频搁架 + 偶次谐波 + 去直流）。约束：低频增益与解析传递函数 ≤1e-9；偶次谐波由平方项生成且无直流（均值 ≤1e-9）；中高频变化 ≤0.3 dB；干湿等功率混合（平方和 1，≤1e-12）；100 万样本不超过 600 ms；非法增益可区分报错。 工作目录为仓库内的 audiowarmth/。 验收：cd audiowarmth && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd audiowarmth && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：音视频处理
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
