# MovingCamera（可移動相機）

跟隨著取景框 `frame` 走的相機：`frame` 在哪、多大，畫面就顯示哪塊空間。本頁講相機**自己**的構造引數、屬性和 `auto_zoom`；對取景框做動畫的推拉搖移玩法（`frame.animate`、`Restore`）在 [MovingCameraScene](../專用場景/01-MovingCameraScene.md) 那頁。

## 引數

### class MovingCamera（構造引數）

```python
def __init__(self, frame: Mobject | None = None, fixed_dimension: int = 0, default_frame_stroke_color: ManimColor = WHITE, default_frame_stroke_width: int = 0, **kwargs: Any) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `frame` | `Mobject \| None` | `None` → `ScreenRectangle(height=config.frame_height)` | 取景框 mobject； **別填**：傳進去也會被 `Camera.__init__` 改回預設——構造尾部會把 `frame_height`/`frame_width`/`frame_center` 依次寫一遍，自定義取景框被拉回 8.0×14.222、挪回原點，實測傳了等於沒傳（兩個引擎逐位元組相同的畫面） |
| `fixed_dimension` | `int` | `0` | 調整畫幅時固定哪一邊（0=按寬算高）；**別填**：0.21 裡只存不用（讀它的程式碼被註釋掉了），填什麼都不改變畫面 |
| `default_frame_stroke_color` | `ManimColor` | `WHITE` | 取景框描邊色；影響取景框自身描邊：預設 frame 不在場景裡、都不畫；顯式 `self.add(self.camera.frame)` 且描邊可見時 **RTM 現在也畫** |
| `default_frame_stroke_width` | `int` | `0` | 取景框描邊寬；同上（預設 `0` = 無畫素輸出，既有渲染零變化） |
| `**kwargs` | `Any` | — | 透傳給 `Camera.__init__`（如 `background_color`，見 [Camera](01-Camera.md)） |

**返回**：無（構造例項）。常用屬性（均讀寫，見下節）：`frame_height`、`frame_width`、`frame_center`；`frame` 本身是取景框 mobject（推拉搖移改它，詳見 MovingCameraScene 頁）。

為什麼這節不出影片：`frame` 會被 `Camera.__init__` 拉回預設、`fixed_dimension` 存而不用（兩個引擎都一樣）；描邊兩個引數要顯式把 `self.camera.frame` add 進場景才畫得出取景框，而預設描邊寬 `0`、填充 `0` 的 frame 在兩個引擎裡都沒有畫素輸出，按預設值渲一段看不出差別。

順帶一提，`Scene` 的 `camera_class` 只收**類**，渲染器建相機用的是 `camera_class()` 無參呼叫。真要塞構造引數，得用 `functools.partial(MovingCamera, ...)` 或子類覆蓋預設值——在上面這些引數身上不值得費這個勁。
### MovingCamera.frame_height / frame_width / frame_center（property）

```python
def frame_height(self) -> float:
def frame_height(self, frame_height: float) -> None:
def frame_width(self) -> float:
def frame_width(self, frame_width: float) -> None:
def frame_center(self) -> Point3D:
def frame_center(self, frame_center: Point3DLike | Mobject) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `frame_height` | `float` | `8.0` | 當前畫面高（manim 單位）；**能填**任意正數；和 `frame_width` **成對**按 16:9 賦值才是等比縮放 |
| `frame_width` | `float` | `14.222` | 當前畫面寬；**能填**任意正數；單獨改它/`frame_height` 會變形（見提醒） |
| `frame_center` | `Point3DLike` 或 `Mobject` | `[0, 0, 0]`（畫面正中） | 取景框中心；**能填**任意座標，也可以直接塞一個 mobject（鏡頭搖移到它身上） |

**返回**：getter 返回 `float` / `Point3D`；setter 無返回（立即生效）。

#### 樣例：frame_height / frame_width / frame_center

