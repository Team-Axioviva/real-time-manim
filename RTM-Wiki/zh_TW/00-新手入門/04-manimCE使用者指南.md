# ManimCE 使用者指南

如果你以前用 **ManimCE**（`manim` 命令列）寫過動畫，本頁把每個函式在 real-time-manim 裡對應成什麼。**RTM 沒有 `manim` 命令、沒有命令列旗標、也不讀 `manim.cfg`。**
## 最快遷移（三步）

1. 匯入從 `from manim import ...` 改成 `from real_time_manim import ...`（RTM 自帶整套 ManimCE 0.21.0，形狀、顏色、動畫的用法**完全一樣**）；
2. 每個 `construct` 開頭加兩行：`win = MLWindow(960, 540)` 和 `win.scene = self`，結尾加 `win.close()`；
3. 命令列出片換成 `fast_record_scene(Scene名, out_path="xxx.mp4")`。

## 函式對照表

| ManimCE 寫法 | RTM 寫法 | 說明 |
| --- | --- | --- |
| `manim -qh scene.py Hello` | `fast_record_scene(Hello, out_path="out.mp4")` | 命令列整個不存在；出片靠函式 |
| `from manim import *` | `from real_time_manim import *` | 同一個名稱空間（RTM 自帶 ManimCE） |
| `self.play(...)` | `win.play(...)` | RTM 的播放統一走視窗；`self.play` 在視窗繫結後也能用，場景內部會調 `self.play` 的方法（如 `move_camera`）要先寫 `self.play = win.play` |
| `self.wait(1)` | `win.play(Wait(1))` | `Wait` 從 `real_time_manim.vulkan_bind` 匯入（頂級 `from real_time_manim import *` 也有） |
| `-ql / -qm / -qh / -qp / -qk` | 無 | 畫質只有 1920×1080@60 一檔，其它請求強制糾正並列印 `[rtm] forcing ...` |
| `--fps 30` | 無 | 幀率只有 60 |
| `-o 名稱` | `out_path="xxx.mp4"` | 直接給帶 `.mp4` 的檔案路徑 |
| `--format png` / `-s`（存最後一幀） | `FrameServer.save_frame(t, path)` / `segment=(a, b)` | 任意幀 O(1) 存 PNG；區間匯出 BMP 目錄 |
| `--save_sections` / `next_section` | 無（不產任何檔案） | 拆成多個場景分別錄，或用 ffmpeg 切 |
| `--renderer cairo/opengl` | 無 | RTM 固定 Vulkan，沒得選 |
| `-a, --write_all` | 自己逐個呼叫 | `fast_record_scene(A); fast_record_scene(B)` |
| `--dry_run` | `count_only=True` | 只數幀數，不採集不寫檔案 |
| `-t, --transparent` | 無 | 輸出永遠不透明（黑底） |
| `manim.cfg` | 基本不讀 | 只有 `background_color`（背景色，能改，見 [畫質與輸出](../01-場景與相機/配置/01-畫質與輸出.md)）、`seed`、tex 路徑等少數鍵有意義 |
| `Scene.render()` / file_writer | 不存在 | RTM 自己跑 `setup() → construct() → tear_down()` |
| `MathTex(...)` | 同名 | 裝了 typst 就走 Typst 編譯，**不用裝 LaTeX**；沒裝則回落到 LaTeX |
| `Tex(...)` | 同名 | 恆需要 LaTeX |
| `--enable_gui` / `-p --preview` | `FramePreview(S).run()` / `hidden=False` | 互動預覽換成了幀預覽視窗 |
| `self.add_sound(...)` | 同名 | 可用；`gain` 單位是 **dB** 不是倍數 |
| `%%manim` Jupyter magic | 無 | 在腳本里跑，不用 magic |

全部旗標的逐條速查見 [ManimCE命令列速查](../01-場景與相機/配置/04-ManimCE命令列速查.md)。

## 最小場景形狀

```python
from real_time_manim import *
from real_time_manim.record import fast_record_scene

class MyScene(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗（尺寸會被強制成 1920×1080）
        win.scene = self   #把場景繫結給視窗（必須）
        sq = Square(color=BLUE).set_fill(BLUE, 0.5)
        win.play(Create(sq), run_time=1.0)   #畫出方塊，時長1秒
        win.play(sq.animate.scale(1.5), run_time=1.0)   #方塊放大
        win.play(Wait(0.5))   #等待0.5秒
        win.close()   #關閉視窗（必須，否則影片不落盤）

fast_record_scene(MyScene, "my_scene.mp4")#匯出到專案目錄下的 my_scene.mp4
```

注意兩條硬規矩：`win.scene = self` 不寫，`play` 直接報錯；`win.close()` 不寫，影片編碼不結束、檔案可能為空。

## 錯誤對照

| 你做了什麼 | 會看到 | 修法 |
| --- | --- | --- |
| 先 `import manim` 再 `import real_time_manim` | `RuntimeWarning`（類身份來自外部 manim） | 永遠先匯入 `real_time_manim` |
| 傳了裸 Mobject 給 `play` | `TypeError: Unexpected argument ... passed to MLWindow.play()` | 用 `FadeIn`/`Create`/`Write` 包一層，或先 `self.add(...)` |
| 忘了 `win.scene = self` | `RuntimeError: win.play() called before the scene was bound...` | 在 `construct` 裡繫結 |
| 忘了 `win.close()` | 輸出檔案為空/不完整 | 結尾調 `win.close()` |
| `play` 裡塞了不認識的引數 | 列印警告 `unsupported keyword(s) ... ignored` | 只傳 `run_time`/`rate_func`，其餘交給動畫建構函式 |
| 用 `next_section` 想分段 | 什麼都不出 | 拆場景或 ffmpeg 切 |
| 調 `Scene.render()` | 無人呼叫，無產物 | 用 `fast_record_scene` / `record_scene` |
| `MathTex` 報 `latex error converting to dvi` | 沒裝 LaTeX 且 typst 路由失敗 | 裝 `real-time-manim[typst]`，或檢查公式轉義（寫成 raw string） |

---

相關：[快速開始](02-快速開始.md) ｜ [ManimCE命令列速查](../01-場景與相機/配置/04-ManimCE命令列速查.md) ｜ [RTM的錄製與視窗引數](../01-場景與相機/配置/05-RTM的錄製與視窗引數.md)
