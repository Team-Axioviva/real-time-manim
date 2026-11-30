# Succession：順序播放

手冊「八、組合動畫」後半，講一個播完再播下一個的序列編排，同一時刻只有一個子動畫在跑。它走 RTM 自有實現，實測可渲，`Wait` 可以直接當子動畫留白。

## 引數

### Succession

```python
Succession(*animations, lag_ratio=1, **kwargs)
```

繼承 `Succession(AnimationGroup)`，來源 `animation/composition.py`。**一個播完再播下一個**（`lag_ratio` 固定預設 `1`，即 100% 接續），用於編排敘事順序：等待 → 加入 → 等待 → 變形……把若干段動作收進一次 `play`。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `*animations` | `Animation \| Iterable[Animation]` | — | 子動畫（列表/生成器會被自動展平；每個都會經 `prepare_animation` 轉換）。**能填** 任意動畫、`.animate` 構建器與 `Wait` |
| `lag_ratio` | `float` | `1` | 固定預設 100% 接續；改成小於 1 可讓相鄰動畫重疊。RTM 自有 `Succession` 現繼承 RTM `AnimationGroup`，該形參生效 |
| `**kwargs` | `Any` | — | 同 `AnimationGroup`：`group`、`run_time=None`、`rate_func=linear` 與 `Animation` 通用引數；`run_time` 現被接收：非 `None` 時等比拉伸整條序列軸（`None` = 各子動畫 `run_time` 之和） |

> **返回**：`Animation`（交給 `play` 播放）。

> `Wait`（已支援）可以作為子動畫直接放進 `Succession` 時間軸，用來在兩段動作之間留白；`Animation` 基類也可直接例項化佔位（見[等待、速率與變速](../等待與變速/01-等待速率與變速.md)）。
>
> `AnimationGroup` 與 `LaggedStart`/`LaggedStartMap` 的實測結論見 [01-AnimationGroup與錯峰](01-AnimationGroup與錯峰.md)。

#### 樣例：動→動→留白→變色，四段一次 play 排完

三個方塊排開，一次 `play` 把"移動→移動→`Wait` 留白→變色"四段動作全部排進序列時間軸。

```python
from real_time_manim import Scene, Text, VGroup, Square, BLUE, GREEN, GREY_B, RED, YELLOW, \
    UP, DOWN, LEFT, RIGHT, FadeIn, Write
from real_time_manim.vulkan_bind import MLWindow, Succession, Wait

class SuccessionDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("02-Succession", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        l1 = Text("Succession(sq1.animate.move_to(sq2),", font_size=30, color=GREY_B)
        l2 = Text("           sq2.animate.move_to(sq3), Wait(0.6),", font_size=30, color=GREY_B)
        l3 = Text("           sq3.animate(run_time=0.8).set_color(RED))", font_size=30, color=GREY_B)
        sig = VGroup(l1, l2, l3).arrange(DOWN, buff=0.06).next_to(title, DOWN, buff=0.4)   #簽名標籤
        sq1 = Square(side_length=1.1, color=BLUE).set_fill(BLUE, 0.5).shift(LEFT * 3.6 + DOWN * 2.1)   #藍色方塊
        sq2 = Square(side_length=1.1, color=GREEN).set_fill(GREEN, 0.5).shift(DOWN * 2.1)   #綠色方塊
        sq3 = Square(side_length=1.1, color=GREY_B).shift(RIGHT * 3.6 + DOWN * 2.1)   #灰色方塊
        win.play(FadeIn(sig, shift=DOWN), FadeIn(VGroup(sq1, sq2, sq3)), run_time=0.4)   #標籤與方塊淡入
        win.play(Succession(                                      #引數 “*animations”（4 個子動畫）
            sq1.animate(run_time=1.0).move_to(sq2.get_center()),
            sq2.animate(run_time=1.0).move_to(sq3.get_center()),
            Wait(0.6),                                            #引數 “*animations”（Wait 直接當空段）
            sq3.animate(run_time=0.8).set_color(RED),
        ))
        win.play(Wait(0.6))   #停留看結果
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：藍塊先移到綠塊位置（1 秒），綠塊再移到灰塊位置（1 秒），接著 `Wait(0.6)` 原地留白 0.6 秒，最後灰塊在 0.8 秒內變成紅色。

四段收進一次 `play`，同一時刻只有一個小段在動，順序絕對可靠（對比 `AnimationGroup` 的並行/錯峰）。未傳組級 `run_time` 時，總時長就是各子動畫 `run_time` 之和。

<video src="../../../zh_CN/03-动画/组合编排/assets/RTM output/02-Succession顺序播放-succession.mp4" controls width="560"></video>

> 提醒：`Succession` 未傳組級 `run_time` 時總時長 = 各子動畫 `run_time` **之和**；傳 `run_time` 會等比拉伸整條序列軸。`Wait` 直接當子動畫傳即可。想要子動畫**重疊**可把 `lag_ratio` 改成小於 1，或改用 `AnimationGroup(lag_ratio=0.5)` / `LaggedStart`。

#### 樣例：rate_func=smooth 作用於整條序列時間軸

兩個圓依次上移，組級 `rate_func=smooth` 作用於整條序列時間軸。

```python
from real_time_manim import Scene, Text, VGroup, Circle, RED, BLUE, GREY_B, YELLOW, UP, \
    DOWN, LEFT, RIGHT, FadeIn, Write, smooth
