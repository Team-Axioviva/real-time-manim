# 數軸 NumberLine

`NumberLine` 是一根帶刻度的直線，也是 `Axes` / `NumberPlane` / `BarChart` 每根軸的底層實現，還能單獨拿來當時間軸、做數軸點移動動畫。本頁講構造引數；方法（`n2p`、`add_numbers`、`add_labels`…）在[數軸方法進階](01b-數軸方法進階.md)。

## 引數

### class NumberLine

```python
def __init__(self, x_range: Sequence[float] | None = None, length: float | None = None,
             unit_size: float = 1, include_ticks: bool = True, tick_size: float = 0.1,
             numbers_with_elongated_ticks: Iterable[float] | None = None,
             longer_tick_multiple: int = 2, exclude_origin_tick: bool = False,
             rotation: float = 0, stroke_width: float = 2.0, include_tip: bool = False,
             tip_width: float = 0.35, tip_height: float = 0.35,
             tip_shape: type[ArrowTip] | None = None, include_numbers: bool = False,
             font_size: float = 36, label_direction: Point3DLike = DOWN,
             label_constructor: type = MathTex, scaling: _ScaleBase = LinearBase(),
             line_to_number_buff: float = 0.25, decimal_number_config: dict | None = None,
             numbers_to_exclude: Iterable[float] | None = None,
             numbers_to_include: Iterable[float] | None = None, **kwargs: Any) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `x_range` | `Sequence[float] \| None` | `None` → `[-7, 7, 1]` | `[x_min, x_max, x_step]`，只給兩元組自動補 `step=1`；`step` 決定刻度/數字標籤疏密 |
| `length` | `float \| None` | `None` | 數軸總長度（Manim 單位），給定後覆蓋 `unit_size` 並反推它 |
| `unit_size` | `float` | `1` | 相鄰整數刻度間距，未指定 `length` 時生效 |
| `include_ticks` | `bool` | `True` | 是否畫刻度線 |
| `tick_size` | `float` | `0.1` | 刻度線長度 |
| `numbers_with_elongated_ticks` | `Iterable[float] \| None` | `None` | 需要加長刻度的數值，如 `[-2, 4]` |
| `longer_tick_multiple` | `int` | `2` | 加長刻度是普通刻度的倍數 |
| `exclude_origin_tick` | `bool` | `False` | 是否去掉 0 處刻度（`Axes` 線性軸預設置 `True`） |
| `rotation` | `float` | `0` | 整條數軸的旋轉角（弧度） |
| `stroke_width` | `float` | `2.0` | 線寬 |
| `include_tip` | `bool` | `False` | 末端是否加箭頭 |
| `tip_width` | `float` | `0.35` | 箭頭寬度 |
| `tip_height` | `float` | `0.35` | 箭頭高度 |
| `tip_shape` | `type[ArrowTip] \| None` | `None` | 箭頭類（如 `StealthTip`），`None` 用預設箭頭 |
| `include_numbers` | `bool` | `False` | 是否在 `label_direction` 方向顯示數字標籤 |
| `font_size` | `float` | `36` | 數字/標籤字號 |
| `label_direction` | `Point3DLike` | `DOWN` | 標籤相對數軸的方向 |
| `label_constructor` | `type` | `MathTex` | 標籤文本類（`MathTex`/`Tex`/`Text`…） |
| `scaling` | `_ScaleBase` | `LinearBase()` | 刻度縮放方式，對數軸傳 `LogBase()`（見[刻度與縮放](10-刻度與縮放.md)） |
| `line_to_number_buff` | `float` | `0.25` | 標籤與數軸的距離 |
| `decimal_number_config` | `dict \| None` | 自動 | 傳給 `DecimalNumber`，預設小數位由 `step` 推斷 |
| `numbers_to_exclude` | `Iterable[float] \| None` | `None` | 不顯示這些數值的標籤 |
| `numbers_to_include` | `Iterable[float] \| None` | `None` | 只顯示這些數值的標籤（傳入即觸發加數字，無需 `include_numbers=True`） |
| `**kwargs` | — | — | 透傳給 `Line`（`color`、`stroke_opacity` 等） |

> **返回**：`NumberLine` 例項（`VMobject`）。構造後常用屬性：`numbers`（數字組）、`labels`、`ticks`、`x_range`/`x_min`/`x_max`/`x_step`、`unit_size`、`scaling`。

> `x_range` 同時含正負值時，刻度從 0 起算，`min`/`max` 處**不一定**有刻度（取決於 `step`）。

#### 樣例：`x_range`/`length`/`include_tip`/`include_numbers` 基本構造

最常用的四個引數一次到位：資料範圍 `[-4,4]`、總長 `8`、帶箭頭、帶數字；紅點用 `n2p` 沿軸移動。

```python
from real_time_manim import Scene, NumberLine, Dot, Text, \
    YELLOW, RED, GREY_B, UP, DOWN, Create, FadeIn, Write
from real_time_manim.vulkan_bind import MLWindow, Wait

class NumberLineBasicDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("01-NumberLine", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        line = NumberLine(x_range=[-4, 4, 1], length=8,   #引數 “x_range”：資料範圍與步長；“length”：總長 8
                         include_numbers=True, include_tip=True)   #引數 “include_numbers”/“include_tip”：數字標籤 + 末端箭頭
        dot = Dot(line.n2p(2), color=RED)   #用 “n2p” 把數值 2 換成場景點（見 01b）
        lab = Text("x_range=[-4,4,1]  length=8  tip+numbers",
                   font_size=26, color=GREY_B).next_to(line, DOWN, buff=0.6)   #引數說明標籤
        win.play(Create(line), run_time=0.8)   #畫出整條數軸（含刻度、數字、箭頭）
        win.play(FadeIn(dot), FadeIn(lab), run_time=0.4)   #紅點與標籤淡入
        win.play(dot.animate.move_to(line.n2p(-3)), run_time=1.0)   #紅點沿軸移到數值 -3
        win.play(dot.animate.move_to(line.n2p(3.5)), run_time=1.0)   #再移到數值 3.5（刻度之間也能停）
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：先畫一條從 -4 到 4、總長 8 個 Manim 單位的數軸。`x_range` 定資料範圍和刻度步長，`length` 定螢幕長度，兩者共同決定比例尺；`include_numbers=True` 在軸下方自動掛數字，`include_tip=True` 在右端補箭頭。

然後紅點用 `n2p(2)` 落在數值 2 上，再依次平移到 -3 和 3.5——`n2p` 就是"數值 → 場景點"的換算器。

<video src="../../zh_CN/05-坐标系与图表/assets/RTM output/01-NumberLine-basic.mp4" controls width="560"></video>

> 提醒：
>
> - 給了 `length` 就別再糾結 `unit_size`，它會被反推覆蓋。
> - 箭頭畫在 `x_max` 之外，所以別把紅點/標籤正好放在 `x_max` 上，會和箭頭疊住。
> - 數軸數字預設走 `MathTex`：**已安裝 `real-time-manim[typst]` extra（且未設 `RTM_TYPST=0`）時由 Typst 後端編譯，否則為真實 LaTeX**；要純文本觀感可以傳 `label_constructor=Text`。

### UnitInterval

```python
def __init__(self, unit_size: float = 10, numbers_with_elongated_ticks: list[float] | None = None,
             decimal_number_config: dict | None = None, **kwargs: Any) -> None:
```

`[0, 1]` 區間專用數軸，是 `NumberLine` 子類，擁有其全部方法。預設步長 0.1、一位小數，0 和 1 處刻度加長，是畫機率區間、貝葉斯圖的基礎件。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `unit_size` | `float` | `10` | 單位長度（比普通數軸長，鋪滿畫面） |
| `numbers_with_elongated_ticks` | `list[float] \| None` | `[0, 1]` | 加長刻度的位置 |
| `decimal_number_config` | `dict \| None` | `{"num_decimal_places": 1}` | 數字格式 |
| `**kwargs` | — | — | 透傳 `NumberLine`（`x_range` 等也會被透傳覆蓋） |

> **返回**：`UnitInterval` 例項。

#### 樣例：`UnitInterval` 預設外觀

預設引數直接可用：0~1 鋪滿 10 個單位、0.1 步長刻度、一位小數標籤、兩端刻度加長。

```python
from real_time_manim import Scene, UnitInterval, Text, \
    YELLOW, GREY_B, UP, DOWN, Create, FadeIn, Write
from real_time_manim.vulkan_bind import MLWindow, Wait

class UnitIntervalDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("01-UnitInterval", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        line = UnitInterval(unit_size=10)   #引數 “unit_size”：0~1 鋪滿 10 個 Manim 單位
        line.add_numbers()   #步長 0.1 自動出一位小數標籤，0/1 處刻度加長
        lab = Text("UnitInterval(unit_size=10)", font_size=28,
                   color=GREY_B).next_to(line, DOWN, buff=0.6)   #引數說明標籤
        win.play(Create(line), run_time=0.8)   #畫出 [0,1] 專用數軸
        win.play(FadeIn(lab), run_time=0.4)   #標籤淡入
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：`UnitInterval(unit_size=10)` 畫出 [0,1] 專用數軸，`add_numbers()` 在每個 0.1 刻度下掛一位小數的數字，0 和 1 處的刻度預設加長一倍。和手寫 `NumberLine(x_range=[0,1,0.1], ...)` 相比，它把"加長端點刻度 + 小數標籤"這兩件事預設配好了。

<video src="../../zh_CN/05-坐标系与图表/assets/RTM output/01-NumberLine-unitinterval.mp4" controls width="560"></video>

> 提醒：
>
> - `UnitInterval` 的 `x_range` 依然可以被 `**kwargs` 覆蓋，但覆蓋後它就不是"單位區間"了，不如直接用 `NumberLine`。
> - 軸上數字走 `MathTex`（**裝了 `real-time-manim[typst]` extra 且未設 `RTM_TYPST=0` 時由 Typst 後端編譯，否則為真實 LaTeX**），與 CE 的 LaTeX 字形略有差異屬正常。

---

相關：[數軸方法進階](01b-數軸方法進階.md) · [二維座標系](02-Axes.md) · [刻度與縮放](10-刻度與縮放.md)
