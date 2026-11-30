# 低頻但公開的其餘 API

§收尾的雜項：點陣圖匯出、子物件重排、家族批次操作與沿路徑取點。可出片的三組都有樣例影片；兩組**無法出片**的在小節裡寫清原因，不留空影片位。

## 引數

### get_image / show / save_image —— 無法出片

```python
def get_image(camera: Camera | None = None) -> Image.Image
def show(camera: Camera | None = None) -> None
def save_image(name: str | None = None) -> None
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `camera` | `Camera` 或 `None` | `None` | 自定義相機 |
| `name` | `str` 或 `None` | `None` | 檔名（不含副檔名），預設用物件名 |

> **返回**：`get_image` 返回 PIL `Image`；`show` 彈出圖片檢視器；`save_image(name)` 儲存到當前 `video_dir` 下的 `name.png`。按文件設計適合除錯「這東西到底長什麼樣」。

**為什麼沒有影片**：manim 0.21 的實現裡這三個方法內部引用了**沒有匯入**的 `Camera`（上游 bug），呼叫直接拋 `NameError: name 'Camera' is not defined`——RTM 與原版引擎實測**一致地崩**，無畫面可渲，因此本小節不貼影片。

繞法：想要點陣圖請直接用渲染管線的輸出（RTM 錄屏幀 / `manim` 的 `-s` 存幀），或自己拿點陣列畫。

```python
from real_time_manim import Square
Square().get_image()   #NameError: name 'Camera' is not defined（兩引擎一致）
```

### sort / shuffle / invert

```python
def sort(point_to_num_func: Callable[[Point3DLike], float] = lambda p: p[0],
         submob_func: Callable[[Mobject], Any] | None = None) -> Self
def shuffle(recursive: bool = False) -> Self
def invert(recursive: bool = False) -> Self
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `point_to_num_func` | 可呼叫 | `lambda p: p[0]` | 由點算排序鍵（`sort`） |
| `submob_func` | 可呼叫或 `None` | `None` | 直接由子物件算排序鍵，**優先順序更高** |
| `recursive` | `bool` | `False` | 是否遞迴到子物件 |

> **返回**：自身。重排 `submobjects` 列表順序，直接影響疊放次序與 `arrange` 的次序：`sort` 預設按中心 x 排序，`shuffle` 隨機打亂，`invert` 反轉順序。

#### 樣例：順序四連變

五個散亂的彩色方塊：`sort`（按位置排序）→ `invert`（反轉）→ 固定種子 `shuffle`（隨機）→ `sort(submob_func=...)`（按顏色名排序），每步後 `arrange` 展示新順序。

```python
import random

from real_time_manim import Scene, VGroup, Square, \
    RED, BLUE, GREEN, YELLOW, PURPLE, UP, RIGHT
from real_time_manim.vulkan_bind import MLWindow, Wait

class SortShuffleInvertDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        colors = (RED, BLUE, GREEN, YELLOW, PURPLE)   #五個顏色
        spots = (LEFT * 3.5 + UP * 1.4, RIGHT * 2.0 + UP * 0.6, LEFT * 1.0 + DOWN * 1.2, RIGHT * 3.2 + DOWN * 1.6, LEFT * 2.4)   #五個互不相同的散亂位置
        v = VGroup(*[Square(color=c, side_length=0.8).shift(p) for c, p in zip(colors, spots)])   #先散亂擺放
        self.add(v)   #進場景
        win.play(Wait(0.4))   #看清初始散亂位置
        v.sort()   #sort：按當前中心 x 從左到右改列表順序
        win.play(v.animate.arrange(RIGHT, buff=0.3), run_time=0.5)   #按列表順序排成一行：顏色按位置排好
        v.invert(recursive=False)   #invert：反轉列表順序
        win.play(v.animate.arrange(RIGHT, buff=0.3), run_time=0.5)   #順序整個反過來
        random.seed(7)   #固定隨機種子，便於復現
        v.shuffle(recursive=False)   #shuffle：隨機打亂
        win.play(v.animate.arrange(RIGHT, buff=0.3), run_time=0.5)   #隨機順序
        v.sort(submob_func=lambda m: str(m.color))   #submob_func 優先順序更高：按顏色名排序
        win.play(v.animate.arrange(RIGHT, buff=0.3), run_time=0.5)   #顏色名從 A 到 Z
        win.play(Wait(0.4))   #進行 0.4s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：五個彩色方塊先散亂擺在九宮格里，隨後列表順序連變四次。

- `sort()` 按當前**中心 x** 改列表順序，`arrange` 後顏色從左到右=位置從左到右。
- `invert()` 把列表整個倒過來，重排後順序映象。
- `shuffle()` 隨機打亂（樣例先 `random.seed(7)` 固定隨機序列，兩引擎/兩次執行才一致）。
- 最後 `sort(submob_func=lambda m: str(m.color))` 用**優先順序更高**的子物件鍵——按顏色名的字母序排成 BLUE→GREEN→PURPLE→RED→YELLOW。

<video src="../../zh_CN/02-Mobject通用/assets/RTM output/11b-低频其余API-sort_shuffle_invert.mp4" controls width="560"></video>

> 提醒：三個方法改的是**列表順序**（同時影響疊放和 `arrange`），不動座標；`shuffle` 不設種子每次結果都不同。
>
> `recursive=True` 會遞迴處理子物件內部的列表。

### apply_to_family

```python
def apply_to_family(func: Callable[[Mobject], None]) -> Self
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `func` | `Callable[[Mobject], None]` | — | 對每個**有頂點**的後代呼叫一次 |

