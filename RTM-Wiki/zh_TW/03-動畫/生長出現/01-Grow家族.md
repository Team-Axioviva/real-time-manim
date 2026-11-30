# 生長出現：Grow 家族（從點 / 中心 / 邊）

整族在 RTM 自有實現裡繼承自 `GrowFromPoint(GrowArrow) ← GrowArrow(Animation)`，語義統一：**從 0 尺寸在指定點長大**，可選把初始顏色設為 `point_color`。三個成員只差"從哪兒長"：指定點、自身中心、包圍盒的某條邊。

## 引數

### `GrowFromPoint`

```python
GrowFromPoint(mobject, point, point_color=None, **kwargs)
```

物件從**指定點**縮放到原尺寸出現（起點把物件 `scale(0)` 並 `move_to(point)`），是該族的通用形式；`point` 可以是座標、也可以是 mobject。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobject` | `Mobject` | —（必填） | 出場物件 |
| `point` | `Point3DLike` | —（必填） | 生長起點。**能填**座標陣列（如 `ORIGIN`）或 mobject（取其中心） |
| `point_color` | `ParsableManimColor \| None` | `None` | 起始顏色；`None` 沿用物件自身顏色（與不傳無差別）。**能填**任意顏色 |
| `**kwargs` | `Any` | — | `Animation` 通用引數（`run_time=1.0`、`rate_func`…）。RTM 自有 Grow 族**不是 `Transform` 子類**：`path_arc` / `path_func` 傳進去會被 `**kwargs` 吞掉、**完全無效**——要自定義出場路徑改用 `Transform` 或 `MoveAlongPath`（見[核心 Transform](../變換/01-Transform核心.md)） |

> **返回**：`GrowFromPoint` 例項。

### `GrowFromCenter`

```python
GrowFromCenter(mobject, point_color=None, **kwargs)
```

從物件**自己的中心**長大，是最常用的出場動畫之一（比 `FadeIn` 更有體積感）。`point` 由中心自動給出。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobject` | `Mobject` | —（必填） | 出場物件 |
| `point_color` | `ParsableManimColor \| None` | `None` | 起始顏色，`None` 沿用物件自身顏色 |
| `**kwargs` | `Any` | — | 同 `GrowFromPoint`（`point` 由中心自動給出） |

> **返回**：`GrowFromCenter` 例項。

### `GrowFromEdge`

```python
GrowFromEdge(mobject, edge, point_color=None, **kwargs)
```

從物件包圍盒的**某條邊**（`edge` 方向上的臨界點）長出來，適合條形圖、標籤從邊緣展開。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobject` | `Mobject` | —（必填） | 出場物件 |
| `edge` | `Vector3DLike` | —（必填） | 生長的邊方向。**能填** `DOWN`/`RIGHT`/`UR` 等方向向量 |
| `point_color` | `ParsableManimColor \| None` | `None` | 起始顏色，`None` 沿用物件自身顏色 |
| `**kwargs` | `Any` | — | 同 `GrowFromPoint` |

> **返回**：`GrowFromEdge` 例項。

#### 樣例：Point / Center / Edge 三種生長起點

`GrowFromPoint`（`point=ORIGIN` 座標與 `point=另一 mobject` 兩種起點 / `point_color=RED` 與 `BLUE`）、`GrowFromCenter`（`point_color=GREEN`）與 `GrowFromEdge`（`edge=RIGHT` / `point_color=ORANGE`）。

```python
import os
from real_time_manim import (
    BLUE,
    GREEN,
    GREY_B,
    ORANGE,
    RED,
    YELLOW,
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Circle,
    Dot,
    Rectangle,
    Scene,
    Square,
    Text,
    Triangle,
    VGroup,
)
from real_time_manim.vulkan_bind import (
    MLWindow,
    FadeIn,
    FadeOut,
    GrowFromCenter,
    GrowFromEdge,
    GrowFromPoint,
    Wait,
    Write,
)
from real_time_manim.record import fast_record_scene  # noqa: F401

