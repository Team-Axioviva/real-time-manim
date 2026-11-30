# RTM 的錄製與視窗引數

RTM 沒有 `manim` 命令列、也不讀 `manim` 的 `config`：**錄製**由 `real_time_manim.record` 的兩個函式完成（`fast_record_scene` 離線滿速 / `record_scene` 即時可見），**視窗與畫幅**由 `MLWindow(w, h, hidden)` 決定，**幀率**只支援 60。這頁是 RTM 自己的核心引數，逐個出片。

## 引數

### `fast_record_scene(...)`（離線快速錄製）

```python
def fast_record_scene(scene, out_path=None, *, fps=60, hidden=True,
                      count_only=False, segment=None, overwrite=True,
                      cleanup=True, verbose=True) -> dict:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `scene` | `Scene` 類 / 例項 / 無參可呼叫 | —（必填） | 要跑的場景。**能填**：場景類（最常用）、場景例項、任何不收引數的函式（見樣例） |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | 輸出 `.mp4` 的**檔案路徑**（不是目錄模板）；子目錄自動建立；一個場景開多個視窗時後續視窗追加 `_partN` |
| `fps` | `int` | `60` | 輸出幀率。**只能填 60**：填別的會列印 `[rtm] forcing 60 fps` 然後照渲 60（見樣例） |
| `hidden` | `bool` | `True` | **能填** `True`（視窗從不彈出，離線滿速）/ `False`（邊渲邊彈窗） |
| `count_only` | `bool` | `False` | 探測模式：只數幀數，不採集、不做 GPU 渲染、不寫檔案 |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` 按幀區間匯出 **BMP 目錄**（`out_path` 變成目錄），而不是一個 MP4 |
| `overwrite` | `bool` | `True` | `False` 時目標檔案已存在就拋 `FileExistsError` |
| `cleanup` | `bool` | `True` | 錄完刪本次執行的臨時輸出；共享的 `media/Tex` / `media/texts` 快取保留。`False` 連本次臨時輸出也保留 |
| `verbose` | `bool` | `True` | 打不打每個視窗的進度行 |

**返回**：`dict` —— `{"out_path": ..., "windows": [...], "files": [...], "with_audio": [...]}`，`files` 是磁碟上真實存在的輸出（`count_only` 時為空）。

**並行錄製**（`jobs=N`）會把場景分到多個程序。每個 worker 仍然要重建 mobject（manim 場景不能 pickle），但昂貴的純資料可以只准備一次：放到 `@classmethod prepare()` 裡，用 `prepared()` 讀取。父程序算一次，各 worker 直接載入 pickle。

```python
from real_time_manim import Scene, prepared, shared_prepare

class Film(Scene):
    @classmethod
    def prepare(cls):
        return {"verts": build_terrain()}      # 只能是 numpy/dict/list 等

    def construct(self):
        data = prepared()                      # 不在錄製流程裡時返回 None
        world = shared_prepare("world-v3", build_world)   # 同樣只算一次
```

`prepared()` 在場景被直接執行（沒有錄製器）時返回 `None`，所以需要獨立執行的話自己留個兜底。`shared_prepare(key, builder, version=...)` 是一個跨程序小快取，適合不方便改成 classmethod 的呼叫；builder 的輸入變了就遞增 `version`。

#### 樣例：`scene`（類 / 例項 / 無參可呼叫）

同一個場景用三種傳法各錄一段：傳類（RTM 自己建例項、跑 `setup()`+`construct()`）、傳例項、傳一個不收引數的函式。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class SceneFormDemo(Scene):
    TAG = "scene = class"   #傳法標籤：類 / 例項 / 無參可呼叫

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        label = Text(self.TAG, font_size=40, color=YELLOW).to_edge(UP)   #上屏顯示當前的傳法
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   #藍色方塊
        self.add(label)   #把標籤放進場景
        win.play(Create(sq), run_time=0.8)   #畫出方塊
        win.play(sq.animate.scale(1.2), run_time=0.6)   #方塊放大
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗


class SceneFormInstance(SceneFormDemo):
    TAG = "scene = instance"   #同一個場景，改成例項形態


