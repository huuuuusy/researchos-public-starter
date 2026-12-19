<p align="right">
  <a href="browser-smoke-checklist.md">English</a> | <strong>中文</strong>
</p>

# 冒烟检查清单

发布前，在本仓库的一份干净副本里运行下面的命令，确认它展示的是示例数据，而不是非公开内容。本仓库没有 Dashboard；`ros` 和 Agent 客户端是唯一入口。

| 范围 | 操作 | 通过标准 |
| --- | --- | --- |
| 演示 | 运行 `python3 scripts/ros_demo.py` 与 `python3 scripts/ros_demo.py --lang zh-CN`。 | 两次都以「接下来」结束，输出与 README 动图和首次上手说明一致；第 5 步只显示计划中的改动并说明未写入；仓库里什么都不改。 |
| 今日 | 运行 `python3 scripts/ros.py --root examples/scheduler-demo-zh today`。 | 「今日」「待判断」和末行只列虚构承诺。 |
| 启动 | 运行 `python3 scripts/start_researchos.py`。 | 报告 `runtime: copy_only` 和 `cancel: unsupported`；不启动任何 provider、服务或命令。 |
| 扩展 | 运行 `python3 scripts/manage_extensions.py list`。 | 随附示例显示为未安装，并说明不联网、不写入长期记忆。 |
| 边界 | 阅读以上命令的输出。 | 不出现私人路径、密钥、真实人物或非公开项目状态。 |

只要出现真实敏感内容、本地路径、API key 或非公开项目状态，就停止发布，回到安全导出审查。
