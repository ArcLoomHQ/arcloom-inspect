# arcloom-inspect

将本地 JSONL 轨迹转换为交互式 HTML，查看父子调用、异常和已知 Token 用量。

**Python 3.9+** · [版本 0.1.5](pyproject.toml) · [源码](src/) · [ArcLoom 内核](https://github.com/ArcLoomHQ/arcloom) · [Apache-2.0](LICENSE)

## 安装

在 [ArcLoomHQ](https://github.com/ArcLoomHQ) 下检出以下依赖仓库，与本仓库放在同一级目录。安装命令包含下方示例和测试所需的本地组件。

[arcloom](https://github.com/ArcLoomHQ/arcloom)

激活虚拟环境，在本仓库根目录执行。

```shell
python -m pip install ../arcloom .
```

## 快速开始

用一条模拟模型事件验证用量计算。将以下代码保存到临时目录下的 `demo.py`，用当前环境执行 `python demo.py`。

```python
from arcloom_inspect import summarize

event = {"run_id": "demo", "sequence": 1, "timestamp": "2026-01-01T00:00:00Z",
         "kind": "model_decided", "details": {"input_tokens": 2, "output_tokens": 3}}
row = summarize([event])[0]
print(row["tokens"], row["complete"])
```

预期输出

```text
5 False
```

## 使用说明

0.1.5 要求 `arcloom>=0.1.21,<0.2`。准备上下文时已消费的辅助用量在 `context_built` 和 `context_rejected` 都计入 `auxiliary`。当前读取 `budget.auxiliary_usage` 的总数，旧日志没有这个字段时读取 `summary_model`。同时存在时只计算一次。分享视图只保留这三项非负整数，分别是输入、输出和缺失用量次数。主模型定价仍单独计算。

`export_review(events, state, authorize=...)` 要求应用显式授权后才返回可导出的审阅对象。状态只保留历史条数，原始请求、答复、异常文本和自定义插件字段均不复制。该方法不删除调用方原有的日志和快照。

缺失已调度模型的终态、缺失子运行文件或缺失子运行结束记录会在 issues 中标出。单文件导出可能缺少子轨迹，建议传入同一批运行的目录。

`monitor(rows, max_ms=..., max_failure_rate=...)` 汇总当前样本的 P95 延迟与失败比例，返回本地预警列表。totals 支持输入、输出、缓存输入三档每百万价格。没有缓存拆分数据的三档请求会列为未定价。不要将估算金额当成服务商账单。

### 用量核对与分享

命令行默认生成去除原始内容、替换运行标识的报告。只有受信任的本地复查才使用 `--private`。`public_view(events)` 按白名单保留计数，`compare(left, right)` 检查两次运行首次行为分歧，`totals(rows, rates)` 按模型的每百万输入和输出单价汇总已知费用，缺失用量和价格分别记录。旧日志若缺少终态或模型结算会标为不完整。

从本地 JSONL 生成无外部脚本、无需服务端的交互式 HTML。安装后执行 `python -m arcloom_inspect results/traces --output results/run.html`。可选 `--run 运行编号` 选择指定运行及其子运行。读取单个文件时只能显示该文件包含的事件。默认只读取指定目录第一层的 jsonl 文件。

打开 HTML 搜索事件名或错误码，按运行过滤，点击父运行或事件详情。按事件计数避免把子运行累计值重复相加。主模型和摘要的已知 Token 分开统计，未知用量保留计数。耗时条比较当前列表的墙钟时间，嵌套运行耗时不可相加。文件保留输入 Trace 的全部字段，仅在受信任的本地环境中保存，不要上传用户数据。

### 两次运行并排核对

`from arcloom_inspect.comparison import render_pair` 后，传入两组只包含同一任务各一次运行的事件，调用 `render_pair(left, right, authorize=check)` 返回离线 HTML。按顺序核对决策、工具、状态、输入输出用量，可在事件详情中提供 `evidence_id`、`result_sha256`、`cost_units`。只显示差异类别，不展示原值。未记录字段的对比结果保持未知。这里不会调用模型、工具或恢复写入。[对照测试](tests/test_comparison.py)

## 测试与验证

在仓库根目录运行[测试用例](tests/)。

```shell
python -m unittest discover -s tests -v
```

上面的快速示例和回归测试不需要远程模型凭据。提交问题时请附上 Python 版本、最小输入和预期结果，并删去本地凭据与用户数据。

## 许可证

本项目采用 [Apache License 2.0](LICENSE)，SPDX 标识为 `Apache-2.0`。
