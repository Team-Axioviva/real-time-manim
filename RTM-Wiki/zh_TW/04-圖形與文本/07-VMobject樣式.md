# VMobject 樣式（一）：填充、描邊與整體樣式

以下方法定義在 `mobject/types/vectorized_mobject.py` 的 `VMobject` 上，**對所有形狀/文本/矩陣/表格通用**（`Mobject` 層的 `scale`/`rotate`/`shift` 不在本頁範圍）。這些樣式通道都已實渲染驗證：`set_fill` / `set_stroke` / `set_color` 核心類可用，`set_style` 的多 stop 漸變與 sheen 已生效，僅 `background_image` 紋理填充不生效。

## VMobject 構造樣式引數（fill/stroke 項）
`VMobject(fill_color=None, fill_opacity=0.0, stroke_color=None, stroke_opacity=1.0, stroke_width=4, background_stroke_color=BLACK, background_stroke_opacity=1.0, background_stroke_width=0, sheen_factor=0.0, joint_type=None, sheen_direction=UL, close_new_points=False, cap_style=CapStyleType.AUTO, **kwargs)`：所有向量類構造時可直接傳的樣式引數，隨 `**kwargs` 一路透傳給具體形狀。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `fill_color` | `ManimColor` | `None` | 填充色 |
| `fill_opacity` | `float` | `0.0` | 填充不透明度（預設不填充） |
| `stroke_color` | `ManimColor` | `None` | 描邊色 |
| `stroke_opacity` | `float` | `1.0` | 描邊不透明度 |
| `stroke_width` | `float` | `4` | 描邊寬度（全域性預設 `DEFAULT_STROKE_WIDTH = 4`） |
| `background_stroke_color` | `ManimColor` | `BLACK` | 背景描邊色（疊加在深色背景上的外描邊） |
| `background_stroke_opacity` | `float` | `1.0` | 背景描邊不透明度 |
| `background_stroke_width` | `float` | `0` | 背景描邊寬度 |
| `sheen_factor` | `float` | `0.0` | 光澤/漸變強度 |
| `sheen_direction` | `array-like` | `UL` | 光澤方向 |
| `joint_type` | `str \| None` | `None` | 折角連線方式（`round`/`miter`/`bevel`） |
| `close_new_points` | `bool` | `False` | 新點是否閉合 |
| `cap_style` | `int \| str` | `AUTO` | 端點樣式（`round`/`square`/`projecting`） |

## VMobject.set_fill
`set_fill(color=None, opacity=None, family=True)`：設定填充色與不透明度；`opacity=None` 表示不改透明度。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `color` | `ManimColor \| list \| None` | `None` | 填充色（可傳顏色列表做多色填充） |
| `opacity` | `float \| None` | `None` | 填充不透明度（0~1） |
| `family` | `bool` | `True` | 是否應用到子物件 |

配對讀取：`get_fill_color()`、`get_fill_opacity()`。

## VMobject.set_stroke
`set_stroke(color=None, width=None, opacity=None, background=False, family=True)`：設定描邊顏色、寬度與不透明度；`background=True` 時改的是"背景描邊"。縮放時若不希望線寬跟著放大，用 `mob.scale(2, scale_stroke=True)`。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `color` | `ManimColor \| None` | `None` | 描邊顏色 |
| `width` | `float \| None` | `None` | 描邊寬度 |
| `opacity` | `float \| None` | `None` | 描邊不透明度 |
| `background` | `bool` | `False` | 是否修改背景描邊 |
| `family` | `bool` | `True` | 是否應用到子物件 |

配對讀取：`get_stroke_width()`、`get_stroke_color()`、`get_stroke_opacity()`。

## VMobject.set_style（僅 `background_image` 不生效）
`set_style(fill_color=None, fill_opacity=None, stroke_color=None, stroke_width=None, stroke_opacity=None, background_stroke_color=None, background_stroke_width=None, background_stroke_opacity=None, sheen_factor=None, sheen_direction=None, background_image=None, family=True)`：一次性設定全部向量樣式（`set_fill` + `set_stroke` + 光澤的合併版），引數為 `None` 的項保持原值。

> 說明：sheen（`sheen_factor`/`sheen_direction`）與**多色/多 stop 漸變填充**在 RTM 的 Vulkan 路徑上已生效——多 stop 漸變不再被平均成單色，而是取首尾 stop 走 native 線性漸變（見 `render/util.py:220-351`，專項 `tests/test_gradient_fill_stops.py`）。只有 `background_image`（紋理填充）在 RTM 下不生效。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `fill_color` | `ManimColor \| None` | `None` | 填充色 |
| `fill_opacity` | `float \| None` | `None` | 填充不透明度 |
| `stroke_color` | `ManimColor \| None` | `None` | 描邊色 |
| `stroke_width` | `float \| None` | `None` | 描邊寬度 |
| `stroke_opacity` | `float \| None` | `None` | 描邊不透明度 |
| `background_stroke_color` | `ManimColor \| None` | `None` | 背景描邊色 |
| `background_stroke_width` | `float \| None` | `None` | 背景描邊寬度 |
| `background_stroke_opacity` | `float \| None` | `None` | 背景描邊不透明度 |
| `sheen_factor` | `float \| None` | `None` | 光澤強度 |
| `sheen_direction` | `array-like \| None` | `None` | 光澤方向 |
| `background_image` | `str \| None` | `None` | 背景紋理圖路徑——**RTM 的 Vulkan 路徑不接線，填了無視覺效果** |
| `family` | `bool` | `True` | 是否應用到子物件 |

配對讀取：`get_style(simple=False)`、`match_style(vmobject, family=True)`。

## VMobject.set_color
`set_color(color, family=True)`：統一改顏色（對填充+描邊同時生效的便捷入口，對 `Text`/`Dot` 等最直觀）。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `color` | `ManimColor` | 必填 | 新顏色 |
| `family` | `bool` | `True` | 是否應用到子物件 |

配對讀取：`get_color()`。

## 示例

```python
sq = Square(side_length=1.5, color=BLUE).set_fill(BLUE, 0.6)
sq.set_stroke(color=YELLOW, width=8)          # ManimCE 等價：sq.set_stroke(...)
sq.set_color(GREEN)
```

相關：[VMobject 樣式（二）](07b-VMobject樣式進階.md) · [基本形狀](01-基本形狀.md) · [容器與組合](06-容器與組合.md)
