# 使用 LLM 與 Agent

real-time-manim 是個年輕的專案，通用大模型（ChatGPT、Claude、通義……）的訓練資料裡幾乎沒有它——但 RTM 本身是 **ManimCE 的資料模型 + Vulkan 視窗**，所以一個會寫 ManimCE 的模型已經會了九成，缺的只是 RTM 這層殼。這一頁教你把這層殼餵給模型：給對上下文，它寫出的 RTM 程式碼大機率一次能跑。

## 1. 你的模型會什麼、不會什麼

| 它本來就會 | 它不會（RTM 特有） |
| --- | --- |
| ManimCE 全部類、動畫、顏色（RTM 內建 ManimCE 0.21.0，名稱空間完全相同） | `MLWindow`、`win.play`、`win.scene`、`win.close` 這套視窗層 |
| 寫 Python、讀 traceback | RTM **沒有 manim 命令列**，出片靠 `fast_record_scene` |
| 通用 Manim 教程裡的一切 | 固定 1920×1080@60、Vulkan、typst 路由等 RTM 規則 |

結論：**別讓它重學 ManimCE，只補 RTM 這層**。下面就是這層。

## 2. 把這段上下文粘給它

任何模型（網頁聊天、Claude Code、Codex 都行），開工前先把這段粘進去。建議用英文粘——寫給 agent 的參考文件也是英文：

```text
You are writing real-time-manim (RTM) code. RTM is a Vulkan real-time rendering
backend for ManimCE: it bundles ManimCE 0.21.0 and re-exports the whole namespace,
so every ManimCE class/animation works — but the driving layer is different.

Hard facts (do not contradict these):
- Import name: real_time_manim (underscores). Never write real-time-manim (the
  pip package name, hyphens) in an import. Always import real_time_manim first.
- There is NO manim CLI. Render from Python:
    fast_record_scene(SceneClass, "out.mp4")   # offline, no window, frame-exact
    record_scene(SceneClass, "out.mp4")        # visible window, wall-clock
- Every scene must create an MLWindow inside construct():
    win = MLWindow(960, 540)   # size is force-corrected to 1920x1080
    win.scene = self           # REQUIRED binding
    win.play(...)              # playback goes through the window, not self.play
    win.close()                # REQUIRED, or nothing is flushed
- Output is fixed at 1920x1080 @ 60 fps: no -ql/-qm quality flags, no --fps,
  no transparent output, manim.cfg is mostly not read.
- MathTex compiles via Typst when the typst extra is installed (no LaTeX needed);
  Tex always needs LaTeX.
- Reference (read before coding, in this order): RTM-Wiki/agent/README.md first,
  then the domain file (runtime, scene-camera, mobject, animation-transform,
  animation-motion, geometry, text, coords-charts, three-d, graph-vector, utils),
  then gotchas.md for errors, patterns.md for recipes.
```

### 解釋

- 第一段先立 RTM 和 ManimCE 的關係：模型不會把 RTM 當陌生庫，而是當「會寫的那套 + 一層視窗」；
- 「Hard facts」都是硬約束（詳見 [三種錄製方法](03-三種錄製方法.md) 和各章參數列），模型拿到後就不會去寫不存在的 `manim -qh`；
- 最後一段是閱讀清單：讓它先讀參考再寫程式碼，比讓它現場試錯快得多。

## 3. 讓它讀 agent wiki

倉庫裡有一整套**寫給 agent 的壓縮參考**：`RTM-Wiki/agent/`，14 個檔案，覆蓋 00–08 全部章節 + 報錯目錄 + 配方：

| 檔案 | 內容 |
| --- | --- |
| `README.md` | 總覽：事實、硬約束、入口、執行模式、閱讀順序（**先讀它**） |
| `runtime.md` | 安裝、執行、MLWindow、錄製、任意幀、Timeline |
| `scene-camera.md` | 場景生命週期、play/wait、上屏、專用場景、相機、config |
| `mobject.md` / `animation-transform.md` / `animation-motion.md` / `geometry.md` / `text.md` / `coords-charts.md` / `three-d.md` / `graph-vector.md` / `utils.md` | 各領域速查（和本手冊 01–08 章一一對應） |
| `gotchas.md` | 報錯目錄：錯誤 → 原因 → 修法（除錯前必讀） |
| `patterns.md` | 可複製的配方：場景骨架、更新器、相機、3D、圖表…… |

