<p align="right">
  <a href="user-manual.en.md">English</a> | <strong>中文</strong>
</p>

# ReSearchOS 用户手册

这份手册按你上手的顺序排，共五步：先弄清本仓库是什么，再建好你自己的库，然后经历第一次来源变化，接着让库长起来，最后补上做法、成熟度与体检。它像新手教程，先带你走一遍：每一步都写明你会用到什么、动手做什么、应该看到什么、做完之后你能做到什么，命令都可以整行复制。第 6 节收着这条主线之外的用法，包括只用浏览器、以另一条判断为前提的判断和中断后怎样接上；附录是查阅用的参考。只想走最短的一条路，就按[首次上手说明](../08_exports/public_starter/onboarding-step-by-step.zh.md)做：它从跑一遍演示，一直带到在自己的库里看一次来源变化，本手册是它背后的参考。状态、治理边界、架构、代码 owner 和目录的定义见[系统参考](system-reference.zh.md)；发布、自定义、任务扩展、贡献与许可见[治理与扩展指南](governance-guide.zh.md)。

现在是 ReSearchOS 的第一阶段：一个人用，材料是你电脑上的文件，拍板在你自己的终端里。第一阶段包含什么、不包含什么，本手册集中写在[附录 D](#附录-d第一阶段的范围)，[README](../README.zh.md#这一版做什么不做什么) 里也有一份，完整的清单在技术报告的补充说明 6。

## 1. 第 1 步：本仓库是什么

ReSearchOS Public Starter 是 ReSearchOS 的公开入门版：一个给个人研究者用的小型文件化工具。你的研究记在卡片里，卡片就是你电脑上的普通文件；随附的例子都是虚构的。它做一件事：让你下过的判断，换了工具、换了项目、隔了一段时间之后还接得上。平时你在 Claude Code、Codex 这类 AI 助手里用它，其他能读写本地文件的命令行工具也可以；这是主要执行路线，只用它就能完整地用起来：你给出一个目标和最少的来源，得到回答或成果；要长期保存的改动，都等你批准、检查过才生效。第一次不需要扩展或模型设置，也不需要先弄懂整个仓库。

分工是这样的：选什么问题、证据到底支持什么，由你判断；模型和工具只做划定了范围的局部工作；ReSearchOS 记着每个结果出自哪份来源、你接受了没有、还有什么没定、下一步做什么，某份来源变了，依赖它的判断会回来等你复核。它不是托管服务，不会自己做科研，不是完整的个人知识库，不是脱离证据也能回答的问答工具，也不是什么都包的成套产品；库是空的时候，它不会替你读懂一个领域。查文献、跑实验和通用的 Agent 运行环境交给专门的工具；有哪些相邻的工具、ReSearchOS 为什么只做这一小块，见[相关科研工具](reference/RELATED_RESEARCH_TOOLS.zh.md)。

这一步不建任何东西，只看一遍演示：五分钟之内，你会看到一条判断怎样在它依据的来源变化之后回到研究者面前。

### 这一步你会用到什么

除了 Python 3.10 或更新版本，不用再装别的：不需要 Python 包、API key、数据库、Node.js、服务器或云账号。我们在 Python 3.10 和 3.13 上做自动测试（CI）。用 Git、GitHub Desktop 或 GitHub 的 **Download ZIP** 拿到仓库，在仓库文件夹里打开终端，用 `python3` 运行。支持 macOS 与 Linux；Windows 请在 WSL（Windows Subsystem for Linux）中运行，因为它依赖的文件锁在原生 Windows 的 Python 中不可用。真实、敏感或未公开的材料不要放进受跟踪的文件；它们该放在哪里见第 2 步。

### 动手做

1. 确认 Python 的版本，应当是 3.10 或更新：

   ```bash
   python3 --version
   ```

2. 运行演示。它在一个虚构演示库的临时副本上运行，不改动你下载的仓库里的任何文件：

   ```bash
   python3 scripts/ros_demo.py --lang zh-CN
   ```

### 你应该看到什么

输出分六个编号步骤，每步以 `━━` 开头，最后是一小段「接下来」。前两步里，研究者确认了演示库里已有的一条判断。第 3 步，这条判断依据的来源卡片变了，`today` 把它标为待复核，并给出三个选项：

```text
━━ 3. 来源变化（基准协议改版）；ros today 标出依赖它的判断
…
    · [b5d4e33c7c] 判断「先在遮挡条件下比较 A 和 B，暂不扩大数据集。」的依据变了
        依据已变化：示例遮挡基准（虚构）（01_knowledge/papers/example-benchmark.md）
        A 复核后仍成立：刷新依据版本并确认 → ros admit --reconfirm j-occlusion-scope
        B 判断需要修改：写新的判断块 → ros propose judgment --file <草稿> --target <卡片或 commitment:id>
        C 维持现状，暂缓 → ros decide b5d4e33c7c defer --until <日期>
```

第 5 步，研究者提出重新确认，本仓库只把它显示为一段拟议的改动，不准入；第 6 步收尾时，这项复核仍列为待处理。你能指出来源变化、候选或计划、仍开着的工作和下一动作，这一步就可以停了。输出里的「还没有准入回执」「不算准入」「复制回退」都是正常现象，不是报错，意思见下面的词表。演示走的是原样确认；把一条判断收窄的走法，见第 3 步的[在演示库上收窄一条判断](#在演示库上收窄一条判断)。

### 如果看到的不一样

- **找不到 `python3`，或者脚本报语法错误。** 先看 `python3 --version` 是不是 3.10 或更新。
- **在 Windows 上跑不起来。** 请在 WSL 里运行，原因见上面「这一步你会用到什么」。
- **输出是英文。** 不带 `--lang zh-CN` 时输出英文。

### 你会遇到的词

演示输出和这几份指南里，有几个词用的是特定意思。第一次上手，看每个词旁边那一句就够了；表里列出的几句输出都是正常现象，不是报错。[技术报告](technical-report.zh.md)正文换了几个更平实的叫法，第二列给出对应；精确定义在报告的附录 A.1 和[补充说明 5](technical-report-supplement.zh.md)。

| 命令和指南里的词 | 报告里的叫法 | 在这里指什么 |
| --- | --- | --- |
| 承诺（commitment） | 在册研究 | 一个项目当前的那一个下一步或下一个判断。`today` 列出的是它，而不是整个项目。 |
| 承诺清单 | — | `06_active_context/research-portfolio.md` 这个文件：每个项目一段，写着它眼下的那项承诺。 |
| 卡片（card） | 相同 | 一份带 frontmatter 的 Markdown 文件，记一个项目、一篇论文、一个人或其他来源。承诺和判断都以卡片为依据。 |
| 研究状态 | 相同 | 问题、证据、已接受的判断及其范围、仍未决的条件，以及下一步。`ros state` 把它们印成 Q、E、J、B、N。 |
| 候选（candidate） | 提议 | 还没有被接受的模型产出或草稿。 |
| 准入（admission / admit） | 接受 | 研究者把候选接受进研究状态。在你自己的库里，`ros admit` 随后把它写进文件；在演示库里只显示计划中的改动。 |
| 判断块 | 相同 | 记录一条已接受判断及其依据的 `> [!judgment]` Markdown 块。 |
| 事项（item） | 相同 | 一件登记在册的维护工作，例如来源变化后复核某条判断。技术文档里有时叫它「要求」。 |
| 待答与延期 | 相同 | 待答的工作在等研究者回答一个问题；延期的工作在等一个触发条件，比如某个日期。 |
| 回执（receipt） | 相同 | 做了什么、查了什么的记录。 |
| 账本（ledger） | 台账 | `ros` 在库的 `06_active_context/work_state/` 里留下的记录：候选、确认、事项和会话。 |
| complete、complete_with_held、human_stopped、budget_stopped | 相同 | `close` 报告的四种结果，依次是：事情都处理完了；只剩在等你回答或已经延期的事；还有事没处理完，你先收了尾；这次会话的预算用完了。带着没处理完的事收尾很正常，不是报错。 |
| 决策边界 | 状态边界 | 每运行一条 `ros` 命令，系统就看一遍从上一条命令到现在有什么变了，再决定该提醒你什么；这个时刻叫决策边界。输出里叫「上一次 ros 命令」。 |
| 复制回退、只复制 | 只打印改动 | 演示库的做法：`ros` 打印要做的改动，文件保持原样。你自己的库会写入你接受的内容。 |
| 「还没有准入回执」 | 没有接受记录 | 这条判断是手工直接写进文件的，没有经过准入这一步，所以 `today` 请你确认它。 |
| 「已事后确认」「不算准入」「未经准入」 | 事后确认 | 判断已经在文件里了，你事后点了头：`today` 不再请你确认它，但这不算准入，也没有准入任何东西。 |
| `personal_vault/` | — | 下载下来的仓库里一个 Git 会忽略的文件夹，放你自己的材料。 |
| 库（vault） | — | `--root` 指向的那个装着卡片和承诺清单的文件夹：`personal_vault/` 是你自己的库，`examples/scheduler-demo/` 是虚构的演示库。技术文档里库也叫研究图（research graph），演示库也叫夹具（fixture）。 |
| public、internal、sensitive、private | — | 卡片的 `sensitivity`（敏感性）标签，决定 `ros context` 会不会把这张卡打包交给助手：public 和 internal 直接打包；sensitive 要你在自己的终端里确认后才打包，助手代你运行时不打包；private 和没写标签的从不打包。 |

### 现在你能做到

你能说出 ReSearchOS 管的是哪一件事：来源变了，依赖它的判断会回来等你决定。你也认得输出里的几个词了。下一步，你会建好自己的库，写下第一项承诺、第一张论文卡和第一条判断。

## 2. 第 2 步：建好你自己的库

第 1 步看的是虚构的例子。这一步把它换成你自己的：一项承诺、它依据的卡片，以及一条写明依据的判断。大约半小时到一小时。

你自己的材料放在下载下来的仓库里的 `personal_vault/` 文件夹。Git 忽略它，所以里面的东西不会被提交；`ros` 和库体检都读它。也正因为它不在 Git 里，你要自己备份：删掉的判断块或卡片没法从本仓库恢复，做法见[第 5 步](#5-第-5-步做法成熟度与体检)。即便如此，含有真实材料的 clone 也不要推送到公开远程仓库。

### 这一步你会用到什么

- 一个能在你电脑上运行命令的助手，例如 Claude Code 或 Codex；或者你自己的终端。两种做法建出的库是一样的。
- 一个正在做的项目，以及你对它的看法所依据的一两篇论文或其他来源。
- 一条界线：[附录 C](#哪些不要交给助手)「哪些不要交给助手」清单上的东西，不放进这个文件夹，也不发给助手。

### 动手做

**做法一：让助手带你走。** 这是最省事的做法。把 README「开始使用」下「让 AI 助手带你上手」的那句话发给助手，它会按 `AGENTS.md` 的「First Run」（中文在 [`docs/reference/AGENTS.zh.md`](reference/AGENTS.zh.md) 的「首次上手」）一步步带你做：先跑第 1 步的演示，再问你一个项目和你对它的看法所依据的一两篇来源，据此起草一项承诺和它的项目卡、每个来源一张卡，最后写一条判断。个人档案、更多论文、合作者卡、研究身份摘要与方向摘要等这一圈跑通之后、你想要时再补。写入之前，它会先把要建的卡片列成清单给你看，你同意后才写，而且只写在 `personal_vault/` 里。有几步要你本人在终端里输入命令，助手会把整行命令给你，并说明为什么必须是你。

还没想好走哪条路，或者还不会用终端，可以先让助手当向导，只复制它给出的命令：

```text
我还不知道怎么使用 ReSearchOS Public Starter。请你作为我的向导，先只读 AGENTS.md；如果环境已经加载该文件，不要重读，也不要扫描仓库。然后用简单中文告诉我：1. 这个项目是做什么的；2. 我现在应该选哪条路线；3. 下一个文件或命令；4. 哪些内容不能放进公开仓库。暂时不要写文件；如果需要信息，最多先问我两个问题。
```

**做法二：自己动手。** 下面六步和助手做的是同一件事，只是只建最少的几样。

1. 复制演示库：

   ```bash
   python3 scripts/ros_demo.py --init personal_vault --lang zh-CN
   ```

   它复制演示库的承诺、卡片和 `config/ros.json`，不带走按第 3 步走查时留在演示库里的记录、示例回答和虚构的判断，并打印接下来的步骤。`personal_vault/` 已经存在时也可以用，文件夹里已有的文件会保留；如果其中已经有 `06_active_context/research-portfolio.md`，它会拒绝执行。

2. 写你的第一项承诺。打开承诺清单 `personal_vault/06_active_context/research-portfolio.md`，保留开头的 frontmatter 和标题，把两项虚构承诺换成你自己的一项。一项承诺需要标题、id、你的责任和状态、一个问题、一个下一步、你上次核对它的日期，以及它依据的卡片；最终负责人、你的角色和项目所处阶段记给你和助手看，`ros` 不读它们。下面是最小的完整写法，把值改成你自己的，`last_verified` 写今天的日期：

   ```markdown
   ### 论文第二章

   - id: thesis-ch2
   - responsibility: lead
   - accountable_owner: 你
   - role_summary: 本章作者
   - lifecycle_phase: writing
   - state: mainline
   - priority: P0
   - question: 基线在新划分上还成立吗？
   - next_step: 在新划分上重跑基线
   - last_verified: 2026-10-29
   - stale_after_days: 14
   - source_path: 01_knowledge/projects/thesis-ch2.md
   ```

   id 和路径由你自己定，`source_path` 相对于 `personal_vault/`。每个字段能取哪些值，见[附录 A](#承诺的字段与取值)。

3. 建项目卡。删掉 `personal_vault/01_knowledge/` 下的两张虚构卡片（`projects/occlusion-tracking.md` 和 `papers/example-benchmark.md`），在 `source_path` 指向的路径上从骨架建一张你自己的：

   ```bash
   cp 09_templates/basic/project.zh.md personal_vault/01_knowledge/projects/thesis-ch2.md
   ```

   填好 `title`，把 `# 项目名` 标题换成同一个名字：`ros` 用 frontmatter 的 `title` 作为卡片的显示名，没有时用第一个 `#` 标题。`09_templates/basic/` 里的每份骨架都有 frontmatter、Agent Summary、事实与看法各节和证据边界，并附一段简短说明，写明文件放在哪里、每个值是什么意思。[examples/starter-cards/zh-CN/](../examples/starter-cards/zh-CN/README.md) 里是每类卡填好的样子。

4. 建一张论文卡。它是下一步那条判断的依据，也是第 3 步要用的卡：

   ```bash
   cp 09_templates/basic/paper.zh.md personal_vault/01_knowledge/papers/split-benchmark.md
   ```

   填标题、作者、发表处、你读的版本和主要结论，只写来源里写了的。这份骨架也适用于问卷、档案目录、数据集说明或实验方案。大多数卡写 `sensitivity: internal`，人物和记录别人说话的卡写 `sensitive`；这个标签的效果见[第 4 步](#4-第-4-步让库长起来)。

5. 在你的库上运行调度器，开启一次会话：

   ```bash
   python3 scripts/ros.py --root personal_vault today
   ```

   新库第一次运行时，你的承诺会列在「待判断」下，请你确认 `state`、`priority`、`responsibility` 和 `question` 四个字段。这是正常的：这些值属于判断，要由你确认过才算数，写进文件的人是谁都一样。`close` 会把四项合成一条命令，形如 `ros decide <编号> <编号> <编号> <编号> confirm`；在你自己的终端里加上 `--root personal_vault` 运行它，回答一次 `y`，再运行 `today`。

   用 `--init personal_vault --lang zh-CN` 建的库，`config/ros.json` 已设为中文输出；要临时换语言，加 `--lang en` 或 `--lang zh-CN`。

6. 写下第一条判断。没有判断，来源变了 `today` 也没有东西可以交还给你。把你眼下的看法写进仓库之外的一个草稿文件，比如 `~/Desktop/judgment-draft.md`，依据写它所依赖的卡片：

   ```text
   > [!judgment] j-baseline-split
   > 结论：先在新划分上重跑基线，再决定要不要换方法。
   > 依据：01_knowledge/papers/split-benchmark.md
   ```

   登记这份草稿，它会成为一个候选，并打印下一条命令。命令里的 `thesis-ch2` 是上面示例的承诺 id，换成你自己的：

   ```bash
   python3 scripts/ros.py --root personal_vault propose judgment --file ~/Desktop/judgment-draft.md --target commitment:thesis-ch2
   ```

   ```text
   已登记 1 条候选：
     ros admit c-69115257
   ```

   运行它给出的那一行，候选编号换成你的终端里打印的：

   ```bash
   python3 scripts/ros.py --root personal_vault admit c-69115257
   ```

   `admit` 先原样显示这条判断写进 `research-portfolio.md` 之后的样子，依据的版本已经填好，然后问你一次。在你自己的终端里回答 `y`：

   ```text
   准入 j-baseline-split？ [y/N] y
   已准入 j-baseline-split → 06_active_context/research-portfolio.md:26
     回执 canonical-…；撤销：ros admit --rollback canonical-…
   ```

   它写入判断块和承诺下的 `judgments` 一行，并打印撤销这次写入的命令。回答 `n`，就记下你的拒绝，文件保持原样。

   最后收尾：

   ```bash
   python3 scripts/ros.py --root personal_vault close
   ```

第一次用不必碰下面这些，跑通第一圈之后它们都还在：任务扩展和它的安装、系统结构图和完整架构、维护命令和代码、把所有人物关系一次画全、事先选好模型或配置模型服务，以及一次导入全部论文、项目和人物。

### 你应该看到什么

第 5 小步确认四个字段之后，`today` 在「今日」下只列出你自己的承诺：

```text
今日（来自研究组合：主责推进中与截止已到的项，1 项承诺）
  ■ 论文第二章
    （没有要复核的事项）下一步：在新划分上重跑基线
```

它在这里，是因为它是一项主责（`lead`）、推进中（`mainline`）的承诺；「今日」怎样决定见第 5 步。接受判断之后，`today` 仍写「没有要复核的事项」，`close` 把这条判断列为「本次会话已准入」，并报告 `结果：完成（complete）；收尾时待办 0，待答或延期 0`。

如果是你在对话里同意之后由助手运行的 `admit`，判断同样会写入，但卡片上写明它是转述的、待你本人确认，`today` 也会一直留一行提醒。在你自己的终端运行下面这行，回答 `y`，它就记为你本人的确认：

```bash
python3 scripts/ros.py --root personal_vault admit --confirm j-baseline-split
```

```text
已确认 j-baseline-split（06_active_context/research-portfolio.md:26）。它原先由助手转述写入，现在卡片上记的是你本人的确认
```

### 如果看到的不一样

- **`--init` 说承诺清单已经存在**（`research-portfolio.md 已经存在；--init 只用于还没有承诺清单的文件夹`）。你以前建过库：直接改那一份，或者把它挪开再重建。
- **`today` 出现「承诺清单问题」。** 每一行都写明是哪个字段、可以取哪些值，例如 `state「active」不是可用值（mainline, waiting, queued, conditional, closed, paused）`；卡片不在你写的路径上时，写的是 `source_path … 在这个文件夹里不存在`。照着改承诺清单即可，这项承诺不会悄悄从检查中消失。`python3 scripts/ros.py --root personal_vault rules --check` 报告同样的问题，一切就位时报告 `问题 0 条`。
- **虚构承诺还在。** 它们还出现在「今日」或「待判断」下，说明两段虚构承诺还留在文件里。如果只出现在「待你回答的问题」下，写着「这条事项所指的判断已不在了」，说明你在替换之前运行过 `today`，那是虚构演示留下的记录：删掉 `personal_vault/06_active_context/work_state/`，再运行一次 `today`。只在还没确认过任何判断时这样做；这个文件夹以后还存着你的确认记录。
- **多出几条「判断类字段……还没有确认」。** `today` 读过这项承诺之后，你又改了它的 `responsibility`，或者改了你主责的承诺的 `state`、`priority` 或 `question`，比如为了改正承诺清单问题。这几处都在 `close` 之后确认，做法见[附录 B](#手工改了承诺字段之后)。
- **`admit` 只打印了改动，没有写入。** 这个库还是只打印的设置：它建于 V1.9 之前，或是手工从演示库复制的。打开它的 `config/ros.json`，把 `runtime_scope` 改成 `"personal_vault"`，再运行一次。卡片和记录都不受影响。
- **助手说它不能替你确认。** `admit --confirm`、`admit --reconfirm` 和 `decide … confirm` 只有你在自己的终端回答时才生效；由助手转述的只记为代理转述，这一条仍然开着。

[首次上手说明](../08_exports/public_starter/onboarding-step-by-step.zh.md)把这几步再走一遍，写明每一步应该看到的输出；字段以本手册[附录 A](#承诺的字段与取值)为准。使用自己的库不需要关闭示例数据。

### 现在你能做到

你有了自己的库：一项承诺、它的项目卡、一张论文卡，和一条写明依据、由你确认过的判断。你也知道哪些事助手可以代做，哪些要你本人在终端里做。下一步，让这张论文卡变一次，看这条判断怎样回到你面前。

## 3. 第 3 步：第一次来源变化

第 2 步，你建了一张论文卡，写了一条依据它的判断。这一步讲 ReSearchOS 最核心的用处：这篇论文后来变了，比如作者发了更正、基准改了协议、档案馆更正了目录，依赖它的判断会回到你面前，由你决定它还成不成立。

ReSearchOS 不会自己去发现论文被更正。你知道了，就去更新那张论文卡，接下来的事它来接手：哪几条判断靠的是这张卡，它都会找出来交给你。

### 这一步你会用到什么

- 第 2 步建的一张论文卡，和一条依据它的判断。
- `ros` 的几条命令。`ros` 是会话调度器的命令行客户端；输出里打印的每个 `ros …`，在终端里都要输入 `python3 scripts/ros.py --root <文件夹> …`，而且 `--root` 要写在子命令之前。在仓库文件夹里运行，对你自己的库，完整写法是 `python3 scripts/ros.py --root personal_vault <命令>`。这一步的主线用 `today`、`admit` 和 `close` 三条；和助手配合时再加 `context`、`run`、`collect`。

下面用示例里的故事来讲：基准 Example Occlusion Benchmark 出了协议第 2 版，重度遮挡的划分重新标过了。你自己做的时候，换成你自己的论文和判断就行。

### 动手做

1. **更新论文卡。** 打开 `personal_vault/01_knowledge/papers/` 下的那张卡，把 frontmatter 里的 `version` 改成新的版本，并在「来源说了什么」一节写清楚变了什么：

   ```text
   version: 协议第 2 版
   …
   - 协议第 2 版：重度遮挡的划分重新标过，阈值从 60% 改为 70%。
   ```

   顺手把 frontmatter 里的 `updated` 改成今天。这是事实类的改动，你自己改、请助手改都可以，改完不用确认。卡片的内容只要有改动，就会触发复核，只改 `updated` 也算。

2. **运行 `today`。**

   ```bash
   python3 scripts/ros.py --root personal_vault today
   ```

   它会在「待判断」下面列出依赖这张卡的判断，告诉你是哪张卡变了，并给出三个选项。示例库里的输出是这样的；你的判断 id 和编号会不同，下面命令里的 `j-occlusion-scope` 和 `b5d4e33c7c` 都换成你的 `today` 打印的：

   ```text
   待判断（1 组：主责推进中但没有下一步或核实已过期，有判断事项等你处理，或写明的日子到了）
     ■ 遮挡迁移论文  ［判断待处理］
       · [b5d4e33c7c] 判断「先在遮挡条件下比较 A 和 B，暂不扩大数据集。」的依据变了
           依据已变化：示例遮挡基准（虚构）（01_knowledge/papers/example-benchmark.md）
           A 复核后仍成立：刷新依据版本并确认 → ros admit --reconfirm j-occlusion-scope
           B 判断需要修改：写新的判断块 → ros propose judgment --file <草稿> --target <卡片或 commitment:id>
           C 维持现状，暂缓 → ros decide b5d4e33c7c defer --until <日期>
   ```

3. **选一个。** 先重新读一遍论文的变化，再看这条判断。它是否仍然成立由你决定，系统判断不了。拿不准时，可以请助手把论文卡和判断一起读一遍、说说它的看法，但决定由你来下。

   - **A，仍然成立。** 选它之前，先说清改了什么、为什么不影响这条结论；说不清，就选 B。原样确认只刷新依据的版本号和确认日期，以后从记录里看不出你有没有重新想过。运行它给出的那一行：

     ```bash
     python3 scripts/ros.py --root personal_vault admit --reconfirm j-occlusion-scope
     ```

     在你自己的终端里回答 `y`，它就把依据换成新版本，并记下这次确认的日期；结论一个字不动。回复里有回执，以及撤销这次写入的命令。

     这一步要你本人在终端里做。判断成不成立是你的决定，助手代你运行，只会记为「代理转述」，什么都不写，这条复核也会一直开着。

   - **B，需要修改。** 比如改版后你觉得应该先只看中度遮挡。想先练一遍，见下面的[在演示库上收窄一条判断](#在演示库上收窄一条判断)；在自己的库里，照[附录 B「替换一条判断」](#附录-b替换一条判断以及改过承诺字段之后的确认)的步骤做：写一条新的判断，注明它改了哪一条，接受它，再把旧的留作历史。新判断可以自己写，也可以请助手起草，见下面的「请助手起草：context、run、collect」。

   - **C，以后再定。** 比如你想等协议文本定稿再说：

     ```bash
     python3 scripts/ros.py --root personal_vault decide b5d4e33c7c defer --until 2027-06-30
     ```

     它会问一句，你回答 `y`，之后「待判断」里不再列出这条复核（`today` 末行的条数仍算上它），过了那一天再出现在 `today` 里。这一步也要你本人在终端里做：由助手代为运行时它不提问，只打印「未生效」并记为代理转述，这条复核在 `today` 和 `close` 里照常列出、仍算待办，同时给出要你在自己的终端里运行的那一行。

4. **运行 `close` 收尾。**

   ```bash
   python3 scripts/ros.py --root personal_vault close
   ```

### 你应该看到什么

选了 A 之后，再运行一次 `today`，这项承诺下面写的是「没有要复核的事项」，接着是它的下一步。`close` 的「本次的判断类改动」里会记一行：这条判断已修改，「本次会话已准入」。

如果你不用 `admit`，自己把判断写进文件，`today` 会请你确认，记录里写的是「事后确认，不算准入」。这不是报错，只是说明文字先进了文件、确认在后。

选了 C 的，`close` 会把这条复核单独列出来，标着「延期到」哪一天；在那之前，`today` 里这项承诺下面不再出现它，它依据的卡片在这期间又改了，也不会提前回来。判断所在的卡片暂时不见了，比如同步时，找回后能核对所在卡、判断和依据都与失联前一致，就保留原日期。若无法核对（例如旧账缺少身份记录），则重新列出复核。

`close` 的第一行是这次会话的结果。还有没处理完的事时，它写的是「由你收尾，仍有未关闭的工作（human_stopped）」，并把它们逐条列出；带着未关闭的工作收尾很正常，下一次 `today` 会接着列。

### 如果看到的不一样

- **判断没有回来。** 先看判断块的「依据」一行有没有写这张论文卡的路径。依据只写了承诺 `commitment:<id>`、没写卡片，系统就不知道它靠的是这张卡。
- **`admit` 说写入被拒绝**（`write refused by the staging owner`）。它把文字给你看过之后，文件又变了，比如在另一个窗口里被改过。什么都没有写入，再运行一次即可。
- **多出了「久未核实」或「在核实后有更新」。** 这两处来自日期，不是来自你改的卡。承诺的 `last_verified` 过了 `stale_after_days` 天，`today` 会把它标为久未核实：核对之后把 `last_verified` 改成今天即可，这是事实类改动。新 clone 上第一次运行 `today`，还可能看到某份来源「在核实后有更新」，因为判断依据是文件的修改时间，而 clone 刚把它设成了当天，晚于承诺的 `last_verified`。`ros_demo.py` 固定了日期，所以第 1 步的演示里没有这两条。
- **`today` 什么都没列出。** 检查 `--root personal_vault` 是否写在子命令之前。不带 `--root` 时，`ros` 把本仓库本身当作库来读，其中没有承诺。
- **`close` 说今天没有开着的会话。** 收过尾的会话不能再收一次：先运行 `today` 开一个新会话，再运行 `close`。
- **还有别的提示。** 运行 `python3 scripts/ros.py --root personal_vault rules --check`，它会逐条说明问题出在哪个字段、可以取哪些值。

### 它是怎样知道的

判断的「依据」一行，在每张卡片路径后面记了一个版本号，比如 `example-benchmark.md@e2d7be3d`（完整的版本号是 64 位哈希，卡片里可能写全，也可能只写开头 8 位，都有效）。这个版本号由卡片的内容算出来，卡片的内容一改，版本号就跟着变。`today` 每次都把依据里记的版本和卡片现在的版本对一遍，对不上，就把这条判断交还给你。所以卡片要写准确：论文改了什么，就在卡上写什么。卡上写得越清楚，你复核时越省事。好几条判断一起回来时，`ros recheck` 按改动的卡片把它们分组，并列出自所记版本以来改了哪几行（前提是 ReSearchOS 留了当时的文本，或库的 Git 历史里有那个版本）。

也因为这样，判断的依据要写它所依赖的卡片，不要写它所在的承诺：承诺的版本只随问题、状态、优先级、责任这类字段变，不含日期、当前阶段和下一步。依据写了承诺，改这类字段时判断会回来等复核，真正的证据或它所依赖的日期变了却没有提醒。判断取决于某个日期或下一步时，把它写进卡片的一节，依据写这一节。判断只依赖一张常改的卡片里的某一节时，草稿里的依据写成 `卡片.md#节标题`：`admit` 像对整张卡片一样替它填上这一节的版本号，卡片别处改了，这条判断不再回来。已有的判断要这样改，照附录 B 写新的判断块。

### 请助手起草：context、run、collect

上面的三条命令由你自己运行。要请助手读材料、起草一条判断时，还有三条命令把这件事接进同一次会话，于是从 `today` 到 `close` 的一轮共六条：`today`、`context`、`run`、`collect`、`admit`、`close`。演示库随附一份示例回答，所以没有助手也能把这一轮走一遍。下面的命令都在演示库 `examples/scheduler-demo-zh/` 上运行；在你自己的库里，把 `--root` 换成 `personal_vault`，把承诺 id 和回答文件换成你自己的。

1. 开启会话，再取出这项承诺的上下文：

   ```bash
   python3 scripts/ros.py --root examples/scheduler-demo-zh today
   python3 scripts/ros.py --root examples/scheduler-demo-zh context commitment:occlusion-paper
   ```

   `today` 开启会话，列出需要你决定的事。`context` 打印这项承诺、它依据的卡片和已有的判断，倒数第二行是 `[交付 4 项；排除 0 项]`，最后一行是这次交付的回执 `[上下文回执 ctx:…]`；和你在同一个文件夹里工作的助手，就是用这条命令取材料的。

2. 把起草的任务写成任务包：

   ```bash
   python3 scripts/ros.py --root examples/scheduler-demo-zh run judgment --target commitment:occlusion-paper --executor copy_packet
   ```

   `run` 先问要不要把内部材料放进任务包，回答 `y`；不放的话，包里没有内部材料，回答也就没有可核对的版本。然后它把任务包写到库里 Git 忽略的 `06_active_context/work_state/ros/packets/` 下，并打印形如 `ros-run-…` 的运行编号和对应的 `collect` 命令：

   ```text
   任务包已写到 …/06_active_context/work_state/ros/packets/ros-run-0406186c6e1b.md（运行 ros-run-0406186c6e1b）。把它交给你的 AI 助手；拿到回答后运行 ros collect ros-run-0406186c6e1b --file <回答文件>
   ```

3. 把回答收回来。平时你把任务包交给助手，把它的回答存成文件；这里用演示库随附的示例回答。下面的编号只是示例，输入时换成你的 `run` 打印出的那个：

   ```bash
   python3 scripts/ros.py --root examples/scheduler-demo-zh collect ros-run-0406186c6e1b --file examples/scheduler-demo-zh/sample-answer.md
   ```

   ```text
   运行 ros-run-0406186c6e1b 返回，产生 1 个候选（尚未准入）：
     ros admit c-d6f6cfd9
   ```

   `collect` 把回答回收为候选，并打印形如 `c-…` 的候选编号和 `admit` 命令。依据没写版本的，按任务包发出时的版本核对：卡片此后改过，或任务包里没有这张卡，`collect` 就退回草稿，这次运行仍开着，可以再交一次。

4. 看这个候选会改什么，然后收尾。同样，候选编号换成你的终端里打印的：

   ```bash
   python3 scripts/ros.py --root examples/scheduler-demo-zh admit c-d6f6cfd9
   python3 scripts/ros.py --root examples/scheduler-demo-zh close
   ```

   `admit` 打印它会对 `06_active_context/research-portfolio.md` 做的改动，但不写入。演示库的文件始终不变，到这里就可以停；这时 `close` 结束会话，并把这个候选列为尚未决定：

   ```text
   本次会话开始以来回收或登记、尚未准入也未拒绝的候选（未写入）：
     · 候选 c-d6f6cfd9：commitment:occlusion-paper · j-occlusion-gap：A 在标准划分上领先 B，还说明不了重度遮挡下的情况；先测这个子集，再说鲁棒性。
   ```

   在你自己的库里，`admit` 会问你并写入这个候选，和第 2 步第 6 小步一样；如果它是用来替换旧判断的，再照附录 B 把旧的那条留作历史。

按当天日期在演示库上运行，`today` 还会列出演示库里原有的判断缺少本机确认记录和几条来自日期的提醒，原因见上面「如果看到的不一样」。走查留下的记录在 Git 忽略的 `examples/scheduler-demo-zh/06_active_context/work_state/` 里，不影响受跟踪的文件。

### 在演示库上收窄一条判断

第 1 步的演示走的是原样确认。来源更正以后，结论常常只有一部分还站得住，这时选 B，写一条收窄的判断。下面在演示库的一份副本上走一遍，不动你的库，也不动仓库里的文件。

先复制演示库，允许这份副本写入（第二行改的就是让演示库只打印的那一项设置），把来源的更正写进论文卡，再运行 `today`：

```bash
cp -R examples/scheduler-demo-zh ~/ros-narrow
perl -pi -e 's/public_starter/personal_vault/' ~/ros-narrow/config/ros.json
printf '\n协议第 2 版：重度遮挡子集重新标注了，旧标签作废；轻度和中度没有变。\n' >> ~/ros-narrow/01_knowledge/papers/example-benchmark.md
python3 scripts/ros.py --root ~/ros-narrow today
```

「待判断」下会有这一项；同时列出的其他确认请求和日期提醒与这个例子无关：

```text
    · [b5d4e33c7c] 判断「先在遮挡条件下比较 A 和 B，暂不扩大数据集。」的依据变了
        依据已变化：示例遮挡基准（虚构）（01_knowledge/papers/example-benchmark.md）
        A 复核后仍成立：刷新依据版本并确认 → ros admit --reconfirm j-occlusion-scope
        B 判断需要修改：写新的判断块 → ros propose judgment --file <草稿> --target <卡片或 commitment:id>
        C 维持现状，暂缓 → ros decide b5d4e33c7c defer --until <日期>
```

改动只碰到重度遮挡，所以结论收窄到轻度和中度。把新判断写成草稿，用 `改了` 一行写明它取代哪一条、为什么，再登记：

```bash
cat > ~/ros-narrow/draft.md <<'EOF'
> [!judgment] j-occlusion-scope-v2
> 结论：先在轻度和中度遮挡下比较 A 和 B，暂不扩大数据集。
> 依据：01_knowledge/projects/occlusion-tracking.md · 01_knowledge/papers/example-benchmark.md
> 适用条件：本季度不引入新的外部数据；重度遮挡等新标注核对之后再比
> 改了：j-occlusion-scope · 全部 · 重度遮挡子集重新标注，这部分先撤出比较
EOF
python3 scripts/ros.py --root ~/ros-narrow propose judgment --file ~/ros-narrow/draft.md --target commitment:occlusion-paper
```

```text
已登记 1 条候选：
  ros admit c-9036361a
```

在你自己的终端运行 `python3 scripts/ros.py --root ~/ros-narrow admit <候选编号>`。它显示新判断写进文件后的样子，下面附上被它改动的旧结论「先在遮挡条件下比较 A 和 B，暂不扩大数据集。」，你回答 `y` 就写入。下一次 `today` 会提示旧的那条已被取代：

```text
已写明被全部取代、还标着现行的判断 1 条（j-occlusion-scope 被 j-occlusion-scope-v2 取代）：要转成历史，在终端运行 ros admit --history <旧判断 id>，例如 ros admit --history j-occlusion-scope
```

运行其中的 `admit --history j-occlusion-scope`，回答 `y`，旧判断就作为历史留在卡上，不再要求复核。来源改了哪里、结论收窄到哪里，以后从这两条判断就能看出来。看完把 `~/ros-narrow` 删掉即可。

### 现在你能做到

论文、协议或材料变了，你会更新卡片，看到依赖它的判断回来，并选择保留、修改或延期；需要时，你也会让助手起草一条判断，再由你决定留不留。这也就是 ReSearchOS 每天在做的事。下一步，你会把更多论文、人物和会议记进库里，并给这个方向写一份摘要，让助手知道做什么事该读哪几张卡。

## 4. 第 4 步：让库长起来

前三步之后，库里只有一个项目、一张论文卡和一条判断。接下来的一周，把平时用到的东西一点点记进来：更多论文，合作者，开过的会，做过的决定。卡片多了，助手每次读哪几张就成了问题，所以这一步还要写两页摘要，并学会两条命令：`plan_context.py` 列出一项任务该读哪些卡，`ros context` 把卡片取给助手。

卡片里写的是你或助手对材料的理解，写下来不等于它已经是确认过的长期记忆，更不等于可以公开的事实。从一份来源、一张卡片开始：卡片写清这份来源的范围、哪些内容核对过、还缺哪一个事实；核对过第一版结果，再按需要补项目历史、报告、决策理由和其他来源。也不必先攒够卡片才开始用：你给出的来源就是第一张工作卡片，眼前的证据不够时，再去库里找别的。

### 这一步你会用到什么

- `09_templates/basic/` 里的骨架。每类卡一份，开头的填写说明写了放在哪里、每个值是什么意思。
- [examples/starter-cards/zh-CN/](../examples/starter-cards/zh-CN/README.md) 里填好的样子：同一个虚构故事串起研究身份摘要、方向摘要、项目卡、论文卡、决策卡、启发式卡、风格卡、人物卡和会议卡，并讲了三层读法、成熟度和敏感性。
- 两条命令：`python3 scripts/plan_context.py <任务> --vault personal_vault` 和 `python3 scripts/ros.py --root personal_vault context <卡片路径>`。

### 动手做

1. **加卡片，每次几张。** 用到什么记什么，不必一次导入全部：

   | 卡片 | 骨架 | 放在哪里 | `sensitivity` |
   | --- | --- | --- | --- |
   | 论文或其他来源 | `paper.zh.md` | `personal_vault/01_knowledge/papers/` | `internal` |
   | 人物 | `person.zh.md` | `personal_vault/04_people/collaborators/`；你自己的档案放 `personal_vault/00_identity/profile.md` | `sensitive` |
   | 会议 | `meeting.zh.md` | `personal_vault/06_active_context/meetings/`，文件名以日期开头 | `sensitive` |
   | 决策 | `decision.zh.md` | `personal_vault/02_decisions/`，文件名以日期开头 | `internal` |

   `--init` 建出的库里只有 `01_knowledge/` 和 `06_active_context/`，别的目录不存在时先建，例如 `mkdir -p personal_vault/04_people/collaborators personal_vault/02_decisions`。记一次会是这样：

   ```bash
   mkdir -p personal_vault/06_active_context/meetings
   cp 09_templates/basic/meeting.zh.md personal_vault/06_active_context/meetings/2026-11-12-benchmark-sync.md
   ```

   每张卡带有 public、internal、sensitive 或 private 的敏感性标签。大多数卡写 `internal`；人物卡和记录别人说话的卡写 `sensitive`；`private` 的卡 `ros context` 从不打包，只用于你不想交给助手的卡。在 `personal_vault/` 里，简短的当前状态放入 `06_active_context/`，有来源的摘要放入 `01_knowledge/`，决策与取舍放入 `02_decisions/`，人物上下文放入 `04_people/`，可复用方法放入 `05_workflows/`；完整的放置表见[新材料放置规则](reference/WHERE_TO_PUT_NEW_MATERIALS.zh.md)。原始材料留在原处、放在仓库之外：卡片记下路径，很多时候已经足够，不要只为了放进库里而复制原始文件。库里的任何内容，不经[安全导出规则](reference/SAFE_EXPORT_POLICY.zh.md)下的单独复查，都不会公开。`09_templates/` 里的完整模板（`project-template.md` 等）多了后期用得上的治理小节，现在用不到。

2. **写两页摘要。** 研究身份摘要是整个库的入口，写你的研究方向、当前主线和做研究的习惯；方向摘要是一个方向的入口，列出这个方向的卡片，并用一张表写明做什么任务读哪张卡：

   ```bash
   mkdir -p personal_vault/00_identity personal_vault/01_knowledge/capsules
   cp 09_templates/basic/research-identity.zh.md personal_vault/00_identity/research-identity.md
   cp 09_templates/basic/capsule.zh.md personal_vault/01_knowledge/capsules/thesis-ch2.md
   ```

   这两页都写 `sensitivity: internal`。用助手走过首次上手的，这两页已经建好；新的方向照同样方式再加一份方向摘要；它有了自己的项目，就在承诺清单里照第 2 步的写法再加一项承诺。助手每次先读它们：`plan_context.py` 会把它们列在任务文件前面。

3. **看一项任务该读哪些卡。** 把 `<任务>` 换成任务的名字，例如 `paper_writing`（写论文）；全部任务用 `python3 scripts/plan_context.py --list` 列出：

   ```bash
   python3 scripts/plan_context.py paper_writing --vault personal_vault --mode quick
   python3 scripts/plan_context.py paper_writing --vault personal_vault --mode standard
   ```

   它按读取档列出助手要读你的哪些卡，跟着库的语言走，不用加 `--lang`。三档各读什么，见下面的「保持读取范围小」。

4. **把卡片取给助手。** 助手不直接打开你的卡片文件，而是运行下面这样的命令，路径换成你自己的卡片：

   ```bash
   python3 scripts/ros.py --root personal_vault context 01_knowledge/papers/split-benchmark.md
   ```

   `ros context` 按卡片的敏感性标签决定带不带这张卡：public 和 internal 的直接打包；sensitive 的要你在自己的终端里回答 y 才打包，助手代你运行时不打包；private 和没写标签的从不打包。

5. **在助手里做一件真实的事。** 给出一个目标和一份来源，做法见下面的「在 Agent 客户端里走一个闭环」。

### 你应该看到什么

库里有了风格卡、研究身份摘要和方向摘要之后，`plan_context.py paper_writing --mode standard` 的输出开头是这样的（示例卡片；库里的路径会印成完整路径，这里缩写为 `personal_vault/…`）：

```text
任务: 论文写作 (paper_writing)
…
读取档位: standard / 5 files / 35000 tokens

本轮只读:
- personal_vault/03_cognition/style/writing.md
- personal_vault/00_identity/research-identity.md
- personal_vault/01_knowledge/capsules/occlusion-tracking-capsule.md
- 05_workflows/research_work/paper-writing.zh.md
- 09_templates/standard-agent-prompts.zh.md

方向摘要点名的卡（任务需要哪张，就用 ros context 取哪张）：
- personal_vault/01_knowledge/projects/occlusion-tracking.md
- personal_vault/01_knowledge/papers/example-benchmark.md
…
```

还没写的卡会列在「你的库里还没有（本次跳过；想写时从模板开始）」下面，每张给出从哪份骨架开始；在它写好之前，助手先跳过。

助手用 `ros context` 取一张 sensitive 的卡时，输出是这样的：

```text
[交付 0 项；排除 1 项]
  已排除 04_people/collaborators/lin-ke.md：敏感卡片只在研究者本人的终端里显示。需要时在你自己的终端运行同一条命令，问到是否在这里显示时回答 y
[上下文回执 ctx:f0e3f4c7…；去向 session_agent:claude_code]
```

### 如果看到的不一样

**助手说某张卡被排除时。** 助手用 `ros context` 取卡片，输出快结束的地方有一行像 `[交付 1 项；排除 1 项]`，其中「排除」数的是没打包的卡，下面每张没打包的卡一行，说明原因，最后一行是上下文回执。被排除的通常是 sensitive 的卡，比如人物卡或会议卡：它们记的是别人，所以不交给助手，助手也不该改为直接打开文件。任务确实需要这张卡时，你在自己的终端运行 `python3 scripts/ros.py --root personal_vault context <卡片>`，回答 `y`，再只把任务需要的部分复制给助手。随附的承诺清单标为 internal，所以项目的问题和判断会被打包；没写标签的卡片或承诺清单不打包。要记住，标签只管 `ros context` 打包什么，管不住助手自己直接打开文件。

### 保持读取范围小

读取档位同时限制首轮文件数和估算 token：

| 档位 | 首轮文件 | 估算总 token | 适用场景 |
| --- | ---: | ---: | --- |
| `Quick` | 1 | 约 10k | 已有精确来源或窄问题。 |
| `Standard` | 最多 5 | 约 35k | 需要一份工作流程和少量项目背景。 |
| `Evidence` | 最多 8 个指定文件 | 约 60k | 正式的说法或公开的输出需要核对。 |

默认从 `Quick` 开始；你给出了具体的论文、草稿或目标路径时，Quick 就从那个文件读起。Standard 可以再加一份工作流程、项目页和少量正式卡片；Evidence 只加能回答眼前核对问题的核对记录、阅读笔记或原件。说得清缺的是哪个事实或哪个判断，才升一档；文件数或 token 快要超了，就少读几个文件、分批处理。这样既省 token、少带无关的内容，库本身又一张卡不少。读取档和助手的「思考深度」是两回事：缺材料时提高读取档；推理步骤多、判断难时，在助手里把思考深度调高（有的客户端叫推理强度或 effort）。用哪个模型、思考多深，都在助手里设置。结果是普通回答、成果文件还是要写回卡片的候选，由任务本身决定，不用你事先分类。只是讨论、推理和起草，直接在助手里按仓库说明做就行，不需要交接。

在你自己的库里，给 `python3 scripts/plan_context.py <路线> --mode quick`（或 `standard`、`evidence`）加上 `--vault personal_vault`，它会按读取档列出助手要读你的哪些卡。它跟着库的语言走，不用加 `--lang`。

- **quick 只读一张。** 对外的任务（例如回复外部请求、导出前检查）先读边界卡，其他任务读这类任务的风格卡，都没有时读研究身份摘要。
- **standard 首轮最多 5 个文件。** 研究身份摘要、风格卡、方向摘要、这项任务的工作流程，以及这条路线另外点名的卡（例如写申请前的边界卡）。方向摘要里点名的卡单独列成一组，助手需要哪张，就用 `ros context` 一张张取，它们不算在首轮这 5 个文件里。
- **evidence 首轮最多 8 个文件。** 在 standard 之外，写论文和写申请时再加两张索引卡，即成果与使用边界和论文作者角色（库里有这两张时才列）；原件只打开这些卡「证据边界」里写明的，而且要有一个说得出的核对问题。

还没写的卡也会列出名字，并给出从哪份骨架开始；在它写好之前，助手先跳过。

### 在 Agent 客户端里走一个闭环

不建库、不用调度器（`ros` 这套命令），也可以直接在助手里做事；有了库之后，同样的几步照样适用。

用 Claude Code、Codex、Gemini CLI 或其他能读写本地文件的 AI 助手打开本文件夹。第一次只需要四件事：目标，即现在要回答、整理或产出什么；来源，即一份你提供的材料或一个明确公开链接；结果，即回答、可打开的成果文件或可核对的 diff；边界与下一步，即哪些是来源事实、哪些仍是候选、接下来做什么。

有具体任务时，直接交出来源：

```text
我这里有一份 PDF：[链接或本地路径]。它是：[公开 / 在投 / 内部 / 边界不清楚]。

请用 ReSearchOS 帮我理解它，并把它和[我的任务]联系起来。先读 AGENTS.md，只补充读取当前任务需要的最小工作流或目标文件。请返回材料边界、短阅读笔记、候选判断、建议保存位置和需要我确认的内容。在我批准候选内容和证据边界之前，不要写入长期记忆。
```

助手应说明读了什么、有意没读什么，哪条路线合适，涉及什么隐私或导出边界，以及结果是普通回答、成果还是拟议的长期变化。好的阅读笔记写清：原文说了什么、你怎么理解、一个局限、还缺什么、下一步；并分清原文支持什么、什么还没验证过。

普通回答已经够用就停；无论如何，说得出依据什么、还有什么没定、下一步做什么，就可以停了。只有内容值得长期留下、而且说得出该存进哪张卡时，才把它留作候选；之后你批准它、再检查一遍，仍是分开的两步。想接着用自己的材料，按第 2 步操作，并告诉助手在你确认前不写文件。

每一轮都是同样几步：

```text
一个目标 + 最少的来源
  -> 助手在说好的范围内工作，或运行一条命令
  -> 得到三种结果之一：回答、成果文件，或一处等你决定的候选改动
  -> 你核对来源、还不知道的地方、敏感性和实际效果
  -> 你批准之后才改长期内容，并留下检查结果、记录和改回去的办法
```

四条规则守住这一轮：助手的输出先是候选；任务做完不等于证据确认；程序生成的数据文件只是展示，一切以 Markdown 卡片为准；私人材料要单独复查才能公开。这些规则背后的几种状态见系统参考的[状态与权威模型](system-reference.zh.md#状态与权威模型)；来源路径只说明证据从哪里来，从来不是保存的位置。

### 现在你能做到

你的库里有了论文、人物、会议和决策卡，有两页摘要告诉助手先读什么；你会查一项任务该读哪些卡，知道哪些卡会交给助手、哪些不会，也会在助手里从一个目标和一份来源走完一轮。完成一个闭环就停：只有每个新文件都说得清归哪一层管、证据边界在哪里，扩大库才有意义。下一步记的不再是材料，而是你自己的做法。

## 5. 第 5 步：做法、成熟度与体检

用了一个月左右，库里记下的材料够多了，有三件事值得补上。第一，把你反复纠正助手的地方记成卡片，它下次就照你的做法来。第二，给卡片标上它长到了哪一步。第三，定期检查库本身：链接断没断，标签对不对，手上到底有几件事，备份了没有，`today` 先列哪些承诺。

### 这一步你会用到什么

- `09_templates/basic/` 里的 `style.zh.md`、`heuristic.zh.md`、`boundaries.zh.md` 等骨架。
- 两条命令：`python3 scripts/build_public_starter_data.py --personal-vault`（库体检）和 `python3 scripts/query_research_agenda.py`（议程查询）。

### 动手做

1. **写风格卡。** 某类工作反复出现时，从 `09_templates/basic/` 加上对应的卡。风格卡用 `style.zh.md`，放在 `personal_vault/03_cognition/style/<任务>.md`，记的是你做某一类任务的习惯，`<任务>` 取 `writing`、`review`、`proposal`、`figures-talks` 或 `mentoring` 之一；助手在读取档 quick 先读对应的那一张：

   ```bash
   mkdir -p personal_vault/03_cognition/style
   cp 09_templates/basic/style.zh.md personal_vault/03_cognition/style/writing.md
   ```

   每一条写规则、为什么、怎么用和出处。你纠正助手时，它先把这次纠正记在「出现过一次的纠正」里；同一个纠正再出现，就把它升成一条做法，每次都要你同意才加进去。交稿之前，助手拿成稿对照用得上的几条查一遍（[示例](../examples/starter-cards/zh-CN/03_cognition/style/writing.md)）。

2. **写启发式卡。** 启发式卡记你做研究的一条习惯：规则、什么时候用、什么时候不用。用 `heuristic.zh.md`，放在 `personal_vault/03_cognition/heuristics/`（目录不存在时先 `mkdir -p personal_vault/03_cognition/heuristics`）。它和风格卡一样写的是你的做法，助手起草后先给你看，你同意才写。

3. **需要时补上其他卡。** 边界卡 `personal_vault/00_identity/boundaries.md`（`boundaries.zh.md`）用你自己的话写哪些材料从不交给助手、哪些事对外不说、机构或期刊对 AI 工具的规定、发出去前要谁点头；对外的任务先读它。写论文和申请到了 evidence 档，会再读两张索引：成果与使用边界（`outputs-index.zh.md`，放在 `01_knowledge/papers/`）和论文作者角色（`author-roles.zh.md`，也放在 `01_knowledge/papers/`），用来核对说法能不能对外讲、贡献有没有出处。同一文件夹里还有审稿意见、基金申请、学术邮件、给学生的反馈和心智模型的骨架（`review.zh.md`、`grant.zh.md`、`message.zh.md`、`feedback.zh.md`、`mental-model.zh.md`），每份的填写说明里写了放在哪里。

4. **标成熟度。** 每类卡用一个字段标它长到了哪一步：论文和报告卡用 `analysis_state`（M1 到 M3），项目卡用 `project_maturity`（I0 到 I3），人物卡用 `relationship_maturity`（R0 到 R3），方向摘要用 `group_level`（G0 到 G2）；启发式卡用 `confidence` 和 `status`，风格卡只用 `status`。只有来源、链接和确认变多了才升级，字数变多不算。这些标签都是可选的，不想管就留着骨架里的默认值：`ros` 不看它们，它们告诉你和助手一张卡长到了哪一步。需要理解 M/I/R/G 标签，或把卡片缺口变成有边界的 Work 任务时，再读[卡片成熟度与增强](reference/CARD_MATURITY_AND_ENHANCEMENT.zh.md)。

5. **给库做体检。** 每次手工改过卡片，都可以跑一遍。照体检结果改卡之前要知道一件事：被判断引用的卡，哪怕只改了一个链接，依赖它的判断都会回来等复核；已经延期的仍等到约定的日期：

   ```bash
   python3 scripts/build_public_starter_data.py --personal-vault
   ```

   它只读不写，检查仓库里的 `personal_vault/`，在「库体检」下列出手写的库常见的问题：链接到不存在的文件、`sensitivity` 标签写错、Agent Summary 是空的、frontmatter 某行末尾带了 `#` 注释（会被当成值的一部分）、方向摘要比它列出的卡更旧、以及卡片 `source` 写的原件在本机找不到（只是提醒）。承诺清单本身由 `ros today` 和 `ros rules --check` 检查。

6. **查手上有几件事。** 问「我当前主责多少任务」时，运行：

   ```bash
   python3 scripts/query_research_agenda.py --view lead-active
   ```

   也可以用 `lead-all`、`support-active`、`support-all`、`waiting`、`queued`、`conditional`、`paused`、`review`、`unclassified`、`all` 查看明确分层。库里有 `personal_vault/06_active_context/research-portfolio.md` 时它读你的承诺清单，否则读虚构的示例议程。某项承诺没写 `responsibility`，或者写了它不认识的值，会被归到 `unclassified`，不会被当成你主责的。报出的数量也不一定完整：只有清单的覆盖核对还有效、又没有尚未归类的候选时，才算完整的数量；输出的「覆盖」一行写着「未闭合」时，它只是已登记的数量。输出按时间分栏只是为了排序，不决定清单里有什么。

7. **备份。** `personal_vault/` 不在 Git 里，你要自己备份它（复制整个文件夹，或放进你自己的私人备份）：删掉的判断块或卡片没法从本仓库恢复。想给库做版本管理，就另建一个没有公开远程的私人仓库副本，并在那个副本的 `.gitignore` 里删掉 `personal_vault/`。无论哪种做法，都用同样的 `personal_vault/` 布局。

   **升级和恢复。** 停止写入后保留同一时点的完整个人库（含 `06_active_context/work_state/`）和对应程序版本。只复制卡片或克隆 Git 仓库可能丢失确认、草稿和未决事项。先在副本上用 `ros state <承诺编号>` 和 `ros today` 核对确认渠道、依赖和待办。本机未见确认记录时，先查原库，别批量重签。遇到台账不匹配，停止写入，从同一快照整体恢复，不拼接文件。旧账首次建立校验前的错配无法追溯。

   回退时另存升级后的工作，配套恢复旧程序与旧库。仅退回 v1.9.0 程序会让依赖代理转述的判断看起来前提已满足。回退后应人工复核这些前提。

8. **决定「今日」列什么。** `today` 只从承诺清单推出「今日」：所有主责（`lead`）、推进中（`mainline`）的承诺，加上 `deadline`（`YYYY-MM-DD` 日期）已到或已过的未关闭承诺，按 `priority` 排序。推进中的协作（`support`）承诺折成一行，`today --all` 展开；「待判断」收主责承诺里没有 `next_step` 或 `last_verified` 已过期的、等你处理的判断，以及写明的日期已到的卡片和判断。想改变列出的内容，就改承诺清单里的 `state`、`priority`、`next_step` 或 `deadline`；哪件事什么时候做，始终由你定。

### 你应该看到什么

库体检没有问题时，输出是这样的：

```text
你的库：读到 3 张卡，其中 2 张登记为资产。
库体检：没有发现问题。
没有写入任何文件。加上 --write 再运行一次，会补建缺少的库目录。
```

议程查询先报数，再逐项列出：

```text
已登记且核验的主责推进中 1 项 | 协作推进中 0 项 | 等待 0 项 | 排队 0 项 | 暂停 0 项 | 需关注 1 项
覆盖：未闭合，以上是已登记数量 | 已登记 1 项 | 已分类 1 项 | 覆盖候选 0 个
- [P0] 论文第二章 —— 在新划分上重跑基线
```

### 如果看到的不一样

- **库体检列出了问题。** 每一条都写明是哪张卡、哪一处，照着改，再跑一遍，直到它说「没有发现问题」；找不到原件的那一条只是提醒。
- **议程查询写着「覆盖：未闭合」。** 这时报出的数量只是已登记的数量，见上面第 6 小步。

### 现在你能做到

你的库里除了材料，还有你自己的做法：风格卡和启发式卡让助手照你的习惯来，边界卡守住不外传的东西。你会给库做体检、查自己手上有几件事、备份，并决定「今日」列什么。五步到这里走完了。真正有用的长期记忆仍需要你自己的论文、笔记、项目、报告、决策或关系上下文，并保留可追溯的边界，且只在当前判断需要时补充。

## 6. 其他用法

这一节收着五步主线之外的用法，各小节互相独立，需要哪个读哪个。

### 没有终端：只在浏览器里聊天

如果你在浏览器里用 ChatGPT 或 Claude，没法运行命令，`ros` 就跑不起来，来源变了把判断交回来复核的这一圈也就用不上。这是第一阶段的限制（见附录 D）。三层读法仍然有用。打开仓库的 GitHub 页面 <https://github.com/huuuuusy/researchos-public-starter>，点 **Code**，再点 **Download ZIP**，下载后解压。要用的骨架是 `09_templates/basic/research-identity.zh.md` 和 `09_templates/basic/capsule.zh.md`，填好的样子在 `examples/starter-cards/zh-CN/`。把骨架和你的发表清单一起贴进聊天，请 AI 帮你起草；方向摘要里「做什么任务读哪张卡」那张表，只列你会上传的卡。把这两页贴进聊天里项目的说明（project instructions），这是第一层；做某项任务时，只上传它需要的一两张卡，这是第二层；PDF、数据、原始笔记这类原件默认不放进聊天，这是第三层，只有要核对某个具体数字或引文时才上传一份。你贴进去和上传的内容都会发给服务商，所以[附录 C](#哪些不要交给助手)「哪些不要交给助手」清单上的东西一律不要上传。

如果你自己或帮你的人偶尔能运行一条命令，`python3 scripts/plan_context.py <路线> --vault personal_vault --mode quick --pack <文件>` 会把这一档要读的卡拼成一份可以直接粘贴的文本，例如 `~/Desktop/chat-pack.md`；换成 `standard` 会再加上方向摘要点名的卡。卡片包开头有一段写给聊天里 AI 的话（这些卡是你写的，里面的路径在你电脑上，需要别的就问你），用 `standard` 时末尾还附上这类任务的做法说明。放进去的只有 public 的卡，以及你在自己的终端答应后的 internal 卡；写明了去向的卡、sensitive 和 private 的卡都不放进来。在你自己的终端里，命令会告诉你没放进来的卡在哪里；对代理只报数量。它不会写进本仓库，除非写在 `personal_vault/` 下。

### 把整体看成一张图

`today` 告诉你眼下该做什么，`ros map` 让你看到判断都靠着什么、怎样走到今天：

```bash
python3 scripts/ros.py --root personal_vault map
```

它按此刻的记录现画一页，在浏览器里打开。一层是一段时间，层上的点是你的判断、承诺、卡片，以及判断引用的小节。依据改了，线就从它连到每一条靠着它的判断；你重看以后，它们再走到下一层。

![虚构研究的总体：9 月 14 日基准的两节改了，四条判断要重看；四天以后，还有两条在等。](figures/readme/time-map-zh.png)

- **从整体到一样东西。** 点一层，把它摊开。点一个点，走进它自己的网络：左边是它靠着的，右边是靠着它的。右侧一栏列出同样的关系，写明它是什么、为什么是这个样子、记在哪里、谁定的。按 `Esc` 退一步。
- **直接看一样东西。** 加上判断编号、卡片路径或 `commitment:<id>`，例如 `ros map j-baseline-split`。
- **时间从哪来。** 决定来自 `ros` 自己的记录。卡片以前的版本来自 Git，而 `personal_vault/` 默认不在 Git 里，除非你让它自成一个仓库（在里面运行 `git init`，以后随手提交）。没有这一步，图上只有你的决定和卡片现在的样子。
- **哪些不画。** 标为 public 和 internal 的卡片会画出来。sensitive 的要你在自己的终端回答 `y` 才画，看完那一页就删掉；private 的只报个数。这一页不改任何东西，也不从网上加载内容，但上面有你的标题，要像对待卡片一样对待它。

想让总体按主题分片，就在库的 `config/ros.json` 里用 `map_areas` 写明每片的名字和文件夹：`"map_areas": {"跟踪": ["01_knowledge/projects/tracking"], "论文": ["01_knowledge/papers"]}`。也可以请助手打开某样东西讲给你听，做法写在 [`skills/time-map`](../skills/time-map/SKILL.md)。

### 一条判断以另一条判断为前提

有时一条判断成立，只因为前面一条成立：你选这个基线，是因为先前定了只比较中度遮挡。把前面那条判断写进依据，加前缀 `judgment:`：

```text
> [!judgment] j-baseline-choice
> 结论：中度遮挡的比较沿用第一轮的跟踪器作基线。
> 依据：judgment:j-occlusion-moderate · 01_knowledge/papers/example-benchmark.md
```

`admit` 会把前面那条判断钉在它判断块的版本上，和钉住一张卡一样。前提须经本人接受，且它自己的依据仍须有效。只有代理转述时，直接或间接依赖它的判断都暂不成立，无须逐条回应额外提示。本人确认后，仍要核对下游引用的版本。前一条在等复核、而后一条的其他依据没变时，`today` 和 `ros recheck` 把后一条列在同一项下面，不另开一项；前一条从未被准入时，后一条单独成一项。两条各自都要重新确认：重新确认前一条，不会顺带确认后一条。

### 把一个方案先搁置

搁置一个方案时，可以写下什么变化值得再看一眼，以及你在哪里记录它。在判断里加一行 `重看`：先写条件，再写 `·`，再写你记录它的卡片小节，这里是你在论文卡里记的 `## Protocol` 一节：

```text
> 放弃的选项：这篇论文里的重度遮挡。
> 重看：定稿协议加入重度遮挡序列 · 01_knowledge/papers/example-benchmark.md#Protocol
```

`admit` 会像钉住依据一样钉住这一节。这一节变了，`today` 会列出一项，说被搁置的方案也许值得重看。它只是提议，什么都不会自动恢复。仍要搁置，就在自己的终端运行 `ros admit --reconfirm <判断 id>`，它会重新钉住这一节；改了主意，就照附录 B 替换这条判断。这一项还开着时删掉 `重看` 一行，不会悄悄关掉它：`today` 会在「待你回答的问题」下问你，确认不再需要时用 `ros answer <问题 id> cancel --reason "…"` 回答。钉住的小节后来找不到了，或同名标题不止一处，`today` 会说地址失联；这不表示内容变了：把 `重看` 一行改指它现在的位置，保留 `@` 后的版本，再按提示确认这次改动。小节改过名的，版本也会不同，`today` 会再提出重看：核对那一节后运行 `ros admit --reconfirm <判断 id>`。没写小节也没写日期的 `重看` 不会提醒。

等的是某一天而不是某处变化时，把小节换成日期：`> 重看：数据授权到期 · 2027-03-01`。从那天起，`today` 在「待判断」里列出这条判断。卡片也一样，在文件头写 `review_date: 2027-03-01`。卡片写上以后的日期、标成 `completed` 或归档，这一项就关闭；标成 `reference`、`closed`、`superseded`、`withdrawn` 或 `archived` 的卡片也不提醒。判断在自己的终端用 `ros decide <编号> defer --until <日期>` 推后；如果直接改判断块里的日期，再用 `ros admit --confirm` 确认这次改动。两者都可以用 `ros decide <编号> cancel --reason "…"` 不再提醒这个日期。只有你按 `YYYY-MM-DD` 写下的日期会提醒，多久没更新不会。

### 一条判断改了先前的一条

新判断改动了你已有的一条时，用 `改了` 一行写清：先前那条的 id，改的是 `全部` 还是 `一处`，哪里变了、为什么。几条 id 之间用顿号隔开。

```text
> [!judgment] j-occlusion-heavy-too
> 结论：中度和重度遮挡都比较。
> 依据：01_knowledge/papers/example-benchmark.md
> 改了：j-occlusion-moderate · 全部 · 定稿协议加入了重度遮挡序列
```

写了找不到的判断，或没写改多少，`propose` 会拒收。你在终端确认之前，先前那条的结论会和新判断一起显示。确认了一条取代 `全部` 的判断以后，`today` 会一直列出先前那条，直到你用 `ros admit --history <先前的判断 id>` 把它只留作历史；系统不替你改。留作历史不等于确认它的文字：你确认过的仍算确认过，只有转述的仍是转述。写 `一处` 时，先前那条仍然有效。`ros context` 和 `ros state` 会列出每一条说自己改了它的判断，前提是那条所在的卡片可以交付；两条说法相反时都列出，不替你选。

### 中断了怎么接上

中断后，在 `personal_vault/` 里留一份简短交接：问题、来源及版本、最后确认的判断（没有就写「无」）、还没定的候选、下一步。交接只是备忘，不等于批准了里面的候选。回来后先看来源有没有变，再接着做；你之前已经批准的事，在原来的范围内继续有效，不用再问一遍。核对交接和来源是否还对得上的命令，见系统参考的[中断后接续与 ReSearchOS 之外的修改](system-reference.zh.md#中断后接续与-researchos-之外的修改)。

### 把活交给别人，再收回来

用哪几条命令，看对方打开的是不是同一个库。

**同一个库。** 另一个助手，或者隔天的你自己，用的是同一个 `--root`。这时不需要任务包：用 `context` 读，用 `propose` 登记草稿。候选就留在这个库里，那次会话的 `close` 会连同结论列出来，由你用 `admit` 决定。

**另一个库，或者对方根本没有库。** 同事，或打不开你文件夹的助手，要靠任务包。在你自己的库里用 `run` 写出任务包；放入内部材料之前它会先问你，private 的卡片不会放进去，sensitive 的要你本人回答之后才放。文件由你自己发出。回答要收回到同一个库，因为只有写出任务包的那个库知道当时送出了什么：

```bash
python3 scripts/ros.py --root personal_vault today --for thesis-ch2
python3 scripts/ros.py --root personal_vault run judgment --target commitment:thesis-ch2 --executor copy_packet
```

将 `thesis-ch2` 换成实际承诺编号。只发送获准分享的任务包。请对方交回完整判断块，保留原库的运行记录。用发包时的运行编号和实际回复路径收回异议。

```bash
python3 scripts/ros.py --root personal_vault collect ros-run-b503d1e3ad91 --file ~/Desktop/answer.md
```

异议也写成一个新的判断块，带自己的依据；`改了` 一行写明它不同意哪一条、是谁提的：

```text
> [!judgment] j-baseline-split-wen
> 结论：在较小的基准上，划分的影响还没有成立。
> 依据：01_knowledge/papers/split-benchmark.md
> 改了：j-baseline-split · 一处 · 小文：较小的基准只跑了一个随机种子
```

名字以回答里写的为准，`ros` 不核实是不是本人。块外的文字（比如附言）不会保留。收回来的是候选：你的卡片不变，`admit` 会把异议和它针对的那条结论并排给你看。对于未标版本的依据，若当前版本与发包时不符，或该依据没有随包发出，`collect` 都会拒收；看过新版本，再发一份任务包。运行编号和候选编号只在自己的库里有效，提示找不到编号时，多半是 `--root` 写错了库。

### 在 ReSearchOS 之外改过文件

如果你或助手不经 `ros` 直接改了卡片，`ros` 没有经手这次修改，它的记录里也就没有这次批准。想留下凭据，就保存改动的 diff、你同意的那句话、改了哪些文件和检查结果。细节见同一节系统参考。

### 判断它有没有帮上忙

拿一件真实的任务来用，隔 24 到 72 小时、按平常的节奏再回来接着做。拿来对照的做法是：同一个模型、同样的材料和时间，再加一页你自己写的交接说明（问题、来源及版本、已有判断、下一步）。记下漏看了哪些证据、接上和纠正花了多少工夫、有没有严重错误、哪些判断变了、维护它费多少事，没比出好处的对比也要留着。装好了、合成测试通过了、工程检查通过了，都不等于有真人接受了它，也不等于证明了它对研究有帮助。报告解释了这条证据边界；其中的合成案例只用来说明怎么比，不能证明已测得的效率提升或研究者成长。

## 附录 A：命令与字段参考

命令行打印出的每个 `ros …`，都指 `python3 scripts/ros.py --root <文件夹> …`，而且 `--root` 要写在子命令之前。不带 `--root` 时，`ros` 把本仓库本身当作库来读，其中没有承诺。

### 本仓库里 `ros` 写什么

库里 `config/ros.json` 的 `runtime_scope` 一行，决定 `ros` 能不能写这个库的文件：

| `runtime_scope` | 用在哪里 | `ros admit` 做什么 |
| --- | --- | --- |
| `personal_vault` | V1.9 起用 `ros_demo.py --init` 建的库 | 把你接受的内容写进文件 |
| `public_starter` | 本仓库和它的演示库 | 只打印改动，文件保持原样 |

缺这个键、拼错或写成其他值，都算 `public_starter`。所以 V1.9 之前建的库，或手工从演示库复制的库，在你改这一行之前仍然只打印；库里别的内容都不用动。代码里的第三个值 `private` 属于技术报告里的原型，它还可以启动模型；本仓库不支持。

在你自己的库里：

- **接受。** `admit <候选>` 显示将写入的原文和所在文件，问你一次；回答 `y` 就写入，回答 `n` 就记下拒绝。挂在承诺下的判断，还会把编号加进那项承诺的 `judgments:` 一行。对文件里已有的判断，`admit --reconfirm` 和 `admit --history` 按编号问一次，不再显示原文；回答 `n` 什么都不写，也不留记录。
- **撤销。** 每次写入都打印回执和撤销它的那一行 `ros admit --rollback <回执>`。文件在那之后又改过时，它会拒绝；如果是后来的一次写入改的，先撤销后来的那次。
- **由助手转述。** 你同意之后由助手运行的 `admit <候选>` 会写入，卡片上写明待你本人确认，直到你在自己的终端运行 `admit --confirm <判断 id>`。重新确认、确认和定为历史，只有你本人回答时才生效。
- **一次处理多条。** 一份来源牵动许多判断时，`ros recheck --card` 写出一张可勾选的卡，`ros admit --card <卡的路径>` 问一次就执行勾选的各条；`admit --reconfirm-source <来源>` 把依据同一份来源的判断逐条问完。
- **规则。** 库里没有自己的 `config/extensions/rules/` 时，用的是本仓库的规则，`admit` 会拒绝写入规则修订：先把整个文件夹复制进库里。

在演示库里，`admit` 打印拟议差异和要贴的文本，`--confirm` 只记下你的确认，`--rollback`、`--card` 与 `--reconfirm-source` 给出说明后停止。

两种库里都没有命令会调用模型：`run` 只接受 `--executor copy_packet`。`start_researchos.py --mode personal-vault` 补建库里缺的文件夹并做一次体检，加 `--check` 只报告命令行工具能不能用。任务包、候选与会话记录只写进 `--root` 下的 `06_active_context/work_state/`。本仓库的 `.gitignore` 把这个文件夹排除在 Git 之外，`--init` 也会在新库里放一份；更早建的库如果自成 Git 仓库，要自己加上这一行。

`ros` 有 14 个子命令。多数先跑一次边界检查，记在同一份账里；`receipt`、`propose rule`、`admit --rollback` 与 `collect --abandon` 不跑。只有 `admit` 会写你的卡片、承诺清单或规则：

| 命令 | 做什么 |
| --- | --- |
| `today` | 开启会话，列出变化与待处理事项。「今日」列出主责推进中的承诺和 `deadline` 已到的承诺，推进中的协作承诺折成一行、`--all` 展开；「待判断」列出没有下一步或核实已过期的主责承诺，有判断等你处理的承诺，以及写明的日期已到的卡片和判断 |
| `close` | 结束会话：这次变了什么、还有什么没处理，以及已接受、已拒绝和尚未决定的候选；范围一行在其中有非零项时显示，或加 `--all` 显示 |
| `propose judgment`、`episode-close`、`rule` | 登记候选 |
| `admit` | 接受、重新确认、确认、定为历史或撤销，见上文；库本身是一个 Git 仓库时，加 `--commit` 还会为写入的文件做一次小提交；默认的 `personal_vault/` 放在本仓库里、被 Git 忽略，在那里文件照常写入，`ros` 会说明没有提交 |
| `decide` | 记下决定；`cancel` 与 `confirm` 只有你在自己的终端回答时才生效，`confirm` 可以一次给多个 id、只问一次；由助手转述的 `defer` 只记为代理转述，这一项照常列出，并打印要你在自己的终端运行的那一行 |
| `answer` | 记下回答；每个选项都只有你在自己的终端回答时才生效；`satisfied` 与 `cancel` 会关闭这条请求；只有检查依据是研究者判断时才提供 `satisfied`，出厂规则里没有这样的检查 |
| `state`、`context`、`rules`、`receipt` | 只读 |
| `map` | 只读你的记录，在 `work_state/` 下画成一页并打开（[图上有什么](#把整体看成一张图)） |
| `recheck` | 列出依据已变化的判断，按改动的来源分组；留有当时的文本或 Git 历史里有那个版本时，列出自所记版本以来改动的行；每组下面列出判断 id，以及仍成立时重新确认用的那一行（你自己的库是 `admit --reconfirm-source <来源>`，演示库是逐条的 `admit --reconfirm <判断 id>`）；`--card` 写出一张可勾选的卡。在推进的研究排在前面，其余折成一行、`--all` 展开。`recheck <卡片>#<对照单>` 比较两边实际用的设置，列出单子上没写的每一处差别（[对照单怎样写](../05_workflows/research_management/ai-agent-collaboration-workflow.zh.md#三比较之前先填对照单)） |
| `run` | 写出供复制的任务包，拒绝所有 provider |
| `collect` | 把任务包的回答收回为候选 |

### 承诺的字段与取值

承诺清单（commitment list）在声明范围内记录主责/协作、承诺状态、优先级、时效、负责人与角色、唯一下一步和权威来源。承诺（commitment）是项目当前唯一的下一步或下一次判断；`today` 列出的是它，而不是整个项目；无论用哪个客户端查看或继续，它都只保留一个有边界的状态和一个下一安全动作。一项承诺的最小写法见[第 2 步](#2-第-2-步建好你自己的库)，各字段的取值如下：

| 字段 | 取值 |
| --- | --- |
| `id` | 由你自己定的简短标识。 |
| `responsibility` | `lead` 或 `support`。 |
| `state` | `mainline`、`queued`、`conditional`、`waiting`、`paused` 或 `closed` 之一。 |
| `last_verified` | 写成 `YYYY-MM-DD` 的日期。 |
| `deadline` | 可选：真实外部事件的 `YYYY-MM-DD` 日期；从这一天起，不论状态如何，这项承诺都在「今日」里。 |
| `source_path` | 这项承诺依据的卡片，路径相对于 `personal_vault/`，由你自己定。 |
| `lifecycle_phase` | `scoping`、`planned`、`experiment_preparation`、`production`、`gated_operation`、`writing`、`release_preparation`、`submitted`、`under_review`、`rebuttal`、`decision`、`revision`、`accepted`、`published`、`paused`、`completed` 之一。 |
| `activation_trigger` | `lifecycle_phase` 取 `submitted`、`under_review` 或 `decision` 时还要写，即让这一项重新回到眼前的事件。 |

`ros` 用不了的值会列在 `today` 输出的「承诺清单问题」一栏和 `ros rules --check` 里，这项承诺不会悄悄从检查中消失。`ros` 不读 `lifecycle_phase` 和 `activation_trigger`，阶段写错或缺少触发条件不会被标出。`question`、`judgments`、`responsibility`、`state` 和 `priority` 是判断类字段，手工改过之后会留下记录，其中几种改动要你确认，做法见[附录 B](#附录-b替换一条判断以及改过承诺字段之后的确认)；`last_verified`、`current_stage`、`next_step` 这类事实不用确认。

### 入口命令

CLI 路线准备同一个“目标、来源、结果、边界”的闭环，不启动服务器；第二条命令给出第一次上手要读的那一个文件，即[首次上手说明](../08_exports/public_starter/onboarding-step-by-step.zh.md)：

```bash
python3 scripts/start_researchos.py --mode cli
python3 scripts/plan_context.py first_run_onboarding --lang zh-CN
```

## 附录 B：替换一条判断，以及改过承诺字段之后的确认

第 3 步里选了 B，就是要用一条新的判断替换旧的。下面仍用示例里的故事：改版之后，你认为应该先只比较中度遮挡。命令里的承诺 id、判断 id 和编号，都换成你自己的终端里打印的。

1. **起草新判断，用一个新的 id。** 把它写进仓库之外的草稿文件，比如 `~/Desktop/judgment-draft.md`：

   ```text
   > [!judgment] j-occlusion-moderate
   > 结论：改版后先只比较中度遮挡，重度遮挡等协议定稿。
   > 依据：01_knowledge/papers/example-benchmark.md
   > 改了：j-occlusion-scope · 全部 · 重度遮挡子集重新标注了
   ```

   `改了` 一行写明它取代哪一条、为什么。

2. **登记，再接受它。** 第二条命令里的候选编号，换成第一条打印出的那个，在你自己的终端里回答 `y`：

   ```bash
   python3 scripts/ros.py --root personal_vault propose judgment --file ~/Desktop/judgment-draft.md --target commitment:occlusion-paper
   python3 scripts/ros.py --root personal_vault admit c-6f5f2bfc
   ```

   `admit` 在问你之前，先显示新判断写进文件后的样子，下面附上被它改动的旧结论。回答 `y`，它就写入新判断块，并把新的 id 加进承诺的 `judgments` 一行。

3. **把旧判断留作历史。** 下一次 `today` 会点出被取代的是哪一条，并给出收起它的命令。在你自己的终端运行它，回答 `y`：

   ```bash
   python3 scripts/ros.py --root personal_vault today
   python3 scripts/ros.py --root personal_vault admit --history j-occlusion-scope
   ```

   旧判断块留在文件里，标上 `状态：历史`，依据不再复核，原来开着的那条复核也随之关闭。你以前怎么判断、为什么改了，以后随时看得到。

4. **收尾。**

   ```bash
   python3 scripts/ros.py --root personal_vault close
   ```

「本次的判断类改动」里这时有两行，新旧判断各一行，都是「本次会话已准入」；`today` 里这项承诺下面写的是「没有要复核的事项」。

### 手工改了承诺字段之后

手工改过的判断类字段，`close` 都会列出，其中三种改动要你确认：任何承诺的 `responsibility`；你主责（`lead`）的承诺的 `state`，包括把它关闭；你主责、还在进行的承诺的 `question` 和 `priority`。确认之前，每次 `today` 都会列出它们。其余的只记录，不问你：第一次写下的值、协作承诺的状态和优先级、已暂停或关闭的承诺的问题和优先级，以及 `judgments` 一行（每条判断本来就单独确认）。只记录不等于你确认过，`ros context` 会写明哪些字段的现值没有经你确认，并给出编号；想确认时，运行 `ros decide <编号> confirm`。

有要确认的，先运行 `close` 收尾，再在你自己的终端运行它打印的那一行，回答 `y`（下面的编号只是示例）：

```bash
python3 scripts/ros.py --root personal_vault decide 1f43c540ed confirm
```

由助手转述的调用只记为代理转述，这一条保持原状态。`last_verified`、`current_stage`、`next_step` 这类事实不用确认。

## 附录 C：安全规则与常见错误

### 开始前要准备什么

不需要会写代码，但要有三样东西。下面关于服务商的说明核对于 2026 年 12 月，之后可能有变。

1. 一个能在你电脑上运行命令的 AI 助手。没用过的话，最省事的是装 [Claude 桌面版](https://claude.com/download)，登录后点 Code 页面（[说明](https://code.claude.com/docs/en/desktop)）；也可以用 OpenAI 的 [Codex](https://openai.com/codex/)。两者都要付费订阅，例如 Claude Pro 或 ChatGPT Plus，价格以官网为准。Claude 和 ChatGPT 目前都不对中国大陆提供服务，注册和付费要在它们支持的国家或地区完成，在大陆的话请先确认能否使用。
2. Python 3.10 或更高版本。在终端里输入 `python3 --version` 可以查看。Mac 第一次运行 `python3` 时可能弹窗要求安装「命令行开发者工具」，装完通常只有 3.9；版本不够就从 [python.org](https://www.python.org/downloads/) 下载安装包，也可以直接请助手一步步教你。Windows 需要先装 WSL，难度较高，建议先在 Mac 上用。
3. 一点耐心对待确认弹窗。默认设置下，助手每次要运行命令或改文件，都会先弹出确认，看一眼它说要做什么再点允许。少数确认要你本人在终端里输入一条命令，助手会把命令给你；终端就是 Mac 上的「终端」App，Claude 桌面版的 Code 页面里也有一个终端面板。

### 你的材料会去哪里

卡片是你电脑上的普通文件，放在下载下来的仓库文件夹里的 `personal_vault/` 中。Git 忽略这个文件夹，正常提交和推送不会带上它，但这不是安全边界：如果仓库放在 iCloud「桌面与文稿」、OneDrive 或 Dropbox 这类同步文件夹里，同步软件照样会把它上传；含有真实材料的仓库副本也不要推送到公开的远程仓库。它不会自动备份，删掉仓库文件夹就一起没了，请把它纳入你平时的备份。ReSearchOS 的命令行工具本身不联网，但助手读到的文件和你在对话里说的话，都会发给助手的服务商（Anthropic 或 OpenAI）处理。卡片上的 `private` 等标签只决定 `ros context` 打包哪些材料，挡不住助手直接打开文件。

### 哪些不要交给助手

下面这些不要放进这个文件夹，也不要发给助手：被试或来访者的原始数据、能认出具体个人的个案记录、访谈录音和逐字稿、含个人信息的伦理申请材料与知情同意书、你正在审的稿件和别人尚未公开的手稿或数据，以及你不愿交给服务商的未公开基金构想。需要提到这类材料时，卡片里只写它在哪里、是什么（例如「伦理批件，存在学校网盘」），不写内容。所在机构或伦理委员会对使用 AI 工具另有规定的，以规定为准。[审稿工作流](../05_workflows/research_work/peer-review.zh.md)照同样的规矩办：助手依据你自己的笔记工作，不看稿件本身。

### 仓库安全与常见错误

不要提交 API 密钥、令牌、`.env` 或本地运行配置，也不要把真实敏感人物、未公开稿件、真实关系笔记、原始语料或私人运行日志放进本仓库。发布前，`python3 scripts/validate_public_safety.py` 会检查这些内容。

公开 demo 的跟踪文件约 19 MB，连同 Git 历史约 100 MB，不复制任何私人的库。ReSearchOS 不治理你的磁盘空间，也不因空间阈值自动删除你的材料。系统只约束自己产生的冗余，具体见[低冗余运行契约](system-reference.zh.md#低冗余运行契约)；本机空间较低或会话副本较大时只给出非阻断提醒。

常见错误是：任务尚未明确就扫描整个仓库；把 Agent 回答当成已确认记忆；把生成的 JSON 数据当作权威来源；把真实材料放在 `personal_vault/` 之外，或把含有真实材料的 clone 推送到公开远程仓库；在 Markdown 或受跟踪配置中写入密钥；删除虚构示例；期待一个空库自己理解一个研究领域。正确使用时，助手会说明读了什么、刻意没读什么；每个来源都有边界；每个解释都先成为候选；每个长期变化最后都有验证结果，或一个明确的缺失证据。

## 附录 D：第一阶段的范围

现在是 ReSearchOS 的第一阶段：一个人用，材料是你电脑上的文件，拍板在你自己的终端里。这一节把本仓库做什么、不做什么集中讲清楚；手册其他地方只在用到时提一句。

`ros` 可以读卡片、做检查、准备交给助手的任务包，并把你接受的改动写进你自己的库，每次写入都有回执，在文件再被改动之前可以凭它撤销。演示库只打印要做的改动；文档里把这叫「复制回退」或「只复制」。它和技术报告里的原型用同一套核心代码，随附的数据都是虚构的。启动模型、维护写入和记下「这一步做完了」，都只在原型里有。[技术报告](technical-report.zh.md)描述的就是这个原型，它能做的比本仓库多，报告里的主张不是本仓库的能力清单。同一套代码有三种用法：

| | 本仓库（出厂） | 用你自己的材料（第 2 步） | 技术报告里的原型 |
| --- | --- | --- | --- |
| 里面是什么 | 虚构的例子，可以公开 | 你自己的卡片，放在 Git 忽略的 `personal_vault/` 里 | 真实的本地研究材料 |
| `ros admit` | 只打印改动 | 把你接受的内容写进你的文件 | 同左 |
| 调用模型 | 从不 | 从不 | 通过本机的命令行工具 |
| 和别的私人系统相连 | 没有 | 没有 | 只在作者自己的部署里 |
| 公开出去 | 例子本身可以公开 | 任何内容都要先单独复查（见安全导出规则） | 同左 |

三种用法都可以配 Claude Code、Codex 或其他能读写本地文件的助手，没有哪一步要求你安装 Codex。执行设置、写入范围这类工程细节，见系统参考的[三种运行方式](system-reference.zh.md#三种运行方式)。

第一阶段的 `ros` 要在终端里运行。只在浏览器里聊天时它跑不起来，来源变了把判断交回来复核的这一圈也就用不上；这时还能怎么用，见第 6 节的[没有终端：只在浏览器里聊天](#没有终端只在浏览器里聊天)。

### 报告里的例子：来源被纠正后保住什么

下面的虚构比较沿用[报告第 4.1 节的贯穿会话](technical-report.zh.md)，展示来源更正前后的状态。哪部分受影响，由候选指出、由你来定；系统自己算不出来。

| 阶段 | 来源、判断与未决条件 | 核对什么 |
| --- | --- | --- |
| 变化前 | 两组基准支持目标在画面内时 A 优于 B；重新出现后的情况未测试，实验已计划 | 证据、范围、未知与下一动作一起保留 |
| 来源更正 | 第二组上 A 的优势消失，第一组不变 | 来源变化触发复核，不裁定科学判断 |
| 候选 | 连同证据保留第一组说法，撤回第二组说法，重新出现的实验保持未决 | 基于更正后的来源版本审阅候选 |
| 决定边界 | 报告的会话里，只有研究者决定之后才准入；演示库里 `ros` 只显示拟议差异，不准入 | 分清拟议变化与已接受的长期状态 |

![构建系统自己重建，研究状态等研究者决定。](figures/architecture/researchos-r11-contrast-zh.png)

*构建系统自己重建，研究状态等研究者决定。论文的第二组基准被更正后，判断 J 来自第一组的证据保留，来自第二组的证据要复核，重新出现条件保持未决，另一个会话提出、论文并不支持的说法被拒绝。只有研究者的准入才写入。*

第 1 步和第 3 步能实际运行的演示用的是另一份虚构的演示库，它不执行报告里的准入；第 3 步收窄判断的例子里，收窄到哪里由你写出，不由系统算出。两个例子都不能说明它比「每次手写一页交接说明」更好。

## 附录 E：给维护者

这一节的内容平时用不到：工程检查、公开 demo 的投影，以及本地执行 provider 的配置。

### 工程检查

工程检查运行 `python3 scripts/validate_headless.py`。它验证完整的无 Dashboard profile：routing、receipts、runtime 与 provider 边界、task extensions、public safety、links 和 focused zero-dashboard 行为，且不为通过而放宽 authority 检查。它不是用 Agent 客户端读一份来源的前提。

### 关闭示例案例

这一步可选，只改变公开 demo 的投影。`python3 scripts/build_public_starter_data.py --disable-cases` 预览去掉虚构案例后的投影；加上 `--write` 会重写受跟踪的 `08_exports/public_starter/generated-public-starter-data.json`，所以除非你确实要发布不带案例的 demo，不要提交这个结果。`python3 scripts/build_public_starter_data.py --write` 会把它们恢复。关闭案例不删除任何文件；示例保留为字段和放置位置的对照。

### 本地执行 provider

除了 Agent 路线，也可以在文本编辑器或 GitHub 上直接读 Markdown，了解目录、案例和手册。Codex 图形界面适合 AI 协助阅读和修改，Codex 命令行可执行小型交接并记录日志；ReSearchOS 没有远程 API provider。ReSearchOS 不附带 Codex，本仓库也不会启动它。若要在独立私有 Agent 任务中执行复制出的任务包，按 OpenAI 当前官方说明安装 Codex 图形界面或命令行，并用 `command -v codex` 与 `codex --version` 检查。macOS 桌面应用可能把命令行程序放在 `/Applications/Codex.app/Contents/Resources/codex`；如果 `codex --version` 不可用而该文件存在，把它加入 `PATH`，或设置 `alias codex="/Applications/Codex.app/Contents/Resources/codex"`。不要把登录令牌、API 密钥或账号信息写入仓库。

本仓库登记了两个本地 provider：`codex` 与 `claude_code`，在这里两者都是 `copy_only`。`python3 scripts/runtime_profile_cli.py list --scope public_starter` 显示本仓库的只复制配置档，`show --profile codex --scope public_starter` 查看某个保留 provider 在本版中的投影；两者都不需要凭据或网络。公开运行态的默认配置是：

```json
{
  "provider_mode": "copy_only",
  "allow_local_codex": false,
  "execution_scope": "none",
  "maintenance_scope": "registered_actions",
  "allow_real_api": false
}
```

换成白话：本机 runner 关闭，只能运行登记过的维护动作（例如重建演示数据），也不调用真实 API。

不要把公开 starter 改成执行主机。本仓库只检查这两个本地命令行 provider，不启动它们，个人库里也一样；把任务派发给它们属于报告中的原型。要让它们做事，由你把任务包贴过去，或直接用它们打开仓库文件夹；命令行工具的登录信息留在仓库之外。检查命令是 `python3 scripts/validate_runtime_config.py` 和 `python3 scripts/start_researchos.py --mode personal-vault --check --provider codex`，后者会报告本机是否装了这个命令行工具。
