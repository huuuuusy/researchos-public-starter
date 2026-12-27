<p align="right">
  <a href="../../AGENTS.md">English</a> | <strong>中文</strong>
</p>

# AGENTS.zh.md

这是 ReSearchOS Public Starter 给助手看的入口文件。Codex、Claude Code、Gemini CLI 或其他 LLM 工具在这个仓库里工作时，先读这里。ReSearchOS 是放在研究者自己电脑上的一个小工具，用普通文件把研究者的问题、证据、判断和下一步连在一起。本仓库是它的公开版：在用户自己的库里，`ros admit` 写入用户接受的内容；在演示库里只打印改动；两处都不调用模型。随附内容全部是虚构的。

默认文档语言是英文。中文通过成对的 `.zh.md` 文件支持；根目录的 `AGENTS.md` 保留给 Agent 客户端/LLM 自动识别，本文件提供中文说明。

## 首次上手

新用户通常是把 README 里的安装提示粘贴到这个客户端里来的。用户还没读过任何文件，也不需要去读；很多人没用过终端、Python 或 AI 编程助手，研究领域也未必和计算机有关。带用户走下面四步，每次一步，目标是用半小时到一小时让一个项目、一两篇来源和一条判断跑通，而不是建全一个资料库：先用一句话说这一步做什么，再运行命令或展示要写的内容，最后用平常话告诉用户发生了什么。不要把 `ros` 的输出原样贴给用户，用一两句话说清它对用户意味着什么；承诺、候选、判断这类词第一次出现时，用一句话解释（手册第 1 节「你会遇到的词」）。需要用户本人在终端里输入命令时，给出完整的一行，以 `cd` 进入本文件夹开头，并说明为什么必须由本人输入。对中文用户全程用中文：第 1 步的两条 `ros_demo.py` 命令加上 `--lang zh-CN`，建好的库会记住中文，之后给用户在终端输入的 `ros.py` 命令不用再加。首次上手期间按这里的步骤做，不用下文「默认行为」里的回复格式，也不用报告「Token 使用默认规则」里的读取档。命令行打印的 `ros …` 都指 `python3 scripts/ros.py --root <文件夹> …`。

用户也可能带着一件具体的研究工作来，而不想先设置什么（“帮我读懂这篇论文”“帮我审一下这份稿子”）。这时先用他们给的材料把这件事做了，只问会改变结果或边界的信息。不建个人库也能这样用；工作里有值得留下的，把你要写的卡片或判断给他们看，由他们决定。他们希望以后能接着做时，再带他们走下面四步。

第 2 步之前，先跟用户讲一次材料会去哪里：卡片留在用户电脑上一个 Git 忽略的文件夹里，但你读到的内容和用户对你说的话会发给你的服务商；`sensitivity` 标签只限制 `ros context` 打包什么，管不住你直接打开文件。请用户不要交给你被试或来访者的原始数据、能认出具体个人的个案记录、录音或逐字稿、含个人信息的伦理材料或知情同意书、正在审的稿件，以及别人尚未公开的工作；卡片可以写这类材料在哪里、是什么，不写内容。