> **返回**：自身。對自身及所有有頂點的後代依次呼叫 `func`，比手寫迴圈方便。

#### 樣例：批次改樣式

三個方塊和兩個圓各用一行 `apply_to_family` 批次改描邊——比 `for m in ...` 迴圈少寫三行。

```python
from real_time_manim import Scene, VGroup, Group, Square, Circle, \
    BLUE, RED, UP, DOWN, RIGHT, FadeIn
from real_time_manim.vulkan_bind import MLWindow, Wait

class ApplyFamilyDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        v = VGroup(*[Square(color=BLUE, side_length=0.9) for _ in range(3)])   #三個方塊
        v.arrange(RIGHT, buff=0.3).shift(UP * 1.5)
        self.add(v)   #進場景
        v.apply_to_family(lambda m: m.set_stroke(width=6))   #對每個有頂點的成員呼叫一次
        win.play(FadeIn(v), run_time=0.4)   #粗描邊的方塊淡入
        g = Group(Circle(radius=0.45), Circle(radius=0.45)).arrange(RIGHT, buff=0.4).shift(DOWN * 1.5)   #兩個圓
        self.add(g)   #進場景
        g.apply_to_family(lambda m: m.set_stroke(color=RED, width=6))   #對圓同樣生效
        win.play(FadeIn(g), run_time=0.4)   #紅粗描邊的圓淡入
        win.play(Wait(0.4))   #進行 0.4s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：一排三個方塊用 `apply_to_family(lambda m: m.set_stroke(width=6))` 一次性全部加粗描邊；下面兩個圓同樣一行搞定紅粗描邊。回撥**只會發給有頂點的成員**（容器本身不收），等價於 `for m in v.family_members_with_points(): f(m)` 的手寫迴圈。

<video src="../../zh_CN/02-Mobject通用/assets/RTM output/11b-低频其余API-apply_family.mp4" controls width="560"></video>

> 提醒：回撥收到的是家族裡**每個有頂點的成員**——包含自身（有頂點時）。它不返回新物件，改的是原地狀態。
>
> 想要「每幀批次改」請改用 updater。

### get_start / get_end / get_start_and_end / get_pieces / point_from_proportion / proportion_from_point

```python
def get_start() -> Point3D    def get_end() -> Point3D    def get_start_and_end() -> tuple
def get_pieces(n_pieces: float) -> Group
def point_from_proportion(alpha: float) -> Point3D
def proportion_from_point(point: Point3DLike) -> float
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `n_pieces` | `float` | — | 切成的段數（僅 `get_pieces`） |
| `alpha` | `float` | — | 路徑比例 0~1（僅 `point_from_proportion`） |
| `point` | 點 | — | 反算比例的目標點（僅 `proportion_from_point`） |

