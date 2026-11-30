# Camera（Cairo 基類相機）

所有場景背後默默幹活的基類相機：RTM 會按視窗把它建好，你幾乎不用手動構造。日常真正能用上的只有三樣：背景色、`is_in_frame` 判定、`use_z_index` 繪製順序。

其餘構造引數，以及「讀畫素 / 手動抓幀」那半邊 API，都屬 Cairo 畫素管線——RTM 走 Vulkan 渲染，沒有接線（下文標）。

## 引數

### class Camera（構造引數）

```python
def __init__(self, background_image: str | None = None, frame_center: Point3D = ORIGIN, image_mode: str = "RGBA", n_channels: int = 4, pixel_array_dtype: str = "uint8", cairo_line_width_multiple: float = 0.01, use_z_index: bool = True, background: PixelArray | None = None, pixel_height: int | None = None, pixel_width: int | None = None, frame_height: float | None = None, frame_width: float | None = None, frame_rate: float | None = None, background_color: ParsableManimColor | None = None, background_opacity: float | None = None, **kwargs: Any) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `background_image` | `str \| None` | `None` | 背景圖路徑； **未接線**：背景圖屬 Cairo 畫素合成，RTM 的向量渲染不認它 |
| `frame_center` | `Point3D` | `ORIGIN` | 畫面中心；**不建議改**：CE 會按它挪畫面，RTM 畫面固定居中不動（只改變 `is_in_frame` 的判定中心），兩引擎不一致 |
| `image_mode` | `str` | `"RGBA"` | 畫素模式； **未接線**（畫素陣列專用，RTM 沒有 `pixel_array`） |
| `n_channels` | `int` | `4` | 畫素通道數； **未接線**，同上 |
| `pixel_array_dtype` | `str` | `"uint8"` | 畫素陣列 dtype； **未接線**，同上 |
| `cairo_line_width_multiple` | `float` | `0.01` | Cairo 線寬倍數； **未接線**：RTM 自己光柵化描邊，不用這個係數 |
| `use_z_index` | `bool` | `True` | 是否按 `z_index` 排序繪製；**能填** `True`/`False`，兩引擎都生效（執行期改屬性同樣生效，見樣例 3） |
| `background` | `PixelArray \| None` | `None` | 初始背景畫素陣列； **未接線**，畫素陣列專用 |
| `pixel_height` | `int \| None` | `None` → 取 `config` | 輸出畫素高度；**不建議改**：RTM 只輸出 1920×1080，填什麼都不改變畫面 |
| `pixel_width` | `int \| None` | `None` → 取 `config` | 輸出畫素寬度；同上 |
| `frame_height` | `float \| None` | `None` → 取 `config` | 邏輯畫幅高（預設 8.0）；**不建議改**：座標換算固定按 `config` 畫幅走，改了不生效 |
| `frame_width` | `float \| None` | `None` → 取 `config` | 邏輯畫幅寬（預設 14.222）；同上 |
| `frame_rate` | `float \| None` | `None` → 取 `config` | 幀率；**不建議改**：RTM 固定 60fps |
| `background_color` | `ParsableManimColor \| None` | `None` → `config.background_color` | 背景色；能填任意顏色，但構造引數傳不進來（見下），用 property 更直接（樣例 1） |
| `background_opacity` | `float \| None` | `None` → `config.background_opacity` | 背景不透明度 0~1；能讀能寫但出片無變化（樣例 1） |
| `**kwargs` | `Any` | — | 額外關鍵字引數（簽名中列出） |

**返回**：無（構造例項）。所有為 `None` 的引數會自動取 `config` 的同名值。

為什麼這節不出影片：`Scene` 只儲存 `camera_class` 這個**類**，渲染器建相機用的是 `camera_class()` 無參呼叫——構造引數根本遞不進去（想遞只能用 `functools.partial(Camera, ...)` 或子類覆蓋預設值）。

而這批引數又沒有一個值得費這個勁：

- 畫素管線引數，RTM 壓根不走；
- 背景相關的兩個，直接改 property（樣例 1）；
- `use_z_index`，執行期改屬性一樣生效（樣例 3）。

### Camera.background_color / Camera.background_opacity（property）

```python
def background_color(self) -> ManimColor:
def background_color(self, color: ManimColor) -> None:
def background_opacity(self) -> float:
def background_opacity(self, alpha: float) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `color` | `ManimColor` | — | 賦值立即重建背景；**能填**任意顏色字串或常量（`"#1E3A5F"`、`BLUE`…） |
| `alpha` | `float` | — | 0~1；**能讀能寫，但出片畫面不變**——影片只存 RGB，沒有透明通道 |

**返回**：getter 返回 `ManimColor` / `float`；setter 無返回，賦值立即生效（不用等下一幀動畫）。

#### 樣例：background_color / background_opacity

