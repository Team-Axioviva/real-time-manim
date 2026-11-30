# 向量場景（VectorScene）

在數軸平面上畫向量、寫座標、標註基向量的線性代數教學場景，網格變換玩法見 [線性變換場景](05-線性變換場景.md)。RTM 實測全部可播動畫的方法都能用。

先記一個通用前提：`add_plane()` 返回的平面**不會**自動掛到 `self.plane` 上，而 `get_vector` / `add_vector` 又要讀 `self.plane`。

所以樣例裡每次 `add_plane` 之後都緊跟一句 `self.plane = plane` 手動掛上，你自己的程式碼也要這麼寫。

## 引數

### class VectorScene

```python
def __init__(self, basis_vector_stroke_width: float = 6.0, **kwargs: Any) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `basis_vector_stroke_width` | `float` | `6.0` | 基向量（`get_basis_vectors` 生成的 `i_hat` / `j_hat`）線寬；**能填**正數，樣例對比 `6.0` 與 `2.0`，改小變細 |
| `**kwargs` | `Any` | — | 透傳給 `Scene.__init__`（`random_seed` 等，見 [Scene 基礎](../場景/01-Scene基礎.md)） |

> **返回**：無（構造例項）。

### add_plane / add_axes

```python
def add_plane(self, animate: bool = False, **kwargs: Any) -> NumberPlane:
def add_axes(self, animate: bool = False, color: ParsableManimColor | Iterable[ParsableManimColor] = WHITE) -> Axes:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `animate` | `bool` | `False` | `True` 時用 `Create` 播畫網格 / 畫座標軸的入場（內部 `self.play`，RTM 裡先 `self.play = win.play`） |
| `color` | `ParsableManimColor \| Iterable[...]` | `WHITE` | 僅 `add_axes`：座標軸顏色，**能填**任意顏色 |
| `**kwargs` | `Any` | — | 僅 `add_plane`：透傳給 `NumberPlane`（如 `x_range`、`y_range`） |

> **返回**：`add_plane` 返回 `NumberPlane`（記得手動 `self.plane = ...`），`add_axes` 返回 `Axes`。

#### 樣例：構造引數與 `add_plane`改動

同一個場景跑兩遍，只換構造引數 `basis_vector_stroke_width`：先 `Create` 畫網格，再換成畫座標軸，最後放上基向量看線寬差別。

```python
from real_time_manim import VectorScene, Text, \
    UP, YELLOW
from real_time_manim.vulkan_bind import MLWindow, Wait

def say(cap, text):   #瞬間換掉頂部說明文字，不佔動畫時間
    cap.become(Text(text, font_size=28, color=YELLOW).to_edge(UP))

class PlaneAxesBase(VectorScene):
    STROKE = 6.0   #子類改小，看基向量變細
    TAG = ""       #子類填標題裡的線寬數字

    def __init__(self, **kwargs):
        super().__init__(basis_vector_stroke_width=self.STROKE, **kwargs)   #把 “basis_vector_stroke_width” 傳給 VectorScene.__init__

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #add_plane / add_axes 內部會調 self.play，先接到視窗上
        cap = Text("", font_size=28, color=YELLOW)   #頂部說明文字（內容後面換）
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(cap)   #放進場景

        say(cap, "add_plane(animate=True)")
        plane = self.add_plane(animate=True)   #用 Create 畫出網格平面
        self.plane = plane   #get_vector / add_vector 都要讀 self.plane，手動掛上
        win.play(Wait(0.6))   #停 0.6s

        say(cap, "add_axes(animate=True, color=WHITE)")
        self.remove(plane)   #把網格收走
        self.add_axes(animate=True, color=WHITE)   #用 Create 畫出座標軸
        win.play(Wait(0.4))   #停 0.4s

        say(cap, "get_basis_vectors() stroke=%.1f" % self.STROKE)
        self.add(self.get_basis_vectors())   #放上 i_hat / j_hat，線寬就是構造引數
        win.play(Wait(0.8))   #停 0.8s 收工
        win.close()   #關閉 RTM 視窗


class PlaneAxesWide(PlaneAxesBase):
    STROKE = 6.0   #預設線寬
    TAG = "6.0"


class PlaneAxesThin(PlaneAxesBase):
    STROKE = 2.0   #細一檔
    TAG = "2.0"
```

