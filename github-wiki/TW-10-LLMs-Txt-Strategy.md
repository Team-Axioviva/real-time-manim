> [English](10-LLMs-Txt-Strategy) · [简体中文](ZH-10-LLMs-Txt-Strategy) · **繁體中文** · [日本語](JA-10-LLMs-Txt-Strategy) · [한국어](KO-10-LLMs-Txt-Strategy) · [हिन्दी](HI-10-LLMs-Txt-Strategy) · [Español](ES-10-LLMs-Txt-Strategy) · [Português](PT-10-LLMs-Txt-Strategy) · [Français](FR-10-LLMs-Txt-Strategy) · [Deutsch](DE-10-LLMs-Txt-Strategy) · [Русский](RU-10-LLMs-Txt-Strategy)

> 本頁描述的是 `llms.txt` 的早期版本（37–48 行）。目前檔案為 66 行，並新增 `llms-full.txt` 與 `python -m real_time_manim` 入口；以 [English](10-LLMs-Txt-Strategy) 與原始碼樹為準。

# 10 llms.txt 的策略

`llms.txt` 只有 37 行、3 KB。它面對的檢驗很簡單：**只讀這一個文件的 agent，寫出來的代碼應該和什麼都沒讀的 agent 不一樣。** 這一頁逐行拆開它，讓你看清它到底交出了哪些經驗。

## 摘要逐句拆

blockquote 是一句話，裡面塞了六個事實。每一個分句的存在，都是因為曾經有 agent 在沒有它的時候寫錯了。

| `llms.txt` 中的分句 | agent 讀到之後會怎麼做 | 它擋住了什麼 |
| --- | --- | --- |
| 「drives ManimCE's own Mobject/Animation model」 | 直接複用 ManimCE 的形狀、動畫、顏色，不再去找 RTM 專有的等價物 | 自己發明 API，或誤以為 RTM 是自帶一套詞彙的 fork |
| 「live 1920x1080@60 window」 | 不再傳分辨率或幀率 | 寫 `MLWindow(960, 540)`，然後被 `[rtm] forcing 1920x1080` 頂回來 |
| 「1.9–2.8x faster MP4 recording」 | 把錄製當正常路徑，並且引用區間而不是承諾 | 宣稱「快 10 倍」，或因為聽起來昂貴而繞開錄製器 |
| 「O(1) frame seeking」 | 需要某一幀時用 `FrameServer`，而不是渲染整片 | 為了看第 240 幀先渲染 300 幀 |
| 「MathTex via an in-process Typst backend」 | 不做 LaTeX 安裝也敢寫 `MathTex`，同時知道 `Tex` 仍然需要 | 在沒有 TeX Live 的機器上拒絕寫公式 |
| 「A Python library (no manim CLI); import `real_time_manim`, never `import manim` first」 | 在腳本里調 `fast_record_scene(...)`，並且先 import RTM | 去 shell 中敲 `manim`，或先 import `manim` 把類身份拆成兩份 |

後面兩句不是事實而是路由：先開哪份文檔、衝突時誰優先（**源碼樹 > `RTM-Wiki/zh_CN/` > 各種翻譯**）、以及 bug 該報到哪裡（issue + 最小可運行 `Scene`；wiki 錯誤走 PR 而不是 issue）。

## 十條行為

只讀這一個文件，還沒打開任何手冊頁，它就已經具備這十條行為：

1. **import 順序** —— 先 `import real_time_manim`；先 `import manim` 會悄悄替換掉內置副本。
2. **沒有 CLI** —— 入口是函數：`fast_record_scene`、`record_scene`、`FrameServer`、`FramePreview`、`MLWindow`、`Timeline`。
3. **場景骨架** —— `MLWindow(...)` → `win.scene = self` → `win.play(...)` → `win.close()`；後兩步是必需的，`atexit` 只是兜底。
4. **輸出固定** 1920×1080 @ 60 fps，傳別的會被糾正並打印提示。
5. **兩個錄製器（兩份契約）** —— `fast_record_scene` 隱藏窗口、幀精確；`record_scene` 彈窗、按牆鍾採樣。
6. **抓單幀很便宜** —— `FrameServer.save_frame(t, path)` 約 10 ms 出一張；`FramePreview` 用來拖看，不是用來導出的。
7. **不用 LaTeX 也能寫公式** —— `MathTex` 走內置 Typst；`Tex` 仍然要裝 TeX。
8. **錄視頻必須有 ffmpeg**，而且不隨包安裝。
9. **一個進程一個窗口** —— 並行是 `jobs=N`（多進程），不是多線程。
10. **下一步去哪** —— 先 `RTM-Wiki/agent/README.md` 看約束和文件地圖，再讀對應的單個領域文件，最後才讀代碼。

前九條是那種「不讀就得靠一條 200 行報錯才學會」的坑；第十條解釋了為什麼這個文件是索引而不是手冊。

## 那二十行

每一行都是 `- [標題](路徑)：名詞短語`。冒號後面是**裡面有什麼的菜單**，不是句子——夠用來判斷值不值得花一次 fetch。

