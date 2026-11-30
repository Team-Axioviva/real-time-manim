# ValueTracker：可動畫的數值

`ValueTracker` 是一個**不可見**的「數值容器」，把數值編碼在頂點座標裡，因此能被 `.animate` 動畫、被 updater 讀取。

它是把引數變化接進動畫的樞紐。

## 引數

### ValueTracker 構造

```python
def ValueTracker(value: float = 0, **kwargs: Any) -> None
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `value` | `float` | `0` | 初始值 |
| `**kwargs` | `Any` | — | 透傳給 `Mobject.__init__` |

> **返回**：新的 `ValueTracker` 例項。
>
> **用法要點**：用 updater 驅動它時**必須 `self.add(tracker)`**（否則場景不推進它）；播放式改值用 `win.play(tracker.animate.set_value(...))`；也可直接 `tracker += 1.5` 立即改值（無動畫）。本身不顯示，要畫出數值用 `DecimalNumber` + updater 或 `always_redraw`。

### get_value / set_value / increment_value

```python
def get_value() -> float
def set_value(value: float) -> Self
def increment_value(d_value: float) -> Self
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `value` | `float` | — | 目標值（僅 `set_value`） |
| `d_value` | `float` | — | 增量，可為負（僅 `increment_value`） |

> **返回**：`get_value` 返回 `float`，另兩個返回自身，可鏈式呼叫。讀取 / 設定 / 增減當前值。

#### 樣例：改值、運算與 `+=` 的坑

頂部讀數即時顯示 tracker 的值：動畫 0→5、動畫 -2、`+= 2` 瞬間改值；再列印各種算術運算的結果（全是**新物件**）。

```python
from real_time_manim import Scene, DecimalNumber, ValueTracker, \
    YELLOW, UP
from real_time_manim.vulkan_bind import MLWindow, Wait

class BasicDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        tracker = ValueTracker(0.0)   #初始值 0
        lbl = DecimalNumber(0, num_decimal_places=2, color=YELLOW).scale(0.8).to_edge(UP, buff=0.5)   #讀數標籤
        lbl.add_updater(lambda d: d.set_value(round(float(tracker.get_value()), 2)))   #每幀讀值顯示
        self.add(lbl, tracker)   #tracker 必須進場景才會被驅動
        win.play(tracker.animate.set_value(5.0), run_time=0.8)   #動畫式改值：0 → 5
        win.play(tracker.animate.increment_value(-2.0), run_time=0.6)   #動畫式增減：-2
        tracker += 2.0   #原地立即改值（+= 原地版本）
        print("after += :", tracker.get_value())   #5.0
        print("(tracker * 3).get_value() =", (tracker * 3).get_value())   #* → 新物件，原物件不變
        print("- / / / // / % / ** =", (tracker - 1).get_value(), (tracker / 2).get_value(), (tracker // 2).get_value(), (tracker % 2).get_value(), (tracker ** 2).get_value())   #各算術運算子 → 新 ValueTracker
        print("bool(tracker) =", bool(tracker))   #bool 等價於 bool(get_value())
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：讀數標籤每幀 `get_value()` 顯示當前值，所以兩條動畫（0→5、再 -2）在畫面上是滾動的數字；隨後 `tracker += 2.0` 是**原地**立即改值——數字一幀內從 3.0 跳到 5.0。控制台列印驗證算術運算：`tracker * 3`、`tracker - 1`、`/ // % **` 全都返回**新的** `ValueTracker`（原物件還是 5.0），`bool(tracker)` 等價於 `bool(get_value())`。

<video src="../../zh_CN/02-Mobject通用/assets/RTM output/10-ValueTracker-basic.mp4" controls width="560"></video>

> 提醒：`tracker += 1.5` 與 `tracker = tracker + 1.5` 語義完全不同：前者**原地**修改原物件（掛著的 updater 引用的還是它），後者換成新物件——舊引用繼續讀舊值，是最常見的「數字不動」事故。
>
> 最常見寫法是在時間型 updater 裡 `tracker += dt`。

### interpolate

```python
def interpolate(mobject1: Mobject, mobject2: Mobject, alpha: float,
                path_func: PathFuncType = straight_path()) -> Self
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobject1` / `mobject2` | `Mobject` | — | 起點 / 終點狀態（通常是臨時的 `ValueTracker`） |
| `alpha` | `float` | — | 0 = 起點，1 = 終點 |
| `path_func` | 可呼叫 | `straight_path()` | 插值路徑 |

> **返回**：自身。覆寫了 `Mobject.interpolate`，只對**點陣列**做插值（`ValueTracker` 沒有顏色概念）。

#### 樣例：瞬間取插值態

動畫到 4 後，`interpolate(ValueTracker(0), ValueTracker(2), 0.5)` 瞬間把值設為 1.0（0 與 2 的中點）——讀數一幀跳變。