```python
from real_time_manim import (
    BLUE, RED, WHITE, YELLOW,
    DOWN, LEFT, RIGHT, UP,
    Circle, Dot, FadeIn, MovingCameraScene, Square, Text, VGroup,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class FrameScaleDemo(MovingCameraScene):
    HEIGHT = 4.0   #想看到的畫面高度：改成 2.0 再跑一次，畫面放大到 4 倍

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        cam = self.camera   #MovingCameraScene 自帶的可移動相機
        a = Square(color=BLUE).set_stroke(width=4).shift(LEFT * 2.5)   #左邊的目標
        b = Square(color=RED).set_stroke(width=4).shift(RIGHT * 2.5)   #右邊的目標
        info = Text("frame: %.2f x %.2f" % (cam.frame_height, cam.frame_width),
                    font_size=28, color=WHITE).move_to(UP * 1.6)   #取景框的高和寬（放在畫面裡側：推近後貼邊會出畫）
        self.add(a, b, info)   #把兩個方塊和讀數放進場景
        win.play(FadeIn(a, b), run_time=0.5)   #兩個方塊淡入：此刻還是預設畫幅
        win.play(Wait(0.4))   #停 0.4s
        cam.frame_height = self.HEIGHT   #改高度
        cam.frame_width = self.HEIGHT * 16 / 9   #寬度按 16:9 跟著改：成對賦值才是等比縮放
        info.become(Text("frame: %.2f x %.2f" % (cam.frame_height, cam.frame_width),
                    font_size=28, color=WHITE).move_to(UP * 1.6))   #讀數重新整理
        win.play(Wait(1.0))   #停 1.0s 看清放大後的畫面
        win.close()   #關閉 RTM 視窗


class FrameCenterDemo(MovingCameraScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        cam = self.camera   #MovingCameraScene 自帶的可移動相機
        a = Square(color=BLUE).set_stroke(width=4).shift(LEFT * 4)   #左邊的目標
        b = Square(color=RED).set_stroke(width=4).shift(RIGHT * 4)   #右邊的目標
        info = Text("frame_center = ORIGIN", font_size=28, color=WHITE).to_edge(UP)   #取景框中心
        self.add(a, b, info)   #把兩個方塊和讀數放進場景
        win.play(FadeIn(a, b), run_time=0.5)   #兩個方塊淡入
        win.play(Wait(0.4))   #停 0.4s
        cam.frame_center = b   #把取景框中心挪到紅方塊上（也接受座標陣列）
        info.become(Text("frame_center = red square", font_size=28, color=WHITE).to_edge(UP))   #讀數重新整理
        win.play(Wait(1.0))   #停 1.0s：鏡頭搖到右邊
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：第一段先按預設畫幅（`8.00 × 14.22`）顯示兩個相距 5 單位的方塊，然後把 `frame_height` 設成 4.0、`frame_width` 按 16:9 配成 7.11——兩個都賦值才是一次乾淨的等比放大，畫面瞬間變成 2 倍近景，讀數同步重新整理。

第二段演示搖移：`cam.frame_center = b` 把取景框中心整個挪到紅方塊上（這一行也接受座標陣列，如 `cam.frame_center = [4, 0, 0]`），畫面平移到右邊，紅方塊居中、藍方塊退出視野。

<video src="../../../zh_CN/01-场景与相机/相机/assets/RTM output/02-MovingCamera-frame_props.mp4" controls width="560"></video>

> 提醒：
>
> - `frame_height`/`frame_width` 是兩個**獨立**的 setter——**單獨**改一個會把取景框拉成非 16:9：CE 按橫豎兩個方向各自縮放（畫面變形），RTM 只按高度做等比縮放、根本不看寬度，兩引擎畫面不一致。
> - 想要安全的等比推拉：成對按 16:9 賦值（如樣例），或用 `frame.animate.set(width=...)`（自動鎖 16:9，見 MovingCameraScene 頁）。
> - 讀數文本放在畫面裡側（`move_to(UP * 1.6)`）也是個小坑：推近後貼邊的 `to_edge(UP)` 文本會直接出畫。

### MovingCamera.auto_zoom(mobjects, margin, only_mobjects_in_frame, animate)

```python
def auto_zoom(self, mobjects: Iterable[Mobject], margin: float = 0, only_mobjects_in_frame: bool = False, animate: bool = True) -> _AnimationBuilder | Mobject:
```

自動把鏡頭對準一組物件並縮放到恰好框住它們。只對 XY 平面內的 2D 內容有效（相機被旋轉過就不準）。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobjects` | `Iterable[Mobject]` | — | 要聚焦的物件；單個 mobject 或列表都行 |
| `margin` | `float` | `0` | 取景框額外留白（manim 單位）；任意非負數；**只加在「更擠」的那條邊上**（按寬/高裡比例更大的一側定尺寸） |
| `only_mobjects_in_frame` | `bool` | `False` | `True`：只考慮**此刻已在畫面內**的物件，畫面外的直接忽略 |
| `animate` | `bool` | `True` | `True` 返回可播放的動畫建構子（要交給 `win.play`）；`False` 立即生效、畫面直接跳過去 |

