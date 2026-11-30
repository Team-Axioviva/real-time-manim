# VMobject 樣式（二）：透明度、光澤與路徑處理

承接[VMobject 樣式（一）](07-VMobject樣式.md)：透明度、光澤漸變、路徑平滑/擷取、端點樣式等其餘 `VMobject` 樣式方法。每個方法各一條樣例，樣例裡把該方法**全部可填引數**各改一次。

## 引數

### `VMobject.set_opacity`

```python
def set_opacity(self, opacity: float, family: bool = True) -> Self:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `opacity` | `float` | 必填 | 0~1。**能填**任意 0~1 的數；它同時改填充與描邊（樣例 0.25 / 0.6 / 1.0 三檔） |
| `family` | `bool` | `True` | 是否連子物件一起改。`True` 時容器與子物件一起降；`False` 只改容器自己，子物件保持各自的不透明度（樣例兩組並排對比） |

#### 樣例：三檔不透明度 + `family` 兩種取值

```python
import os
import subprocess
import sys
import numpy as np
from real_time_manim import (
    Scene, Square, Circle, Polygon, Line, Dot, Triangle, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN, PI,
    Create, FadeIn, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class OpacityDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("07b-set_opacity", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        # —— opacity 三檔：0.25 / 0.6 / 1.0（不呼叫就是 1.0）——
        for i, op in enumerate([0.25, 0.6, 1.0]):
            sq = Square(side_length=1.3, color=BLUE).set_fill(BLUE, 0.9)
            sq.move_to([-4.0 + i * 1.8, 1.3, 0])
            sq.set_opacity(op)   #引數 “opacity”：填充與描邊一起變
            cap = Text("opacity=%.2f" % op, font_size=18, color=GREY_B).next_to(sq, DOWN, buff=0.2)
            win.play(Create(sq), FadeIn(cap), run_time=0.45)   #逐個畫 + 字幕

        # —— family：同一個 VGroup，True 連子物件一起改，False 只改容器自己 ——
        g1 = VGroup(Square(side_length=0.9, color=GREEN).set_fill(GREEN, 0.9),
                    Circle(radius=0.5, color=GREEN).set_fill(GREEN, 0.9))
        g1.arrange(RIGHT, buff=0.3).move_to([-2.6, -1.4, 0])
        g1.set_opacity(0.3, family=True)   #引數 “family=True”：容器與子物件一起降
        cap1 = Text("family=True", font_size=18, color=GREY_B).next_to(g1, DOWN, buff=0.2)
        win.play(FadeIn(g1), FadeIn(cap1), run_time=0.5)   #兩個子物件都變淡

        g2 = VGroup(Square(side_length=0.9, color=ORANGE).set_fill(ORANGE, 0.9),
                    Circle(radius=0.5, color=ORANGE).set_fill(ORANGE, 0.9))
        g2.arrange(RIGHT, buff=0.3).move_to([2.6, -1.4, 0])
        g2.set_opacity(0.3, family=False)   #引數 “family=False”：只改容器
        cap2 = Text("family=False", font_size=18, color=GREY_B).next_to(g2, DOWN, buff=0.2)
        win.play(FadeIn(g2), FadeIn(cap2), run_time=0.5)   #子物件保持自己的 0.9
        win.play(Wait(0.5))   #停留對比兩組
        win.close()   #關閉 RTM 視窗


# ===== 樣例 2：set_sheen / set_sheen_direction —— 光澤漸變 ==================
```

這段程式碼在做什麼：第一行三個方塊分給 `opacity` 0.25 / 0.6 / 1.0，越右越實。

下面兩組 `VGroup`（方塊 + 圓）都用 0.3，唯一區別是 `family`：左邊 `True` 連子物件一起變淡；右邊 `False` 只改容器本身，兩個子物件保持各自的 0.9，所以看起來還是實心。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/07b-VMobject样式进阶-opacity.mp4" controls width="560"></video>

> 提醒：`set_opacity` 會**同時**改填充和描邊，這才是它和 `set_fill(BLUE, 0.3)` 的區別。葉子物件上 `family` 沒有可見差別，只有容器（`VGroup`/`Text`）上兩種取值才看得出。

### `VMobject.set_sheen`

```python
def set_sheen(self, factor: float, direction: Vector3DLike | None = None, family: bool = True) -> Self:
def set_sheen_direction(self, direction: Vector3DLike, family: bool = True) -> Self:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `factor` | `float` | 必填 | 光澤強度。0 關閉（回到純色），常用 0.2~1.5；樣例 0.0 / 0.6 / 1.5 |
| `direction` | `array-like \| None` | `None` | 漸變方向；不填沿用物件已有的 `sheen_direction`；樣例 `UP` / `RIGHT` 各一次 |
| `family` | `bool` | `True` | 是否應用到子物件 |
| `set_sheen_direction(direction, family=True)` | 方法 | — | 單獨改方向、強度沿用上一次的 `factor`（樣例先 `set_sheen(1.0, UP)` 再改成 `DOWN`） |

#### 樣例：三檔強度 + 兩個方向 + 單獨改方向

```python
import os
import subprocess
import sys
import numpy as np
from real_time_manim import (
    Scene, Square, Circle, Polygon, Line, Dot, Triangle, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN, PI,
    Create, FadeIn, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class SheenDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("07b-set_sheen", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        # —— factor 三檔 ——
        for i, f in enumerate([0.0, 0.6, 1.5]):
            sq = Square(side_length=1.2, color=BLUE).set_fill(BLUE, 1.0)
            sq.move_to([-4.0 + i * 1.7, 1.3, 0])
            sq.set_sheen(f, direction=UP)   #引數 “factor / direction=UP”
            cap = Text("factor=%.1f" % f, font_size=18, color=GREY_B).next_to(sq, DOWN, buff=0.2)
            win.play(Create(sq), FadeIn(cap), run_time=0.45)   #0 關閉 / 0.6 / 1.5

        # —— direction 換成 RIGHT，光澤改成從左到右 ——
        sq2 = Square(side_length=1.2, color=TEAL).set_fill(TEAL, 1.0).move_to([1.4, -1.2, 0])
        sq2.set_sheen(1.0, direction=RIGHT)   #引數 “direction=RIGHT”
        cap2 = Text("direction=RIGHT", font_size=18, color=GREY_B).next_to(sq2, DOWN, buff=0.2)
        win.play(Create(sq2), FadeIn(cap2), run_time=0.5)

        # —— set_sheen_direction：單獨改方向，強度沿用上一次的 factor ——
        sq3 = Square(side_length=1.2, color=PURPLE).set_fill(PURPLE, 1.0).move_to([4.4, -1.2, 0])
        sq3.set_sheen(1.0, direction=UP)   #先按 UP
        sq3.set_sheen_direction(DOWN)   #再單獨改方向（family 預設 True）
        cap3 = Text("set_sheen_direction(DOWN)", font_size=18, color=GREY_B).next_to(sq3, DOWN, buff=0.2)
        win.play(Create(sq3), FadeIn(cap3), run_time=0.5)
        win.play(Wait(0.5))   #停留看漸變方向
        win.close()   #關閉 RTM 視窗


# ===== 樣例 3：make_smooth —— 折線變平滑曲線 ==============================
```

這段程式碼在做什麼：上面三個藍方塊只差 `factor`——0 是純色、0.6 有淡淡的高光、1.5 幾乎變成白到藍的漸變。

下面兩個單獨演示方向：青方塊 `direction=RIGHT` 變成左右漸變；紫方塊先 `set_sheen(1.0, UP)`，再用 `set_sheen_direction(DOWN)` 把方向翻過來，強度不用再傳。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/07b-VMobject样式进阶-sheen.mp4" controls width="560"></video>

> 提醒：光澤是**填充**的漸變，描邊不參與。`direction` 給的是漸變指向（高光在**反方向**那一端），所以 `UP` 看起來是"頂上亮、往下暗"。多 stop 的自定義漸變色也能畫（引擎取首尾兩站走原生線性漸變）。

### `VMobject.make_smooth`

```python
def make_smooth(self) -> Self:
```

無引數，直接對物件呼叫。把當前路徑的角點改成平滑錨點（等價於 `change_anchor_mode("smooth")`），用來"折線變曲線"。

#### 樣例：同一條折線的原樣與平滑版並排

```python
import os
import subprocess
import sys
import numpy as np
from real_time_manim import (
    Scene, Square, Circle, Polygon, Line, Dot, Triangle, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN, PI,
    Create, FadeIn, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class MakeSmoothDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("07b-make_smooth", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        verts = [[-3.2, 1.0, 0], [-1.6, -0.6, 0], [-0.2, 1.2, 0], [1.4, -0.4, 0]]   #折線頂點
        raw = Polygon(*verts, color=GREY_B, stroke_width=5)   #原樣（折角）
        smoothed = Polygon(*verts, color=GREEN, stroke_width=5)   #待平滑的那份
        smoothed.make_smooth()   #把角點改成平滑錨點：折線變曲線
        raw.shift(DOWN * 1.4)   #上：原樣
        smoothed.shift(DOWN * 1.4)
        cap1 = Text("jagged (raw)", font_size=20, color=GREY_B).next_to(raw, UP, buff=0.25)
        cap2 = Text("make_smooth()", font_size=20, color=GREEN).next_to(smoothed, UP, buff=0.25)
        win.play(Create(raw), FadeIn(cap1), run_time=0.6)   #先看折線
        win.play(Create(smoothed), FadeIn(cap2), run_time=0.6)   #再看平滑後的同一條路徑
        win.play(Wait(0.5))   #停留對比
        win.close()   #關閉 RTM 視窗


# ===== 樣例 4：make_jagged —— 平滑曲線改回折線 ============================
```

這段程式碼在做什麼：同一組頂點畫兩份——灰色那份保持折角，綠色那份呼叫 `make_smooth()`。兩條路徑先後畫出來，綠色那條在原來每個拐角處都鼓成了弧，這就是"折線變曲線"；頂點個數與位置都沒變，變的只是錨點模式。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/07b-VMobject样式进阶-smooth.mp4" controls width="560"></video>

> 提醒：`make_smooth()` 是**就地**改這個物件（返回 `self`，可以鏈式），想保留原始折線就 `poly.copy().make_smooth()`。

### `VMobject.make_jagged`

```python
def make_jagged(self) -> Self:
```

無引數。`make_smooth()` 的反操作：把平滑錨點改回折角（等價於 `change_anchor_mode("jagged")`）。

#### 樣例：同一個圓的原樣與"折線版"

```python
import os
import subprocess
import sys
import numpy as np
from real_time_manim import (
    Scene, Square, Circle, Polygon, Line, Dot, Triangle, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN, PI,
    Create, FadeIn, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class MakeJaggedDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("07b-make_jagged", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        circle = Circle(radius=1.2, color=BLUE).set_fill(BLUE, 0.3)   #圓本身就是平滑的
        circle.move_to(LEFT * 2.2 + DOWN * 0.6)
        jagged = Circle(radius=1.2, color=ORANGE).set_fill(ORANGE, 0.3)
        jagged.make_jagged()   #把平滑錨點改回折角：圓變成多邊形
        jagged.move_to(RIGHT * 2.2 + DOWN * 0.6)
        cap1 = Text("Circle (smooth)", font_size=20, color=BLUE).next_to(circle, UP, buff=0.25)
        cap2 = Text("make_jagged()", font_size=20, color=ORANGE).next_to(jagged, UP, buff=0.25)
        win.play(Create(circle), FadeIn(cap1), run_time=0.6)   #先看圓
        win.play(Create(jagged), FadeIn(cap2), run_time=0.6)   #再看同半徑的"折線圓"
        win.play(Wait(0.5))   #停留對比
        win.close()   #關閉 RTM 視窗


# ===== 樣例 5：pointwise_become_partial —— 沿路徑擷取一段 ==================
```

這段程式碼在做什麼：兩個半徑相同的圓，右邊那個呼叫 `make_jagged()` 後輪廓變成多邊形（點數不變，每段之間不再平滑過渡），一眼看出它是在同一批點上切換錨點模式，而不是真的重建了一個多邊形。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/07b-VMobject样式进阶-jagged.mp4" controls width="560"></video>

> 提醒：`make_jagged` 之後物件仍然是 VMobject、仍然可填充，只是輪廓不再是曲線；要恢復曲線再呼叫 `make_smooth()`。

### `VMobject.pointwise_become_partial`

```python
def pointwise_become_partial(self, vmobject: VMobject, a: float, b: float) -> Self:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `vmobject` | `VMobject` | 必填 | 源物件（讀它的路徑） |
| `a` | `float` | 必填 | 起始比例 0~1（沿路徑） |
| `b` | `float` | 必填 | 結束比例 0~1；`[0, 1]` 就是整條路徑 |

#### 樣例：四段四分之一 + 整條路徑

```python
import os
import subprocess
import sys
import numpy as np
from real_time_manim import (
    Scene, Square, Circle, Polygon, Line, Dot, Triangle, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN, PI,
    Create, FadeIn, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class PartialDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("07b-pointwise_become_partial", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        # —— 同一條圓，四段 [a, b] 各截一次 ——
        spans = [(0.0, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 1.0)]   #引數 “a / b”
        for i, (a, b) in enumerate(spans):
            src = Circle(radius=0.9, color=TEAL, stroke_width=6)   #源物件
            part = Circle(radius=0.9)   #接收擷取結果的物件
            part.pointwise_become_partial(src, a, b)   #引數 “vmobject / a / b”
            part.set_stroke(TEAL, 6)
            part.move_to([-4.0 + i * 2.2, 1.2, 0])
            cap = Text("[%.2f, %.2f]" % (a, b), font_size=18, color=GREY_B).next_to(part, DOWN, buff=0.25)
            win.play(Create(part), FadeIn(cap), run_time=0.45)   #四段四分之一弧

        # —— [0, 1] 就是整條路徑（與源物件等長）——
        src = Circle(radius=0.9, color=GOLD, stroke_width=6)
        whole = Circle(radius=0.9)
        whole.pointwise_become_partial(src, 0, 1)   #a=0, b=1：整條
        whole.set_stroke(GOLD, 6).move_to([-1.0, -1.4, 0])
        cap = Text("[0, 1] = whole path", font_size=18, color=GREY_B).next_to(whole, DOWN, buff=0.25)
        win.play(Create(whole), FadeIn(cap), run_time=0.5)
        win.play(Wait(0.5))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 6：get_stroke_width —— 讀出當前線寬 ============================
```

這段程式碼在做什麼：同一半徑的圓當源，四個"接收物件"分別 `pointwise_become_partial(src, a, b)`，於是每個只拿到四分之一段弧，字幕標著各自的 `[a, b]`。最後一條 `[0, 1]` 拿到整條路徑，弧長與源物件一致——這就是 `ShowPassingFlash` 一類"只顯現一段"效果的底層方法。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/07b-VMobject样式进阶-partial.mp4" controls width="560"></video>

> 提醒：`a > b` 不報錯但拿到的是反向（空/逆向）路徑；`a == b` 會退化成一點。實際做掃光效果時一般讓 `b - a` 固定、整體平移這個視窗。

### `VMobject.get_stroke_width`

```python
def get_stroke_width(self, background: bool = False) -> float:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `background` | `bool` | `False` | `False` 讀當前描邊寬度；`True` 讀背景描邊寬度（沒設定過就是 0） |

返回 `float`。

#### 樣例：讀線寬 → 改線寬 → 再讀

```python
import os
import subprocess
import sys
import numpy as np
from real_time_manim import (
    Scene, Square, Circle, Polygon, Line, Dot, Triangle, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN, PI,
    Create, FadeIn, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class GetWidthDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("07b-get_stroke_width", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        ln = Line([-4.4, 1.0, 0], [-0.4, 1.0, 0], color=BLUE, stroke_width=4)   #初始線寬 4
        info = Text("get_stroke_width() = %.1f" % ln.get_stroke_width(), font_size=24, color=WHITE)
        info.next_to(ln, DOWN, buff=0.4)
        win.play(Create(ln), FadeIn(info), run_time=0.5)   #讀出來是 4.0

        ln.set_stroke(width=14)   #改線寬
        info.become(Text("after set_stroke(width=14) = %.1f" % ln.get_stroke_width(),
                         font_size=24, color=WHITE).next_to(ln, DOWN, buff=0.4))
        win.play(Create(ln), run_time=0.4)   #線變粗
        win.play(FadeIn(info), run_time=0.3)   #讀出來變 14.0

        # —— background=True：讀的是"背景描邊寬度"（預設 0，未設定過就是 0）——
        info2 = Text("get_stroke_width(background=True) = %.1f" % ln.get_stroke_width(background=True),
                     font_size=24, color=ORANGE).next_to(info, DOWN, buff=0.25)
        win.play(FadeIn(info2), run_time=0.4)   #引數 “background=True”
        win.play(Wait(0.5))   #停留看讀數
        win.close()   #關閉 RTM 視窗


# ===== 樣例 7：set_cap_style —— 三種線端點樣式 ============================
```

這段程式碼在做什麼：先用 `stroke_width=4` 畫一條線，把 `get_stroke_width()` 的讀數打在字幕上（4.0）；接著 `set_stroke(width=14)` 把線加粗，同一個讀數變成 14.0；最後一行顯示 `background=True` 的讀數——它是"背景描邊"通道，這個物件從沒設定過，所以是 0.0。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/07b-VMobject样式进阶-strokewidth.mp4" controls width="560"></video>

> 提醒：讀數就是構造/`set_stroke` 時給的值（不隨 `scale()` 變），拿它做線寬補償時要自己乘縮放係數。

### `VMobject.set_cap_style`

```python
def set_cap_style(self, cap_style: CapStyleType) -> Self:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `cap_style` | `CapStyleType` | 必填 | 線端點樣式。可填 `CapStyleType.ROUND`（圓頭）/ `BUTT`（平頭，正好在端點停住）/ `SQUARE`（方頭，會往兩端各伸出半個線寬）/ `AUTO`（跟隨描邊預設） |

#### 樣例：三種端點樣式，粗線才看得清

```python
import os
import subprocess
import sys
import numpy as np
from real_time_manim import (
    Scene, Square, Circle, Polygon, Line, Dot, Triangle, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN, PI,
    Create, FadeIn, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class CapStyleDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("07b-set_cap_style", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        from manim import CapStyleType   #三種端點樣式的列舉
        styles = [("ROUND", CapStyleType.ROUND), ("BUTT", CapStyleType.BUTT),
                  ("SQUARE", CapStyleType.SQUARE)]   #引數 “cap_style”
        for i, (name, style) in enumerate(styles):
            ln = Line([-4.4, 1.4 - i * 1.5, 0], [-1.2, 1.4 - i * 1.5, 0],
                      color=TEAL, stroke_width=40)   #粗線才看得清端點
            ln.set_cap_style(style)   #引數 “cap_style=CapStyleType.%s” % name
            cap = Text("CapStyleType.%s" % name, font_size=20, color=GREY_B).next_to(ln, RIGHT, buff=0.4)
            win.play(Create(ln), FadeIn(cap), run_time=0.5)   #三種端點依次出現
        win.play(Wait(0.5))   #停留對比
        win.close()   #關閉 RTM 視窗


# ===== 樣例 8：change_anchor_mode —— smooth / jagged 兩檔 =================
```

這段程式碼在做什麼：三條一樣長、一樣粗（`stroke_width=40`）的線，從上到下依次設成 `ROUND` / `BUTT` / `SQUARE`：圓頭兩端鼓成半圓，平頭正好停在端點，方頭往兩側各伸出半個線寬（所以看起來最長）。線細的時候這三種幾乎看不出差別，必須用粗線演示。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/07b-VMobject样式进阶-capstyle.mp4" controls width="560"></video>

> 提醒：它是**描邊**屬性，隻影響開放路徑的兩端；閉合路徑（圓、矩形）沒有端點，設了也看不出區別。

### `VMobject.change_anchor_mode`

```python
def change_anchor_mode(self, mode: Literal["jagged", "smooth"]) -> Self:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mode` | `str` | 必填 | 只接受 `"smooth"`（平滑）與 `"jagged"`（折角）兩檔，正是 `make_smooth`/`make_jagged` 的底層開關 |

#### 樣例：同一組頂點的平滑檔與折角檔

```python
import os
import subprocess
import sys
import numpy as np
from real_time_manim import (
    Scene, Square, Circle, Polygon, Line, Dot, Triangle, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN, PI,
    Create, FadeIn, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class AnchorModeDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("07b-change_anchor_mode", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        verts = [[-3.0, 0.8, 0], [-1.4, -0.8, 0], [0.2, 1.0, 0], [1.8, -0.6, 0]]
        smooth = Polygon(*verts, color=GREEN, stroke_width=5)
        smooth.change_anchor_mode("smooth")   #引數 “mode="smooth"”
        smooth.shift(UP * 0.9 + LEFT * 1.4)
        jagged = Polygon(*verts, color=ORANGE, stroke_width=5)
        jagged.change_anchor_mode("jagged")   #引數 “mode="jagged"”
        jagged.shift(DOWN * 1.2 + LEFT * 1.4)
        cap1 = Text('mode="smooth"', font_size=20, color=GREEN).next_to(smooth, RIGHT, buff=0.4)
        cap2 = Text('mode="jagged"', font_size=20, color=ORANGE).next_to(jagged, RIGHT, buff=0.4)
        win.play(Create(smooth), FadeIn(cap1), run_time=0.6)   #平滑檔
        win.play(Create(jagged), FadeIn(cap2), run_time=0.6)   #折角檔
        win.play(Wait(0.5))   #停留對比
        win.close()   #關閉 RTM 視窗


# ===== 樣例 9：apply_function —— 自定義形變與參考點 ========================
```

這段程式碼在做什麼：同一組頂點畫兩份，一份 `change_anchor_mode("smooth")`、一份 `"jagged"`，兩檔上下並排——綠色那條在拐角處是弧，橙色那條是硬折角；`make_smooth()` / `make_jagged()` 就是這兩個取值的封裝。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/07b-VMobject样式进阶-anchor.mp4" controls width="560"></video>

> 提醒：`mode` 只認 `"smooth"`/`"jagged"` 兩個字串（早期文件裡寫的 `"corners"` 是不對的，會拋 `ValueError`）。

### `VMobject.apply_function`（`about_point` / `about_edge` 上游無效）

```python
def apply_function(self, function: MappingFunction, *, about_point: Point3DLike | None = None, about_edge: Vector3DLike | None = None) -> Self:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `function` | `callable` | 必填 | 接收一個點、返回新點的函式；**能填**任意逐點對映（樣例給了波浪、縮放、縮放+平移、只壓 y 四種） |
| `about_point` | `array-like \| None` | `None` | **別指望**：ManimCE 0.21 的 `apply_function` 不讀這個引數——傳與不傳結果完全一樣（實測四種寫法最終中心都是同一個），RTM 會按參考點變換，**兩引擎畫面會不同**，所以樣例不演示它 |
| `about_edge` | `array-like \| None` | `None` | 同上（上游同樣忽略） |

#### 樣例：四種逐點對映

```python
import os
import subprocess
import sys
import numpy as np
from real_time_manim import (
    Scene, Square, Circle, Polygon, Line, Dot, Triangle, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN, PI,
    Create, FadeIn, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class ApplyFunctionDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("07b-apply_function", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        # —— 逐點扭曲：正弦波改 x ——
        wave = lambda p: p + 0.35 * np.sin(p[1] * PI) * RIGHT   #引數 “function”：逐點改 x
        a = Square(side_length=1.6, color=BLUE).set_fill(BLUE, 0.6).move_to([-3.6, 1.2, 0])
        a.apply_function(wave)   #引數 “function”
        cap1 = Text("apply_function(wave)", font_size=18, color=GREY_B).next_to(a, DOWN, buff=0.25)
        win.play(Create(a), FadeIn(cap1), run_time=0.5)   #方塊被扭成波浪邊

        # —— 整體放大：p * 1.5 ——
        b = Square(side_length=1.2, color=GREEN).set_fill(GREEN, 0.6).move_to([1.2, 1.2, 0])
        b.apply_function(lambda p: p * 1.5)   #引數 “function”：整體縮放
        cap2 = Text("function = p * 1.5", font_size=18, color=GREY_B).next_to(b, DOWN, buff=0.25)
        win.play(Create(b), FadeIn(cap2), run_time=0.5)   #方塊整體變大

        # —— 縮放 + 平移：p * 0.8 + UP * 0.4 ——
        c = Square(side_length=1.2, color=RED).set_fill(RED, 0.6).move_to([1.2, -1.4, 0])
        c.apply_function(lambda p: p * 0.8 + UP * 0.4)   #引數 “function”：縮放後再整體上移
        cap3 = Text("function = p * 0.8 + UP * 0.4", font_size=18, color=GREY_B).next_to(c, DOWN, buff=0.25)
        win.play(Create(c), FadeIn(cap3), run_time=0.5)   #縮小並上移

        # —— 只改一個座標：把 y 壓扁 ——
        d = Square(side_length=1.2, color=PURPLE).set_fill(PURPLE, 0.6).move_to([4.2, -1.4, 0])
        d.apply_function(lambda p: p * [1.0, 0.5, 1.0])   #引數 “function”：只壓 y
        cap4 = Text("function = p * [1, 0.5, 1]", font_size=18, color=GREY_B).next_to(d, DOWN, buff=0.25)
        win.play(Create(d), FadeIn(cap4), run_time=0.5)   #方塊被壓扁
        win.play(Wait(0.5))   #停留對比
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：四個方塊各給一個 `function`。

- 正弦波把豎邊扭成波浪；
- `p * 1.5` 整體放大；
- `p * 0.8 + UP * 0.4` 縮小並上移；
- `p * [1, 0.5, 1]` 只把 y 壓到一半。

四種都是"逐點寫真座標"的寫法，所以方塊會真的變形（不是整體位移），`function` 返回的必須是 `[x, y, z]` 三個數。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/07b-VMobject样式进阶-applyfunc.mp4" controls width="560"></video>

> 提醒：`function` 拿到的是**絕對座標**（不是相對物件中心），所以 `p * 1.5` 會把物件推離原點——想讓它在原地縮放，得自己寫成 `center + (p - center) * 1.5`（把 `center` 先算出來存成變數）。

---

相關：[VMobject 樣式（一）](07-VMobject樣式.md) · [基本形狀](01-基本形狀.md) · [線與箭頭](02-線與箭頭.md)