class Page_01_Grow家族(Scene):
    def construct(self):
        win = MLWindow(1280, 720, hidden=True)   # 引數 w=1280 / h=720 / hidden=True
        win.scene = self

        title = Text("Grow 家族：Point / Center / Edge", font_size=44, color=YELLOW).to_edge(UP)
        win.play(Write(title, run_time=0.8), run_time=0.8)

        # —— 一、GrowFromPoint：從指定點長出來（point 可以是座標，也可以是 mobject）——
        l1 = Text("GrowFromPoint(mobject, point, point_color, run_time=1.3)",
                  font_size=30, color=GREY_B).next_to(title, DOWN, buff=0.4)
        sq = Square(side_length=1.4, color=BLUE).next_to(l1, DOWN, buff=0.7).shift(LEFT * 2.6)
        anchor = Dot(radius=0.1, color=GREY_B).next_to(l1, DOWN, buff=0.7).shift(RIGHT * 1.4)
        tri = Triangle(color=RED).scale(0.8).next_to(l1, DOWN, buff=0.7).shift(RIGHT * 3.4)
        win.play(FadeIn(VGroup(l1, anchor), shift=DOWN), run_time=0.4)
        win.play(
            GrowFromPoint(                          # 引數 mobject=sq
                sq,
                ORIGIN,                              # 引數 point=ORIGIN（座標當起點）
                point_color=RED,                     # 引數 point_color=RED（起點是紅色）
                run_time=1.3,                        # 引數 **kwargs(run_time)
            ),
            run_time=1.3,
        )
        win.play(
            GrowFromPoint(                          # 引數 mobject=tri
                tri,
                anchor,                              # 引數 point=另一個 mobject（取其中心）
                point_color=BLUE,                    # 引數 point_color=BLUE
                run_time=1.3,                        # 引數 **kwargs(run_time)
            ),
            run_time=1.3,
        )
        win.play(FadeOut(VGroup(l1, sq, anchor, tri)), run_time=0.5)

        # —— 二、GrowFromCenter：從自身中心長大 ——
        l2 = Text("GrowFromCenter(mobject, point_color=GREEN, run_time=1.3)",
                  font_size=30, color=GREY_B).next_to(title, DOWN, buff=0.4)
        ci = Circle(radius=0.85, color=GREEN).next_to(l2, DOWN, buff=0.7)
        win.play(FadeIn(l2, shift=DOWN), run_time=0.4)
        win.play(
            GrowFromCenter(                         # 引數 mobject
                ci,                                 # （point 由自身中心自動給出）
                point_color=GREEN,                  # 引數 point_color=GREEN
                run_time=1.3,                       # 引數 **kwargs(run_time)
            ),
            run_time=1.3,
        )
        win.play(FadeOut(VGroup(l2, ci)), run_time=0.5)

        # —— 三、GrowFromEdge：從包圍盒的某條邊長出來 ——
        l3 = Text("GrowFromEdge(mobject, edge=RIGHT, point_color=ORANGE)",
                  font_size=30, color=GREY_B).next_to(title, DOWN, buff=0.4)
        rect = (Rectangle(width=3.4, height=1.1, color=ORANGE)
                .next_to(l3, DOWN, buff=0.8))
        win.play(FadeIn(l3, shift=DOWN), run_time=0.4)
        win.play(
            GrowFromEdge(                           # 引數 mobject
                rect,
                RIGHT,                              # 引數 edge=RIGHT（從右邊長出來）
                point_color=ORANGE,                 # 引數 point_color=ORANGE
                run_time=1.3,                       # 引數 **kwargs(run_time)
            ),
            run_time=1.3,
        )

        win.play(Wait(0.5))
        win.play(FadeOut(VGroup(l3, rect)), run_time=0.6)
        win.close()


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    fast_record_scene(
        Page_01_Grow家族,
        out_path=os.path.join(os.path.dirname(here), "RTM output", "01-Grow家族.mp4"),
        fps=60, hidden=True, overwrite=True, cleanup=True, verbose=True)
```

這段程式碼在做什麼：三段依次演示。

- ① `GrowFromPoint(sq, ORIGIN, point_color=RED, run_time=1.3)` 讓藍方塊從畫面中心（座標當起點）帶紅色漸變長出來；接著 `GrowFromPoint(tri, anchor, point_color=BLUE, run_time=1.3)` 讓紅三角從灰點 `anchor`（mobject 當起點、取其中心）長出來。
- ② `GrowFromCenter(ci, point_color=GREEN, run_time=1.3)` 讓綠圓從自身中心長大。
- ③ `GrowFromEdge(rect, RIGHT, point_color=ORANGE, run_time=1.3)` 讓橙色長條從包圍盒右邊長出來。

每段之間把標籤和物件一起淡出，畫面保持乾淨。

<video src="../../../zh_CN/03-动画/生长出现/assets/RTM output/01-Grow家族.mp4" controls width="560"></video>

> 提醒：
>
> - `point_color=None`（預設）與不傳完全一樣，都是沿用物件自身顏色；想看"起點變色"效果就顯式給一個顏色。
> - `point` 傳 mobject 時取的是它的**中心**，別傳還沒定位好的物件。

---

相關：[箭頭與旋入式生長](01b-箭頭與旋入.md)、[強調與閃爍](../強調與提示/01-強調與閃爍.md)、[核心 Transform](../變換/01-Transform核心.md)