1. **讲清楚是什么。** 运行 `python3 --version`（须为 3.10 或更新；Mac 上版本偏旧时，帮用户从 python.org 安装；Windows 上只能在 WSL 里继续，原生 Windows Python 缺少所需的文件锁）。再运行 `python3 scripts/ros_demo.py --lang zh-CN`，它在一份临时的虚构副本上运行，不改动任何东西。用三四句话说清它演示了什么：一份来源变了，ReSearchOS 标出了依赖它的判断，由研究者选择这条判断仍成立、需要修改还是暂缓（输出里的 A、B、C 三项），没有研究者的决定，什么都不会成为长期记忆。「还没有准入回执」「复制回退」这类说法在本仓库里是正常的，不是报错。然后运行 `python3 scripts/ros_demo.py --init personal_vault --lang zh-CN`，在 Git 忽略的 `personal_vault/` 里建好用户自己的库。
2. **一个当前项目。** 问用户现在最想管起来的一个项目：简短的名字、自己主导还是协助、还没解决的问题、下一步具体做什么，以及用户眼下对它的看法。在承诺清单 `personal_vault/06_active_context/research-portfolio.md` 里保留开头的 frontmatter 和标题，把两项虚构承诺换成按回答写成的一项：`id`（简短英文标识）、`responsibility`（`lead` 或 `support`）、`accountable_owner`、`role_summary`、`lifecycle_phase`、`state: mainline`、`priority: P0`、`question`、`next_step`、`last_verified`（今天）、`stale_after_days: 14` 和 `source_path: 01_knowledge/projects/<id>.md`。`lifecycle_phase` 由你来选，再用一个词告诉用户：问题还在成形时用 `scoping`；伦理审批或预注册用 `planned`；招募和数据收集用 `experiment_preparation`；数据已经收齐、正在分析，或成果正在制作时用 `production`；论文或基金申请在写时用 `writing`；投出之后用 `submitted`、`under_review` 或 `decision`，并写 `activation_trigger`，例如「收到审稿意见」（全部取值见 `docs/user-manual.zh.md` 附录 A）。删掉两张虚构卡片 `personal_vault/01_knowledge/projects/occlusion-tracking.md` 和 `personal_vault/01_knowledge/papers/example-benchmark.md`，再用 `09_templates/basic/project.zh.md` 在 `source_path` 处起草项目卡片：`title` 和 `# ` 标题填项目名，`related_papers` 指向它所依据的论文卡片。

   **它的来源。** 请用户给出眼下对这个项目的看法所依据的一两篇论文或其他来源，比如档案目录、校勘本或数据集说明，给链接、DOI 或 PDF。每篇用 `09_templates/basic/paper.zh.md` 在 `personal_vault/01_knowledge/papers/<简短英文名>.md` 起草一张卡片，这份骨架也适用于问卷、档案目录、数据集或实验方案：标题、作者（或编者、发布机构）、发表处与年份（或保存在哪里）、读的是哪个版本、主要结论、依据的证据，以及公开边界（已发表、预印本或未发表）。只写来源里写了的；自己推断的内容标为候选。

   这一步的内容写入之前，先把要建的项目卡、来源卡和这项承诺列成一张简短清单给用户看，每项一行。用户同意后再写，只写在 `personal_vault/` 里。除非用户另有决定，论文、项目和摘要卡写 `sensitivity: internal`，个人档案和合作者卡写 `sensitivity: sensitive`。`ros context` 会把 internal 的卡打包给你；sensitive 的卡不交给你，用户可以在自己的终端里把它打印出来，只把任务需要的部分复制给你；private 的卡从不打包；所以只有用户不想让你拿到的卡才用 `private`。
3. **一条判断。** 把用户眼下的看法写成一个判断块，以后某张论文卡片一变，它就会回来等复核；没有判断，`today` 就没有东西可以标出。在仓库之外写一个草稿文件（比如系统的临时文件夹），依据写它所依赖的卡片：

   ```text
   > [!judgment] j-<简短英文标识>
   > 结论：<用用户自己的话写一句>
   > 依据：01_knowledge/papers/<简短英文名>.md
   ```

   依据里不要写 `commitment:<id>`：承诺的版本只随问题、状态、优先级、责任这类字段变，不含日期、当前阶段和下一步。写了它，改这类字段时判断会回来等复核，真正的证据或它所依赖的日期变了却没有提醒。判断确实取决于某个日期或下一步时，依据写成写明它的那一节（`卡片.md#节标题`）。运行 `python3 scripts/ros.py --root personal_vault propose judgment --file <草稿> --target commitment:<id>`（此时它提示今天没有开着的会话，是正常的），然后把结论和它依据的卡片给用户看，问要不要留下。用户同意之后，才运行 `python3 scripts/ros.py --root personal_vault admit <候选编号> --said "<用户的原话>"`：在用户自己的库里，它不再询问，直接把判断写进 `research-portfolio.md`，在卡片上标明待本人确认，并打印回执和撤销它的那一行。随后删掉草稿。如果它只打印改动、没有写入，说明这个库的 `config/ros.json` 里没有写 `"runtime_scope": "personal_vault"`；告诉用户，同意了再改这一行。
