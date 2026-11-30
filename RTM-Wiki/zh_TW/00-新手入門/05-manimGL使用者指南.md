# ManimGL 使用者指南

如果你以前用 **ManimGL**（3b1b 的 `manimgl` 互動式版本）寫過動畫，本頁把它的各個函式在 real-time-manim 裡對應成什麼。RTM 和 manimGL 一樣是**即時渲染引擎**（manimGL 用 OpenGL，RTM 用 Vulkan，快 1.8–2.8 倍），但互動方式完全不同：RTM **沒有 `manimgl` 命令列、沒有中途 `embed`、沒有改程式碼自動過載**，互動換成「幀預覽視窗」。

## 函式對照表

| ManimGL 寫法 | RTM 寫法 | 說明 |
| --- | --- | --- |
| `manimgl scene.py`（彈視窗播動畫） | 指令碼直接跑 `construct`，或 `FramePreview(S).run()` | RTM 的視窗由 `MLWindow` 在 `construct` 裡建立 |
| `manimgl scene.py -w`（寫影片） | `fast_record_scene(S, out_path="out.mp4")` | 離線快速出片，幀級精確 |
| `manimgl scene.py -w -o`（寫完自動開啟） | 出片後自己開啟 mp4 | 沒有自動開啟 |
| `-l / -m / -h` 畫質檔 | 無 | 只有 1920×1080@60 一檔 |
| `self.embed()`（中途掉進 Python REPL） | 無 | 想要「停在某一幀」用 `FramePreview` 跳幀 |
| `self.wait()` 彈出輸入框 | `FramePreview` 的 `p`（播放）/ `s`（存 PNG）/ `q`（退出） | 沒有場景內的輸入框 |
| `self.wait(stop_condition=...)` | `win.play(Wait(..., stop_condition=...))` | 保留；但只在正向播放時生效（跳幀時不安全） |
| 改程式碼自動過載（live edit） | 無 | 改完重跑指令碼 |
| `%%manim -w` IPython magic | 無 | 在腳本里跑，不用 magic |
| `config.renderer = "opengl"` | 無 | RTM 固定 Vulkan，沒得選 |
| `-s, --skip_animations`（跳到結尾） | `FrameServer.save_frame(fs.duration, path)` | 任意幀 O(1) 直達，含最後一幀 |
| `gui` 面板（pyqt 控制元件） | 無 | 控制條只有幀預覽那一條（輸入框 / 滑塊） |
| `self.add_sound(...)` | 同名 | 可用；`gain` 單位是 **dB** |
| `from manimlib import *` | `from real_time_manim import *` | RTM 的名稱空間是 **ManimCE 0.21.0**，不是 manimGL 的 `manimlib`——類名/動畫名大多相同，個別細節以 CE 為準 |

## 最小場景形狀

manimGL 裡 `construct` 直接寫 `self.play(...)`，RTM 裡多一個視窗物件：

```python
from real_time_manim import *
from real_time_manim.record import fast_record_scene

class MyScene(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗（尺寸會被強制成 1920×1080）
        win.scene = self   #把場景繫結給視窗（必須）
        circle = Circle(color=YELLOW).set_fill(YELLOW, 0.5)
        win.play(FadeIn(circle), run_time=1.0)   #淡入一個圓，時長1秒
        win.play(circle.animate.shift(RIGHT * 3), run_time=1.0)   #圓向右移
        win.play(Wait(0.5))   #等待0.5秒
        win.close()   #關閉視窗（必須，否則影片不落盤）

fast_record_scene(MyScene, "my_scene.mp4")#匯出到專案目錄下的 my_scene.mp4
```

和 manimGL 一樣，動畫是 `alpha`（時間）的純函式，所以任意幀都能立刻算出來——只是入口從「改程式碼過載 + `embed`」變成了 [幀預覽](03-三種錄製方法.md) 的跳幀。

## 錯誤對照

| 你做了什麼 | 會看到 | 修法 |
| --- | --- | --- |
| 先 `import manimlib` 或 `import manim` 再 `import real_time_manim` | `RuntimeWarning`（類身份來自外部複製） | 永遠先匯入 `real_time_manim` |
| 用了 `self.embed()` / `interactive_embed` | 屬性不存在 | 用 `FramePreview` 找幀 |
| 忘了 `win.scene = self` | `RuntimeError: win.play() called before the scene was bound...` | 在 `construct` 裡繫結 |
| 忘了 `win.close()` | 輸出檔案為空/不完整 | 結尾調 `win.close()` |
| 傳了裸 Mobject 給 `play` | `TypeError: Unexpected argument ... passed to MLWindow.play()` | 用 `FadeIn`/`Create` 包一層，或先 `self.add(...)` |
| 用 manimGL 的 `manimlib` 專用類 | 匯入不到或行為不同 | 按 ManimCE 0.21.0 的類名寫（RTM 的名稱空間就是它） |

---

相關：[快速開始](02-快速開始.md) ｜ [三種錄製方法](03-三種錄製方法.md) ｜ [ManimCE 使用者指南](04-manimCE使用者指南.md)