這段程式碼在做什麼：第一段（線寬 6.0）先用 `add_plane(animate=True)` 把網格 `Create` 出來並手動掛上 `self.plane`，收走網格後用 `add_axes(animate=True, color=WHITE)` 畫座標軸，最後放上預設的 `i_hat`/`j_hat` —— 基向量的粗細就是構造引數。第二段除了把線寬改成 `2.0` 之外一字不差，兩段拼在同一條影片裡對比。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/04-向量场景VectorScene-plane.mp4" controls width="560"></video>

> 提醒：`self.plane = plane` 別忘了（`get_vector` / `add_vector` / `label_vector` 都讀它）。`add_axes` 畫完座標軸後，樣例刻意 `self.remove(plane)` 再畫軸，是為了讓兩步在畫面上不疊在一起。`basis_vector_stroke_width` 隻影響 `get_basis_vectors()`（也影響場景啟動時自動放上的基向量），不影響座標軸線寬。

### add_vector / get_vector

```python
def add_vector(self, vector: Arrow | Vector3DLike, color: ParsableManimColor | Iterable[ParsableManimColor] = PURE_YELLOW, animate: bool = True, **kwargs: Any) -> Arrow:
def get_vector(self, numerical_vector: Vector3DLike, **kwargs: Any) -> Arrow:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `vector` | `Arrow \| Vector3DLike` | — | 向量：座標列表 `[2, 1]` 或現成的 `Arrow` 物件 |
| `color` | `ParsableManimColor \| Iterable[...]` | `PURE_YELLOW` | 向量顏色，**能填**任意顏色 |
| `animate` | `bool` | `True` | 是否 `GrowArrow` 出場（內部 `self.play`，RTM 裡先 `self.play = win.play`） |
| `numerical_vector` | `Vector3DLike` | — | 僅 `get_vector`：按座標生成 `Arrow` |
| `**kwargs` | `Any` | — | 透傳給 `Arrow` / 動畫 |

> **返回**：兩者都返回 `Arrow`；`add_vector` 會把它加進場景並登記進 `moving_vectors`，`get_vector` **只生成不加**，什麼時候 `self.add` 由你自己決定。

#### 樣例：`add_vector` / `get_vector`改動

同一張網格上：`add_vector` 加一個自動出場的黃色向量，`get_vector` 生成另一個後手動 `self.add`。

```python
from real_time_manim import VectorScene, Text, \
    UP, YELLOW
from real_time_manim.vulkan_bind import MLWindow, Wait

def say(cap, text):   #瞬間換掉頂部說明文字，不佔動畫時間
    cap.become(Text(text, font_size=28, color=YELLOW).to_edge(UP))

