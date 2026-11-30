# 二維座標系 Axes

`Axes` 是由兩根 `NumberLine` 組合而成的直角座標系：`x_range`/`y_range` 定資料範圍，`x_length`/`y_length` 定螢幕長度。`c2p`/`p2c` 負責換算，`plot` 畫曲線，`get_area` 求面積（換算見[座標換算](03-座標換算.md)，曲線見[05-函式曲線](05-函式曲線.md)）。

## 引數

### class Axes

```python
def __init__(self, x_range: Sequence[float] | None = None, y_range: Sequence[float] | None = None,
             x_length: float | None = None, y_length: float | None = None,
             axis_config: dict | None = None, x_axis_config: dict | None = None,
             y_axis_config: dict | None = None, tips: bool = True, **kwargs: Any) -> None:
```

`x_range`/`y_range` 決定**資料範圍與刻度步長**，`x_length`/`y_length` 決定**螢幕物理長度**，二者共同決定比例尺（= `x_length / (x_max - x_min)`）。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `x_range` | `Sequence[float] \| None` | `None` → `[-7, 7, 1]` | `[x_min, x_max, x_step]`；兩元組自動補 `step=1`；`step` 隻影響刻度/標籤密度，不影響比例尺 |
| `y_range` | `Sequence[float] \| None` | `None` → `[-4, 4, 1]` | 同上 |
| `x_length` | `float \| None` | `None` → 按幀寬推算（約 12） | x 軸螢幕長度（Manim 單位） |
| `y_length` | `float \| None` | `None` → 按幀高推算（約 6） | y 軸螢幕長度 |
| `axis_config` | `dict \| None` | `{"include_tip": tips, "numbers_to_exclude": [0]}` | 傳給**兩根** `NumberLine` 的公共引數（`font_size`、`include_numbers`、`scaling`…） |
| `x_axis_config` | `dict \| None` | `{}` | 只作用於 x 軸，與 `axis_config` 合併（後者優先順序低） |
| `y_axis_config` | `dict \| None` | `{"rotation": 90*DEGREES, "label_direction": LEFT}` | 只作用於 y 軸（預設轉 90°） |
| `tips` | `bool` | `True` | 兩軸是否帶箭頭 |
| `**kwargs` | — | — | 透傳 `VGroup`/`CoordinateSystem`（`color`、`stroke_width`…） |

> **返回**：`Axes` 例項。關鍵語義：0 不在 `[min, max]` 內時座標系自動平移，使 0 點（或最近端點）落在螢幕中心，`c2p` 依舊正確。常用屬性：`x_axis`、`y_axis`、`axes`、`x_range`、`y_range`、`dimension=2`。

#### 樣例：`x_range`/`length`/`tips`/`axis_config` 基本構造

範圍 `[-4,4]×[-3,3]`、螢幕 `8×5`、去掉軸端箭頭、縮小軸上字號，再掛刻度數字、軸名稱並畫一條拋物線。

```python
from real_time_manim import Scene, Axes, Text, \
    YELLOW, BLUE, GREY_B, UP, DOWN, Create, FadeIn, Write
from real_time_manim.vulkan_bind import MLWindow, Wait

class AxesCtorDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("02-Axes", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        ax = Axes(x_range=[-4, 4, 1], y_range=[-3, 3, 1],   #引數 “x_range”/“y_range”：資料範圍與刻度步長
                  x_length=8, y_length=5,                   #引數 “x_length”/“y_length”：螢幕物理長度
                  tips=False, axis_config={"font_size": 24})   #引數 “tips”：軸端箭頭；“axis_config”：兩軸公共引數
        ax.add_coordinates()   #兩軸掛刻度數字
        labels = ax.get_axis_labels("x", "y")   #x/y 兩個軸名稱（需自己加入場景）
        curve = ax.plot(lambda x: 0.5 * x**2, color=BLUE)   #順手畫一條拋物線（引數見 05 頁）
        lab = Text("x_range=[-4,4,1]  y_range=[-3,3,1]  tips=False",
                   font_size=24, color=GREY_B).to_edge(DOWN)   #引數說明標籤
        win.play(Create(ax), run_time=1.0)   #畫出座標系（含刻度數字）
        win.play(FadeIn(labels), FadeIn(lab), run_time=0.4)   #軸名稱與說明標籤淡入
        win.play(Create(curve), run_time=1.0)   #畫出拋物線
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：先按"資料範圍 [-4,4]×[-3,3]、螢幕 8×5"建座標系，比例尺由此確定（x 方向每資料單位 1 個 Manim 單位，y 方向約 0.83）。`tips=False` 去掉軸端箭頭，`axis_config={"font_size": 24}` 把兩軸數字統一縮小。

`add_coordinates()` 掛刻度數字（0 處預設排除），`get_axis_labels("x", "y")` 生成兩個軸名（返回值要自己加進場景），最後 `plot` 畫一條拋物線演示"座標系上直接畫函式"。

<video src="../../zh_CN/05-坐标系与图表/assets/RTM output/02-Axes-ctor.mp4" controls width="560"></video>

> 提醒：
>
> - `get_axis_labels(...)` 的返回值**不會自動進場景**，忘了 `self.add`/`FadeIn` 就是空的。
> - 0 被排除在刻度數字外是 `axis_config` 預設值 `numbers_to_exclude=[0]` 乾的，想顯示 0 就顯式傳 `axis_config={"numbers_to_exclude": []}`。

### add_coordinates

```python
def add_coordinates(self, *axes_numbers: Iterable[float] | None | dict, **kwargs) -> Self
```

給座標軸加刻度數字或自定義標籤，按軸順序逐個接收引數：

- 不傳引數：全部軸用預設數字
- `None`：該軸保持預設
- `list`：只顯示這些數值
- `dict`：數值對映成任意標籤

標籤用 `ax.coordinate_labels`（`VGroup`）取回。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `*axes_numbers` | `Iterable[float] \| None \| dict` | 全部 `None` | 按軸順序（x, y, [z]）逐個給出，`None`=預設數字，`list`=指定數值，`dict`=數值→標籤 |
| `**kwargs` | — | — | 透傳 `NumberLine.add_numbers`/`add_labels`（如 `font_size`） |

> **返回**：`Self`（鏈式呼叫）。

#### 樣例：`add_coordinates` 的 list / dict 寫法

x 軸用 dict 把數值 1/2 對映成 "Mon"/"Tue"，y 軸用 list 只顯示 -2/0/2 三個數；不傳引數的軸保持預設數字。

```python
from real_time_manim import Scene, Axes, Text, \
    YELLOW, GREY_B, UP, DOWN, Create, FadeIn, Write