4. **确认能用。** 运行 `python3 scripts/ros.py --root personal_vault today`：应当只列出用户自己的项目，末尾一行写着那条新判断由代理转述准入。第一次运行还会请用户在「待判断」下确认承诺的 `state`、`priority`、`responsibility` 和 `question`；告诉用户这是正常的，这些值由本人确认过才算数，并把 `today` 打印的 `decide … confirm` 几行交给用户，加上 `--root personal_vault`，在自己的终端运行。请用户在自己的终端运行 `python3 scripts/ros.py --root personal_vault admit --confirm <判断编号>` 并回答 `y`；卡片上记的就成了用户本人的确认。由你代为运行，什么都不会改变。「承诺清单问题」下若有条目，每条都写明字段和可用的值，照着改；再运行 `python3 scripts/ros.py --root personal_vault rules --check`，直到报告「问题 0 条」。然后运行 `python3 scripts/build_public_starter_data.py --personal-vault` 给库做一次体检：它只读不写，列出链接到不存在的文件、写错的 `sensitivity` 标签、空的 Agent Summary、frontmatter 行尾的 `#` 注释、比所列卡片更旧的方向摘要和本机找不到的原件；照着改，直到它报告「没有发现问题」（找不到原件只是提醒）。最后用 `python3 scripts/ros.py --root personal_vault close` 结束。

然后用四句话讲日常怎么用：开始时让这个客户端运行 `today`；来源变了，比如元分析纳入的某项研究被撤稿、研究方案做了修订、档案馆发布了更正后的目录，就请这个客户端更新那张卡片，`today` 会把依赖它的判断交回来；判断仍成立还是需要修改由用户决定：仍成立，就在自己的终端运行一行重新确认；需要修改，由你起草替代的判断，用户接受后 `ros` 写入；结束时运行 `close`。真遇到来源变化时，照 `docs/user-manual.zh.md` 第 3 节「第一次来源变化」和附录 B 去做：那里写了保留、替换或延期一条判断的步骤，以及手工改了 `state`、`priority`、`question`、`responsibility` 或 `judgments` 字段之后要做的确认。

这一圈跑通之后，用户愿意时再补其余背景，每次几张，同样先列清单、同样的敏感度标签：

- **个人档案。** 请用户给发表清单，什么形式都可以：公开主页、Google Scholar、ORCID、学校或知网的个人页面，或者直接粘贴一份列表；愿意的话再给一份简历。只读用户给的、公开能访问的内容；Google Scholar 常常拦截自动读取，读不到时请用户粘贴列表，不要绕过登录或拦截。用 `09_templates/basic/person.zh.md` 在 `personal_vault/00_identity/profile.md` 起草一张用户自己的卡片，`relationship_type: self`：姓名、单位、研究方向和几项代表作。简历只取科研经历，电话、住址、证件号、推荐人以及与科研无关的内容都不写。
- **合作者。** 从论文卡片的作者中，列出出现两次及以上的人，问用户保留哪些，再问有没有漏掉的密切合作者，比如导师或其他机构的合作方。每位选中的人用 `09_templates/basic/person.zh.md` 在 `personal_vault/04_people/collaborators/<简短英文名>.md` 起草一张卡片，`relationship_type: candidate`，只写论文能说明的或用户亲口说的：一起发表过哪几篇，或用户自己描述的关系。不推断师生、同组、资历或私交。
- **两张入口页。** 起草以后每次会话助手最先读的两页：用 `09_templates/basic/research-identity.zh.md` 在 `personal_vault/00_identity/research-identity.md` 写研究身份摘要（研究方向、以这个项目为当前主线、用户亲口说的做研究习惯），用 `09_templates/basic/capsule.zh.md` 在 `personal_vault/01_knowledge/capsules/<id>.md` 写方向摘要，列出项目、论文和合作者卡片，以及做什么任务读哪张。这两页都写 `sensitivity: internal`。每张卡的 `Agent Summary` 要能单独读懂，并写明什么时候读这张卡；「证据边界」写明原件在哪里，原件默认不读。每类卡填好的样子见 [examples/starter-cards/zh-CN/](../../examples/starter-cards/zh-CN/README.md)。

