# arcloom-inspect

从本地 JSONL 生成无外部脚本、无需服务端的交互式 HTML。安装后执行 `python -m arcloom_inspect results/traces --output results/run.html`。可选 `--run 运行编号` 选择指定运行及其子运行。读取单个文件时只能显示该文件包含的事件。默认只读取指定目录第一层的 jsonl 文件。

打开 HTML 搜索事件名或错误码，按运行过滤，点击父运行或事件详情。按事件计数避免把子运行累计值重复相加。主模型和摘要的已知 Token 分开统计，未知用量保留计数。耗时条比较当前列表的墙钟时间，嵌套运行耗时不可相加。文件保留输入 Trace 的全部字段，仅在受信任的本地环境中保存，不要上传用户数据。运行 `python -m unittest discover -s tests -v` 验证解析、筛选和转义。
