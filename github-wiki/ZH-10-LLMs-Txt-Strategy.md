> [English](10-LLMs-Txt-Strategy) · **简体中文** · [繁體中文](TW-10-LLMs-Txt-Strategy) · [日本語](JA-10-LLMs-Txt-Strategy) · [한국어](KO-10-LLMs-Txt-Strategy) · [हिन्दी](HI-10-LLMs-Txt-Strategy) · [Español](ES-10-LLMs-Txt-Strategy) · [Português](PT-10-LLMs-Txt-Strategy) · [Français](FR-10-LLMs-Txt-Strategy) · [Deutsch](DE-10-LLMs-Txt-Strategy) · [Русский](RU-10-LLMs-Txt-Strategy)

> 本页描述的是 `llms.txt` 的早期版本（37–48 行）。当前文件为 66 行，且新增了 `llms-full.txt` 与 `python -m real_time_manim` 入口；以 [English](10-LLMs-Txt-Strategy) 与源码树为准。

# 10 llms.txt 的策略

`llms.txt` 只有 37 行、3 KB。它面对的检验很简单：**只读这一个文件的 agent，写出来的代码应该和什么都没读的 agent 不一样。** 这一页逐行拆开它，让你看清它到底交出了哪些经验。

## 摘要逐句拆

blockquote 是一句话，里面塞了六个事实。每一个分句的存在，都是因为曾经有 agent 在没有它的时候写错了。

| `llms.txt` 里的分句 | agent 读到之后会怎么做 | 它挡住了什么 |
| --- | --- | --- |
| 「drives ManimCE's own Mobject/Animation model」 | 直接复用 ManimCE 的形状、动画、颜色，不再去找 RTM 专有的等价物 | 自己发明 API，或误以为 RTM 是自带一套词汇的 fork |
| 「live 1920x1080@60 window」 | 不再传分辨率或帧率 | 写 `MLWindow(960, 540)`，然后被 `[rtm] forcing 1920x1080` 顶回来 |
| 「1.9–2.8x faster MP4 recording」 | 把录制当正常路径，并且引用区间而不是承诺 | 宣称「快 10 倍」，或因为听起来昂贵而绕开录制器 |
| 「O(1) frame seeking」 | 需要某一帧时用 `FrameServer`，而不是渲染整片 | 为了看第 240 帧先渲染 300 帧 |
| 「MathTex via an in-process Typst backend」 | 不做 LaTeX 安装也敢写 `MathTex`，同时知道 `Tex` 仍然需要 | 在没有 TeX Live 的机器上拒绝写公式 |
| 「A Python library (no manim CLI); import `real_time_manim`, never `import manim` first」 | 在脚本里调 `fast_record_scene(...)`，并且先 import RTM | 去 shell 里敲 `manim`，或先 import `manim` 把类身份拆成两份 |

后面两句不是事实而是路由：先开哪份文档、冲突时谁优先（**源码树 > `RTM-Wiki/zh_CN/` > 各种翻译**）、以及 bug 该报到哪里（issue + 最小可运行 `Scene`；wiki 错误走 PR 而不是 issue）。

## 十条行为

只读这一个文件，还没打开任何手册页，它就已经具备这十条行为：

1. **import 顺序** —— 先 `import real_time_manim`；先 `import manim` 会悄悄替换掉内置副本。
2. **没有 CLI** —— 入口是函数：`fast_record_scene`、`record_scene`、`FrameServer`、`FramePreview`、`MLWindow`、`Timeline`。
3. **场景骨架** —— `MLWindow(...)` → `win.scene = self` → `win.play(...)` → `win.close()`；后两步是必需的，`atexit` 只是兜底。
4. **输出固定** 1920×1080 @ 60 fps，传别的会被纠正并打印提示。
5. **两个录制器（两份契约）** —— `fast_record_scene` 隐藏窗口、帧精确；`record_scene` 弹窗、按墙钟采样。
6. **抓单帧很便宜** —— `FrameServer.save_frame(t, path)` 约 10 ms 出一张；`FramePreview` 用来拖看，不是用来导出的。
7. **不用 LaTeX 也能写公式** —— `MathTex` 走内置 Typst；`Tex` 仍然要装 TeX。
8. **录视频必须有 ffmpeg**，而且不随包安装。
9. **一个进程一个窗口** —— 并行是 `jobs=N`（多进程），不是多线程。
10. **下一步去哪** —— 先 `RTM-Wiki/agent/README.md` 看约束和文件地图，再读对应的单个领域文件，最后才读代码。

前九条是那种「不读就得靠一条 200 行报错才学会」的坑；第十条解释了为什么这个文件是索引而不是手册。

## 那二十行

每一行都是 `- [标题](路径)：名词短语`。冒号后面是**里面有什么的菜单**，不是句子——够用来判断值不值得花一次 fetch。