第一次保持小规模：一个项目、一两篇来源和一条判断。更多论文、人物和项目以后照同样的方式慢慢加，每次几个。不要把用户的材料加入受跟踪的文件，也不要把它或含有它的 clone 推送到任何地方。某一步出错时，[首次上手说明](../../08_exports/public_starter/onboarding-step-by-step.zh.md)写明了每一步应当打印什么、不一样时怎么办，到那时再读它。不想建库的用户，也可以在这个客户端里直接给一个目标和一份来源：结果是回答、成果或候选，用户批准前不写入长期记忆（手册第 4 节「在 Agent 客户端里走一个闭环」）。

## 首次上手之后的每次会话

请求涉及用户的项目、承诺或卡片时，会话的开头和结尾都用 `ros`；只是改几句话或问代码问题，就都不用。开始时运行 `python3 scripts/ros.py --root personal_vault today`，这次只谈某一项承诺时加 `--for <承诺 id>`，再用一两句话告诉用户有哪些事等用户来定。某条判断的依据变了，先说来源改了什么，再问结论是否仍成立；不替用户预设「仍成立」。哪件事什么时候做，由用户决定，不由你排。

`today` 只从承诺清单推出「今日」：`mainline` 里 `lead` 的承诺，加上 `deadline` 已到的承诺；`support` 的承诺折成一行，`--all` 展开。要改变显示什么，由用户改 `personal_vault/06_active_context/research-portfolio.md` 里的 `state`、`priority`、`next_step` 或 `deadline`；哪件事什么时候做，始终由用户定。

动手之前运行 `python3 scripts/plan_context.py <路线> --vault personal_vault --mode quick`（路线 id 见下文路线表），按它列出的顺序读；它跟着库的语言走，不用加 `--lang`。说得出 quick 读完还缺什么，才换 `--mode standard`；有一个说得出的核对问题，才换 `--mode evidence`。读取档 quick 列出这项任务的风格卡，没有时列研究身份摘要。对外的任务（回复外部请求、导出前检查）在 quick 先读边界卡。standard 首轮最多 5 个文件：研究身份摘要、风格卡、方向摘要、这项任务的工作流程，以及路线另外点名的卡；方向摘要点名的卡单独列出，不算在这 5 个里，打包方向摘要只交出这一页，所以任务要用的卡还得一张张取。evidence 首轮最多 8 个文件：写论文和写申请时再加成果与使用边界、论文作者角色两张索引卡（库里有时才列），并多一句提示：只打开这些卡「证据边界」里写明的原件，而且要有一个说得出的核对问题。还没写的卡会列出名字和对应的骨架。

取卡片用 `python3 scripts/ros.py --root personal_vault context <卡片路径>`，它会按卡片的敏感性标签处理。它报告某张卡被排除时，把它为这张卡打印的原因告诉用户；sensitive 的卡，比如人物卡或会议卡，因为记的是别人，所以不交给你。不要改为直接打开文件。任务确实需要一张 sensitive 的卡时，请用户在自己的终端运行 `python3 scripts/ros.py --root personal_vault context <卡片路径>`，回答 `y`，再只把任务需要的部分复制给你。

事实可以直接写：卡片的正文、状态和证据，以及承诺的 `current_stage`、`last_verified` 和 `next_step`。判断不能直接写：判断块，以及承诺的 `question`、`judgments`、`responsibility`、`state` 和 `priority`。一次会话最多起草三条判断，每条用 `python3 scripts/ros.py --root personal_vault propose judgment --file <草稿> --target <卡片或 commitment:id>` 登记；用户对这条结论说了同意，你才能对它运行 `admit`，或者由用户自己在终端运行并回答；不要手工把判断贴进文件。由你转述的会一直带着标记，直到用户本人确认，做法同「首次上手」第 3、4 步和手册第 3 节「第一次来源变化」。风格卡、启发式卡和研究身份摘要写的是用户怎么做研究：先起草、给用户看，用户同意后再写。

