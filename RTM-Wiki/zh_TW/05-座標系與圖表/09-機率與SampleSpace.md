# 機率與取樣空間 SampleSpace

RTM 走通用矢量回退出圖（2026-10-11 實渲染驗證，回退能正確畫出）。手冊第九節實際只有 `SampleSpace` 一個條目（未收錄 `Tree`、`Bayes` 等其它機率 mobject）。

## SampleSpace

`SampleSpace(height=3, width=3, fill_color=DARK_GREY, fill_opacity=1, stroke_width=0.5, stroke_color=LIGHT_GREY, default_label_scale_val=1)`

二維矩形"樣本空間"圖塊（機率論影片裡的方框），可按機率列表水平 / 垂直切分成若干子塊，並配花括號與文字標註。它是 `Rectangle` 子類，`sample_space[i]` 可索引取第 i 塊。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `height` / `width` | `float` | `3` / `3` | 尺寸 |
| `fill_color` | `ParsableManimColor` | `DARK_GREY` | 填充色 |
| `fill_opacity` | `float` | `1` | 不透明度 |
| `stroke_width` | `float` | `0.5` | 描邊寬度 |
| `stroke_color` | `ParsableManimColor` | `LIGHT_GREY` | 描邊顏色 |
| `default_label_scale_val` | `float` | `1` | 標籤縮放係數 |

## 方法一覽

| 方法 | 簽名 | 頻率 | 作用 |
| --- | --- | --- | --- |
| `add_title` | `(title="Sample space", buff=0.25) -> None` | 🟡 | 在上方加 `Tex` 標題（過寬會自動縮到與方框同寬） |
| `divide_horizontally` | `(*args, **kwargs) -> None` | 🟡 | 水平切分，結果存 `horizontal_parts` 並 `add` 進自身 |
| `divide_vertically` | `(*args, **kwargs) -> None` | 🟡 | 垂直切分，結果存 `vertical_parts` |
| `get_horizontal_division` | `(p_list, colors=[GREEN_E, BLUE_E], vect=DOWN) -> VGroup` | ⚪ | 只生成水平切塊不加入 |
| `get_vertical_division` | `(p_list, colors=[MAROON_B, YELLOW], vect=RIGHT) -> VGroup` | ⚪ | 只生成垂直切塊不加入 |
| `get_division_along_dimension` | `(p_list, dim, colors, vect) -> VGroup` | ⚪ | 通用切分（`dim`: 0=垂直, 1=水平） |
| `complete_p_list` | `(p_list) -> list[float]` | ⚪ | 機率和不足 1 時自動補餘量 |
| `add_label` | `(label) -> None` | ⚪ | 記錄一個標籤字串到 `self.label`（不生成 mobject） |
| `get_side_braces_and_labels` | `(labels, direction=LEFT, **kwargs) -> VGroup` | 不支援 | 給 `horizontal_parts` 加花括號與標籤。**上游 manim 0.21 有 bug，呼叫即崩**（見下） |
| `get_top_braces_and_labels` | `(labels, **kwargs) -> VGroup` | 不支援 | 同上（`vertical_parts` 頂部加括號） |
| `get_bottom_braces_and_labels` | `(labels, **kwargs) -> VGroup` | 不支援 | 同上（底部） |
| `get_subdivision_braces_and_labels` | `(parts, labels, direction, buff=0.1, min_num_quads=1) -> VGroup` | 不支援 | 三者通用版；崩因就在它身上（見下） |

> **上面四個「花括號 + 標籤」helper 在 manim 0.21 裡全都用不了**（兩引擎一致）：
> `get_subdivision_braces_and_labels` 把 `min_num_quads` 透傳給 `Brace(...)`
> （`manim/mobject/graphing/probability.py:159`），而 0.21 的 `Brace` 已沒有這個形參，
> 於是拋 `TypeError: Mobject.__init__() got an unexpected keyword argument 'min_num_quads'`。
> 想要花括號標籤請**自己 `Brace(part, direction)` + `brace.get_text(...)`**，本頁樣例就是這麼做的。
| `add_braces_and_labels` | `() -> None` | ⚪ | 把已生成的括號與標籤併入自身 |

## 引數（切分類）

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `p_list` | `float \| Iterable[float]` | 必填 | 各塊佔比（和 < 1 時自動補 `1-sum`） |
| `colors` | `Sequence[ParsableManimColor]` | 見方法表 | 配色（會做 `color_gradient` 漸變） |
| `vect` | `Vector3D` | 見方法表 | 切分/標籤的朝向 |
| `labels` | `list[str \| VMobject]` | 必填 | 每塊的標籤 |
| `buff` | `float` | `0.1` | 括號間距 |
| `min_num_quads` | `int` | `1` | 花括號細分段數 |

## 樣例 1：`divide_vertically` + 花括號標籤

`divide_vertically(p_list, colors, vect)` 按機率列表把方框豎著切成幾塊，結果存進 `poly.vertical_parts` 並 `add` 進自身；`poly[i]` 也能直接索引第 i 塊。樣例切出 0.37 / 0.13 / 0.50 三塊，再給首尾兩塊掛上 `Brace` + 數值標籤。

