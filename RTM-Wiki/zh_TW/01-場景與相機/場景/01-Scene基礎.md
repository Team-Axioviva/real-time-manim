# Scene 基礎

一個 RTM 指令碼 = 一個繼承 `Scene` 的類 + 覆寫 `construct()`。`setup()` 先跑，用來準備公共物件；`construct()` 再跑，你的動畫全寫在這裡。

RTM 由 record 模組直接驅動這個過程，不走 `manim` 命令列，也不經過 `Scene.render`。

## 引數

### class Scene（`__init__`）

```python
def __init__(self, renderer: CairoRenderer | OpenGLRenderer | None = None, camera_class: type[Camera] = Camera, always_update_mobjects: bool = False, random_seed: int | None = None, skip_animations: bool = False) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `renderer` | `CairoRenderer \| OpenGLRenderer \| None` | `None` | **不要傳**：RTM 自己接管視窗與錄製，自定義渲染器沒有意義 |
| `camera_class` | `type[Camera]` | `Camera` | 該場景用的相機類。**能填**任何 `Camera` 子類；專用場景會自動換好（如 [MovingCameraScene](../專用場景/01-MovingCameraScene.md) 用 `MovingCamera`），一般不用手傳 |
| `always_update_mobjects` | `bool` | `False` | **不建議改**：隻影響 RTM 對"靜態 Wait"的判定（凍結還是步進計幀），實測畫面無差異 |
| `random_seed` | `int \| None` | `None`（取 `config.seed`） | 隨機種子，寫死一個數便於復現。**能填**任意整數；畫面會隨種子改變（見樣例） |
| `skip_animations` | `bool` | `False` | **不建議改**：RTM 不走 manim 的跳過路徑，`animate` 照常執行，實測畫面無差異 |

> **返回**：無（構造例項）。**不要**在自己的場景裡亂覆寫 `__init__`：只有要傳構造引數（如 `random_seed`）時才覆寫，並轉發 `super().__init__(...)`；其它預處理寫在 `setup()` 裡。

#### 樣例：`Scene.__init__` 構造引數

五個引數裡只有 `random_seed` 能直接看出來：同一個場景只換這一個數字，五個方塊的顏色排列就換一種。`camera_class` / `always_update_mobjects` / `skip_animations` 的當前取值一併打在螢幕上。

```python
import random