class SceneFormCallable(SceneFormDemo):
    TAG = "scene = callable"   #同一個場景，改成無參可呼叫形態


def run_callable():
    SceneFormCallable().construct()   #無參可呼叫形態：一個不收引數的函式，把場景跑完


if __name__ == "__main__" and ("scene_forms" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(SceneFormDemo, out_path="scene_class.mp4", verbose=True)   #類：最常用的形態
    fast_record_scene(SceneFormInstance(), out_path="scene_instance.mp4", verbose=True)   #例項：自己先建好再傳
    fast_record_scene(run_callable, out_path="scene_callable.mp4", verbose=True)   #無參可呼叫：流程完全自己寫
```

這段程式碼在做什麼：三個子類只是把標籤換成了 `scene = class` / `scene = instance` / `scene = callable`，場景內容一模一樣；然後用三條 `fast_record_scene` 呼叫分別以**類、例項、無參可呼叫**三種形態錄製，出來的三段畫面對應影片裡的三格。

傳類時 RTM 會替你建例項並跑 `setup()`+`construct()`；傳例項就跑你給的那個；傳函式則只調用它，跑什麼全由函式自己寫（樣例裡就是 `SceneFormCallable().construct()`）。

<video src="../../../zh_CN/01-场景与相机/配置/assets/RTM output/05-RTM的录制与窗口参数-scene_forms.mp4" controls width="560"></video>

> 提醒：傳無參可呼叫時 RTM **不會**替你調 `setup()`——如果你的場景依賴 `setup()`（比如 `MovingCameraScene` 的取景框是在 `setup()` 裡建的），要麼傳類/例項，要麼在函數里自己調。日常一律傳類就好。

#### 樣例：`out_path`（輸出路徑）

`out_path` 就是「檔案落在哪」：直接給檔案路徑，不存在的子目錄自動建立，不走 `media_dir` 那套目錄模板。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class OutPathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        label = Text("out_path = clips/demo.mp4", font_size=38,
                     color=YELLOW).to_edge(UP)   #上屏顯示輸出路徑
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   #藍色方塊
        self.add(label)   #把標籤放進場景
        win.play(Create(sq), run_time=0.8)   #畫出方塊
        win.play(sq.animate.scale(1.2), run_time=0.6)   #方塊放大
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗


if __name__ == "__main__" and ("out_path" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(OutPathDemo, out_path="clips/demo.mp4", verbose=True)   #out_path 直接給檔案路徑，子目錄自動建立
```

這段程式碼在做什麼：場景內容和上一個樣例一樣，只是呼叫裡 `out_path="clips/demo.mp4"` ——輸出直接落到 `clips/` 子目錄下的 `demo.mp4`，`clips/` 不存在會自動建。

頁面裡嵌的這條影片就是這個檔案本身（最終按命名規範釋出為 `../../../zh_CN/01-场景与相机/配置/assets/RTM output/05-RTM的录制与窗口参数-out_path.mp4`）。

<video src="../../../zh_CN/01-场景与相机/配置/assets/RTM output/05-RTM的录制与窗口参数-out_path.mp4" controls width="560"></video>

> 提醒：
>
> - 不傳 `out_path` 時預設寫到 `~/Downloads/output.mp4`，一不小心就把桌面下載目錄塞滿了——建議每次都顯式給路徑。
> - 多視窗場景第二個視窗會寫 `xxx_part2.mp4`，別和自己給的檔名打架。

#### 樣例：`fps`（幀率，只能 60）

同一個場景分別請求 `fps=30` 和 `fps=60` 各錄一段：請求 30 會被強制糾正成 60 並列印提示，兩段的幀數、時長完全一樣。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class FpsDemo(Scene):
    FPS = 30   #請求的幀率：改成 60 就不觸發強制糾正

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        label = Text("fps = %d" % self.FPS, font_size=40, color=YELLOW).to_edge(UP)   #上屏顯示請求的幀率
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   #藍色方塊
        self.add(label)   #把標籤放進場景
        win.play(Create(sq), run_time=0.8)   #畫出方塊
        win.play(sq.animate.scale(1.2), run_time=0.6)   #方塊放大
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗


class FpsDemo60(FpsDemo):
    FPS = 60   #同一個場景，請求 60 fps


if __name__ == "__main__" and ("fps" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(FpsDemo, out_path="fps_30.mp4", fps=30, verbose=True)   #fps=30：列印 “[rtm] forcing 60 fps” 後照渲
    fast_record_scene(FpsDemo60, out_path="fps_60.mp4", fps=60, verbose=True)   #fps=60：不觸發提示
```

這段程式碼在做什麼：兩段的唯一區別是呼叫裡的 `fps=30` / `fps=60`（場景裡只是把數字打到標籤上）。

`fps=30` 那次控制台會列印 `[rtm] forcing 60 fps: RTM supports high quality only (asked for 30)`，然後照樣按 60fps 出片——所以影片裡兩段各 114 幀、1.90s，逐幀對齊，只有標籤文字不同。

<video src="../../../zh_CN/01-场景与相机/配置/assets/RTM output/05-RTM的录制与窗口参数-fps.mp4" controls width="560"></video>

> 提醒：想要 30fps 的成片，先按 60fps 渲，再 `ffmpeg -i in.mp4 -r 30 out.mp4` 轉——直接填 `fps=30` 只會得到一行提示。`MLWindow` 的 `w`/`h` 同理：任何非 1920×1080 的請求都被強制糾正（下一小節有實拍）。

#### 樣例：`count_only` / `segment` / `overwrite` / `cleanup` / `verbose`（不出片）

這五個引數改的是「錄不錄、錄到哪、覆蓋不覆蓋、留不留臨時目錄、說不說話」，畫面內容一模一樣（甚至不產影片），所以只給程式碼和實測輸出，不貼影片。下面這段探針在 demo 腳本里，跑 `python 05-RTM的錄製與視窗引數.py probes` 可復現：

```python
if __name__ == "__main__" and "probes" in sys.argv[1:]:
    result = fast_record_scene(FpsDemo, out_path="probe_count.mp4", count_only=True, verbose=True)   #count_only：只數幀，不採集也不寫檔案
    print("count_only 的返回值：", result)   #out_path 照常返回，但磁碟上沒有這個檔案
    fast_record_scene(FpsDemo, out_path="probe_bmp", segment=(0, 30), verbose=True)   #segment：按幀區間匯出 BMP 目錄，不是 MP4
    fast_record_scene(FpsDemo, out_path="probe_clean.mp4", cleanup=False, verbose=True)   #cleanup=False：保留本次執行的臨時輸出
    try:
        fast_record_scene(FpsDemo, out_path="probe_clean.mp4", overwrite=False, verbose=True)   #overwrite=False：目標已存在就報錯
    except FileExistsError as exc:
        print("overwrite=False 的報錯：", exc)   #FileExistsError：target already exists
    fast_record_scene(FpsDemo, out_path="probe_quiet.mp4", verbose=False)   #verbose=False：不打進度行
```

實測輸出（依次）：

| 引數 | 實測行為 |
| --- | --- |
| `count_only=True` | 列印 `[FastRecord] Count: 114 frames`，不寫任何檔案；返回值的 `files` 是空列表 |
| `segment=(0, 30)` | 列印 `[FastRecord] BMP mode (0, 30)` 和 `[FastRecord] BMP: 30 frames in ...`，目錄裡是 `frame_000000.bmp` ~ `frame_000029.bmp` |
| `cleanup=False` | 本次執行的臨時輸出保留在原地（預設只刪它；共享快取始終保留） |
| `overwrite=False` | 目標已存在時拋 `FileExistsError: target already exists: ... (pass overwrite=True to replace it)` |
| `verbose=False` | 不打 `[record] window #1 -> ...` / `[FastRecord] ...` 這些進度行 |

> 提醒：
>
> - `segment` 匯出的是**BMP 序列**（未壓縮，很佔盤），拿它對接逐幀工具鏈；只想知道「這段動畫有多少幀」就用 `count_only=True`，最快。
> - `overwrite=False` 的保護只看檔案存不存在，不比內容——批次腳本里很適合用來防覆蓋。

### `record_scene(...)`（即時可見視窗錄製）

```python
def record_scene(scene, out_path=None, *, fps=60, overwrite=True,
                 cleanup=True, verbose=True) -> dict:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `scene` | `Scene` 類 / 例項 / 無參可呼叫 | —（必填） | 要跑的場景，三種形態同 `fast_record_scene` |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | 輸出 `.mp4` 檔案路徑，同上 |
| `fps` | `int` | `60` | 採集幀率（後臺執行緒按它抓視窗）；同樣只支援 60 |
| `overwrite` | `bool` | `True` | 同 `fast_record_scene` |
| `cleanup` | `bool` | `True` | 同 `fast_record_scene` |
| `verbose` | `bool` | `True` | 同 `fast_record_scene` |

和 `fast_record_scene` 的區別只有一條：**視窗必須可見**，動畫按真即時間播放，後臺執行緒邊看邊抓屏（底層是 `win.start_record(...)` … `win.stop_record()`）。適合「渲染的同時給人看」的場合；批量出片用 `fast_record_scene` 快得多。

#### 樣例：`record_scene`

同一個動畫走即時錄製：彈出可見視窗、按牆鍾播完、後臺抓屏合成 mp4。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class RecordSceneDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        label = Text("record_scene = live window", font_size=38,
                     color=YELLOW).to_edge(UP)   #即時錄製：視窗可見
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   #藍色方塊
        self.add(label)   #把標籤放進場景
        win.play(Create(sq), run_time=0.8)   #畫出方塊
        win.play(sq.animate.scale(1.2), run_time=0.6)   #方塊放大
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗


if __name__ == "__main__" and ("record_scene" in sys.argv[1:] or not sys.argv[1:]):
    record_scene(RecordSceneDemo, out_path="record_scene.mp4", fps=60, verbose=True)   #即時可見視窗錄製：彈窗、按真即時間跑
```

這段程式碼在做什麼：場景內容和前面一樣（標籤換成 `record_scene = live window`），但錄製走的是 `record_scene`——你會看到視窗真的彈出來把動畫播完，控制台列印 `[Record] Recording to ... at 60 fps`，收尾時報告 `Captured N frames in X.Xs (... fps), encoding ...`。

輸出影片的時間和真實播放一致。

<video src="../../../zh_CN/01-场景与相机/配置/assets/RTM output/05-RTM的录制与窗口参数-record_scene.mp4" controls width="560"></video>

> 提醒：即時錄製的**幀數不保證和離線渲染對齊**——它按牆鍾走（含視窗啟動/收尾時間），抓屏速度還受機器效能限制（本機實測約 6.5 幀/秒抓屏，成片按實際時長重排到 60fps，畫面略卡但節奏正確：130 幀 / 2.17s，對比離線的 114 幀 / 1.90s）。
>
> 要幀級可復現的輸出，用 `fast_record_scene`。

### `MLWindow(w, h, hidden)`（視窗與畫幅）

```python
def __init__(self, w=1920, h=1080, hidden=None):
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `w` | `int` | `1920` | 視窗/幀緩衝寬度 = RTM 的「解析度」。**只能填 1920**：傳別的列印 `[rtm] forcing 1920x1080` 後強制糾正 |
| `h` | `int` | `1080` | 視窗/幀緩衝高度，同上 |
| `hidden` | `bool \| None` | `None` → 跟隨類屬性 `_hidden_default` | **能填** `True`（構建為隱藏視窗）/ `False` / `None`（跟隨預設）。一般不直接傳：`fast_record_scene(hidden=...)` 已經替你設好 |

**強制規格**：畫幅只支援 `1920×1080`（`MLWindow.SUPPORTED_WIDTH/HEIGHT`），幀率只支援 `60`（`SUPPORTED_FPS`）。傳別的值不報錯，而是強制糾正並列印提示——所以 `MLWindow(960, 540)` 列印 `[rtm] forcing 1920x1080` 是**正常現象**，不用改。

視窗建好後 `win.scene = self` 把 manim 場景綁上去，`win.play(...)` 驅動播放，`win.close()` 收尾（**經錄製助手包裝**時順帶結束編碼：`record._AutoRecord` 會在真正的 `MLWindow.close()` 之前先跑 `_finish_fast_record()` / `stop_record()`，見本頁 `enable_fast_record` 小節）。

#### 樣例：`w` / `h` / `hidden`（一組強相關引數）

兩段各請求一組不同的視窗引數（960×540 隱藏 / 3840×2160 可見），輸出畫面逐幀相同——尺寸請求被強制糾正、顯隱隻影響桌面彈不彈窗。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class MLWindowDemo(Scene):
    SIZE = "MLWindow(960, 540)  hidden=True"   #視窗引數：尺寸 + 是否隱藏
    W, H = 960, 540   #視窗尺寸：改別的值會被強制糾正成 1920x1080

    def construct(self):
        win = MLWindow(self.W, self.H)   #建立一個 RTM 視窗：“w” / “h” 就是這兩個引數
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        label = Text(self.SIZE, font_size=38, color=YELLOW).to_edge(UP)   #上屏顯示這組視窗引數
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   #藍色方塊
        self.add(label)   #把標籤放進場景
        win.play(Create(sq), run_time=0.8)   #畫出方塊
        win.play(sq.animate.scale(1.2), run_time=0.6)   #方塊放大
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗


class MLWindowBig(MLWindowDemo):
    SIZE = "MLWindow(3840, 2160)  hidden=False"   #請求 4K + 可見視窗：照樣被糾正成 1920x1080
    W, H = 3840, 2160   #4K 尺寸：只用來觸發強制糾正提示


if __name__ == "__main__" and ("mlwindow" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(MLWindowDemo, out_path="mlwin_small.mp4", hidden=True, verbose=True)   #hidden=True：視窗從不彈出
    fast_record_scene(MLWindowBig, out_path="mlwin_big.mp4", hidden=False, verbose=True)   #hidden=False：邊渲邊彈窗
```

這段程式碼在做什麼：`MLWindowDemo` 把 `MLWindow(960, 540)` 的請求打在標籤上、`MLWindowBig` 請求 `MLWindow(3840, 2160)`，兩次錄製一次 `hidden=True`（不彈窗）一次 `hidden=False`（會彈窗）。

控制台各打一行強制糾正提示，影片裡兩段除了標籤文字完全一樣：請求 540p 得到的是 1080p，請求 4K 得到的還是 1080p，彈不彈窗不影響畫面。

<video src="../../../zh_CN/01-场景与相机/配置/assets/RTM output/05-RTM的录制与窗口参数-mlwindow.mp4" controls width="560"></video>

> 提醒：
>
> - 別再琢磨調解析度了——RTM 只有 1920×1080@60 這一種輸出（原始碼裡寫死 `SUPPORTED_WIDTH/HEIGHT/FPS`，理由是小視窗會把解析度相關 bug 藏起來）。想要低清就渲完用 ffmpeg 縮。
> - `hidden=False` 時視窗會搶焦點，錄完自動關。

### `MLWindow.set_post(...)`（輝光 / 色調對映）

```python
def set_post(self, enabled=True, *, bloom=None, threshold=None, knee=None,
             exposure=None, radius=None, tonemap=None)
```

開啟這個視窗的原生後處理。引數都是可選的，沒傳的沿用當前值。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `enabled` | `bool` | `True` | `False` 跳過複製和所有後處理 pass，畫面與不開後處理完全一致 |
| `bloom` | `float` | `0.6` | 疊加的模糊高光強度（`0` 關閉輝光） |
| `threshold` | `float` | `0.82` | 亮度閾值，高於它才進入亮部提取 |
| `knee` | `float` | `0.12` | 閾值附近的軟過渡寬度 |
| `exposure` | `float` | `1.0` | 色調曲線前的曝光倍數 |
| `radius` | `float` | `1.6` | 半解析度下的模糊半徑（texel） |
| `tonemap` | `str` | `"none"` | `"none"`、`"aces"` 或 `"reinhard"` |

```python
class BloomDemo(Scene):
    def construct(self):
        win = MLWindow()
        win.scene = self
        win.set_post(bloom=0.9, threshold=0.65, tonemap="aces")
        self.add(Circle(radius=1.2, color=WHITE, fill_opacity=1, stroke_width=0))
        win.play(Wait(1.0))
        win.close()
```

說明：

- 後處理在場景 resolve 之後、截圖/呈現之前執行，所以 `win.screenshot(...)`、`fast_record_scene` 和 `record_scene` 都會帶上效果。
- `set_post(bloom=0, tonemap="none")` 與不開後處理逐畫素一致。
- `tonemap="aces"` 是真正的調色（白色 255 變成約 204，中間調被提亮）。本身已經很亮的畫面建議配合 `exposure` 調整；`"none"` 只加輝光、不動原圖。
- 成本是一次全解析度複製加幾個 1/4 解析度 pass；1080p 實測落在幀時間噪聲內。
- 不想改程式碼：`RTM_POST=1`（或 `RTM_POST=aces`）對所有視窗啟用；`RTM_POST_BLOOM`、`RTM_POST_THRESHOLD`、`RTM_POST_KNEE`、`RTM_POST_EXPOSURE`、`RTM_POST_RADIUS`、`RTM_POST_TONEMAP` 可覆蓋各項數值。

### `MLWindow.enable_fast_record(...)`（錄製的底層入口）

```python
def enable_fast_record(self, path, fps=60, segment=None, hidden=True, count_only=False):
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `path` | `str` | —（必填） | MP4 輸出路徑（管道模式），或 `segment` 模式下的 BMP 幀目錄 |
| `fps` | `int` | `60` | 幀率；非 60 被強制成 `SUPPORTED_FPS` 並列印提示 |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` → BMP 目錄模式 |
| `hidden` | `bool` | `True` | 隱藏視窗（win32 下 `ShowWindow(SW_HIDE)`） |
| `count_only` | `bool` | `False` | 只數幀：不採集、不做 GPU 渲染 |

`fast_record_scene` 內部就是建立 `MLWindow` 後調它；**編碼收尾由 `fast_record_scene` / `record_scene` 安裝的 `record._AutoRecord` 包裝的 `close` 先調 `_finish_fast_record()`（或 `stop_record()`），再執行真正的 `MLWindow.close()`**（`record.py:181-186`、`window/recording.py:217-221`）。

日常用 `fast_record_scene` 即可，需要直接控制視窗時才用這一層。即時錄影對應的底層是 `win.start_record(path, fps=60)` … `win.stop_record()`（`record_scene` 用的就是這對）。

本小節不出片：它的每個引數都和 `fast_record_scene` 同名同義，畫面效果見上面的對應樣例。

> 提醒：直接用這一層要自己負責收尾——`MLWindow.close()` 本身**不做錄製編碼收尾**，**直接手調 `enable_fast_record(...)` + `win.close()` 不會收尾**，必須呼叫內部收尾方法 `win._finish_fast_record()`（內部 API，普通場景不需要）；忘調它（走 `fast_record_scene` 時即忘調 `win.close()`）ffmpeg 管道就不關，影片不完整/不存在。
>
> 另外 `segment` 模式寫出的 BMP 檔名是 `frame_000000.bmp` 起步，自己按需排序。

**總結**：出片三件事——場景傳給 `fast_record_scene`（或要可見視窗就 `record_scene`），檔案給 `out_path`，畫幅認 `MLWindow` 的 1920×1080；幀率只有 60，其餘 `config`/命令列的習慣一律改掉。

背景色是唯一接線的 config 鍵，見 [01-畫質與輸出](01-畫質與輸出.md)。

出片情況：`scene_forms` 342 幀 / 5.70s、`out_path` 114 幀 / 1.90s、`fps` 228 幀 / 3.80s、`mlwindow` 228 幀 / 3.80s 逐幀對齊；`record_scene` 130 幀 / 2.17s。

---

相關：[01-畫質與輸出](01-畫質與輸出.md) ｜ [03-路徑與視窗](03-路徑與視窗.md) ｜ [04-ManimCE 命令列速查](04-ManimCE命令列速查.md)
