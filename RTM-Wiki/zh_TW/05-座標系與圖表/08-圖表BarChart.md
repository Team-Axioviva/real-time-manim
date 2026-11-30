# 圖表 BarChart

RTM 走通用矢量回退出圖（2026-10-11 實渲染驗證，回退能正確畫出）。柱狀圖繼承 `Axes`，所以 `c2p`、`plot`、`get_area`、`x_axis_config` / `y_axis_config` 全部可用。

## BarChart

`BarChart(values, bar_names=None, y_range=None, x_length=None, y_length=None, bar_colors=["#003f5c", "#58508d", "#bc5090", "#ff6361", "#ffa600"], bar_width=0.6, bar_fill_opacity=0.7, bar_stroke_width=3, **kwargs)`

構造時自動鋪柱子、給 y 軸加數字、給 x 軸加 `bar_names` 標籤。內部固定 `x_range=[0, len(values), 1]`、`tips=False`；x 軸預設 `font_size=24`、`label_constructor=Tex`。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `values` | `MutableSequence[float]` | 必填 | 每根柱子的值，**可為負** |
| `bar_names` | `Sequence[str] \| None` | `None` | x 軸標籤；比 `values` 短沒問題，比 `values` **長會索引越界**；負值柱標籤自動放到軸上方 |
| `y_range` | `Sequence[float] \| None` | 自動 `[min(0,min(v)), max(0,max(v)), round(max(v)/y_length, 2)]` | y 軸範圍與步長；給兩元組會自動補步長 |
| `x_length` | `float \| None` | `min(len(values), frame_width-2)` | x 軸長度 |
| `y_length` | `float \| None` | `frame_height - 4`（=4） | y 軸長度 |
| `bar_colors` | `Iterable[str]` | 5 色調色盤（見簽名） | 柱色；長度與 `values` 不同時自動插值漸變；**必須傳列表**（傳 `str` 會在 v0.17 後移除並告警） |
| `bar_width` | `float` | `0.6` | 柱寬（0~1，佔格子的比例） |
| `bar_fill_opacity` | `float` | `0.7` | 填充不透明度 |
| `bar_stroke_width` | `float` | `3` | 柱子描邊寬度 |
| `**kwargs` | — | — | 透傳 `Axes`：`x_axis_config`、`y_axis_config`、`y_range` 等 |

關鍵屬性：`bars`（`VGroup[Rectangle]`）、`values`、`bar_names`、`bar_colors`、`x_labels`、`bar_labels`。

## BarChart.get_bar_labels

`BarChart.get_bar_labels(color=None, font_size=24, buff=0.25, label_constructor=Tex) -> VGroup`

給每根柱子頂端加數值標籤（正柱在上、負柱在下）。**只返回不自動加入**，必須自己 `self.add(...)`；也不會寫回 `chart.bar_labels`（該屬性構造時為 `None`），請把返回值存到變數。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `color` | `ParsableManimColor \| None` | `None`（跟隨柱子填充色） | 標籤顏色 |
| `font_size` | `float` | `24` | 字號 |
| `buff` | `float` | `0.25` | 與柱子的距離 |
| `label_constructor` | `type[MathTex]` | `Tex` | 文本類（想要數學字型傳 `MathTex`） |

## BarChart.change_bar_values

`BarChart.change_bar_values(values, update_colors=True) -> None`

**就地**更新柱高（不重新建圖），是做"數值增長"動畫（`Transform` / `always_redraw`）的核心方法。新 `values` 長度不必與原值相同（超出部分忽略），原柱高為 0 時會重建該柱。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `values` | `Iterable[float]` | 必填 | 新的柱值 |
| `update_colors` | `bool` | `True` | 是否按 `bar_colors` 重新漸變上色 |

## 樣例 1：構造 + `get_bar_labels`

構造時自動鋪柱子、給 y 軸加數字、給 x 軸加 `bar_names` 標籤；`get_bar_labels` 另外**返回**柱頂數值標籤。樣例用帶負值的 `values` 讓負柱自動朝下，`y_range` 只給兩元組，步長自動補。