from real_time_manim.vulkan_bind import MLWindow, Succession, Wait

class SuccessionRateFuncDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("02-SuccessionRateFunc", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        l1 = Text("Succession(a.animate.shift(UP), b.animate.shift(UP),", font_size=30, color=GREY_B)
        l2 = Text("           rate_func=smooth)", font_size=30, color=GREY_B)
        sig = VGroup(l1, l2).arrange(DOWN, buff=0.06).next_to(title, DOWN, buff=0.4)   #簽名標籤
        a = Circle(radius=0.55, color=RED).set_fill(RED, 0.5).shift(LEFT * 2.2 + DOWN * 2.3)   #紅色圓
        b = Circle(radius=0.55, color=BLUE).set_fill(BLUE, 0.5).shift(RIGHT * 2.2 + DOWN * 2.3)   #藍色圓
        win.play(FadeIn(sig, shift=DOWN), FadeIn(VGroup(a, b)), run_time=0.4)   #標籤與圓淡入
        win.play(Succession(                                      #引數 “rate_func”（作用於整條序列時間軸）
            a.animate(run_time=1.0).shift(UP * 1.6),
            b.animate(run_time=1.0).shift(UP * 1.6),
            rate_func=smooth,
        ))
        win.play(Wait(0.6))   #停留看結果
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：兩個圓一前一後上移，`smooth` 作為**組級** `rate_func` 作用於整條序列時間軸——整段的起步與收尾是緩動的，中間接續處也平滑，而不是每個子動畫各自緩動一次。

<video src="../../../zh_CN/03-动画/组合编排/assets/RTM output/02-Succession顺序播放-ratefunc.mp4" controls width="560"></video>

> 提醒：組級 `rate_func` 作用的是**整條序列時間軸**（起步/收尾緩動、接縫平滑）；想單獨調某個子動畫的節奏，把 `rate_func` 寫進那個子動畫自己的構造裡。

### 與錯峰的區別

| | `Succession` | `AnimationGroup(lag_ratio=...)` | `LaggedStart` |
| --- | --- | --- | --- |
| 預設節奏 | `lag_ratio=1` 完全序列 | `lag_ratio=0` 完全並行 | `lag_ratio=0.05` 微錯峰 |
| 同一時刻 | 只有一個子動畫 | 全部/按比例重疊 | 大部分重疊 |
| 典型用途 | 敘事順序、分步講解 | 並列動作、整體編排 | 流水式逐個出現 |

無法演示：`lag_ratio` —— 已支援，本頁不演示；`run_time` —— 已支援（非 `None` 時等比拉伸整條序列軸），本頁不演示（樣例未傳，預設即各子動畫 `run_time` 之和）。

---

相關：[AnimationGroup 與錯峰](01-AnimationGroup與錯峰.md) · [等待、速率與變速](../等待與變速/01-等待速率與變速.md) · [更新器動畫與自動變化](../更新器動畫/01-更新器動畫與自動變化.md)
