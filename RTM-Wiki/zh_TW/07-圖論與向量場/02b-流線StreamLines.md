# 流線 StreamLines

在網格上撒"質點"，用尤拉法沿場積分出軌跡並畫成平滑曲線，直觀表現流動方向；顏色預設按場強在漸變色上取。**建立時會做完整段軌跡模擬**，所以 `virtual_time` 越大建立越慢。RTM 沒有專門實現流線，走通用矢量回退出圖——實測逐條建立、持續流動、平滑收束全部正常（見下方各樣例）。

## class StreamLines（RTM 通用矢量回退渲染）

```python
StreamLines(func: Callable[[np.ndarray], np.ndarray], color: ParsableManimColor | None = None, color_scheme: Callable[[np.ndarray], float] | None = None, min_color_scheme_value: float = 0, max_color_scheme_value: float = 2, colors: Sequence[ParsableManimColor] = DEFAULT_SCALAR_FIELD_COLORS, x_range: Sequence[float] = None, y_range: Sequence[float] = None, z_range: Sequence[float] = None, three_dimensions: bool = False, noise_factor: float | None = None, n_repeats = 1, dt = 0.05, virtual_time = 3, max_anchors_per_line = 100, padding = 3, stroke_width = 1, opacity = 1, **kwargs)
```

### 引數

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `func` | `Callable` | 必填 | 場函式 |
| `color` / `color_scheme` / `min_color_scheme_value` / `max_color_scheme_value` / `colors` | 同 `ArrowVectorField` | 同上 | 配色相關 |
| `x_range` / `y_range` / `z_range` | `Sequence[float] \| None` | `None` | 質點**出生區域**（`[min, max, step]`） |
| `three_dimensions` | `bool` | `False` | 三維流線 |
| `noise_factor` | `float \| None` | `None` → `step_y / 2` | 每個出生點的隨機抖動幅度（避免完全規整） |
| `n_repeats` | `int` | `1` | 每個出生點撒幾個質點 |
| `dt` | `float` | `0.05` | 積分步長，越小軌跡越準 |
| `virtual_time` | `float` | `3` | 每條流線模擬的"時長"，越大線越長、建立越慢 |
| `max_anchors_per_line` | `int` | `100` | 每條線最多錨點數，超出會抽稀（降複雜度不降長度） |
| `padding` | `float` | `3` | 質點跑出出生區多遠後終止 |
| `stroke_width` | `float` | `1` | 線寬 |
| `opacity` | `float` | `1` | 不透明度 |
| `**kwargs` | - | - | 透傳給 `VectorField` |

**返回** `StreamLines`；所有流線存在 `stream_lines` 屬性裡。

### 動畫方法

| 簽名 | 頻率 | 作用 |
| --- | --- | --- |
| `create(lag_ratio=None, run_time=None, **kwargs) -> AnimationGroup` | 🔴 | 逐條**隨機順序**畫出流線；`run_time` 預設取 `virtual_time`，`lag_ratio` 預設取 `run_time/2/條數` |
| `start_animation(warm_up=True, flow_speed=1, time_width=0.3, rate_func=linear, line_animation_class=ShowPassingFlash, **kwargs) -> None` | 🔴 | 開始**持續流動**動畫（掛 updater，無返回值）；`warm_up=True` 先逐條亮起，`time_width` 是同時可見的線段比例 |
| `end_animation() -> AnimationGroup` | 🔴 | 平滑收束持續動畫（未 `start_animation` 會拋 `ValueError`），返回可 `play` 的動畫 |

#### 樣例：create 逐條隨機順序畫出

`sx*sin + sy*cos` 的場，出生網格 `x∈[-4,4]`、`y∈[-2.5,2.5]` 步長 1。藍色 3 號線寬，錨點抽到 15，`virtual_time=1` 控制建立成本；`sl.create(run_time=1.4)` 逐條隨機順序畫出。