**返回**：`animate=True` 時返回可播放的動畫建構子，否則返回更新後的取景框。

#### 樣例：auto_zoom

```python
from real_time_manim import (
    BLUE, RED, WHITE, YELLOW,
    DOWN, LEFT, RIGHT, UP,
    Circle, Dot, FadeIn, MovingCameraScene, Square, Text, VGroup,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class AutoZoomAnimDemo(MovingCameraScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        cam = self.camera   #MovingCameraScene 自帶的可移動相機
        group = VGroup(
            Square(color=BLUE).set_stroke(width=4).shift(LEFT * 2.5),   #左邊的方塊
            Circle(color=RED).set_stroke(width=4).shift(RIGHT * 2.5),   #右邊的圓
            Dot(color=YELLOW).shift(DOWN * 2),   #下方的小點
        )   #三個物件一組
        self.add(group)   #把三個物件放進場景
        win.play(cam.auto_zoom(group, margin=0.5), run_time=1.0)   #帶動畫地推近，恰好框住三個物件
        win.play(Wait(0.6))   #停 0.6s
        win.close()   #關閉 RTM 視窗


class AutoZoomNoAnimDemo(MovingCameraScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        cam = self.camera   #MovingCameraScene 自帶的可移動相機
        group = VGroup(
            Square(color=BLUE).set_stroke(width=4).shift(LEFT * 2.5),   #左邊的方塊
            Circle(color=RED).set_stroke(width=4).shift(RIGHT * 2.5),   #右邊的圓
            Dot(color=YELLOW).shift(DOWN * 2),   #下方的小點
        )   #三個物件一組
        self.add(group)   #把三個物件放進場景
        cam.auto_zoom(group, margin=0.5, animate=False)   #animate=False：立即生效，畫面直接跳過去
        win.play(Wait(1.0))   #停 1.0s
        win.close()   #關閉 RTM 視窗


class AutoZoomOnlyDemo(MovingCameraScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        cam = self.camera   #MovingCameraScene 自帶的可移動相機
        sq = Square(color=BLUE).set_stroke(width=4).shift(LEFT * 5)   #很靠左的方塊
        circ = Circle(color=RED).set_stroke(width=4).shift(RIGHT * 2.5)   #右邊的圓
        self.add(sq, circ)   #把方塊和圓放進場景
        win.play(cam.auto_zoom(circ, margin=0.4), run_time=0.8)   #先推近圓圈：方塊出畫
        win.play(cam.auto_zoom([circ, sq], margin=0.4, only_mobjects_in_frame=True), run_time=0.8)   #方塊在畫面外，被忽略：鏡頭不動
        win.play(Wait(0.5))   #停 0.5s
        win.play(cam.auto_zoom([circ, sq], margin=0.4), run_time=0.8)   #不加限制：方塊也算上，鏡頭拉遠
        win.play(Wait(0.5))   #停 0.5s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：影片依次是三段。

- 第一段把三個物件（方塊、圓、小點）打包成一組，`cam.auto_zoom(group, margin=0.5)` 返回一個「把取景框套上去」的動畫，`win.play` 播出來就是平滑推近、外加半單位留白。
- 第二段同一組物件、同一 margin，但 `animate=False`——不返回動畫，呼叫瞬間畫面直接跳到目標取景。
- 第三段講 `only_mobjects_in_frame`：先推近右邊的圓（左邊的方塊被擠出畫面），再對 `[圓, 方塊]` 調 `only_mobjects_in_frame=True`——方塊在畫面外被忽略，鏡頭紋絲不動；最後同樣的呼叫去掉這個限制，方塊也算上，鏡頭拉遠到兩者都裝下。

<video src="../../../zh_CN/01-场景与相机/相机/assets/RTM output/02-MovingCamera-auto_zoom.mp4" controls width="560"></video>

> 提醒：
>
> - `auto_zoom` 返回的是 `frame.animate` 動畫建構子，**必須**交給 `win.play` 播放才會動（`animate=False` 時它直接改好取景框就返回，別再套 play）。
> - `margin` 不是四邊各加一半——它整體加在按比例更擠的那條邊的尺寸上。
> - `only_mobjects_in_frame=True` 的典型用法是「聚焦當前鏡頭裡已有的東西，別為了夠到畫面外的物件亂拉鏡頭」。

---

相關：[Camera](01-Camera.md)、[MovingCameraScene](../專用場景/01-MovingCameraScene.md)、[ZoomedScene](../專用場景/03-ZoomedScene.md)、[Scene 基礎](../場景/01-Scene基礎.md)
