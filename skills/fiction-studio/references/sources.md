# 科幻小说工作室的改编依据

这是一份本地 Codex 改编版，适合“我提供核心想法和几场必写的戏，你先写出一个有结尾的版本”。以下列出影响实现的六项来源，核查日期为 2026-12-19。项目按公开版本静态检查，未安装或运行第三方服务。

## 改编底本

[PenglongHuang / chinese-novelist-skill](https://github.com/PenglongHuang/chinese-novelist-skill/blob/2d37dee8d548c1ccc34e16eed3aa26ffe531e5ef/SKILL.md#L40-L66) 使用 MIT 许可，原版权与许可保留在 [LICENSE](../LICENSE)。[原规划阶段](https://github.com/PenglongHuang/chinese-novelist-skill/blob/2d37dee8d548c1ccc34e16eed3aa26ffe531e5ef/references/flows/phase2-planning.md#L7-L71) 在确认方向后写两段目标文风样本，首章后再校准。这里保留人物推动情节、用实际段落校准文风、分章续写和成稿检查。重写入口、规划、生成和修订流程，移除强制问答、选模式、每章悬念指标和本地服务。把采样提前到选风格之前，同一个关键时刻试出不同讲述者，允许作者不作选择直接收稿。

## 取用的局部做法

| 来源 | 可核对的机制 | 本地决定 |
|---|---|---|
| [Long-Novel-GPT](https://github.com/MaoXiaoYuZ/Long-Novel-GPT/blob/107c31e54686947a6d00404e332475a60b66e630/readme.md#L17-L30) 和 [DraftWriter](https://github.com/MaoXiaoYuZ/Long-Novel-GPT/blob/107c31e54686947a6d00404e332475a60b66e630/core/draft_writer.py#L12-L35) | 大纲、章节、正文分层，可按选区分块写作 | 长篇才增加规划层，短篇直接写。局部改稿只替换唯一定位的文本 |
| [ArcVellum](https://github.com/o-1717986918/arcvellum/blob/cfb4ff35302fdc201b641ff33186f526067304b1/README.md#L82-L99) | 记录人物、关系、世界规则与提示词版本，区分候选和正式正文 | 保持一个可编辑主稿，把备选和连续性笔记分离。该版本验收案例仅覆盖单场景 |
| [BW448 / novel-writing-skills](https://github.com/bw448/novel-writing-skills/blob/14f8aff056e76393b5b01fbed8bb6f4ed9960aa3/skills/novel-chapter-write/SKILL.md#L39-L80) | 草稿、局部修订、确认定稿分流，[开章前校准风格](https://github.com/bw448/novel-writing-skills/blob/14f8aff056e76393b5b01fbed8bb6f4ed9960aa3/skills/novel-chapter-write/SKILL.md#L139-L182) | 明确局部编辑边界，最新手改比旧风格表优先 |

## 为什么要试写，而不把所有设定问完

[Ippolito 等，Wordcraft，§§6–7](https://arxiv.org/pdf/2211.05030v1#page=8) 的 13 名有出版经历的作者中，有人受工具启发改了原来方向，也有作者难以维持两种叙述声音。把作者明确要求与 Agent 自选细节分开，能让人迅速看出哪里可以替换。

[Mirowski 等，Dramatron，§5.1](https://arxiv.org/pdf/2209.14958v1#page=8) 邀请 15 名戏剧和影视专业人士参与剧本共创。p10 觉得先看整稿再改更简单，p13 偏好逐步生成。这里默认先交可修改稿，同时保留“只构思”和“只试写”的入口。两项研究都没有证明哪种方式生成中文长篇最快或最好。同场多文风试写是本地设计，可按作者反馈取消或改变。