```python
from real_time_manim import Scene, DecimalNumber, ValueTracker, \
    YELLOW, UP, straight_path
from real_time_manim.vulkan_bind import MLWindow, Wait

class InterpolateDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        tracker = ValueTracker(0.0)   #數值追蹤器
        lbl = DecimalNumber(0, num_decimal_places=2, color=YELLOW).scale(0.8).to_edge(UP, buff=0.5)   #讀數標籤
        lbl.add_updater(lambda d: d.set_value(round(float(tracker.get_value()), 2)))   #每幀讀值顯示
        self.add(lbl, tracker)   #進場景
        win.play(tracker.animate.set_value(4.0), run_time=0.6)   #先動畫到 4.0
        tracker.interpolate(ValueTracker(0.0), ValueTracker(2.0), 0.5, path_func=straight_path())   #直接取 0 與 2 在 0.5 處的插值（瞬間）
        print("after interpolate =", tracker.get_value())   #1.0
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：讀數先隨動畫從 0 滾到 4.0。

然後 `interpolate` 用兩個臨時 `ValueTracker`（0 和 2）在 `alpha=0.5` 處算出中點，**瞬間**把本體的值設為 1.0——數字一幀內從 4.0 跳到 1.0。

這正是 `Transform` 兩個 `ValueTracker` 時內部做的事；手動呼叫適合「直接擺一箇中間值」的場合。

<video src="../../zh_CN/02-Mobject通用/assets/RTM output/10-ValueTracker-interpolate.mp4" controls width="560"></video>

> 提醒：`interpolate` 是瞬間函式，想要連續過渡把 `animate` 交給 `Transform`。
>
> 兩個臨時物件 `ValueTracker(0)` / `ValueTracker(2)` 造完就扔，只取它們的點陣列。

### ComplexValueTracker

```python
def ComplexValueTracker(value: float = 0, **kwargs: Any) -> None
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `value` | `complex` / `float` | `0` | 初始複數值 |

> **返回**：新的 `ComplexValueTracker`。跟蹤**複數**引數，值內部存成 `[實部, 虛部, 0]`，可 `dot.move_to(ct.points)` 當幾何位置用。覆寫 `get_value -> complex`、`set_value(value) -> Self`。
>
> 繼承的算術運算子在 0.21 上**實測不可用**（`tracker * 1j` / `tracker + 1` 都拋 `TypeError: float argument must be a string or a real number, not 'complex'`），兩引擎一致的上游行為。

#### 樣例：複數即座標

`ComplexValueTracker(-2 + 1j)` 起步，一個藍點用 updater 直接跟著 `ct.points`；`animate.set_value(3 + 2j)` 讓點從 (-2, 1) 平滑走到 (3, 2)。

```python
from real_time_manim import Scene, Dot, ComplexValueTracker, \
    BLUE
from real_time_manim.vulkan_bind import MLWindow, Wait

class ComplexDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        ct = ComplexValueTracker(-2 + 1j)   #複數追蹤器：值內部存成 [實部, 虛部, 0]
        cdot = Dot(color=BLUE, radius=0.12)   #藍點
        cdot.add_updater(lambda x: x.move_to(ct.points))   #點直接跟著內部座標走
        self.add(cdot, ct)   #進場景
        win.play(ct.animate.set_value(3 + 2j), run_time=1.0)   #動畫式改值：點從 (-2, 1) 走到 (3, 2)
        cdot.clear_updaters()   #停掉跟隨
        print("ct.get_value() =", ct.get_value())   #3+2j
        #無法演示：ct * 1j / ct + 1 等算術運算
        #    TypeError: float() argument must be a string or a real number, not 'complex'
        win.play(Wait(0.4))   #進行 0.4s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：`ComplexValueTracker(-2 + 1j)` 的值以 `[實部, 虛部, 0]` 存在點座標裡，藍點的 updater 直接 `move_to(ct.points)`——複數就是畫面座標。

`ct.animate.set_value(3 + 2j)` 在 1 秒裡把實部從 -2 拖到 3、虛部從 1 拖到 2，藍點沿直線平滑飛到右上；改值完成後停掉跟隨、列印 `ct.get_value()`（`3+2j`）。

<video src="../../zh_CN/02-Mobject通用/assets/RTM output/10-ValueTracker-complex.mp4" controls width="560"></video>

> 無法演示：`ComplexValueTracker` 的算術運算 `ct * 1j` / `ct + 1` / `ct * 2`——**上游行為**：`TypeError: float argument must be a string or a real number, not 'complex'`（複數標量存進實數點座標後按 float 取值）。
>
> `set_value` / `get_value` / `.animate` 均正常，本頁其餘引數均已渲染；需要複數運算請自己拿 `get_value` 算完再 `set_value` 回去。

---

相關：[更新器](08-更新器.md)｜[更新器工具函式](08b-更新器工具函式.md)
