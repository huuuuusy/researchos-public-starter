<p align="right">
  <a href="README.md">English</a> | <strong>中文</strong>
</p>

# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/researchos-mark-dark.svg"><img src="docs/assets/brand/researchos-mark.svg" alt="" width="56" align="absmiddle"></picture> ReSearchOS

**跨 AI 会话保留科研判断和它的依据，已记录的来源变了，就重新审视这些判断。**

ReSearchOS 是放在你自己电脑上的一个 Markdown 文件夹，加上几条命令。你跟 AI 助手跨很多次对话做研究时，它把你得出的每条科研判断，连同它依据的来源和适用范围一起记下来；某个已记录的来源变了，你下一次运行命令时，它把依赖这个来源的判断交还给你，保留、收窄还是留作未决，由你决定。它适合需要长期跟踪研究判断的个人研究者。

![一个虚构的例子：论文出了更正，依据它的判断被交还，研究者保留一部分、收窄一部分，并把一个问题留作未决。](docs/figures/readme/keep-update-hold-zh.gif)

[开始使用](#开始使用) · [用户手册](docs/user-manual.zh.md) · [技术报告](docs/technical-report.zh.md)

## 要解决的问题

三周前你读了一篇论文，得出「方法 A 比 B 好」。这个结论根据哪组实验、在什么条件下成立、还有什么没验证、下一步打算做什么，都散在聊天记录里。后来论文出了更正，你已经想不起哪些结论用过它；AI 助手也可能顺手把一句没有依据的说法写进了你的笔记。

缺的是一份记录：当初为什么这样判断，什么时候该重新看一眼。ReSearchOS 把这份记录放在你自己的文件里，不依赖某一个助手或某一段聊天记录。

AI 可以帮你形成、检查和执行判断；哪些判断由你负责，只有你能决定。背后的几项原则见[为什么这样设计](#为什么这样设计)。

## 开始使用

不需要会写代码。你需要一个能在电脑上运行命令的 AI 助手，比如 Claude 桌面版的 Code 页面或 OpenAI 的 Codex，以及 macOS 或 Linux 上的 Python 3.10 或更高版本，此外什么都不用装。Windows 要先装 WSL，难度较高，建议先在 Mac 上用。订阅、地区和安装 Python 的说明见用户手册的[开始前要准备什么](docs/user-manual.zh.md#开始前要准备什么)。

放进真实材料之前请先知道：命令行工具只处理本地文件、不联网，但助手读到的内容会发给它的服务商。保密或受限的材料，比如被试数据、你正在审的稿件、别人未公开的工作，不要放进这个文件夹，也不要交给助手，并遵守所在机构的规定。你的卡片放在 `personal_vault/`，Git 会忽略它，正常提交不会带上，但这既不是安全边界，也不是备份。详见[你的材料会去哪里](docs/user-manual.zh.md#你的材料会去哪里)和[哪些不要交给助手](docs/user-manual.zh.md#哪些不要交给助手)。

**让 AI 助手带你上手。** 打开助手，发送：

```text
帮我装好 ReSearchOS（https://github.com/huuuuusy/researchos-public-starter），按 docs/reference/AGENTS.zh.md 的「首次上手」一步步带我设置，用中文和我交流。我不会编程，请每一步都用通俗的话告诉我在做什么。
```

助手会把它下载下来，先在虚构的例子上讲清它做什么；再问你一个正在做的项目、你对它的看法所依据的一两篇来源，以及你眼下的看法，据此建好你自己的库，写入那个 Git 忽略的文件夹之前，先把卡片清单给你看。没有装 git 的话，助手也可以从同一个页面下载 ZIP。个人档案、更多论文和合作者，等第一圈跑通之后再补。已经下载好了的话，在 Codex 或 Claude Code 里打开这个文件夹，说一句：「按 docs/reference/AGENTS.zh.md 的「首次上手」带我上手，用中文和我交流。」只在浏览器里用 ChatGPT 或 Claude、没有终端的话，[没有终端](docs/user-manual.zh.md#没有终端只在浏览器里聊天)写了这时还能怎么用。

也可以先不设置，直接请助手用你自己的材料帮你做一件研究上的事；你不同意，它不会写任何卡片。

**自己动手。** 先在虚构数据上跑一遍演示，它在一份临时副本上运行，不改动任何东西：

```bash
python3 scripts/ros_demo.py --lang zh-CN
```

**已经有库。** 直接接着用，不用重新设置；重复初始化会被拒绝。`--root` 写放着 `06_active_context/research-portfolio.md` 的那个文件夹，它在电脑上哪里都行。`today` 说有什么等你处理，`context` 取出一项承诺。请将示例中的 `thesis-ch2` 换成研究组合文件中的实际编号。

```bash
python3 scripts/ros.py --root personal_vault today
```

```bash
python3 scripts/ros.py --root personal_vault context commitment:thesis-ch2
```

要把活交给别人，见[把活交给别人，再收回来](docs/user-manual.zh.md#把活交给别人再收回来)。

**第一次建库。** 运行下方命令，再打开 `personal_vault/06_active_context/research-portfolio.md`，在首次运行 `today` 前把两项虚构承诺换成你自己的一项。演示记录与虚构判断不会带入新库。

```bash
python3 scripts/ros_demo.py --init personal_vault --lang zh-CN
```

可选演示（需要 Git，会保留临时目录）。想看用久了是什么样，可以把一项虚构研究的四个月画成一张能点开的图（[图上有什么](docs/user-manual.zh.md#把整体看成一张图)）：

```bash
python3 scripts/ros_demo.py --map --lang zh-CN
```

[首次上手说明](08_exports/public_starter/onboarding-step-by-step.zh.md)写明每一步应该看到什么。逐条命令手动走一遍演示会话（[用户手册第 3 节](docs/user-manual.zh.md#3-第-3-步第一次来源变化)）是可选的。[示例卡片](examples/starter-cards/zh-CN/README.md)给出每类卡填好的样子，空白骨架在 [`09_templates/basic/`](09_templates/basic/README.zh.md)。

## 它怎么做

1. **研究写成卡片。** 论文卡、项目卡、合作者卡都是普通的 Markdown 文件。每条判断都写明依据（哪个文件的哪个版本）和适用范围。
2. **`today` 发现来源变了。** 它列出要你决定的事。某张来源卡片变了，比如你换上了更正后的论文卡，它会把依赖这个来源的判断标为待复核。它读的是卡片，不是 PDF：PDF 本身变了，在你更新卡片之前它看不到。
3. **助手的产出先当候选。** 助手在这个文件夹里工作时，先用 `context` 只取这次需要的卡片，再动手做事；你想留作判断的内容，由助手用 `propose` 登记成候选。
4. **由你拍板。** 哪些候选留下、哪些不要，你说了算。在你自己的库里，`admit` 把将写入的原文给你看，你同意就写进卡片，并打印撤销它的那一行；演示只打印改动。收工跑 `close`，列出这次变了什么、还有什么没做完。

![虚构演示上的一次会话，内容取自 python3 scripts/ros_demo.py --lang zh-CN 的输出。](docs/figures/readme/session-zh.gif)

这次会话里，一张来源卡片变了，依赖它的判断被标为待复核。研究者认为判断仍成立，输出只显示将要做的改动，并不真正准入；收尾时复核仍待处理。输出里写的 `ros …`，指 `python3 scripts/ros.py --root <文件夹> …`，文件夹就是放卡片的那个库。输出里有几个词用的是特定意思，比如候选、准入、事项；[你会遇到的词](docs/user-manual.zh.md#你会遇到的词)每个用一句话说明。

要把活交给另一个助手，`run` 生成一个可以贴过去的任务包，`collect` 把那边的回答收回来，同样作为候选。`rules --check` 检查承诺清单（`06_active_context/research-portfolio.md`），清单里记着每个项目眼下的那一个下一步。`ros` 一共 14 个子命令，[用户手册附录 A](docs/user-manual.zh.md#本仓库里-ros-写什么)逐个列出它们做什么。也可以不用 `ros`，直接用能读写本地文件的助手打开本文件夹，给出一个目标和一份来源；提示词见[用户手册第 4 节](docs/user-manual.zh.md#在-agent-客户端里走一个闭环)。

## 为什么这样设计

助手几秒钟就能写出一个结论，站不站得住，仍要有人读过原文才知道。所以要把研究拆到每一部分都能判断，每一部分连同成立的条件一起留下，以后才能接着做。ReSearchOS 为结论记下依据是什么、还只是提议还是你已经接受。它看不出你有没有认真想过，能做的是在来源变化时把结论交还给你。

![ReSearchOS 的设计哲学：虚构例子里一条判断的几周，以及让它延续下去的循环、四项原则和退役规则。](docs/figures/architecture/researchos-r18-philosophy-zh.png)

最高原则只有一条：哪些判断由你长期负责，只有你能决定。落到做法上是四项原则：

- **人的判断。** 机器的产出一律先是候选，你接受了才算数。
- **带条件的组合。** 前一步的实际结果确立了前提，后一步才开始；不知道，就不算成立。
- **跨工具的记录。** 记录是本地可读的文件；模型和客户端可以换，记录不随工具流失。
- **可纠正的积累。** 纠正只收窄受影响的部分，历史保留。

系统对自己也有一条约束：更简单的做法同样有效时，它所替代的那一部分就应当退役。

第一阶段只做到了这些原则的一部分。来源变了，交回的是整条判断，由你来收窄；前提还不成立时只提醒，不阻止；直接写进卡片的判断会列出来请你确认，但拦不住。推导见[技术报告第 2 节](docs/technical-report.zh.md#2-设计哲学)，没有做到的部分见[附录 B.3](docs/technical-report.zh.md#b3-第一阶段没有做到的部分)。

## 这一版做什么、不做什么

ReSearchOS 是一个持续维护研究状态、本地为主的系统。第一阶段只管一位研究者自己的 Markdown 卡片，拍板在你自己的终端里；随附的数据都是虚构的。在你自己的库里，`ros` 只在你接受之后才写入一条判断，在那个文件再被改动之前都能撤销；演示库保持原样，只显示改动，文档把这种做法叫「复制回退」。`ros` 从不替你调用模型；启动模型属于[技术报告](docs/technical-report.zh.md)描述的原型（见[补充说明 2](docs/technical-report-supplement.zh.md#补充说明-2-会话操作与实现映射)）。`ros` 写什么、写在哪里，见[用户手册附录 A](docs/user-manual.zh.md#本仓库里-ros-写什么)。

它不是在线服务，不替你做研究，也不是完整的个人知识库。这一阶段不含多人协作、细到某一条论据的依赖、没运行命令时自动察觉变化。没有网页 Dashboard，也没有插件体系：`ros` 和你的助手是唯一入口，`config/extensions/` 下的任务扩展是唯一的扩展口。目前只有作者一个人长期在用，它有没有帮助还没有和更简单的做法比较过。完整清单见技术报告的[补充说明 6](docs/technical-report-supplement.zh.md)。

## 文件夹里有什么

- `scripts/`、`config/` 和 `evals/` 分别是命令行工具、运行配置和测试。
- `examples/scheduler-demo/` 和 `08_exports/public_starter/` 是虚构演示和首次上手说明。
- `00_identity/` 到 `06_active_context/` 是一个库的各层（身份、知识、决策、认知、人物、工作流、当前状态）。这里放的是各层说明和可以公开的方法笔记；你自己的 `personal_vault/` 用同样的布局。
- `skills/` 是助手可以照着做的四项通用技能：独立审读、跨模型交接、技能复盘、交叉协作；它们和其余技能怎样分工，见[技能](docs/skills.zh.md)。
- `07_archive/` 存可以公开的历史，`09_templates/` 存卡片模板和数据格式，`corpus/` 保持为空（原始材料从不提交），`distilled/` 存简短的方法摘要。

## 接下来读什么

[文档索引](docs/README.zh.md)按新手需要的顺序列出各份指南。[AGENTS.md](docs/reference/AGENTS.zh.md) 是写给助手看的，规定它在这个仓库里怎么做事。[V25 技术报告](docs/technical-report.zh.md)（[中文 PDF](docs/technical-report.zh.pdf) · [English PDF](docs/technical-report.en.pdf)）追踪一个研究判断如何形成、被沿用并得到修订。正文以 v1.9.0 为基线，附录 B 区分个人原型和公开实现。另见 [V18 补充说明](docs/technical-report-supplement.zh.md)和[版本差异与案例复现](docs/releases/v1.9.1.zh.md)。

## 状态

本目录是 [V1.9.1-rc.2](docs/releases/v1.9.1.zh.md)。上一稳定版于 2026-12-24 以 `v1.9.0` 发布（见 [V1.9 发布说明](docs/releases/v1.9.0.zh.md)与[更新记录](CHANGELOG.md)）。1.x 系列是 ReSearchOS 的第一阶段：一位研究者、本机文件、终端上的决定。

## 如何引用

软件历次存档见 [Zenodo 系列记录](https://doi.org/10.5281/zenodo.23769799)。复现时请注明实际使用的标签或提交。引用本候选版所附的技术报告时，请标明 V25，报告未经同行评审。

> Hu, S. (2026). *ReSearchOS: Forming, Reusing, and Revising Research Judgments in Long-Term Human–AI Collaboration*. Technical report V25. [English](docs/technical-report.en.pdf) · [中文](docs/technical-report.zh.pdf)

```bibtex
@misc{hu2026researchos,
  author       = {Hu, Shiyu},
  title        = {{ReSearchOS}: Forming, Reusing, and Revising Research Judgments in Long-Term Human–AI Collaboration},
  howpublished = {Technical report V25 (not peer reviewed)},
  year         = {2026},
  url          = {https://github.com/huuuuusy/researchos-public-starter/blob/main/docs/technical-report.en.md}
}
```

GitHub 页面上的「Cite this repository」按钮会根据 [CITATION.cff](CITATION.cff) 以它自己的 APA 和 BibTeX 格式给出这条引用。

## 许可

ReSearchOS 公开 starter 允许个人学习、个人研究、学术研究、教学、非商业评估，以及非商业学术再分发或二次开发；它不是采用 OSI 认可开源许可证发布的项目。超出上述范围的任何使用，包括任何商业使用，都需要事先取得书面许可；完整条款见 [LICENSE.md](LICENSE.md)，中文说明见 [COMMERCIAL_USE.zh.md](docs/reference/COMMERCIAL_USE.zh.md)。贡献、支持与安全渠道见[贡献指南](docs/reference/CONTRIBUTING.zh.md)、[支持](docs/reference/SUPPORT.zh.md)和[安全政策](docs/reference/SECURITY.zh.md)。这里的名字只指本项目，与使用相同或相近名字的其他项目、产品或公司没有关联。

由 [Shiyu Hu](https://huuuuusy.github.io/) 创建并维护。