from real_time_manim.vulkan_bind import MLWindow, Wait

class AxesAddCoordDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("02-add_coordinates", font_size=34, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.5)   #寫出標題

        ax = Axes(x_range=[-3, 3, 1], y_range=[-2, 2, 1], x_length=9, y_length=5)   #預設 tips=True（軸端帶箭頭）
        ax.add_coordinates({1: "Mon", 2: "Tue"}, [-2, 0, 2])   #“add_coordinates”：x 軸 dict 數值->標籤，y 軸 list 只顯指定數值
        labels = ax.get_axis_labels("x", "y")   #軸名稱
        lab = Text("add_coordinates({1:Mon,2:Tue}, [-2,0,2])",
                   font_size=24, color=GREY_B).to_edge(DOWN)   #引數說明標籤
        win.play(Create(ax), run_time=0.9)   #畫出座標系（含箭頭與自定義標籤）
        win.play(FadeIn(labels), FadeIn(lab), run_time=0.4)   #軸名稱與說明標籤淡入
        win.play(Wait(0.6))   #進行 0.6s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：`add_coordinates` 按軸順序逐個接收引數——x 軸收到 dict，數值 1/2 處顯示 "Mon"/"Tue"（其餘刻度不再掛數字）；y 軸收到 list `[-2, 0, 2]`，只在這三個刻度下掛數字。想全預設就整段不傳引數，想某軸不動就傳 `None`。

<video src="../../zh_CN/05-坐标系与图表/assets/RTM output/02-Axes-addcoordinates.mp4" controls width="560"></video>

> 提醒：
>
> - dict 的 `str` 值走 `MathTex`（數學斜體），要正體可以傳 `Tex`/`Text` 物件。
> - `add_coordinates` 會**覆蓋**同軸已有的數字，重複呼叫前先把 `ax.coordinate_labels` 移除，否則新舊標籤疊在一起。

### 取軸：get_axis / get_axes / get_x_axis / get_y_axis / get_origin / get_*_unit_size（只留表格）

```python
def get_axis(self, index: int) -> NumberLine
def get_axes(self) -> VGroup
def get_x_axis(self) -> NumberLine
def get_y_axis(self) -> NumberLine
def get_origin(self) -> Point3D
def get_x_unit_size(self) -> float
def get_y_unit_size(self) -> float
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `index` | `int` | 必填 | `0`=x，`1`=y；`get_origin()` 返回 `(0,0)` 的場景點，`get_*_unit_size()` 返回 1 個數據單位的螢幕長度（比例尺） |

### 軸標籤：get_axis_labels / get_x_axis_label / get_y_axis_label（只留表格）

```python
def get_axis_labels(self, x_label: float | str | Mobject = "x", y_label: float | str | Mobject = "y") -> VGroup
def get_x_axis_label(self, label, edge=UR, direction=UR, buff=0.1, **kwargs) -> Mobject
def get_y_axis_label(self, label, edge=UR, direction=UP * 0.5 + RIGHT, buff=0.1, **kwargs) -> Mobject
```

一次生成 x/y 兩個標籤（存 `ax.axis_labels`），或用單個方法精確控制位置；**返回的標籤需要自己 `self.add(...)`**（見上面樣例裡的 `FadeIn(labels)`）。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `x_label` / `y_label` / `label` | `float \| str \| Mobject` | `"x"` / `"y"` | `str`/`float` 用 `MathTex` 生成，也可直接傳 `Tex`/`Text` |
| `edge` | `Vector3D` | `UR` | 標籤貼靠的軸邊緣 |
| `direction` | `Vector3D` | 見簽名 | 相對 `edge` 的進一步擺放方向 |
| `buff` | `float` | `0.1` | 與軸的距離 |
| `**kwargs` | — | — | 透傳（`ThreeDAxes` 版還支援 `rotation`、`rotation_axis`） |

---

相關：[座標換算](03-座標換算.md) · [引導線與折線圖](02b-引導線與折線圖.md) · [繪製函式曲線](05-函式曲線.md) · [數軸 NumberLine](01-NumberLine.md)