```python
import numpy as np
from real_time_manim import (
    BLACK, BLUE_E, Brace, Create, DOWN, FadeIn, GRAY, GREEN_E, GREY_B, LEFT,
    RIGHT, SampleSpace, Scene, Text, UP, WHITE, YELLOW, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class VerticalDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("09-SampleSpace", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        poly = SampleSpace(width=2, height=2, stroke_width=5, fill_opacity=0.1)   #樣本空間方框
        poly.divide_vertically(   #“divide_vertically”：按機率列表垂直切塊
            p_list=np.array([0.37, 0.13, 0.5]),   #引數 “p_list”：各塊佔比（和不足 1 自動補餘量）
            colors=[BLACK, WHITE, GRAY],   #引數 “colors”：配色（自動做漸變）
            vect=RIGHT)   #引數 “vect”：切分方向
        poly.add_title("Sample space")   #“add_title”：方框上方的標題
        win.play(Create(poly), run_time=0.8)   #畫出方框與切塊
        win.play(Wait(0.5))   #進行 0.5s 的等待

        b0 = Brace(poly.vertical_parts[0], LEFT)   #給第 0 塊在左側掛花括號
        t0 = b0.get_text("0.37")   #“get_text”：花括號旁的標籤
        b2 = Brace(poly.vertical_parts[2], RIGHT)   #最右一塊在右側掛
        t2 = b2.get_text("0.50")
        win.play(FadeIn(b0), FadeIn(t0), run_time=0.4)   #左右兩個標籤依次淡入
        win.play(FadeIn(b2), FadeIn(t2), run_time=0.4)
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：

- `divide_vertically` 按 `p_list` 的比例把寬度分掉；`colors` 只有 3 個 → 每塊一色（多於 3 塊時用 `color_gradient` 插值）。
- `add_title` 用 `Tex` 在方框上方寫標題（過寬會自動縮到與方框同寬）。
- 花括號是標準 `Brace`：貼在 `vertical_parts[i]` 的左側 / 右側，`get_text` 給出旁邊那行標籤。

<video src="../../zh_CN/05-坐标系与图表/assets/RTM output/09-概率与SampleSpace-basic.mp4" controls width="560"></video>

> 提醒：
>
> - `add_title` 內部是 `Tex(title)`，**標題裡別寫 `_`**（數學模式下標，會 `Missing $ inserted`）；要下劃線得轉義，或改用 `Text`。
> - `p_list` 的和只要 ≤1，不足部分由 `complete_p_list` 自動補成最後一塊。

## 樣例 2：`divide_horizontally` + 佔比不足自動補餘量

`divide_horizontally` 是同一套邏輯的橫向版本，結果存 `grid.horizontal_parts`。樣例只給 `[0.4, 0.25]`，剩下的 0.35 自動補成第三塊。

```python
import numpy as np
from real_time_manim import (
    BLACK, BLUE_E, Brace, Create, DOWN, FadeIn, GRAY, GREEN_E, GREY_B, LEFT,
    RIGHT, SampleSpace, Scene, Text, UP, WHITE, YELLOW, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class HorizontalDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("09-divide_horizontally", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        grid = SampleSpace(height=2.5, width=3, fill_opacity=0.6)   #更扁的樣本空間
        grid.divide_horizontally(   #“divide_horizontally”：按機率列表水平切塊
            p_list=[0.4, 0.25],   #只給兩塊 = 0.65，剩餘 0.35 由 complete_p_list 自動補成第三塊
            colors=[GREEN_E, BLUE_E],
            vect=DOWN)   #引數 “vect”：切分方向
        grid.add_title("horizontal division")   #標題寫明切分方式（Tex 裡別寫 `_`）
        win.play(Create(grid), run_time=0.8)   #畫出三塊
        win.play(Wait(0.5))   #進行 0.5s 的等待

        labels = ["0.40", "0.25", "0.35"]
        braces = [Brace(grid.horizontal_parts[i], LEFT) for i in range(3)]   #每行左側一個花括號
        texts = [braces[i].get_text(labels[i]) for i in range(3)]
        win.play(*[FadeIn(b) for b in braces], run_time=0.4)   #三個花括號一起淡入
        win.play(*[FadeIn(t) for t in texts], run_time=0.4)   #三個標籤一起淡入
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：橫向切分後，`horizontal_parts` 從上到下排列；`colors=[GREEN_E, BLUE_E]` 只給兩色 → 三塊做漸變上色。`complete_p_list` 把不足 1 的部分補到末尾，所以第三塊的標籤是自動算出的 `0.35`。

<video src="../../zh_CN/05-坐标系与图表/assets/RTM output/09-概率与SampleSpace-horizontal.mp4" controls width="560"></video>

> 提醒：
>
> - `horizontal_parts[i]` 是**子塊 mobject**，可以直接 `Brace` / 上色 / 做動畫。
> - `parts.braces`、`parts.labels` 只有走那四個（在 0.21 裡壞掉的）helper 才會被寫上。

相關：[圖表 BarChart](08-圖表BarChart.md) · [容器與組合](../04-圖形與文本/06-容器與組合.md) · [布林運算](../04-圖形與文本/05-布林運算.md)