> **返回**：`get_start` / `get_end` 返回**第一個/最後一個頂點**；`point_from_proportion` / `proportion_from_point` 是「沿曲線取點」的通用入口，**基類拋 `NotImplementedError`**，由 `Line` / `Arc` / `VMobject` 等子類實現；`get_pieces(n)` 把物件切成 n 段的組。前幾個無引數方法返回 `np.ndarray` / `tuple`。

#### 樣例：沿線取點與切段

直線的首尾頂點、25% 處打紅點、`get_pieces(4)` 切四段漸變色；圓上取 25% 點並 `proportion_from_point` 反算回比例（`0.25`）。

```python
from real_time_manim import Scene, Line, Circle, Dot, \
    BLUE, RED, YELLOW, ORANGE, UP, DOWN, LEFT, RIGHT, FadeIn
from real_time_manim.vulkan_bind import MLWindow, Wait

class PathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        line = Line(LEFT * 3.5, RIGHT * 0.5, color=YELLOW).shift(UP * 1.5)   #一段線
        self.add(line)   #進場景
        print("get_start =", line.get_start().round(2))   #第一個頂點
        print("get_end =", line.get_end().round(2))   #最後一個頂點
        p = line.point_from_proportion(0.25)   #沿路徑 25% 處
        self.add(Dot(color=RED, radius=0.09).move_to(p))   #打點標出來
        print("point_from_proportion(0.25) =", p.round(2))
        pieces = line.get_pieces(4)   #切成 4 段
        pieces.set_color_by_gradient(RED, BLUE)
        self.add(pieces)   #進場景
        win.play(FadeIn(pieces), run_time=0.5)   #四段漸變色顯示
        c = Circle(radius=0.9, color=ORANGE).shift(RIGHT * 3.0 + DOWN * 1.2)   #圓：曲線上的取點更直觀
        self.add(c)   #進場景
        q = c.point_from_proportion(0.25)
        print("circle 25% =", q.round(2))
        print("proportion_from_point =", round(c.proportion_from_point(q), 4))   #反算比例
        win.play(FadeIn(c), run_time=0.4)   #圓淡入
        win.play(Wait(0.4))   #進行 0.4s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：黃色直線的 `get_start` / `get_end` 打印出首尾頂點座標；`point_from_proportion(0.25)` 取路徑 25% 處並打紅點（在線上偏左 1/4 處）；`get_pieces(4)` 把線切成四段、用漸變色染色後淡入——四段顏色各不相同。

右下的圓演示曲線上的取點與**反算**：`point_from_proportion(0.25)` 取一個點，`proportion_from_point(q)` 把比例 `0.25` 精確算回來。

<video src="../../zh_CN/02-Mobject通用/assets/RTM output/11b-低频其余API-path.mp4" controls width="560"></video>

> 提醒：`get_start` / `get_end` 對無頂點物件（空 `Group`）會拋異常，先 `has_points()` 判一下。
>
> `point_from_proportion` 的實現按**累計弧長**取點，對 `Line` / `Arc` / `Circle` 這類均勻路徑直覺正確；`proportion_from_point` 要求點**確實在路徑上**（`Circle` 上實測返回0.25，偏一點就 `ValueError: does not lie on this curve`）。

### mobject/utils.py 渲染器基類工廠 —— 無畫面

```python
def get_mobject_class() -> type           # 當前渲染器的 Mobject 基類
def get_vectorized_mobject_class() -> type  # VMobject
def get_point_mobject_class() -> type     # PMobject
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| （均無引數） | — | — | 按當前渲染器返回對應基類 |

**為什麼沒有影片**：這三個函式返回的是**類物件**（`Mobject` / `VMobject` / `PMobject`），本身不產生任何畫面，只適合 print。給 Manim 自身程式碼和外掛作者用的，**普通動畫指令碼不需要也不應該呼叫**：

```python
from real_time_manim import get_mobject_class, get_vectorized_mobject_class, get_point_mobject_class
print(get_mobject_class(), get_vectorized_mobject_class(), get_point_mobject_class())
#<class 'manim.mobject.mobject.Mobject'> <class '...VMobject'> <class '...PMobject'>
```

---

相關：[測量](03-測量.md)｜[螢幕框架與橫幅](11-螢幕框架與橫幅.md)
