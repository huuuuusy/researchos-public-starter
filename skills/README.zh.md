# 五项可以直接用的技能

[English](README.md) | **中文**

[十六项技能](../docs/skills.zh.md)里，这四项不依赖某个人的审美和文风，换一个研究者仍然成立，所以连同做法一起分享。

| 技能 | 用在什么时候 | 做法 |
| --- | --- | --- |
| [独立审读](blind-review/SKILL.md) | 稿子交出去之前 | [method](blind-review/method.zh.md) |
| [跨模型交接](model-handoff/SKILL.md) | 换一个模型看，或它的回答回来了 | [method](model-handoff/method.zh.md) |
| [技能复盘](skill-retrospective/SKILL.md) | 规则写了，同一个错还在犯 | [method](skill-retrospective/method.zh.md) |
| [交叉协作](cross-discipline-collaboration/SKILL.md) | 和另一个学科的人一起想一个问题 | [跨领域进入流程](../05_workflows/research_management/cross-domain-scientific-entry-workflow.zh.md) |

第五项不在十六项之内。它随工具而来，用来看你自己的记录：

| 技能 | 用在什么时候 | 打开什么 |
| --- | --- | --- |
| [时空图](time-map/SKILL.md) | 想看整体，或者一条判断、一张卡靠着什么、改了会影响什么 | [`ros map`](../docs/user-manual.zh.md#把整体看成一张图) |

`SKILL.md` 是给助手读的入口，写得很短；做法、理由和常见的错误在 method 里。

## 怎么用

- **不安装。** 在 ReSearchOS 的文件夹里对助手说：「照 `skills/blind-review/SKILL.md` 审一下这篇稿子。」
- **安装。** 把整个技能文件夹复制到你的助手读取技能的地方，以后说「盲读一下」它就会想起来。Claude Code 是 `~/.claude/skills/`，别的助手看它自己的说明。独立审读、跨模型交接和技能复盘复制后可以单独用，只是指向其他文件夹的链接会失效；交叉协作和时空图要在 ReSearchOS 的文件夹里用。

## 改成你自己的

做法里的数字和条件只是起点，例如「最多五条」「两周之内三个项目」。用过几次以后，把你的纠正记在这类任务的风格卡上，再决定改不改做法。

前三项来自作者一个人的使用，交叉协作还没有用新问题试过。它们是否提高了研究质量，都没有检验过。