from real_time_manim import (
    Scene,
    Square, Text, VGroup,
    BLUE, RED, GREEN, YELLOW, WHITE,
    UP, DOWN, LEFT, RIGHT,
    FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class CtorDemo(Scene):
    SEED = 1   #隨機種子：改成 7 再跑一次，五個方塊的顏色順序會變

    def __init__(self, **kwargs):
        super().__init__(random_seed=self.SEED, **kwargs)   #把 “random_seed” 傳給 Scene.__init__

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 場景，繫結給名為 “win” 的 RTM 視窗
        info = VGroup(
            Text("random_seed=%d" % self.SEED, font_size=36, color=YELLOW),
            Text("camera_class=%s" % type(self.camera).__name__, font_size=28, color=WHITE),
            Text("always_update_mobjects=%s  skip_animations=%s" % (
                self.always_update_mobjects, self.skip_animations), font_size=22, color=GREEN),
        ).arrange(DOWN, buff=0.15).to_edge(UP)   #三行標籤：把當前構造引數的取值打在螢幕上
        order = [0, 1, 2, 3, 4]   #準備一個 0~4 的下標列表
        random.shuffle(order)   #洗牌；洗牌結果只由 “random_seed” 決定
        colors = [BLUE, RED, GREEN, YELLOW, WHITE]   #五種顏色
        row = VGroup(*[Square(color=colors[i], side_length=0.9) for i in order])   #按洗牌後的下標建立方塊
        row.arrange(RIGHT, buff=0.3).to_edge(DOWN)   #從左到右排成一行，顏色順序 = 洗牌順序
        self.add(info, row)   #把標籤和這一行方塊放進場景
        win.play(FadeIn(row), run_time=0.5)   #整行淡入
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：覆寫 `__init__`，把 `SEED` 傳給 `Scene.__init__` 的 `random_seed`；然後在 `construct` 裡用這個種子決定的隨機序列給 `[0, 1, 2, 3, 4]` 洗牌，按洗好的順序把五種顏色的方塊排成一行淡入。螢幕頂端同時顯示當前的 `random_seed`、`camera_class` 和另外兩個布林引數的取值。

整個場景沒有別的隨機來源，所以這一行的顏色順序完全由 `random_seed` 一個數字決定——影片前半段是 `SEED = 1`（綠黃白藍紅），後半段是 `SEED = 7`（白藍黃紅綠）。

<video src="../../../zh_CN/01-场景与相机/场景/assets/RTM output/01-Scene基础-ctor.mp4" controls width="560"></video>

> 提醒：`random.seed` / `np.random.seed` 在 `Scene.__init__` 裡就播好了，之後你程式碼裡的任何隨機呼叫都吃這個種子；想每次跑出來一模一樣，就把 `SEED` 寫死。
>
> 預設 `camera_class=Camera`，就是螢幕上顯示的 `Camera`；換成 `MovingCamera` 之類的專用相機見 [MovingCamera](../相機/02-MovingCamera.md)。

### 場景生命週期：`Scene.setup` / `Scene.construct` / `Scene.tear_down`

```python
def setup(self) -> None:
def construct(self) -> None:
def tear_down(self) -> None:
```

| 方法 | 何時跑 | RTM 是否呼叫 | 說明 |
| --- | --- | --- | --- |
| `setup()` | `construct()` 之前 | 呼叫 | 無引數無返回。準備公共物件（各方塊、圖表、相機設定）寫在這裡；`MovingCameraScene`、`ZoomedScene` 這些子類的初始化也靠它 |
| `construct()` | `setup()` 之後 | 呼叫 | 無引數無返回。你的動畫程式碼全寫在這裡：上屏用 `add(...)`，播動畫用 `win.play(...)`，下屏用 `remove(...)` |
| `tear_down()` | 場景收尾時 | 呼叫 | 無引數無返回。manim 在 `Scene.render()` 末尾調它；RTM 由 record 生命週期（`real_time_manim/record.py` 的 `scene_lifecycle`）在 try/finally 裡調，正常與異常路徑都保證跑**一次**，且只跑你的鉤子、不觸發檔案寫入器的二次清理（pytest `tests/test_gap_wait_timeline.py` 驗證）。收尾清理也可以寫在 `construct()` 末尾（`win.close()` 之後也行） |

#### 樣例：指令碼骨架（setup → construct）

`setup` 裡準備的方塊在 `construct` 裡被畫出來，就證明 `setup` 確實先跑；`tear_down` 裡的列印會在場景收尾時出現。

```python
from real_time_manim import Scene, Square, Text, Create
from real_time_manim.vulkan_bind import MLWindow, Wait

class LifeDemo(Scene):
    def setup(self):
        self.square = Square(color=BLUE)   #setup 在 construct 之前跑，適合準備公共物件

    def tear_down(self):
        print("tear_down ran")   #（2026-10-16 起 RTM 也會呼叫：record 生命週期 try/finally 裡保證跑一次）

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 場景，繫結給名為 “win” 的 RTM 視窗
        title = Text("setup -> construct", font_size=40, color=YELLOW).to_edge(UP)   #螢幕標題
        self.add(title)   #把標題放進場景
        win.play(Create(self.square), run_time=0.8)   #畫出 setup() 裡準備好的方塊
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：`setup()` 裡建立一個藍色方塊，掛在 `self.square` 上；`construct()` 裡開一個 RTM 視窗、放一行標題，然後用 `Create` 把那個方塊畫出來，最後等 0.5 秒收工。

方塊能被畫出來，就說明 `setup()` 先於 `construct()` 執行。`tear_down()` 在場景收尾時跑，控制台會打出 `tear_down ran`——想驗證，跑一次看控制台。

<video src="../../../zh_CN/01-场景与相机/场景/assets/RTM output/01-Scene基础-life.mp4" controls width="560"></video>

> 提醒：`MLWindow(960, 540)` 會被強制糾正成 1920×1080 並列印一行提示，不是報錯，不用改尺寸。
>
> 多個場景共用的準備工作一律放 `setup()`——RTM 專門為它補了生命週期呼叫，`MovingCameraScene` 的取景框 `self.camera.frame` 就是在 `setup()` 裡建立的。

### `Scene.render`

```python
def render(self, preview: bool = False) -> bool:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `preview` | `bool` | `False` | 為 `True` 時渲染完開啟檔案檢視器 |

返回 `bool`（`True` 表示場景需要重跑）。

**RTM 不走 `Scene.render`**：record 模組（`fast_record_scene` / `record_scene`）直接按 `setup` → `construct` 驅動場景並接管錄製，`render` 裡的收尾（檔案寫入器 `finish`、"開啟檔案檢視器"）都不會發生——`tear_down` 現在改由 record 生命週期在收尾時呼叫（見上一節）。不出影片；要出片請用 [三種錄製方法](../../00-新手入門/03-三種錄製方法.md) 裡的 `fast_record_scene(...)`。

### `Scene.camera` / `Scene.time`

```python
@property
def camera(self) -> Camera | OpenGLCamera: ...
@property
def time(self) -> float: ...
```

| 屬性 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `self.camera` | `Camera \| OpenGLCamera` | `camera_class` 的例項 | 直接讀的屬性：當前場景的相機物件。推拉搖移就是改它的狀態（如 `self.camera.frame`），見 [Camera](../相機/01-Camera.md) |
| `self.time` | `float` | 隨出幀累加 | **可用**：每畫出一幀就累加一幀的 `dt`（對齊 manim `add_frame` 的語義；幀沒畫出就不累加）。想記錄"已經播了多少秒"直接讀它，或自己累計 `run_time` |

#### 樣例：`Scene.time` 逐幀讀數

方塊在動、時間在流逝，標籤跟著每幀重新整理——這就是 `self.time` 隨出幀累加的直接證據。

```python
from real_time_manim import Scene, Square, Text, UP, DOWN, RIGHT, linear
from real_time_manim.vulkan_bind import MLWindow, Wait

class TimeDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 場景，繫結給名為 “win” 的 RTM 視窗
        sq = Square(color=GREEN).shift(DOWN)   #一個會動的方塊，證明時間確實在流逝
        label = Text("scene.time = 0.00", font_size=40, color=YELLOW).to_edge(UP)   #顯示 self.time 的標籤

        def show_time(m):   #每幀把 “self.time” 刷進標籤
            m.become(Text("scene.time = %.2f" % self.time, font_size=40, color=YELLOW).to_edge(UP))

        label.add_updater(show_time)   #mobject 級 updater：RTM 每幀都會驅動它
        self.add(sq, label)   #把方塊和標籤放進場景
        win.play(sq.animate.shift(RIGHT * 4), run_time=0.8, rate_func=linear)   #方塊勻速右移
        win.play(Wait(0.4))   #進行 0.4s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：給標籤掛一個 mobject 級 updater，每幀把 `self.time` 的值刷成文字；方塊同時勻速右移 0.8 秒，畫面裡時間在走、標籤也跟著往上跳。

`self.time` 讀的是渲染器的累加時鐘：Timeline 每畫出一幀就把 `renderer.time` 加一幀的 `dt`（沒畫出的幀不計），與 manim 的 `add_frame` 同一套語義。

<video src="../../../zh_CN/01-场景与相机/场景/assets/RTM output/01-Scene基础-time.mp4" controls width="560"></video>

> 提醒：需要"當前播到第幾秒"時直接讀 `self.time`（每畫出一幀累加一次，幀沒畫出就不走）；想把它顯示在畫面裡，照樣例用一個 updater 刷 `Text`，或用 `ValueTracker` 把時間也變成一個可見的值。
>
> `self.camera` 則完全可用：它就是普通的相機物件，改 `frame`、`set(width=...)` 這些操作 RTM 都認。
---

相關：[內容上屏](02-內容上屏.md) · [播放與等待](03-播放與等待.md) · [快速開始](../../00-新手入門/02-快速開始.md) · [三種錄製方法](../../00-新手入門/03-三種錄製方法.md)