class VectorAddDemo(VectorScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #add_vector 內部會調 self.play，先接到視窗上
        cap = Text("", font_size=28, color=YELLOW)   #頂部說明文字（內容後面換）
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(cap)   #放進場景
        plane = self.add_plane(animate=False)   #直接放上網格
        self.plane = plane   #get_vector / add_vector 都要讀 self.plane，手動掛上

        say(cap, "add_vector([2, 1], color=YELLOW, animate=True)")
        self.add_vector([2, 1], color=YELLOW, animate=True)   #座標生成向量，GrowArrow 出場
        win.play(Wait(0.8))   #停 0.8s

        say(cap, "get_vector([-2, 1]) -> self.add(arrow)")
        arrow = self.get_vector([-2, 1])   #只生成 Arrow：不加入場景、不登記
        self.add(arrow)   #自己決定什麼時候加進去
        win.play(Wait(0.8))   #停 0.8s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：放好網格並掛上 `self.plane` 後，先 `add_vector([2, 1], animate=True)` —— 按座標生成黃色箭頭並 `GrowArrow` 長出來；再用 `get_vector([-2, 1])` 只生成一個白色箭頭物件，場景裡看不到任何變化，直到手動 `self.add(arrow)` 它才出現。一屏裡最終並排兩個向量，直觀展示兩個方法"加不加、播不播"的區別。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/04-向量场景VectorScene-addvec.mp4" controls width="560"></video>

> 提醒：`add_vector` 的 `animate` 預設是 `True`（`get_vector` 則完全不播動畫）；想要"先生成、稍後再上屏"就用 `get_vector` + 自己 `self.add`。`color` 只在你傳座標（而不是現成 `Arrow`）時生效。這兩個方法都要讀 `self.plane`，別忘了手動掛。

### write_vector_coordinates、label_vector、get_vector_label

```python
def write_vector_coordinates(self, vector: Vector, **kwargs: Any) -> Matrix:
def label_vector(self, vector: Vector, label: ManimTextLabel | str, animate: bool = True, **kwargs: Any) -> ManimTextLabel:
def get_vector_label(self, vector: Vector, label: ManimTextLabel | str, at_tip: bool = False, direction: str = "left", rotate: bool = False, color: ParsableManimColor | None = None, label_scale_factor: float = LARGE_BUFF - 0.2) -> ManimTextLabel:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `vector` | `Vector` | — | 被標註 / 寫座標的向量（場景裡已有的 `Arrow`） |
| `label` | `ManimTextLabel \| str` | — | 標籤內容；**傳單個字元時排成帶箭頭的字母形式**（樣例裡的 `v`），多字元正常橫排 |
| `animate` | `bool` | `True` | 僅 `label_vector`：是否 `Write` 出場（內部 `self.play`，RTM 裡先 `self.play = win.play`） |
| `at_tip` | `bool` | `False` | 僅 `get_vector_label`：標籤放到箭頭尖端 |
| `direction` | `str` | `"left"` | 僅 `get_vector_label`：放向量哪一側，`"left"` / `"right"` |
| `rotate` | `bool` | `False` | 僅 `get_vector_label`：是否隨向量方向傾斜 |
| `color` | `ParsableManimColor \| None` | `None`（跟隨向量） | 僅 `get_vector_label`：標籤顏色 |
| `label_scale_factor` | `float` | `LARGE_BUFF - 0.2` | 僅 `get_vector_label`：標籤縮放，樣例用 `1.0` |
| `**kwargs` | `Any` | — | 透傳給 `Matrix` / 標籤建立 / 動畫 |

> **返回**：`write_vector_coordinates` 返回 `Matrix`（列矩陣，並進前景層）；`label_vector` / `get_vector_label` 返回標籤 mobject —— 前者播動畫並登記，後者**只生成**，自己 `self.add`。

#### 樣例：`write_vector_coordinates` / `label_vector`改動

一個向量依次做三件事：寫出列矩陣 `[2, 1]`、`label_vector` 寫上標籤（單字元排成箭頭字母）、`get_vector_label` 在尖端生成另一個標籤手動加上。

```python
from real_time_manim import VectorScene, Text, \
    UP, YELLOW, GREEN
from real_time_manim.vulkan_bind import MLWindow, Wait

def say(cap, text):   #瞬間換掉頂部說明文字，不佔動畫時間
    cap.become(Text(text, font_size=28, color=YELLOW).to_edge(UP))

class VectorLabelDemo(VectorScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #下面幾個方法內部都會調 self.play，先接到視窗上
        cap = Text("", font_size=28, color=YELLOW)   #頂部說明文字（內容後面換）
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(cap)   #放進場景
        plane = self.add_plane(animate=False)   #直接放上網格
        self.plane = plane   #add_vector 要讀 self.plane，手動掛上
        v = self.add_vector([2, 1], color=YELLOW, animate=True)   #先要有一個向量物件

        say(cap, "write_vector_coordinates(v)")
        self.write_vector_coordinates(v)   #寫出列矩陣 [2, 1]，並登記進前景層
        win.play(Wait(0.8))   #停 0.8s

        say(cap, "label_vector(v, 'v')")
        self.label_vector(v, "v")   #在向量旁 Write 一個標籤；單字元會排成箭頭字母 v
        win.play(Wait(0.8))   #停 0.8s

        say(cap, "get_vector_label(v, 'w', at_tip=True, ...)")
        lab = self.get_vector_label(   #只生成標籤、不播動畫，引數都在這裡
            v, "w", at_tip=True, direction="right",
            rotate=False, color=GREEN, label_scale_factor=1.0)
        self.add(lab)   #自己加進場景
        win.play(Wait(0.8))   #停 0.8s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：先加一個 `[2, 1]` 黃色向量，然後三步標註依次登場。

- ① `write_vector_coordinates(v)` 在向量旁寫出列矩陣 `★[2, 1]`
- ② `label_vector(v, "v")` 用 `Write` 在向量旁寫標籤，單字元 `v` 被排成帶箭頭的字母形式
- ③ `get_vector_label(v, "w", at_tip=True, ...)` 只生成一個綠色 `w` 放到箭頭尖端，手動 `self.add` 才出現

三個標註最終同屏共存。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/04-向量场景VectorScene-labels.mp4" controls width="560"></video>

> 提醒：`label_vector` 會播動畫（`animate=True` 預設），RTM 裡要先 `self.play = win.play`；`get_vector_label` 不播動畫，屬於"生成器"，別忘了 `self.add`。單字元 `label` 的箭頭字母排版是上游排版規則，不是渲染問題。
>
> `at_tip=True` 會把標籤放到箭頭尖端 —— 如果旁邊還有矩陣，兩者會捱得比較近，想錯開就用預設的 `at_tip=False` + `direction="left"`。

### get_basis_vectors / get_basis_vector_labels

```python
def get_basis_vectors(self, i_hat_color: ParsableManimColor | Iterable[ParsableManimColor] = X_COLOR, j_hat_color: ParsableManimColor | Iterable[ParsableManimColor] = Y_COLOR) -> VGroup:
def get_basis_vector_labels(self, **kwargs: Any) -> VGroup:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `i_hat_color` | `ParsableManimColor \| Iterable[...]` | `X_COLOR`（即 `GREEN_C`） | `î` 的顏色；**能填**任意顏色，樣例換成標準 `GREEN`（只深一檔，畫面差別微妙） |
| `j_hat_color` | `ParsableManimColor \| Iterable[...]` | `Y_COLOR`（即 `RED_C`） | `ĵ` 的顏色；樣例換成 `RED` |
| `**kwargs` | `Any` | — | 僅 `get_basis_vector_labels`：透傳給標籤建立 |

> **返回**：兩者都返回 `VGroup`（只生成不加場景，`self.add` 自己來）；線寬由構造引數 `basis_vector_stroke_width` 決定。

#### 樣例：`get_basis_vectors`改動

同屏先放預設配色（`X_COLOR` / `Y_COLOR`）的基向量 + 標籤，再換成 `GREEN` / `RED` 對比。

```python
from real_time_manim import VectorScene, Text, \
    UP, YELLOW, GREEN, RED
from real_time_manim.vulkan_bind import MLWindow, Wait

def say(cap, text):   #瞬間換掉頂部說明文字，不佔動畫時間
    cap.become(Text(text, font_size=28, color=YELLOW).to_edge(UP))

class BasisDemo(VectorScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        cap = Text("", font_size=28, color=YELLOW)   #頂部說明文字（內容後面換）
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(cap)   #放進場景
        plane = self.add_plane(animate=False)   #直接放上網格
        self.plane = plane   #與向量無關，只是擺個背景

        say(cap, "get_basis_vectors() 預設 X_COLOR / Y_COLOR")
        basis = self.get_basis_vectors()   #預設：i_hat 綠（X_COLOR）、j_hat 紅（Y_COLOR）
        labels = self.get_basis_vector_labels()   #i_hat / j_hat 的 MathTex 標籤
        self.add(basis, labels)   #一起放進場景
        win.play(Wait(0.9))   #停 0.9s

        self.remove(basis, labels)   #收走預設色的基向量
        say(cap, "get_basis_vectors(i_hat_color=GREEN, j_hat_color=RED)")
        basis2 = self.get_basis_vectors(   #換成 manim 標準 GREEN / RED（和預設色不同）
            i_hat_color=GREEN, j_hat_color=RED)
        self.add(basis2, labels)   #標籤複用，顏色換了
        win.play(Wait(0.9))   #停 0.9s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：先 `get_basis_vectors()` 拿預設配色的 `î`/`ĵ`（分別是 `GREEN_C`/`RED_C`）配上 `get_basis_vector_labels()` 的 `MathTex` 標籤一起上屏；0.9 秒後收走，換成顯式傳 `GREEN`/`RED` 的版本（標籤複用），再看 0.9 秒。

兩檔顏色只差一檔深淺，肉眼對比微妙 —— 想要明顯區分就直接傳自己的顏色（如 `BLUE`/`ORANGE`）。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/04-向量场景VectorScene-basis.mp4" controls width="560"></video>

> 提醒：預設值 `X_COLOR = GREEN_C`、`Y_COLOR = RED_C`，和 `GREEN`/`RED` 只差一檔深淺，所以樣例前後兩段看起來幾乎一樣 —— 換成對比強的顏色差別才明顯。兩個方法都只生成不加場景。標籤是 `MathTex`（走 RTM 的 Typst 轉換通道渲染），線寬只歸 `basis_vector_stroke_width` 管。

### vector_to_coords

```python
def vector_to_coords(self, vector: Vector3DLike, integer_labels: bool = True, clean_up: bool = True) -> tuple[Matrix, Line, Line]:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `vector` | `Vector3DLike` | — | 要分解的座標，如 `[-1, 2]`、`[1.5, -1]` |
| `integer_labels` | `bool` | `True` | 標籤取整顯示（`-1` 而不是 `-1.0`）；**能填** `False` 看小數標籤 |
| `clean_up` | `bool` | `True` | 動畫結束後恢復場景原狀（分解線、矩陣自動退場） |

> **返回**：`(矩陣, x 線, y 線)` 三元組（方法內部自己播動畫，RTM 裡要先 `self.play = win.play`；這段方法沒有 `run_time` 可傳，節奏固定，單次約 6 秒）。

#### 樣例：`vector_to_coords`改動

同一場景連做兩次分解：整數向量 `[-1, 2]`（`integer_labels=True`）和小數向量 `[1.5, -1]`（`integer_labels=False`）。

```python
from real_time_manim import VectorScene, Text, \
    UP, YELLOW
from real_time_manim.vulkan_bind import MLWindow, Wait

def say(cap, text):   #瞬間換掉頂部說明文字，不佔動畫時間
    cap.become(Text(text, font_size=28, color=YELLOW).to_edge(UP))

class CoordsDemo(VectorScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #vector_to_coords 內部會調 self.play，先接到視窗上
        cap = Text("", font_size=28, color=YELLOW)   #頂部說明文字（內容後面換）
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(cap)   #放進場景
        plane = self.add_plane(animate=False)   #直接放上網格
        self.plane = plane   #與向量無關，只是擺個背景

        say(cap, "vector_to_coords([-1, 2], integer_labels=True)")
        self.vector_to_coords([-1, 2], integer_labels=True, clean_up=True)   #向量->座標的分解動畫，結束恢復原狀
        win.play(Wait(0.5))   #停 0.5s

        say(cap, "vector_to_coords([1.5, -1], integer_labels=False)")
        self.vector_to_coords([1.5, -1], integer_labels=False, clean_up=True)   #小數就顯示小數標籤
        win.play(Wait(0.5))   #停 0.5s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：第一次把 `[-1, 2]` 分解 —— 白色向量長出來，接著畫出綠色的 x 分量線（標 `-1`）和紅色的 y 分量線（標 `2`），再寫出列矩陣 `[-1, 2]`，`clean_up=True` 讓這一切自動退場。

第二次換成小數向量 `[1.5, -1]` 並把 `integer_labels` 關掉，標籤就顯示 `1.5`、`-1.0`（而不是四捨五入的 `2`、`-1`）。兩次演示的就是同一套分解動畫在兩種標籤規則下的樣子。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/04-向量场景VectorScene-coords.mp4" controls width="560"></video>

> 提醒：`vector_to_coords` 內部連播兩個動畫、**沒有 `run_time` 引數**（簽名固定），單次約 6 秒，整條影片 13 秒就是這麼來的。
>
> `clean_up=True` 會在結束時把分解線和矩陣收掉，想留住過程就傳 `False`。
>
> 反方向的 `coords_to_vector`（座標矩陣 → 向量）在上游 `manim` 0.21 裡有 bug，見下一節。

### lock_in_faded_grid / coords_to_vector / show_ghost_movement

```python
def lock_in_faded_grid(self, dimness: float = 0.7, axes_dimness: float = 0.5) -> None:
def coords_to_vector(self, vector: Vector2DLike, coords_start: Point3DLike = 2 * RIGHT + 2 * UP, clean_up: bool = True) -> None:
def show_ghost_movement(self, vector: Arrow | Vector2DLike | Vector3DLike) -> None:
```

三個方法在上游 `manim` 0.21 裡自身帶 bug，**純命令列渲染同樣崩潰**，不是 RTM 的問題，所以不配影片：

| 方法 | 上游問題 | 狀態 |
| --- | --- | --- |
| `lock_in_faded_grid` | 內部調 `renderer.update_frame()` 缺 `scene` 引數，原始碼裡就掛著 TODO 註釋 | 不可用 |
| `coords_to_vector` | `Matrix(vector)` 報 `TypeError: 'numpy.float64' object is not iterable` | 不可用 |
| `show_ghost_movement` | 構造 `VMobject(*Dots)` 報 `ValueError`（0.20.1 裡則是 `Dot object has no attribute 'hex'`） | 不可用 |

如果只是想要"淡網格"效果，用 `add_plane(animate=False)` 後手動 `plane.set_opacity(0.3)` 之類的方式代替；"平移幽靈"效果可參考 `apply_*` 動畫的路徑弧線思路（見 [線性變換場景](05-線性變換場景.md)）。

---

相關：[線性變換場景](05-線性變換場景.md)、[ThreeDScene](02-ThreeDScene.md)、[Scene 基礎](../場景/01-Scene基礎.md)