兩種喂法：

1. **agent 在倉庫裡跑**（Claude Code / Codex / Hermes）：什麼都不用做——倉庫根目錄的 `AGENTS.md` 會把它們自動導向 `RTM-Wiki/agent/README.md`；
2. **網頁聊天**：讀不了倉庫，把第 2 節的塊粘過去就夠用；想要更全，再把 `agent/README.md` 的內容整個貼一遍。

## 4. 最小場景骨架

讓 agent 從這段骨架開始改，而不是從零寫：

```python
from real_time_manim import *

class MyScene(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗（尺寸會被強制成 1920×1080）
        win.scene = self   #把場景繫結給視窗（必須）
        sq = Square(color=BLUE).set_fill(BLUE, 0.5)
        win.play(Create(sq), run_time=1.0)   #畫出方塊，時長1秒
        win.play(Wait(0.5))   #等待0.5秒
        win.close()   #關閉視窗（必須，否則不落盤）

fast_record_scene(MyScene, "out.mp4")#匯出到專案目錄下的 out.mp4
```

### 解釋

- 骨架就四件事：**建窗、繫結、播放、關閉**——`win.scene = self` 不寫，`play` 直接報錯；`win.close()` 不寫，檔案可能為空；
- `fast_record_scene` 離線出片：不彈窗、幀級精確，改一處跑一次只要幾秒（見 [三種錄製方法](03-三種錄製方法.md)）。

## 5. agent 常犯的錯

| 它寫了 | 會看到 | 回它這句 |
| --- | --- | --- |
| `manim -qh scene.py Hello` | `command not found` | RTM 沒有命令列，改用 `fast_record_scene(Hello, "out.mp4")` |
| `from manim import *` / `import manimlib` | `RuntimeWarning`（類身份來自外部複製） | 永遠先 `import real_time_manim` |
| `import real-time-manim` | `SyntaxError` | 匯入名是 `real_time_manim`（下劃線） |
| 忘了 `win.scene = self` | `RuntimeError: win.play() called before the scene was bound...` | 在 `construct` 裡繫結 |
| 忘了 `win.close()` | 輸出檔案為空/不完整 | 結尾調 `win.close()` |
| 裸 Mobject 傳給 `win.play` | `TypeError: Unexpected argument ... passed to MLWindow.play()` | 用 `FadeIn`/`Create`/`Write` 包一層 |
| `-ql` / `--fps 30` / `-t` 等旗標 | 不存在 | 輸出固定 1920×1080@60，只有一檔 |
| 編造了一個不存在的 RTM API | `AttributeError` | 讓它先讀 `RTM-Wiki/agent/` 對應檔案，或 grep 原始碼 |

## 6. 工作流：讓它自己跑

`fast_record_scene` 不彈窗、幾秒出片，所以「寫 → 跑 → 讀報錯 → 改」這個迴圈非常快：

1. 粘第 2 節的塊 + 你的需求（能讀倉庫的 agent 讓它先讀 `AGENTS.md`）；
2. 讓它自己 `python xxx.py` 跑一遍（Claude Code / Codex 都能執行命令）；
3. 報錯就把 traceback 原樣粘回去——它讀得懂，`gotchas.md` 裡的條目它也能對上；
4. 網頁聊天不能跑程式碼：你跑，把 traceback 粘回去，效果一樣。

---

相關：[下載與安裝](01-下載與安裝.md) ｜ [快速開始](02-快速開始.md) ｜ [三種錄製方法](03-三種錄製方法.md) ｜ [ManimCE 使用者指南](04-manimCE使用者指南.md)