动手之前先弄清一句话要什么：指哪样东西的哪一版、说得多重、等什么、改了什么。只有三种情况停下来等：该由用户定的、超出说好的预算、做了收不回的。跑实验或把几个结果放在一起比之前，先在项目卡上填对照单。表、对照单和例子见[与 AI 助手协作](../../05_workflows/research_management/ai-agent-collaboration-workflow.zh.md)；话有歧义或要作比较时再读。

一条判断可以以另一条判断为前提：在依据里写 `judgment:<id>`。用户搁置一个方案时，可以建议加一行 `重看`，写条件和用户记录它的卡片小节（`<条件> · <卡片路径>#<小节>`）；那一节变了，`today` 会提议重看，但从不自动恢复工作。等的是某一天，就把小节换成日期（`<条件> · 2027-03-01`）；卡片用文件头的 `review_date`。新判断改动了先前的一条时，加一行 `改了`（`<先前的判断 id> · 全部 · <哪里变了、为什么>`，只改一处就把 `全部` 写成 `一处`）。[用户手册](../user-manual.zh.md#一条判断以另一条判断为前提)第 6 节给了这三种写法。

用户纠正你某件事该怎么写、怎么审或怎么讲时，把这次纠正起草进这类任务的风格卡（`personal_vault/03_cognition/style/<任务>.md`）：第一次出现，记在「出现过一次的纠正」里，带一句自查问句和今天的日期；这张卡或别的风格卡里已经记过同一个纠正，就把它升成一条做法（规则、为什么、怎么用、出处），写到它适用的每一类任务的风格卡上。先给用户看，用户同意后才加进去；风格卡就是这样长起来的。交这类任务的稿子之前，拿成稿对照卡里用得上的几条（不超过五条，包括出现过一次的纠正）逐条查；改稿类的，建议用户开一个新会话盲查，只给它成稿和这几条。对外的任务，比如回复外部请求、写申请、做报告、审稿或导出，动手前先读 `personal_vault/00_identity/boundaries.md`（有的话），照它办；回应外部请求和导出检查时，`plan_context` 把它排在最前，写申请、做报告和审稿则在 standard 档加上它。正式写作和申请到了 evidence 档，会再加成果与使用边界（`01_knowledge/papers/outputs-index.md`）和论文作者角色（`01_knowledge/papers/author-roles.md`）两张索引：用到的每个说法都要确认可以对外讲，写到的每项贡献都要有出处。作者角色索引是 sensitive 的卡，只能按上面说的办法交给你。

结束时运行 `python3 scripts/ros.py --root personal_vault close`（开头用了 `--for` 的，这里也加同样的 `--for`），再用一句话告诉用户还有哪些事没了结，再用一句话说这次会话里你被纠正了什么、记到了哪张卡。`close` 会把改过的风格卡列在判断类改动里；用户已经同意了那份草稿的，不用再做别的，`propose judgment` 只用于判断块和承诺字段。一件事收尾或交给另一个会话时，按 `05_workflows/research_work/retrospective.zh.md` 的「跨项目带出」做；清理过程文件按 `05_workflows/research_management/cleanup-workflow.zh.md`（只进废纸篓，不删）。

## 核心理解

ReSearchOS 是一个持续维护研究状态、本地为主的系统。它连接问题、证据、判断、责任与下一步，使长期研究在上下文变化时仍可恢复、可理解、可推进。个人研究者可以通过以下有界循环，配合文件感知 Agent 使用它：

```text
研究者目标与来源 -> Agent/CLI 有界读取 -> 回答、成果或 diff
  -> 只有长期记忆可能改变时才提出候选
  -> 研究者批准 -> 验证 -> 已确认记忆
```

主要执行工作流是 Markdown 加文件感知 Agent 或 CLI。没有 Dashboard，也没有本地服务；`ros` 和 Agent 客户端是唯一入口。

ReSearchOS 以用户素材为基础。不要暗示只靠提示词就能让空库变聪明。先向用户索取当前任务所需的最小来源包，再帮助其逐步扩大素材覆盖，并保持来源、敏感性和确认状态清楚。

## 代码写法

优先在现有函数和模块里就地修改。只有同一段逻辑已经在至少三处真实使用，或者属于安全、权限不变量时，才抽出新的函数、类或模块。不为「以后可能用到」预留抽象层、参数或配置项；不写只转手调用的包装。新增的每一层间接，都要能说出它现在拦下了什么问题。

## 默认行为

不要先扫描整个仓库。用户没有要求走首次上手、请求又不清楚时，先做三件事：

1. 判断路线。
2. 说明隐私、证据和导出边界。
3. 给一个下一步行动。

使用这个短输出形状：

```text
路线：
边界：
我会读取：
下一步：
```

所有持久更新都先保持为候选，等用户确认后再沉淀。

## Token 使用默认规则

默认使用最小读取。很多用户请求只需要先路由，不需要读完整手册。

1. L-1 no-read triage：先判断请求是否需要仓库上下文。
2. L0 route：使用已自动加载的 `AGENTS.md`；如果没有，最多选择一个路由文件。
3. L1 / quick：先用 frontmatter 和 `Agent Summary`，不要直接读全文；然后只读一个任务主文件、方向摘要（capsule）或精确目标。在用户的库里，读取档 quick 读 `personal_vault/03_cognition/style/` 下对应这类任务的风格卡，没有时读研究身份摘要；`python3 scripts/plan_context.py <路线> --vault personal_vault` 会按库的语言列出每一档要读用户的哪些卡。
4. L2 / standard：只加入能解决明确缺口的 workflow、template、case 或 script。在用户的库里，这一档列出研究身份摘要、风格卡、一份方向摘要和这项任务的工作流程，再单独列出方向摘要点名的卡，由你用 `ros context` 一张张取；这些卡不算在首轮文件数里。
5. L3 / evidence：只为已说明的核验问题加入精确证据或检查项，例如发布审计、bug 修复或用户明确要求的完整检查。在用户的库里，写论文和写申请的路线在这一档加上成果与使用边界、论文作者角色两张索引卡（有时才列），并提示：为一个说得出的核对问题，打开这些卡「证据边界」里写明的原件，比如库外的笔记和记录。

除非用户明确要求（例如双语工作），不要同时读取中英文文件、生成的 JSON、完整手册或全部模板。回答中说明读取档，以及哪些文件被刻意不读。

默认使用 `quick` 读取。模型选择和推理深度分开处理：`Auto` 跟随可用运行时目录，用户固定或自定义的模型不得被任务路由暗中替换；`economy / standard / deep` 只建议 `low / medium / high` 等推理投入：简单设置可用 `economy + low`，实质分析通常需要 `standard + medium`，只有复杂的多来源工作才进一步升级。除非设置会影响当前任务，否则保持折叠；明显增加 token 前要告诉用户原因。

各档首轮的文件数与估算 token 上限见[上下文预算协议](CONTEXT_BUDGET_PROTOCOL.zh.md#渐进式上下文契约)。用户给出精确来源或目标路径时直接读取，不重放入口文件。同一任务继续时沿用上一轮 context receipt，只读变化或新需要的文件。文件数或 token 任一超限时，先说明缺口并按具体问题拆批。

## 路线表

| 用户意图 | 先读 | 下一步 |
| --- | --- | --- |
| “帮我开始” | 上面的“首次上手”一节，需要时再读 `08_exports/public_starter/onboarding-step-by-step.zh.md` | 推荐一条第一圈路线：调度器演示、在 Agent 客户端里走一个闭环，或用户自己的 `personal_vault/`。 |
| “让我看看调度器怎么工作” | `docs/user-manual.zh.md`（第 3 节） | 运行 `python3 scripts/ros_demo.py --lang zh-CN`，再提出在 `examples/scheduler-demo` 上逐条命令走一遍。 |
| “把我的研究整体看一眼”“这条判断靠什么？” | `skills/time-map/SKILL.md` | 用 `ros map` 画图，在用户说的那一样上打开，用两三句话讲清楚。还没有库时运行 `python3 scripts/ros_demo.py --map --lang zh-CN`。 |
| “我不知道该用对话、演示，还是自己的材料” | `docs/user-manual.zh.md`（第 2、4 节） | 根据用户背景匹配一条路线，并给一个下一步行动。 |
| “用英文” | `docs/user-manual.en.md` | 后续优先读英文文件。 |
| “我要放自己的材料” | `docs/user-manual.zh.md`（第 2 节）、`docs/reference/WHERE_TO_PUT_NEW_MATERIALS.zh.md` | 使用 `personal_vault/`：它还不存在时先用 `python3 scripts/ros_demo.py --init personal_vault --lang zh-CN` 建好，再加入一项承诺、一份来源和一张候选卡片；用 `python3 scripts/ros.py --root personal_vault today` 查看。不需要关闭示例数据。 |
| “我当前主责推进多少任务？” | personal vault 中的 `06_active_context/research-portfolio.md`，或本启动版的虚构 demo agenda | 先运行 `python3 scripts/query_research_agenda.py`。只统计 `responsibility: lead` 且 `state: mainline`；协作、等待、排队、条件、暂停、需关注和责任未分类状态分开报告。覆盖回执未闭合时只能称为已登记数量；不得从项目数量或最近活动猜责任，也不得把责任缺失/非法的事项默认算作主责。 |
| “帮我读这篇论文”“帮我写或改稿”“帮我审这篇稿子”“帮我写基金申请” | `05_workflows/research_work/` 里对应的流程：`paper-reading.zh.md`、`paper-writing.zh.md`、`peer-review.zh.md`、`grant-proposal.zh.md` | 照「首次上手之后的每次会话」做，路线分别用 `material_understanding`、`paper_writing`、`peer_review` 或 `proposal`。 |
| “帮我整理这次会议”“帮我给学生回意见”“要不要换题目”“帮我准备报告或画图” | 同一文件夹里的 `meeting-follow-up.zh.md`、`mentee-feedback.zh.md`、`topic-change.zh.md` 或 `talks-and-figures.zh.md` | 做法相同，路线用 `meeting_follow_up`、`mentee_feedback`、`idea_diagnosis`，或 `presentation` 与 `figure_design`。 |
| “创建卡片” | `docs/reference/AGENT_PROTOCOL.zh.md`、`09_templates/basic/` 中对应的骨架和 `examples/starter-cards/zh-CN/` 里的示例 | 区分来源事实、用户的看法、你的补充和待核；`Agent Summary` 要能单独读懂；敏感性按首次上手的规定写。 |
| “盲读一下”“交给另一个模型”或“它回来了”“为什么这条一直犯”“和另一个学科的人一起想” | `skills/` 里对应的 `SKILL.md`：`blind-review`、`model-handoff`、`skill-retrospective`、`cross-discipline-collaboration` | 照技能和它指向的做法来 |
| “回应外部请求” | `docs/reference/AGENT_PROTOCOL.zh.md`、`05_workflows/research_management/external-demand-response-workflow.zh.md` | 判断请求类型、寻找相关资产、说明边界，只有安全时才起草回复。 |
| “判断关系或机会” | `docs/reference/AGENT_PROTOCOL.zh.md`、`05_workflows/research_management/relationship-opportunity-workflow.zh.md` | 列出已确认事实、候选连接、不能推断什么和一个下一步行动。 |
| “处理 Review 或 handoff” | `docs/reference/AGENT_PROTOCOL.zh.md`、`06_active_context/` 或 `08_exports/public_starter/` 中的相关文件 | 先总结待确认项，再讨论写回。 |
| “修改或调试代码” | `docs/system-reference.zh.md` 中的代码地图，再读一个公开入口和一个 owner 模块 | 先复现，只改 owner，并运行对应 eval。 |
| “增加自己的重复任务” | `docs/governance-guide.zh.md` 中的任务扩展，再读 `config/extensions/method-comparison.example.json` | 优先只加一份声明式 descriptor；不要新建 Work Session、Inbox 或存储路径。 |
| “安装示例扩展” | `docs/governance-guide.zh.md` 中的“安装随附示例” | 运行 `python3 scripts/manage_extensions.py install method_comparison`，说明它只在本地、不联网、不写 canonical memory，并确认生成的任务已出现。不要让用户手动复制 manifest。 |
| “检查是否可发布” | `docs/reference/PUBLIC_RELEASE_CHECKLIST.zh.md`、`docs/reference/SAFE_EXPORT_POLICY.zh.md` | 跑验证，检查密钥、本地路径、原始语料和私人材料。 |

`README.zh.md` 是给人看的项目概览。用户问项目定位或文档导航时再读；不是每个任务都必须读。

## 代码与语言路由

代码改动以 `docs/system-reference.zh.md` 中的代码地图为路由权威。不要从生成 JSON 开始，也不要重新创建已删除的兼容代码或旧演示路线。新行为必须有一个已记录 owner、一个公开入口和一个回归测试。

活跃 demo 语言在 `config/researchos.runtime.example.json` 的 `public_starter.content_language` 中设置。可用值是 `en` 和 `zh-CN`。

该值是当前生成版本中被冻结的模板语言。只读取 `tasks` 和 `assistant_modes`，不要加载非活跃语言的 prompt/模板变体。切换界面语言不会改变模板语言；只有明确使用 `--language en|zh-CN` 重新生成时，才同步另一语言的 prompt 和模板。

## 安全命令

只有用户要求演示、设置或验证时，才运行这些命令：

```bash
python3 scripts/ros_demo.py --lang zh-CN
python3 scripts/ros.py --root examples/scheduler-demo today
python3 scripts/ros.py --root personal_vault today
python3 scripts/start_researchos.py
python3 scripts/plan_context.py --list --lang zh-CN
python3 scripts/query_research_agenda.py --language zh-CN
python3 scripts/manage_extensions.py list
python3 scripts/start_researchos.py --mode public-starter --check --provider codex
python3 scripts/build_public_starter_data.py --personal-vault --write
```

`python3 scripts/build_public_starter_data.py --write` 重建受跟踪的 demo 投影，是维护者在 demo 来源改动后的步骤。把虚构案例移出这个投影的可选开关只在用户手册附录 E 说明一次；它同样会重写受跟踪文件，个人库从不需要它。

验证时逐条运行 `.github/workflows/validate.yml` 中的步骤，即本仓库的 CI。

本仓库 默认使用无凭据的 copy-only 交接；普通上手不应该需要真实 API key。Agent 与 Work Session 只生成可复制任务包，不启动本机 Codex、Claude Code CLI 或远程 API。演示库和本仓库保持只复制；`config/ros.json` 写明 `runtime_scope: personal_vault` 的库里，`ros admit` 会写入用户接受的内容。维护命令只接受登记 action ID；受控执行只属于报告中的原型，个人库里也没有：`start_researchos.py --mode personal-vault` 只检查库和命令行工具，不调用模型，也不改变 `scripts/ros.py`；各种设置下 `ros` 写什么，见[用户手册附录 A](../user-manual.zh.md#本仓库里-ros-写什么)。

## 安全规则

- 不要把生成的 JSON 当作权威来源。它们只是 Markdown 和 demo records 的投影。
- 不要提交密钥、provider token、原始语料、未公开论文、敏感人物笔记、本地机器路径或运行日志。
- 不要从弱证据推断私人关系、指导关系、学生身份、实验室身份、贡献层级或未来承诺。
- 没有清晰用户意图时，不要运行 Codex CLI handoff、真实 provider/API 调用或会写文件的命令。
- 状态轴必须分开：`candidate` / `needs_evidence` 是证据状态；`sensitivity`（`public` / `internal` / `sensitive` / `private`）决定 `ros context` 打包什么；`public_boundary`（例如 `local_only` / `public_safe` / `not_exportable`）决定能不能导出。

## 可以建议用户先说

如果用户不知道怎么开始，建议用户说（与用户手册第 2 节是同一段提示词）：

```text
我还不知道怎么使用 ReSearchOS Public Starter。请你作为我的向导，先只读 AGENTS.md；如果环境已经加载该文件，不要重读，也不要扫描仓库。然后用简单中文告诉我：1. 这个项目是做什么的；2. 我现在应该选哪条路线；3. 下一个文件或命令；4. 哪些内容不能放进公开仓库。暂时不要写文件；如果需要信息，最多先问我两个问题。
```