```python
import numpy as np
from real_time_manim import Scene, Text, StreamLines, \
    BLUE, YELLOW, GREY_B, UP, DOWN, LEFT, \
    Write, FadeIn
from real_time_manim.vulkan_bind import MLWindow, Wait

class StreamLinesCreateDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("02b-StreamLines-create", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題
        lab = Text("sl.create(run_time=..., lag_ratio=...)",
                   font_size=26, color=GREY_B).next_to(title, DOWN, buff=0.3)   #簽名標籤
        win.play(FadeIn(lab, shift=DOWN), run_time=0.3)   #標籤從下方淡入
        func = lambda pos: np.sin(pos[0] / 2) * UP + np.cos(pos[1] / 2) * LEFT   #場函式
        sl = StreamLines(
            func,                                   #引數 “func”
            x_range=[-4, 4, 1], y_range=[-2.5, 2.5, 1],   #出生網格
            color=BLUE,                             #引數 “color”：整體藍色
            stroke_width=3,                         #引數 “stroke_width”
            max_anchors_per_line=15,                #抽稀錨點：建立更快、線更順
            virtual_time=1,                         #引數 “virtual_time”：軌跡模擬時長
        )
        win.play(sl.create(run_time=1.4), run_time=1.4)   #逐條隨機順序畫出
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：構造時就已經把每條流線的完整軌跡積分出來了。`virtual_time=1` 只模擬 1 個虛擬秒，再配合 `max_anchors_per_line=15` 抽稀，建立很快。

隨後 `sl.create(run_time=1.4)` 把這批曲線**隨機順序**逐條畫出來——預設 `lag_ratio` 會按 `run_time/2/條數` 自動攤開，所以整段是錯落生長的節奏。

<video src="../../zh_CN/07-图论与向量场/assets/RTM output/02b-流线StreamLines-create.mp4" controls width="560"></video>

> 提醒：
>
> - `create()` 的 `run_time` **預設取 `virtual_time`**——不顯式給，就會出現"等 3 秒才畫完"的錯覺。
> - `virtual_time` 越大構造越慢（建立時整段軌跡都積完了）；大圖請先調小它，或調小 `max_anchors_per_line`。

#### 樣例：start_animation / end_animation 持續流動

同一張流線先 `create` 畫出來，再 `start_animation(warm_up=False, flow_speed=1.5, time_width=0.5)` 掛上持續流動，2 秒後 `win.play(sl.end_animation(), ...)` 平滑收束。

```python
import numpy as np
from real_time_manim import Scene, Text, StreamLines, \
    BLUE, YELLOW, GREY_B, UP, DOWN, LEFT, \
    Write, FadeIn
from real_time_manim.vulkan_bind import MLWindow, Wait

class StreamLinesFlowDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("02b-StreamLines-flow", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題
        lab = Text("start_animation(flow_speed=1.5, time_width=0.5) ... end_animation()",
                   font_size=24, color=GREY_B).next_to(title, DOWN, buff=0.3)   #簽名標籤
        win.play(FadeIn(lab, shift=DOWN), run_time=0.3)   #標籤從下方淡入
        func = lambda pos: np.sin(pos[0] / 2) * UP + np.cos(pos[1] / 2) * LEFT   #場函式
        sl = StreamLines(
            func,                                   #引數 “func”
            x_range=[-4, 4, 1], y_range=[-2.5, 2.5, 1],   #出生網格
            color=BLUE,                             #引數 “color”：整體藍色
            stroke_width=3,                         #引數 “stroke_width”
            max_anchors_per_line=15,                #抽稀錨點
            virtual_time=1,                         #引數 “virtual_time”
        )
        win.play(sl.create(run_time=0.8), run_time=0.8)   #先把流線畫出來
        self.add(sl)   #把 “sl” 收進場景：updater 掛在它身上，不 add 就整片黑屏
        sl.start_animation(warm_up=False, flow_speed=1.5, time_width=0.5)   #引數 “flow_speed” / “time_width”
        win.play(Wait(2.0))   #光點沿線持續流動 2 秒
        win.play(sl.end_animation(), run_time=0.6)   #平滑收束持續動畫
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：`start_animation` 是**直接掛 updater**（沒有返回值，不能單獨 `play`），所以放在 `win.play(Wait(2.0))` 前面呼叫即可。

三個引數各管一件事：

- `flow_speed=1.5` 決定光點跑多快；
- `time_width=0.5` 決定同時亮著的線段佔整條的多少；
- `warm_up=False` 跳過"逐條預熱亮起"，直接流動。

最後 `end_animation()` 返回一個可 `play` 的動畫，把持續效果平滑收掉。

中間那行 `self.add(sl)` 不能省：`create` 只是把**每條線**放進場景，`sl` 這個組本身沒入場景，而 updater 掛在 `sl` 上。不 add 它，`begin()` 已經把線裁成空的，updater 又永遠不跑，畫面就是一片黑（實測兩引擎同黑）。

<video src="../../zh_CN/07-图论与向量场/assets/RTM output/02b-流线StreamLines-flow.mp4" controls width="560"></video>

> 提醒：
>
> - `end_animation()` 在**沒呼叫過** `start_animation` 時會拋 `ValueError`；反過來，只 `start_animation` 不收束也能渲（畫面停在流動狀態），但兩條必須成對出現才講得清這對 API。
> - 持續動畫期間 `Wait` 裡光點一直在走，幀與幀內容不同，兩引擎的光點相位可能有細微差別，屬正常。
> - **最要命的坑是忘 `self.add(sl)`**——症狀是開始流動後整片流線消失且不報錯。

---

相關：[向量場與流線](02-向量場與流線.md) · [Graph 與 DiGraph](01-Graph與DiGraph.md) · [圖的增刪與佈局](01b-圖的增刪與佈局.md)
