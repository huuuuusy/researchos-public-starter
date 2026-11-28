---
type: workflow
title: "报告与作图"
route: presentation
status: active
sensitivity: public
updated: 2026-11-11
---

<p align="right">
  <a href="talks-and-figures.md">English</a> | <strong>中文</strong>
</p>

# 报告与作图

## Agent Summary

准备学术报告、幻灯片、海报或论文配图时，想让助手帮你定下每一部分该讲什么、并检查它有没有讲到，就用这个工作流。`presentation` 和 `figure_design` 两条路由共用它。它不会给图编造数据，也不能代替你自己看渲染出来的效果。

## 读哪些卡

quick 档读你的作图与报告风格卡 `personal_vault/03_cognition/style/figures-talks.md`。如果你还没写这张卡，助手改读你的研究身份摘要 `personal_vault/00_identity/research-identity.md`。

standard 档再加 `personal_vault/00_identity/research-identity.md`、本工作流、报告或图所讲项目的方向摘要（`personal_vault/01_knowledge/capsules/<项目>.md`），以及方向摘要的表格里为报告或作图列出的卡；做报告时还加上你的边界卡 `personal_vault/00_identity/boundaries.md`（有的话）。

evidence 档不再加卡。助手只打开这些卡的「证据边界」里写明的原件，比如图背后的数据文件或照片的出处，而且只为一个说清楚的问题，例如柱状图上的数值和已发表的表格是否一致。

想知道助手会读你的哪些卡，可以运行 `python3 scripts/plan_context.py presentation --vault personal_vault`（单张图用 `figure_design`）。

## 步骤

先说清听众是谁，他们听完应该记住哪一点。系里的研讨会、面向公众的讲座和学术会议，要讲的那一点通常不一样。下面这些是公开发表的建议里常见的做法，每条都注了出处；它们是起点，不是标准。你的领域或会议另有惯例的，照你的领域来，并把不同之处写进风格卡，风格卡优先于这个工作流。

### 作图

1. 写出这张图要说的那一句话，和撑起这句话的那一组对比：A 对 B、前对后、某个条件对它的基线。要比的两样东西并排放，能共用一根坐标轴就共用。一张图要两句话才说得清，就拆成两张图，或者一张图加一张表（Rougier 等，2014，第 2、4 条）。
2. 按图要说明的东西选材料。证据，比如一个结果、一次观察、一个失败案例，用真实材料：真实的帧、测量值、田野点照片、扫描页，在图注里写明出处。机制，比如一个方法或一个过程怎样运作，用示意图。有真东西的地方不画简笔画，示意图也不要画得像数据（Rougier 等，2014，第 7 条）。
3. 复用已发表的结果图时，只能裁剪、放大局部和加标注，不改数值、坐标轴、刻度，也不改表示数据的颜色。写明出处，说清裁掉了什么。要说明的那一点需要换坐标轴或新的对比时，用原始数字重画，并说明是重画的（Rougier 等，2014，第 7 条）。
4. 按最终印刷宽度定字号。先定这张图在页面或幻灯片上有多宽（单栏、双栏、整页幻灯片），就按这个宽度做，最小的字对照会议或期刊的下限查一遍。不要把按别的尺寸做好的图缩小了事（Rougier 等，2014，第 3、5 条）。
5. 每个数字、标注和出处都和卡片及其来源核对。
6. 把图放进页面或幻灯片，整页渲染出来，先按实际尺寸看整体，再一块一块放大看：标注、图例、刻度、有没有压字、对没对齐。用色盲模拟工具查一遍配色；对比不要只靠红绿两色区分，再加上形状、线型或直接标注（Wong，2011）。

交图之前，逐条查：

- 图注写清了要看哪里、得出什么结论。
- 每个数值都和来源一致；复用的图除了裁剪、放大和标注，没有别的改动。
- 真实材料在图注里写了出处。
- 按最终印刷宽度，最小的字也看得清。
- 配色过了色盲检查。
- 渲染出来的页面看过；没法看的，说明里写「未查看」。

### 报告与幻灯片

1. 按听众会依次提出的问题排章节，一个问题一节（Bourne，2007，第 5 条）。
2. 做幻灯片之前先列一张逐页表：每页的标题写成这一页的结论，一句话；这一页的主图；主图的来源（某张卡、某个图文件、某篇已发表的论文）。不服务于任何结论的内容删掉，或放进备用页（Alley 和 Robertshaw，2004；Bourne，2007，第 8 条）。
3. 只按顺序读一遍标题。光看标题讲不出这个故事，就先调顺序或改结论，再动具体哪一页。
4. 已有的图只有在支撑这一页的结论时才复用；否则按上面作图的步骤来。
5. 按报告时长给讲稿定字数。语速因人而异，由你自己测出来写进风格卡；给提问和总会超时的那几页留出余量，讲不完就删内容，不要靠加快语速（Bourne，2007，第 2、7 条）。
6. 排练之后，先把卡壳、超时、讲着讲着断了线的地方都列出来，再动手改，按这张单子一次改完。排练时录下来，比凭记忆看得清楚（Bourne，2007，第 7、9 条）。
7. 每个数字、标注和出处都和卡片核对；改过的每一页都按实际尺寸渲染看过，才算完成。

交报告之前，逐条查：

- 光看标题就能讲出这个故事，每个标题都是一个结论。
- 每页有一张主图，并写了来源。
- 讲稿在时长之内，余量还在。
- 上次排练卡壳的地方都改了，或者是有意留下的。
- 每张图都过了上面交图前的检查。
- 改过的每一页都看过渲染效果；没看的，说明里写「未查看」。

## 产出

作图时：这张图的那一句话和那组对比、图的草稿，以及逐条标过的交图检查。做报告时：逐页表、幻灯片草稿、讲稿字数安排和交报告前的检查。都附一小段说明：哪些内容对照哪张卡核过，哪些还要你亲自看。

## 哪些要你确认

报告日期、听众、时长和文件放在哪里是事实，助手直接写进项目卡。你的语速，以及你自己定下的作图或幻灯片规矩，写进风格卡，助手要你同意后才改。报告的核心信息、怎么把你的工作和别人的工作放在一起讲、长期的视觉风格选择，这些是判断：助手先写成草稿，用 `python3 scripts/ros.py --root personal_vault propose judgment --file <草稿> --target <卡片>` 登记，你在自己的终端里确认后才长期保留。

## 出处

- Rougier, N. P., Droettboom, M., & Bourne, P. E. (2014). Ten simple rules for better figures. *PLOS Computational Biology*, 10(9), e1003833. https://doi.org/10.1371/journal.pcbi.1003833
- Wong, B. (2011). Points of view: Color blindness. *Nature Methods*, 8, 441. https://doi.org/10.1038/nmeth.1618
- Bourne, P. E. (2007). Ten simple rules for making good oral presentations. *PLOS Computational Biology*, 3(4), e77. https://doi.org/10.1371/journal.pcbi.0030077
- Alley, M., & Robertshaw, H. (2004). Rethinking the design of presentation slides: The importance of writing sentence headlines. In *Innovations in Engineering Education: Mechanical Engineering Education, Mechanical Engineering/Mechanical Engineering Technology Department Heads* (ASME IMECE 2004), 439–444. https://doi.org/10.1115/IMECE2004-61827
