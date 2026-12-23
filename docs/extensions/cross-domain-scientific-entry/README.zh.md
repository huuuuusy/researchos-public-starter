---
title: 跨域科研入域
sensitivity: public_safe
status: active
---

<p align="right"><a href="README.md">English</a> | <strong>中文</strong></p>

# 跨域科研入域

## 用途

两个学科的研究者就同一个问题各查一遍，合到一起只谈差异，各自看出自己的问题或判断哪里要改。

## 使用与非目标

答案会决定后面做什么、又有另一个学科的人愿意花时间时使用。它不是文献调研，不替代领域专家，也不能证明谁学会了什么。

## 可用性与一致性

报告中的原型、本仓库和 personal vault 中都有可选的 scoped variants。工作流共享，只有可选的私有 handoff 不同。

## 依赖

需要 `researchos_core`、流程和一页记录。需要真人对方；一个人用只算准备。

## 生命周期

用 `python3 scripts/manage_extensions.py install cross_domain_scientific_entry` 安装；对应的 `disable`、`enable` 或 `uninstall` 动作可以撤回。

## 数据、权限与导出

安装只在本地复制一份已审阅的 manifest，不运行远程代码，也不写长期记忆。来源仍归用户所有；输出在 Review 前都是候选，公开主张需要另行批准。

## 验证

运行 `python3 scripts/validate_task_extensions.py`和该扩展自己的测试。

## 故障恢复

开始前的半页没写，就不事后补，这一轮只算探索。对方中途退出，只留自己那部分。

## 价值与替代

好处是看出一条判断在哪里被用到了没测过的情形。只想了解一个领域时，普通文献调研更简单。

## 退役

用新问题试过以后，两人的问题和适用条件都没有改动，或者回看时改动已经不再用，就退役。

## 过程

1. 开始前，两人各写半页：怎么问、猜什么、什么会改主意。
2. 各查各的，合流时只谈差异，归为三类：改了我的问题、限制了我的结论、仍不同意。
3. 各人确认自己的改动，三到六周后回看哪些还在用。

完整步骤见[流程](../../../05_workflows/research_management/cross-domain-scientific-entry-workflow.zh.md)。没有程序自动运行这些步骤。2.0.0 版替换了原来一个研究者用的流程，还没有用新问题试过。
