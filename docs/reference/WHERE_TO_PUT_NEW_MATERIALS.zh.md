---
type: guide
title: "新增材料放置指南"
status: ready
created: 2026-06-27
updated: 2026-10-29
tags:
  - material-intake
  - repository-maintenance
sensitivity: public
exportable_to:
  - public_template
---

<p align="right">
  <a href="WHERE_TO_PUT_NEW_MATERIALS.md">English</a> | <strong>中文</strong>
</p>

# 新增材料放置指南

## Agent Summary

本指南说明 ReSearchOS 新材料应该放在哪里。核心规则是：原始材料、派生知识、决策、认知模型、人物、工作流、当前上下文、导出和模板是不同层级，不要混用。你自己的材料放进 clone 里被 Git 忽略的 `personal_vault/`，它用同样的分层目录。私人、在投、未公开或敏感材料可以在那里分析，但不能放进本仓库 受跟踪的文件。

## 自己的材料放进 `personal_vault/`

你自己的卡片放在 `personal_vault/`，这是 clone 里一个被 Git 忽略的文件夹；下面的分层路径都相对于它，例如论文笔记放进 `personal_vault/01_knowledge/`，当前状态放进 `personal_vault/06_active_context/`。仓库根目录下的分层目录存放本仓库 自己的说明和虚构示例，不要把你的材料放在那里。含有真实材料的 clone 不要推送到公开远程仓库；想给库做版本管理，就另建一个没有公开远程的私人仓库副本。建库步骤见[用户手册第 2 节](../user-manual.zh.md#2-第-2-步建好你自己的库)。

## 一句话规则

原始材料留在原处，即仓库之外的本地来源目录，卡片记下它的路径；本仓库 里的 `corpus/` 保持为空。放在临时位置的原件（下载目录、聊天附件、临时文件夹）第一次读时就复制进 `personal_vault/corpus/`，因为临时位置会被清掉。派生知识进入 `01_knowledge/`；判断和取舍进入 `02_decisions/`；可复用认知进入 `03_cognition/`；人物上下文进入 `04_people/`；流程进入 `05_workflows/`；当前状态进入 `06_active_context/`；经安全导出复查后才进入 `08_exports/`；模板进入 `09_templates/`。

## 放置表

| 材料 | 放置位置 | 边界 |
| --- | --- | --- |
| 原始 PDF、slides、文档、网页导出 | 仓库之外的本地来源目录；卡片记下路径 | 不当作已确认记忆。 |
| 论文笔记、材料摘要、项目事实 | `01_knowledge/` | 保留来源链接。 |
| 研究身份摘要；方向摘要 | `00_identity/research-identity.md`；`01_knowledge/capsules/` | 助手最先读的第一层入口页；只链到卡片，不写卡片里没有的内容。 |
| 取舍、确认、被拒方案 | `02_decisions/` | 涉及人物或策略时默认敏感。 |
| mental model、heuristic、写作原则 | `03_cognition/`；思维模型放 `03_cognition/mental_models/` | 只有反复有用或已确认后才沉淀。 |
| 风格卡：你怎么写作、审稿、写申请、做图和报告、带学生 | `03_cognition/style/<任务>.md`，每类任务一张 | 助手先读对应的那一张；它写的是你怎么做研究，所以由助手起草，你同意后才写。 |
| 审稿意见、基金申请、学术邮件、给学生的反馈 | `06_active_context/reviews/`、`grants/` 或 `messages/`；反馈放 `04_people/feedback/` | 从 `09_templates/basic/` 里的 `review.zh.md`、`grant.zh.md`、`message.zh.md` 或 `feedback.zh.md` 开始；那里还有 `style.zh.md` 和 `mental-model.zh.md`。 |
| 你的边界：从不交给助手的材料、对外不说的事、对 AI 工具的规定、谁来点头 | `00_identity/boundaries.md` | 从 `09_templates/basic/boundaries.zh.md` 开始；对外的任务先读它。 |
| 哪些成果能对外引用，每项成果里谁做了什么 | `01_knowledge/papers/outputs-index.md`；`01_knowledge/papers/author-roles.md` | 从 `outputs-index.zh.md` 和 `author-roles.zh.md` 开始；写论文和申请到 evidence 档时读。 |
| 人物或合作者卡片 | `04_people/` | 受跟踪的 starter 文件只放虚构或公开安全示例。 |
| 可复用工作流或 SOP | `05_workflows/` | 保持通用，不写单个私人项目全历史。 |
| 当前任务、待确认问题、交接 | `06_active_context/` | 短期操作状态，不是完整历史。 |
| 一次具体 PPT、会议、申请、分析或 revision 工作产物 | 工作期：`06_active_context/`；结束后：`07_archive/task_artifacts/` | 先提炼长期内容；只有完整过程有独立价值时才归档。 |
| 公开安全 demo 或上下文包 | `08_exports/` | 必须通过安全导出边界。 |
| 模板、提示词、数据契约 | `09_templates/` | 模板中不要填入敏感真实数据。 |

## 私人和在投材料

ReSearchOS 可以在 `personal_vault/` 里处理私人、在投、审稿中和未公开材料。由这些材料生成的卡片默认标为 `local_only` 或 `not_exportable`，除非用户明确解锁公开边界。不要把真实材料提交到本仓库。

一次性工作产物应遵循[阶段性派生工作产物生命周期](../../05_workflows/research_management/derived-work-artifact-lifecycle.zh.md)。把文件移入 archive 不会改变其敏感级别，也不构成公开许可。

## 与人共享的项目文件夹

Overleaf 项目、GitHub 仓库和共享网盘会同步出去：现在可能只有你看得到，以后合作者、学生或审稿人也可能看到，删掉的文件还留在它们的历史里。所以按「将来谁可能看到」来放，而不是按「现在谁看得到」。项目文件夹只放构建成品要用的东西：源文件、图、脚本、来源表、核对清单和最终文件。对人的看法、合作打算、经费和没公开的想法写进 `personal_vault/`，即使这件事是在项目文件夹里开始做的；项目的 README 只留一行指向它的卡。文件自己写着「私人」或者含对别人的评价时，不提交、不推送到共享的项目里，先指出来再问。

## 更新一件正在推进的事：一张卡，一个当前状态

1. 一件事只用一张卡，卡里只有一个「当前状态」：在哪一步，哪些决定仍然有效，下一步做什么。有了进展就改写这一节、`updated` 的日期，以及 Agent Summary 里写着旧状态的那句，不追加「11 月 2 日状态」这样的日期段。
2. 每一轮的经过压成「经过」里的一行：日期、做了什么、定了什么。细节留在项目自己的文件和历史里。
3. 人物卡只记关于这个人的事实，加一行指向这件事的卡，不重复它的状态。
4. 精简只去重复，例如复述下面各节的摘要、被后来的交接取代的交接。事实、决定和判断块引用的内容都留着；被判断引用的卡不改名、不挪位置。

## 当新材料变成新类别时

不要因为出现一种新材料，就直接创建新的顶层目录或 dashboard tab。如果邮件、外部调研论文、审稿任务、预算、算力、数据集权限等类别开始反复出现，并且需要自己的生命周期，请先读 `05_workflows/research_management/asset-type-extension-workflow.md` 和 `09_templates/data_contracts/researchos-extension-contract-v1.md`。

当这个类别有重复记录、稳定字段、关系连接、确认需求或资源分配影响时，才走扩展流程。否则继续作为普通 M1 材料接入。

## 不确定时

1. 原始材料保留原位。
2. 先建立一条小型 M1 登记。
3. 标明敏感性和导出边界。
4. 判断这个材料回答什么问题。
5. 把派生笔记放到正确层级。
6. 不确定判断保持候选。