| # | 分节 | 条目 | 指向 | agent 拿它做什么 |
| ---: | --- | --- | --- | --- |
| 1 | Documentation | Agent wiki（从这里开始） | `RTM-Wiki/agent/README.md` | 事实、硬约束、入口、文件地图、阅读顺序 |
| 2 | Documentation | Runtime | `RTM-Wiki/agent/runtime.md` | 安装、`MLWindow`、录制器、`Timeline` |
| 3 | Documentation | Scenes & cameras | `RTM-Wiki/agent/scene-camera.md` | 场景生命周期、`play`/`wait`、相机、config |
| 4 | Documentation | Recipes & patterns | `RTM-Wiki/agent/patterns.md` | 可直接跑的 `construct()` 骨架 |
| 5 | Documentation | Style spec | `RTM-Wiki/agent/style.md` | 实测的 3b1b 取值，以及背后的可编辑参数表 |
| 6 | Documentation | Gotchas 与错误目录 | `RTM-Wiki/agent/gotchas.md` | 报错 → 原因 → 修法 |
| 7 | Documentation | 人类手册（zh_CN） | `RTM-Wiki/zh_CN/README.md` | 144 页；事实来源 |
| 8 | Documentation | 人类手册（en_US） | `RTM-Wiki/en_US/README.md` | 同一本手册的英文版 |
| 9 | Documentation | 源码级讲解 | 本 GitHub wiki | 10 章内部机制导览 |
| 10 | Getting Started | 安装 | `RTM-Wiki/en_US/00-Getting-Started/01-Installation.md` | pip、MoltenVK、ffmpeg、Typst 扩展 |
| 11 | Getting Started | 快速开始 | `…/02-Quickstart.md` | 第一个场景、实时窗口、第一个 MP4 |
| 12 | Getting Started | 三种录制方法 | `…/03-Recording-Methods.md` | fast vs live、`FrameServer`、`FramePreview` |
| 13 | Getting Started | ManimCE 用户指南 | `…/04-ManimCE-Users-Guide.md` | 迁移已有 manim 代码 |
| 14 | Getting Started | ManimGL 用户指南 | `…/05-ManimGL-Users-Guide.md` | 从 ManimGL 迁移 |
| 15 | Building Videos | 快速开始 | `…/02-Quickstart.md` | 标准场景骨架，再给一次 |
| 16 | Building Videos | 配方 | `RTM-Wiki/agent/patterns.md` | 骨架，再给一次 |
| 17 | Building Videos | 场景与相机 | `RTM-Wiki/agent/scene-camera.md` | play 语法、sections、subcaption |
| 18 | Building Videos | 录成 MP4 | `RTM-Wiki/agent/runtime.md` | 执行模式与录制器 API |
| 19 | Reporting Issues | issue 模板 | `.github/ISSUE_TEMPLATE/` | 五个模板，挑对的那个 |
| 20 | Reporting Issues | 给 agent 的 issue 指引 | `AGENTS.md` | 最小复现、环境信息、`gh` 命令 |

有两处刻意重复：`Quickstart`、`patterns`、`scene-camera` 同时出现在「Getting Started」/「Documentation」和「Building Videos」下面。这个文件是按任务命中来读的，不是从头读到尾，所以同一个目标可以出现在它所回答的那个任务下。

## 风格规则

- **先说坑，再说功能。** 唯一写成禁令的分句，是那个会静默破坏行为的：*"never `import manim` first"*。
- **写数字，不写形容词。** `1.9–2.8x`、`1920x1080@60`、`O(1)`——是区间，不是「极速」。
- **冒号后是名词短语。** `recording methods: fast_record_scene vs record_scene, FrameServer, FramePreview` 是菜单；成句的地方在手册里。
- **动词开头写动作。** 「Start with the agent-facing condensed reference」「pick the right one and fill it fully」。
- **每行都落在一个可打开的目的地。** 没有任何一条描述了读者一次 fetch 打不开的东西。
- **只有一种措辞。** agent 文档只写英文，于是只有一句话需要保持正确。

## 不放什么

- **API 签名和参数表** —— 它们在 `RTM-Wiki/agent/*.md` 里；在这里复述会多出第二个会漂移的事实来源。
- **144 页手册的逐页摘要** —— 那是手册自己的目录。
- **更新日志、基准数字、宣传语** —— 没有一条会改变 agent 写出的代码。
- **译文** —— 只有一种措辞要维护。

## 让摘要与代码同步

没有生成器，也没有 CI 检查。文件里每条路径都能解析（死链比没有索引更糟，因为 agent 会退化成猜测），但**句子**会过期：Linux 后端落地时，摘要里还写着「Windows 10+/macOS」，直到有人读到才改。所以真正要紧的维护规则只有一条——**平台矩阵、入口或硬约束变了，摘要要在同一次提交里一起改。**

加一个页面是加一行；重命名一个页面是在同一次提交里改那一行。文件里其它东西都不用动。

## 局限

- 它是索引不是规范：`llms.txt` 和 `real_time_manim/` 冲突时，代码是对的。
- 它假设模型会跟随链接；不能联网取文件的模型只拿得到摘要——所以摘要把最容易先失效的六个事实写在里面。
- 分节名贴合的是本仓库的形态（一个包、一套手册、一份浓缩参考）；别的项目该借的是这个想法，不是这些标题。

> 它路由到的浓缩参考在 [02 运行时模型](ZH-02-Runtime-Model) 展开；它点名的录制契约见 [06 录制与并行](ZH-06-Recording)。