```python
from real_time_manim import (
    BarChart, DOWN, FadeIn, GREY_B, Scene, Text, UP, WHITE, YELLOW,
    Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class BasicDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("08-BarChart", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        chart = BarChart(values=[-4, 6, -2, 3],   #引數 “values”：可為負，負值柱自動朝下
                         bar_names=["one", "two", "three", "four"],   #引數 “bar_names”：x 軸標籤
                         y_range=[-7, 9, 2],   #引數 “y_range”：給兩元組自動補步長
                         y_length=5.5, x_length=10,   #兩軸螢幕長度
                         x_axis_config={"font_size": 24})   #透傳 Axes：x 軸刻度字號
        labels = chart.get_bar_labels(color=WHITE, font_size=24)   #“get_bar_labels”：柱頂數值標籤（只返回，要自己 add）
        win.play(FadeIn(chart), run_time=0.8)   #整套座標系與柱體淡入
        win.play(FadeIn(labels), run_time=0.4)   #數值標籤淡入
        win.play(Wait(0.8))   #進行 0.8s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：

- `BarChart` 繼承 `Axes`，構造時把 `values` 變成一排 `Rectangle`（`chart.bars`），負值柱向下畫；y 軸刻度數字與 x 軸 `bar_names` 標籤一起生成（`label_constructor` 預設 `Tex`）。
- `get_bar_labels()` 再按每根柱的頂端（負柱則在底端）生成一個數值標籤 `VGroup`——**只返回不自動上屏**，樣例裡顯式 `FadeIn(labels)`。

<video src="../../zh_CN/05-坐标系与图表/assets/RTM output/08-图表BarChart-basic.mp4" controls width="560"></video>

> 提醒：
>
> - `bar_names` 比 `values` **長會索引越界**（短沒關係）。
> - `get_bar_labels` 的返回值不會寫回 `chart.bar_labels`（該屬性構造時為 `None`），要自己存變數再上屏。

## 樣例 2：`change_bar_values` 就地改柱高

`change_bar_values(values)` **就地**換柱高、不重建圖表；沿 `.animate` 播就是平滑長高 / 縮矮。樣例從 `[3, 4, 2]` 依次變到 `[7, 5, 3]`、`[1, 2, 9]`。

```python
from real_time_manim import (
    BarChart, DOWN, FadeIn, GREY_B, Scene, Text, UP, WHITE, YELLOW,
    Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class ChangeValuesDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("08-change_bar_values", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        chart = BarChart(values=[3, 4, 2],   #起始柱高
                         bar_names=["A", "B", "C"],
                         y_range=[0, 10, 2],
                         y_length=5, x_length=9,
                         x_axis_config={"font_size": 24})
        lab = Text("chart.animate.change_bar_values(...)", font_size=24,
                   color=GREY_B).to_edge(UP).shift(DOWN * 0.9)   #引數說明放到標題下方
        win.play(FadeIn(chart), FadeIn(lab), run_time=0.8)   #座標系與說明一起出場
        win.play(chart.animate.change_bar_values([7, 5, 3]),   #“change_bar_values”：就地換柱高
                 run_time=1.0)   #沿 .animate 平滑過渡
        win.play(chart.animate.change_bar_values([1, 2, 9]),
                 run_time=1.0)   #再換一次
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：`change_bar_values` 本身是同步方法，直接調只會在下一幀瞬變。樣例用 `chart.animate.change_bar_values(...)` 把它包成動畫，柱子的高度與顏色在 1 秒裡連續插值。

這是做「數值增長」類動畫的核心手法，配合 `always_redraw` / `ValueTracker` 可以逐幀跟隨。

<video src="../../zh_CN/05-坐标系与图表/assets/RTM output/08-图表BarChart-changevalues.mp4" controls width="560"></video>

> 提醒：
>
> - 新 `values` 長度**不必**與原值相同（超出部分忽略，原高為 0 的柱子會重建）。
> - `update_colors=True`（預設）會按 `bar_colors` 重新漸變上色。

相關：[二維座標系](02-Axes.md) · [座標換算](03-座標換算.md) · [面積與黎曼矩形](06-面積與黎曼矩形.md)
