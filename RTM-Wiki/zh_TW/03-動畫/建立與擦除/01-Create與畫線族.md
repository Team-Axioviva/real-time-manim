# Create 與畫線族：Create / Write / DrawBorderThenFill / ShowPartial

這一節講"一筆一筆畫出來"收錄的類：它們都沿向量筆畫，把物件從無到有畫出來。

- `Create`：最標準的畫圖動畫。
- `Write`：最常用的出場動畫。
- `DrawBorderThenFill`：適合帶填充的圖形。
- `ShowPartial`：它們共同的抽象基類。

## 引數

### `Create` 

```python
Create(mobject, run_time=1.0, lag_ratio=1.0, **kwargs)
```

繼承 `Create(Animation)`（RTM 自有實現，`real_time_manim/animations/create.py`；**不是** `ShowPartial` 子類）。它沿向量筆畫**從頭到尾逐漸畫出**，是最標準的"畫圖"動畫。RTM 版**不做型別校驗**；預設 `lag_ratio=1.0`，讓多個子筆畫**依次**畫完。

> **2026-10-17 更新 · 匯入**：本頁簽名描述的是 **RTM 自有** `Create`，須 `from real_time_manim.vulkan_bind import Create`（或 `real_time_manim.animations`）。
>
> 樣例程式碼從 `real_time_manim` **頂層**匯入，拿到的是**內建 ManimCE 0.21 版**：
>
> - `Create(ShowPartial)`
> - `introducer` 固定 `True`
> - 非向量物件拋 `TypeError`
>
> 兩版同名同參、用法一致，樣例不依賴這處差別。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobject` | `VMobject` | —（必填） | 要畫出來的物件。**能填** `Square`/`Circle`/`Text`/`MathTex`/`Arrow`…任意 `VMobject`；RTM 自有版不校驗型別，傳普通 `Mobject` 也能構造（但畫面仍是按筆畫推進） |
| `run_time` | `float` | `1.0` | 畫完所需秒數；**能填**任意正數 |
| `lag_ratio` | `float` | `1.0` | 子筆畫錯峰比例；**能填** `0`~`1`，`1.0` = 一個接一個畫，`0` = 所有筆畫同時長 |
| `introducer` | `bool` | `False` | 播放前把物件加入場景。RTM 自有 `Create` **未固定**該形參（走 `Animation` 預設 `False`、顯式傳 `True` 生效）。樣例顯式傳 `True` 兩邊等價 |
| 其餘 | — | — | 繼承 `Animation` 的 `rate_func`/`remover`/`name`/`suspend_mobject_updating`/`reverse_rate_function`/`use_override`（見[公共引數](../通用/01-生命週期與公共引數.md)） |

> **返回**：`Create` 例項。

#### 樣例：公共引數傳滿，字母按 lag_ratio 依次畫出

一個 Text 吃滿 `Animation` 全套公共引數：`lag_ratio=0.3` 讓字母錯峰依次畫出，其餘逐個點名。

```python
from real_time_manim import Scene, Text, VGroup, BLUE, YELLOW, GREY_B, UP, DOWN, \
    smooth, Create, FadeIn, Write
from real_time_manim.vulkan_bind import MLWindow, Wait

class CreateDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("01-Create", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        l1 = Text("Create(mobject, lag_ratio=0.3, introducer=True,",
                  font_size=30, color=GREY_B)
        l2 = Text("         run_time=1.3, rate_func=smooth, remover=False, ...)",
                  font_size=30, color=GREY_B)
        lab1 = VGroup(l1, l2).arrange(DOWN, buff=0.06).next_to(title, DOWN, buff=0.4)   #兩行 “Create” 簽名標籤
        obj1 = Text("Create", font_size=52, color=BLUE).next_to(lab1, DOWN, buff=0.7)   #被逐筆畫出的字
        win.play(FadeIn(lab1, shift=DOWN), run_time=0.4)   #標籤從下方淡入
        win.play(
            Create(obj1,                               #引數 “mobject”
                   lag_ratio=0.3,                      #引數 “lag_ratio”：字母依次畫
                   introducer=True,                    #引數 “introducer”
                   run_time=1.3,                       #引數 “run_time”
                   rate_func=smooth,                   #引數 “rate_func”
                   remover=False,                      #引數 “remover”：畫完保留
                   name="Create(Text)",                #引數 “name”
                   suspend_mobject_updating=True,      #引數 “suspend_mobject_updating”
                   reverse_rate_function=False,        #引數 “reverse_rate_function”
                   use_override=True),                 #引數 “use_override”
            run_time=1.3,
        )
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：把 `Animation` 公共引數整套傳給 `Create` 走一遍，重點看 `lag_ratio=0.3`。

- `lag_ratio=0.3`：Text 的每個字母錯峰 30% 依次畫出（預設 `1.0` 是一個接一個，`0` 則所有筆畫同時長）。
- `rate_func=smooth`：收尾帶緩動。
- `remover=False`：畫完字留在畫面上。
- `introducer=True`：物件播放前不用手動進場景。

<video src="../../../zh_CN/03-动画/创建与擦除/assets/RTM output/01-Create与画线族-create.mp4" controls width="560"></video>

### `Write` 

```python
Write(mobject, rate_func=linear, reverse=False, run_time=None, lag_ratio=None, **kwargs)
```

繼承 `Write(DrawBorderThenFill) ← DrawBorderThenFill(Animation)`。它模擬"手寫/手畫"：先描邊、再填充，逐筆出現，是最常用的出場動畫，`Text`、`Tex`、`MathTex`、任意 `VMobject` 都能用。

預設速率是 `linear`。`run_time` 與 `lag_ratio` 預設都是 `None`，按物件複雜度自動取值（`length < 15` 時 `run_time=1`，否則 `2`；`lag_ratio = min(4/length, 0.2)`），顯式傳入則以你傳的為準。`reverse=True` 則變成"倒著寫"，並自動 `remover=True`、`introducer=False`。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `vmobject` | `VMobject` | —（必填） | 要寫出來的物件 |
| `rate_func` | `Callable` | `linear` | **不建議改**：寫字用勻速才符合手寫直覺 |
| `reverse` | `bool` | `False` | `True` 倒序書寫，且預設 `remover=True`（寫完即移除） |
| `run_time` | `float \| None` | `None` | **能填**任意正數；不傳則按長度自動取 `1` 或 `2` |
| `lag_ratio` | `float \| None` | `None` | **能填** `0`~`1`；不傳則自動取 `min(4/max(1,length), 0.2)` |
| 其餘 | — | — | `Animation` 通用引數 + `DrawBorderThenFill` 的 `stroke_width=2`/`stroke_color=None` |

> **返回**：`Write` 例項。

#### 樣例：linear 勻速手寫，顯式覆蓋自動 run_time / lag_ratio

"Hello Manim" 用 `Write` 寫出，`run_time=1.5` / `lag_ratio=0.2` 壓過按長度自動取的預設值。

```python
from real_time_manim import Scene, Text, VGroup, GREEN, YELLOW, GREY_B, UP, DOWN, \
    linear, FadeIn, Write
from real_time_manim.vulkan_bind import MLWindow, Wait

class WriteDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("01-Write", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        l3 = Text("Write(vmobject, rate_func=linear, reverse=False,",
                  font_size=30, color=GREY_B)
        l4 = Text("        run_time=1.5, lag_ratio=0.2, stroke_width=2, ...)",
                  font_size=30, color=GREY_B)
        lab2 = VGroup(l3, l4).arrange(DOWN, buff=0.06).next_to(title, DOWN, buff=0.4)   #兩行 “Write” 簽名標籤
        obj2 = Text("Hello Manim", font_size=48, color=GREEN).next_to(lab2, DOWN, buff=0.7)   #被寫出的字
        win.play(FadeIn(lab2, shift=DOWN), run_time=0.4)   #標籤從下方淡入
        win.play(
            Write(obj2,                                #引數 “vmobject”
                  rate_func=linear,                    #引數 “rate_func”：勻速手寫
                  reverse=False,                       #引數 “reverse”：正序書寫
                  run_time=1.5,                        #引數 “run_time”：覆蓋自動值
                  lag_ratio=0.2,                       #引數 “lag_ratio”：覆蓋自動值
                  stroke_width=2,                      #引數 “stroke_width”
                  stroke_color=None),                  #引數 “stroke_color”
            run_time=1.5,
        )
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：`Write(obj2, rate_func=linear, run_time=1.5, lag_ratio=0.2, ...)` 先描邊再填充，逐筆寫出 "Hello Manim"。`linear` 勻速才像手寫；`run_time` / `lag_ratio` 顯式傳入，就壓過了按長度自動取值的預設邏輯（見提醒）。

<video src="../../../zh_CN/03-动画/创建与擦除/assets/RTM output/01-Create与画线族-write.mp4" controls width="560"></video>

> 提醒：`run_time` / `lag_ratio` 不傳時 `Write` 會按字數自動取值（`length<15` → `run_time=1`，否則 `2`；`lag_ratio=min(4/max(1,length), 0.2)`）——想精確控制就顯式傳，樣例裡就是顯式覆蓋。

### `DrawBorderThenFill` 

```python
DrawBorderThenFill(mobject, run_time=2.0, stroke_width=2, stroke_color=None,
                   rate_func=double_smooth, introducer=True, **kwargs)
```

繼承 `DrawBorderThenFill(Animation)`（RTM 自有實現）。它是**先畫輪廓、再顯示填充**的兩段式動畫，也是 `Write` 的直接父類，但自己沒有 `lag_ratio` 自動邏輯，也不逐筆細分，適合讓"帶填充的圖形"整體出現。RTM 自有版**不做型別校驗**。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobject` | `VMobject` | —（必填） | 被動畫的向量物件；RTM 自有版不校驗型別 |
| `run_time` | `float` | `2` | 總時長（兩階段共用）。**能填**任意正數 |
| `rate_func` | `Callable` | `double_smooth` | 兩段各用一次平滑，形成"頓一下再填充"的手感；**不建議改** |
| `stroke_width` | `float` | `2` | 第一階段輪廓線寬。**能填**任意正數 |
| `stroke_color` | `str \| None` | `None` | 輪廓顏色；`None` 時取物件自身描邊色（無描邊則取填充色） |
| `introducer` | `bool` | `True` | 播放前加入場景（RTM 自有版把它寫成顯式形參，預設 `True`，可傳 `False`） |
| 其餘 | — | — | `Animation` 通用引數 |

> **返回**：`DrawBorderThenFill` 例項。

#### 樣例：stroke_width=6 藍輪廓 + double_smooth 頓挫填充

橙色實心方塊走一遍兩段式：先用 `stroke_width=6` 的 `stroke_color=BLUE` 描出粗輪廓，頓一下再填橙色。

```python
from real_time_manim import Scene, Text, Square, VGroup, BLUE, ORANGE, YELLOW, GREY_B, \
    UP, DOWN, double_smooth, DrawBorderThenFill, FadeIn, Write
from real_time_manim.vulkan_bind import MLWindow, Wait

class BorderFillDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("01-DrawBorderThenFill", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        l5 = Text("DrawBorderThenFill(vmobject, run_time=1.8,",
                  font_size=30, color=GREY_B)
        l6 = Text("    rate_func=double_smooth, stroke_width=6,",
                  font_size=30, color=GREY_B)
        l7 = Text("    stroke_color=BLUE, introducer=True)",
                  font_size=30, color=GREY_B)
        lab3 = VGroup(l5, l6, l7).arrange(DOWN, buff=0.06).next_to(title, DOWN, buff=0.4)   #三行簽名標籤
        obj3 = (Square(side_length=1.8, color=ORANGE)
                .set_fill(ORANGE, 1.0).next_to(lab3, DOWN, buff=0.6))   #帶填充的橙色方塊
        win.play(FadeIn(lab3, shift=DOWN), run_time=0.4)   #標籤從下方淡入
        win.play(
            DrawBorderThenFill(                        #引數 “vmobject”
                obj3,
                run_time=1.8,                          #引數 “run_time”
                rate_func=double_smooth,               #引數 “rate_func”：兩段各一次平滑
                stroke_width=6,                        #引數 “stroke_width”：輪廓更粗
                stroke_color=BLUE,                     #引數 “stroke_color”：藍色輪廓
                introducer=True),                      #引數 “introducer”
            run_time=1.8,
        )
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：兩段式——`DrawBorderThenFill` 先用 `stroke_width=6` 的藍線把方塊輪廓描一圈（`stroke_color=BLUE`），`double_smooth` 在兩段之間頓一下，再把橙色填滿。和 `Write` 不同，它不逐筆細分，整塊輪廓一次性出。

<video src="../../../zh_CN/03-动画/创建与擦除/assets/RTM output/01-Create与画线族-border_fill.mp4" controls width="560"></video>

### `ShowPartial`（抽象基類，不建議直接使用）

```python
ShowPartial(mobject, **kwargs)
```

繼承 `ShowPartial(Animation)`（**這是 ManimCE 的類**：`ShowPartial` 不在 RTM 自有 39 個動畫的匯出清單裡，隨內建 ManimCE 從 `real_time_manim` 頂層匯入）。

它是**抽象基類**，在 CE 裡是"每幀只顯示一部分筆畫"的動畫（`Create`、`ShowPassingFlash`）的父類。構造時會檢查物件有沒有 `pointwise_become_partial` 方法，沒有就拋 `TypeError`。

直接例項化會在播放時報 `NotImplementedError("Please use Create or ShowPassingFlash")`，所以**使用者不應直接使用**；這裡列出它，只是為了說明 CE 側的繼承鏈。

RTM **自有**的 `Create` / `ShowPassingFlash` 都**不是**它的子類（各自直接繼承 `Animation`）。RTM 下直傳實測可播：`real_time_manim/compat.py` 給 `_get_bounds` 打了補丁，按 Create 式 bounds 渲染。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobject` | `VMobject \| OpenGLVMobject \| OpenGLSurface` | —（必填） | 被動畫的物件 |
| 其餘 | — | — | `Animation` 通用引數（本類無額外形參） |

> **返回**：`ShowPartial` 例項（**別直接播**，用 `Create` / `ShowPassingFlash`）。

#### 樣例：抽象基類直傳一播，圓沿筆畫畫出

`ShowPartial(obj4, run_time=1.3, introducer=True)` 直接構造播一發，看它和 `Create` 同族的"畫一部分"效果（RTM 下靠 compat 補丁可播）。

```python
from real_time_manim import Scene, Text, Circle, YELLOW, GREY_B, UP, DOWN, \
    FadeIn, ShowPartial, Write
from real_time_manim.vulkan_bind import MLWindow, Wait

class ShowPartialDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("01-ShowPartial", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        l8 = Text("ShowPartial(mobject, run_time=1.3, introducer=True)",
                  font_size=30, color=GREY_B).next_to(title, DOWN, buff=0.4)   #簽名標籤
        obj4 = Circle(radius=0.7, color=GREEN).next_to(l8, DOWN, buff=0.7)   #被逐幀畫出的圓
        win.play(FadeIn(l8, shift=DOWN), run_time=0.4)   #標籤從下方淡入
        win.play(
            ShowPartial(obj4,                          #引數 “mobject”
                        run_time=1.3,                  #引數 “run_time”
                        introducer=True),              #引數 “introducer”
            run_time=1.3,
        )
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：抽象基類 `ShowPartial(obj4, run_time=1.3)` 直接播——綠色圓沿筆畫從起點畫到終點，效果和 `Create` 同族；它的存在價值是當 `Create` / `ShowPassingFlash` 的父類，正常程式碼別直接用它。

<video src="../../../zh_CN/03-动画/创建与擦除/assets/RTM output/01-Create与画线族-showpartial.mp4" controls width="560"></video>

---

相關：[生命週期與公共引數](../通用/01-生命週期與公共引數.md) · [反向擦除](02-反向擦除.md) · [逐個顯示與集合](03-逐個顯示與集合.md)