| # | 分節 | 條目 | 指向 | agent 拿它做什麼 |
| ---: | --- | --- | --- | --- |
| 1 | Documentation | Agent wiki（從這裡開始） | `RTM-Wiki/agent/README.md` | 事實、硬約束、入口、文件地圖、閲讀順序 |
| 2 | Documentation | Runtime | `RTM-Wiki/agent/runtime.md` | 安裝、`MLWindow`、錄製器、`Timeline` |
| 3 | Documentation | Scenes & cameras | `RTM-Wiki/agent/scene-camera.md` | 場景生命週期、`play`/`wait`、相機、config |
| 4 | Documentation | Recipes & patterns | `RTM-Wiki/agent/patterns.md` | 可直接跑的 `construct()` 骨架 |
| 5 | Documentation | Style spec | `RTM-Wiki/agent/style.md` | 實測的 3b1b 取值，以及背後的可編輯參數表 |
| 6 | Documentation | Gotchas 與錯誤目錄 | `RTM-Wiki/agent/gotchas.md` | 報錯 → 原因 → 修法 |
| 7 | Documentation | 人類手冊（zh_CN） | `RTM-Wiki/zh_CN/README.md` | 144 頁；事實來源 |
| 8 | Documentation | 人類手冊（en_US） | `RTM-Wiki/en_US/README.md` | 同一本手冊的英文版 |
| 9 | Documentation | 源碼級講解 | 本 GitHub wiki | 10 章內部機制導覽 |
| 10 | Getting Started | 安裝 | `RTM-Wiki/en_US/00-Getting-Started/01-Installation.md` | pip、MoltenVK、ffmpeg、Typst 擴展 |
| 11 | Getting Started | 快速開始 | `…/02-Quickstart.md` | 第一個場景、實時窗口、第一個 MP4 |
| 12 | Getting Started | 三種錄製方法 | `…/03-Recording-Methods.md` | fast vs live、`FrameServer`、`FramePreview` |
| 13 | Getting Started | ManimCE 用户指南 | `…/04-ManimCE-Users-Guide.md` | 遷移已有 manim 代碼 |
| 14 | Getting Started | ManimGL 用户指南 | `…/05-ManimGL-Users-Guide.md` | 從 ManimGL 遷移 |
| 15 | Building Videos | 快速開始 | `…/02-Quickstart.md` | 標準場景骨架，再給一次 |
| 16 | Building Videos | 配方 | `RTM-Wiki/agent/patterns.md` | 骨架，再給一次 |
| 17 | Building Videos | 場景與相機 | `RTM-Wiki/agent/scene-camera.md` | play 語法、sections、subcaption |
| 18 | Building Videos | 錄成 MP4 | `RTM-Wiki/agent/runtime.md` | 執行模式與錄製器 API |
| 19 | Reporting Issues | issue 模板 | `.github/ISSUE_TEMPLATE/` | 五個模板，挑對的那個 |
| 20 | Reporting Issues | 給 agent 的 issue 指引 | `AGENTS.md` | 最小復現、環境信息、`gh` 命令 |

有兩處刻意重複：`Quickstart`、`patterns`、`scene-camera` 同時出現在「Getting Started」/「Documentation」和「Building Videos」下面。這個文件是按任務命中來讀的，不是從頭讀到尾，所以同一個目標可以出現在它所回答的那個任務下。

## 風格規則

- **先説坑，再説功能。** 唯一寫成禁令的分句，是那個會靜默破壞行為的：*"never `import manim` first"*。
- **寫數字，不寫形容詞。** `1.9–2.8x`、`1920x1080@60`、`O(1)`——是區間，不是「極速」。
- **冒號後是名詞短語。** `recording methods: fast_record_scene vs record_scene, FrameServer, FramePreview` 是菜單；成句的地方在手冊中。
- **動詞開頭寫動作。** 「Start with the agent-facing condensed reference」「pick the right one and fill it fully」。
- **每行都落在一個可打開的目的地。** 沒有任何一條描述了讀者一次 fetch 打不開的東西。
- **只有一種措辭。** agent 文檔只寫英文，於是只有一句話需要保持正確。

## 不放什麼

- **API 簽名和參數表** —— 它們在 `RTM-Wiki/agent/*.md` 中；在這裡複述會多出第二個會漂移的事實來源。
- **144 頁手冊的逐頁摘要** —— 那是手冊自己的目錄。
- **更新日誌、基準數字、宣傳語** —— 沒有一條會改變 agent 寫出的代碼。
- **譯文** —— 只有一種措辭要維護。

## 讓摘要與代碼同步

沒有生成器，也沒有 CI 檢查。文件中每條路徑都能解析（死鏈比沒有索引更糟，因為 agent 會退化成猜測），但**句子**會過期：Linux 後端落地時，摘要中還寫着「Windows 10+/macOS」，直到有人讀到才改。所以真正要緊的維護規則只有一條——**平台矩陣、入口或硬約束變了，摘要要在同一次提交中一起改。**

加一個頁面是加一行；重命名一個頁面是在同一次提交中改那一行。文件中其它東西都不用動。

## 侷限

- 它是索引不是規範：`llms.txt` 和 `real_time_manim/` 衝突時，代碼是對的。
- 它假設模型會跟隨鏈接；不能聯網取文件的模型只拿得到摘要——所以摘要把最容易先失效的六個事實寫在裡面。
- 分節名貼合的是本倉庫的形態（一個包、一套手冊、一份濃縮參考）；別的項目該借的是這個想法，不是這些標題。

> 它路由到的濃縮參考在 [02 運行時模型](TW-02-Runtime-Model) 展開；它點名的錄製契約見 [06 錄製與並行](TW-06-Recording)。
