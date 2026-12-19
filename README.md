# Codex Workflows

让 Codex 根据需求在科研、学习、开发与小说创作之间切换。一个主控按需分工，简单任务直接完成。

| 入口 | 用途 |
| --- | --- |
| [AGENTS.md](AGENTS.md) | 全局协作与任务分流规则，可按段落选用 |
| [codex-orchestrator](skills/codex-orchestrator/SKILL.md) | 多智能体分工、正反证据检索、实验记录、结果比较与论文审计 |
| [fiction-studio](skills/fiction-studio/SKILL.md) | 从主旨和关键场景探索文风，生成可编辑初稿，续写及局部改稿 |

## 如何使用

1. [下载 ZIP](https://github.com/limit-coding/codex-workflows/archive/refs/heads/main.zip) 并解压，或执行 `git clone https://github.com/limit-coding/codex-workflows.git`。
2. 先检查文件，将 `skills/` 下需要的技能目录复制到 `~/.codex/skills/`，保持原目录名。已有同名目录时先比较，避免覆盖自己的修改。只需要小说创作时，单独复制 `fiction-studio` 即可。
3. 将 [AGENTS.md](AGENTS.md) 中对应的段落合并进自己的 `~/.codex/AGENTS.md`，保留个人规则。如果使用自定义技能目录，请同步调整示例路径。
4. 在新会话里用自然语言描述需求，或用 `$fiction-studio` 指定小说创作。模型、账号及计算资源沿用自己的配置。

## 科幻小说试用

> 我想写一个有关记忆所有权的短篇。一个人每天醒来都要把昨天的记忆交给雇主。必须有一场停电和一封寄给昨天的自己的信。你自己探索几种文风，选一版写到结尾，给我可编辑的初稿。

只想看风格时可以说“只试写同一场停电，换三种叙述声音，先别写完”。如果已经手改，可以说“以我刚改过的正文为准，只改最后两段，另存新稿”。

小说技能改编自 MIT 授权的 chinese-novelist-skill，随附原版权与许可。参见[改编依据](skills/fiction-studio/references/sources.md)与[原许可](skills/fiction-studio/LICENSE)。

## 科研和开发

- 例子：“帮我检索这个想法的最强反例，并设计最小验证实验，先不运行。” 或 “检查现有结果能否支持这条结论，不新增训练。”
- Python 工具面向 macOS 和 Linux，建议 Python 3.9 或更新。脚本依赖标准库。运行测试可在仓库根目录执行 `python3 -B -m unittest discover -s skills/codex-orchestrator/tests`。测试使用模拟命令和临时数据。
- 原生子智能体和独立 CLI 执行取决于接收方环境。分享版 CLI 沿用本地模型设置，请先核对版本是否支持所需选项。外部领域技能、GPU Fleet、Slurm 及远端机器均未随包提供。实验工具只做本地记录与核对，主机名为示例。实际资源限制由执行端实施。


## 配套文档

[任务预留与恢复](skills/codex-orchestrator/references/dispatch.md) · [科研流程](skills/codex-orchestrator/references/science.md) · [实验预算](skills/codex-orchestrator/references/runs.md) · [证据记录](skills/codex-orchestrator/references/notebook.md) · [长篇续写与改稿](skills/fiction-studio/references/continuity.md)