```python
from real_time_manim import (
    BLUE, RED, WHITE, YELLOW,
    DOWN, LEFT, RIGHT, UP,
    Circle, FadeIn, Scene, Square, Text,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class BackgroundDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        sq = Square(color=BLUE).set_fill(BLUE, 0.8)   #一個藍色方塊當參照物
        cap = Text("default background", font_size=32, color=YELLOW).to_edge(UP)   #頂部說明
        self.add(sq, cap)   #把方塊和說明放進場景
        win.play(FadeIn(sq), run_time=0.5)   #方塊淡入：此刻還是預設的黑背景
        win.play(Wait(0.4))   #停 0.4s
        self.camera.background_color = "#1E3A5F"   #改背景色：賦值立即生效
        cap.become(Text("background_color = '#1E3A5F'", font_size=32, color=YELLOW).to_edge(UP))   #說明文字換成背景色
        win.play(Wait(0.8))   #停 0.8s 看清深藍背景
        self.camera.background_opacity = 0.6   #改背景不透明度：可讀可寫
        info = Text("background_opacity = 0.6 (video unchanged)", font_size=26, color=WHITE).next_to(cap, DOWN)   #讀回透明度：出片是不透明的 MP4
        self.add(info)   #把讀數放進場景
        win.play(Wait(0.8))   #停 0.8s：畫面不會變淡
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：先放一個藍色方塊，此刻背景還是 manim 預設的黑。

接著一行 `self.camera.background_color = "#1E3A5F"` 把背景換成深藍——不用播放任何動畫，賦值那一瞬間畫面就變了，影片裡能清楚看到背景跳色。

然後寫入 `background_opacity = 0.6` 並把當前值打到螢幕上：這個值讀得出來也寫得進去，但出片是不透明的 MP4（只有 RGB），所以後半段畫面紋絲不動。

<video src="../../../zh_CN/01-场景与相机/相机/assets/RTM output/01-Camera-background.mp4" controls width="560"></video>

> 提醒：
>
> - 背景色隨時可改、隨時生效，做「換色轉場」不用額外動畫。
> - `background_opacity` 只是記錄在相機上的一個數，匯出影片時會被丟掉——想做半透明效果，請給 mobject 本身設 `fill_opacity`，別指望背景變淡。
> - `MLWindow(960, 540)` 會被強制糾正成 1920×1080 並列印一行提示，這不是報錯。

### Camera.is_in_frame(mobject)

```python
def is_in_frame(self, mobject: Mobject) -> bool:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobject` | `Mobject` | — | 待判斷物件；**能填**任意 mobject（不運算元物件的單獨成員） |

**返回**：`bool`。按取景框邊界做純數學判定：整個物件都在畫面外返回 `False`，**露出一點就算 `True`**（RTM 下取景框固定為預設畫幅 14.222×8、中心 ORIGIN；`MovingCamera` 下按它的 `frame` 算）。

#### 樣例：is_in_frame

```python
from real_time_manim import (
    BLUE, RED, WHITE, YELLOW,
    DOWN, LEFT, RIGHT, UP,
    Circle, FadeIn, Scene, Square, Text,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class IsInFrameDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        near = Square(color=BLUE).set_fill(BLUE, 0.8)   #畫面正中的方塊：在取景框內
        far = Circle(radius=0.8, color=RED).shift(RIGHT * 10)   #遠處的圓：在取景框外
        cap = Text("camera.is_in_frame(mobject) -> bool", font_size=30, color=YELLOW).to_edge(UP)   #頂部說明
        info = Text("square=%s  circle=%s" % (self.camera.is_in_frame(near), self.camera.is_in_frame(far)),
                    font_size=28, color=WHITE).next_to(cap, DOWN)   #第一組讀數：方塊 True、圓 False
        self.add(near, far, cap, info)   #把四個物件放進場景
        win.play(FadeIn(near), run_time=0.5)   #方塊淡入
        win.play(Wait(0.5))   #停 0.5s
        win.play(near.animate.shift(RIGHT * 8.5), run_time=0.8)   #把方塊推出取景框
        info.become(Text("after move: square=%s" % self.camera.is_in_frame(near),
                    font_size=28, color=WHITE).next_to(cap, DOWN))   #第二組讀數：方塊變 False
        win.play(Wait(0.8))   #停 0.8s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：畫面正中放一個方塊、右邊很遠處放一個圓（遠到根本看不見），先讀一組 `is_in_frame` 結果打到螢幕上——方塊 `True`、圓 `False`；然後把方塊平移出畫面，動畫結束後再判一次，讀數翻成 `False`。

整個判定是純幾何計算、不碰渲染，所以任何時刻呼叫都是瞬間出結果，常用來做「物件出畫就換鏡頭」這類邏輯。

<video src="../../../zh_CN/01-场景与相机/相机/assets/RTM output/01-Camera-is_in_frame.mp4" controls width="560"></video>

> 提醒：
>
> - 判定標準是「和取景框有沒有交集」，物件一半在畫面外照樣返回 `True`；圓放在 `RIGHT * 10` 加進場景後完全看不見，這正是 `False` 的效果——出不出畫不用肉眼猜，問它就行。
> - 普通 `Camera` 的取景框永遠是預設畫幅，`frame_center` 改了它也跟著變（但畫面不動，見上表），拿不準就別動 `frame_center`。

### Camera.use_z_index

**作用**：是否按 `z_index` 排序繪製。屬性可讀寫（`True`/`False`），改完下一幀就生效。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `use_z_index` | `bool` | `True` | **能填** `True`（按 `z_index` 排序，`z_index` 大的畫在上面）/ `False`（按新增順序繪製，後加的畫在上面） |

**返回**：無（普通屬性賦值）。

#### 樣例：use_z_index

```python
from real_time_manim import (
    BLUE, RED, WHITE, YELLOW,
    DOWN, LEFT, RIGHT, UP,
    Circle, FadeIn, Scene, Square, Text,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class UseZIndexDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        a = Square(color=BLUE).set_fill(BLUE, 0.9).shift(LEFT * 0.4)   #藍色方塊：先加進場景
        a.z_index = 1   #z 序高：use_z_index=True 時畫在上面
        b = Square(color=RED).set_fill(RED, 0.9).shift(RIGHT * 0.4)   #紅色方塊：後加進場景
        b.z_index = 0   #z 序低：只按新增順序繪製時反而在上面
        cap = Text("use_z_index=True", font_size=32, color=YELLOW).to_edge(UP)   #頂部說明
        self.add(a, b, cap)   #先 a 後 b 放進場景
        win.play(Wait(1.0))   #停 1.0s：藍色在上（按 z_index 排序繪製）
        self.camera.use_z_index = False   #關掉 z 序：改成按新增順序繪製
        cap.become(Text("use_z_index=False", font_size=32, color=YELLOW).to_edge(UP))   #說明文字跟著換
        win.play(Wait(1.0))   #停 1.0s：紅色在上（後加的畫在上面）
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：兩個半透明方塊錯開疊放，藍色先加但 `z_index=1`、紅色後加但 `z_index=0`。

前半段 `use_z_index=True`（預設），按 `z_index` 排序繪製，重疊區是藍色壓著紅色；中途一行 `self.camera.use_z_index = False` 關掉 z 序，立刻改成按新增順序繪製，重疊區翻成紅色壓著藍色。

同一對物件、同一位置，只改這一個布林值，上下關係整個反過來。

<video src="../../../zh_CN/01-场景与相机/相机/assets/RTM output/01-Camera-use_z_index.mp4" controls width="560"></video>

> 提醒：這是執行期屬性，不需要重新建相機——構造引數傳不進 `Camera`（見本頁開頭），直接 `self.camera.use_z_index = False` 就行。
>
> 另外，兩個物件 `z_index` 相同時，兩種模式的畫面完全一樣（都按新增順序），所以想看出差異，得像樣例這樣給物件設不同的 `z_index`。

### 畫素讀取與手動捕獲（capture_mobjects / capture_mobject / get_image / set_background_from_func）

```python
def capture_mobjects(self, mobjects: Iterable[Mobject], **kwargs: Any) -> None:
def capture_mobject(self, mobject: Mobject, **kwargs: Any) -> None:
def get_image(self, pixel_array: PixelArray | list | tuple | None = None) -> Image.Image:
def set_background_from_func(self, coords_to_colors_func: Callable[[np.ndarray], np.ndarray]) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobjects` | `Iterable[Mobject]` | — | `capture_mobjects`：要捕獲的物件 |
| `mobject` | `Mobject` | — | `capture_mobject`：要捕獲的物件 |
| `**kwargs` | `Any` | — | 透傳給 `get_mobjects_to_display`，如 `excluded_mobjects=[...]` |
| `pixel_array` | `PixelArray \| list \| tuple \| None` | `None` | `get_image`：為 `None` 時取當前幀 |
| `coords_to_colors_func` | `Callable[[np.ndarray], np.ndarray]` | — | `set_background_from_func`：輸入 (x,y) 座標對，輸出 4 元素 RGBA 浮點陣列 |

**返回**：`capture_mobjects` / `capture_mobject` / `set_background_from_func` 無返回；`get_image` 返回 `PIL.Image.Image`。

**無影片**：這四個是 Cairo 畫素陣列管線的 API——把畫面畫進 `camera.pixel_array` 再讀回來。RTM 走 Vulkan 向量渲染，畫完直接進視窗/編碼器，根本沒有可讀的畫素陣列，這些呼叫拿不到當幀影像。

想要「截一幀」，請用 `fast_record_scene` 出片後用 ffmpeg 抽幀。

**補充區分**：**相機**的 `background_image`（構造引數）在 RTM 下未接線（見本頁開頭參數列）；這裡說的是**給 mobject** 用的 `Mobject.color_using_background_image`——RTM 只取那張圖片的平均色當作該物件的描邊色（`real_time_manim/background_color.py:1-40`），與「截一幀當背景」無關，也不構成截幀手段。

---

相關：[MovingCamera](02-MovingCamera.md)、[ThreeDCamera](03-ThreeDCamera.md)、[MovingCameraScene](../專用場景/01-MovingCameraScene.md)、[Scene 基礎](../場景/01-Scene基礎.md)
