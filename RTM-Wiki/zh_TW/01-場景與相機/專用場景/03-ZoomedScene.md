# ZoomedScene（區域性放大場景）

畫中畫放大場景：`MovingCameraScene` 的子類，內建一臺"放大相機"（`self.zoomed_camera`，本身是 `MovingCamera`）和一個顯示放大結果的小窗（`self.zoomed_display`），`setup()` 階段自動建立這兩個物件。

開啟放大後，小窗裡持續顯示放大相機拍到的畫面——把取景框套到哪個小目標上，哪個目標就在小窗裡變大。RTM 實測整條畫中畫鏈路可用（含 `animate=True` 的入場動畫與手動編排）。

## 引數

### class ZoomedScene

```python
def __init__(self, camera_class: type[Camera] = MultiCamera, zoomed_display_height: float = 3, zoomed_display_width: float = 3, zoomed_display_center: Point3DLike | None = None, zoomed_display_corner: Vector3D = UP + RIGHT, zoomed_display_corner_buff: float = DEFAULT_MOBJECT_TO_EDGE_BUFFER, zoomed_camera_config: dict[str, Any] = {"default_frame_stroke_width": 2, "background_opacity": 1}, zoomed_camera_image_mobject_config: dict[str, Any] = {}, zoomed_camera_frame_starting_position: Point3DLike = ORIGIN, zoom_factor: float = 0.15, image_frame_stroke_width: float = 3, zoom_activated: bool = False, **kwargs: Any) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `camera_class` | `type[Camera]` | `MultiCamera` | 主相機類。**不建議**改：把小窗註冊進主相機靠的是 `MultiCamera` 的 `add_image_mobject_from_camera` |
| `zoomed_display_height` | `float` | `3` | 放大小窗高（螢幕空間，與主畫幅無比例關係）；**能填**任意正數 |
| `zoomed_display_width` | `float` | `3` | 放大小窗寬；**能填**任意正數，樣例 2 用了 `4` |
| `zoomed_display_center` | `Point3DLike \| None` | `None` | 小窗中心座標；`None`（預設）時由 `corner` 定位，一般留空 |
| `zoomed_display_corner` | `Vector3D` | `UP + RIGHT` | 小窗貼在哪個角，**能填** `UP + RIGHT`（右上，預設）、`DOWN + LEFT`（左下）等方向組合 |
| `zoomed_display_corner_buff` | `float` | `DEFAULT_MOBJECT_TO_EDGE_BUFFER`（`0.4`） | 小窗與邊角的間距；**能填**正數，樣例 2 用了 `0.3` |
| `zoomed_camera_config` | `dict` | `{"default_frame_stroke_width": 2, "background_opacity": 1}` | 放大相機（取景框）配置，一般不改 |
| `zoomed_camera_image_mobject_config` | `dict` | `{}` | 小窗影像 `ImageMobject` 的配置，一般留空 |
| `zoomed_camera_frame_starting_position` | `Point3DLike` | `ORIGIN` | 放大取景框初始位置（決定剛開啟時放大哪兒）；可以改，但樣例裡用 `frame.move_to()` 現場挪 |
| `zoom_factor` | `float` | `0.15` | 放大倍數的倒數：取景框尺寸 = 小窗 × `zoom_factor`，**越小放得越大**；**能填** `0.05` ~ `0.5`，樣例對比 `0.15` 與 `0.08` |
| `image_frame_stroke_width` | `float` | `3` | 小窗白色邊框線寬；**能填** `0`（無邊框）~ `6` |
| `zoom_activated` | `bool` | `False` | **不建議手動填**：由 `activate_zooming()` 管理，手動置 `True` 只會跳過註冊步驟直接出錯 |
| `**kwargs` | `Any` | — | 透傳給 `MovingCameraScene.__init__`（取景框等，見 [MovingCameraScene](01-MovingCameraScene.md)） |

> **返回**：無（構造例項）。

#### 樣例：構造引數改動

同一個場景、同一套動畫，只換四個構造引數：預設檔（`0.15`、`3×3`、右上角）和狠檔（`0.08`、`4×2.5`、左下角）。

```python
from real_time_manim import ZoomedScene, Text, VGroup, Dot, \
    UP, DOWN, LEFT, RIGHT, YELLOW, GREEN, RED
from real_time_manim.vulkan_bind import MLWindow, Wait

def make_target():   #一個“小而密”的目標：字小、點也小，不放大看不清
    return VGroup(
        Text("RTM", font_size=22, color=YELLOW),   #很小的標題字
        Dot(radius=0.04, color=GREEN),              #兩個小圓點
        Dot(radius=0.04, color=RED).shift(RIGHT * 0.18),
    ).arrange(DOWN, buff=0.1).shift(LEFT * 2 + DOWN * 0.8)   #擺到畫面左下偏中的位置

class ZoomBase(ZoomedScene):
    LABEL = ""   #子類填本段的標題文字
    KW = {}      #子類填要傳給 ZoomedScene.__init__ 的構造引數

    def __init__(self, **kwargs):
        super().__init__(**self.KW, **kwargs)   #把 “KW” 裡的鍵傳給 ZoomedScene.__init__

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        target = make_target()   #要放大的小目標
        self.add(target)   #放進場景（這時小得看不清）
        cap = Text(self.LABEL, font_size=28, color=YELLOW).to_edge(UP)   #頂部標題顯示當前構造引數
        self.add(cap)   #放進場景（2D 場景裡文字預設就釘在螢幕上）
        self.activate_zooming(animate=False)   #開啟放大：小窗瞬間出現，不播動畫
        self.zoomed_camera.frame.move_to(target)   #把放大鏡的取景框套到目標上
        win.play(Wait(0.8))   #停 0.8s 看放大結果
        win.play(target.animate.shift(RIGHT * 1.2), run_time=1.2)   #目標右移，滑出取景框
        win.play(self.zoomed_camera.frame.animate.move_to(target), run_time=0.8)   #取景框再追過去
        win.play(Wait(0.4))   #停 0.4s 收工
        win.close()   #關閉 RTM 視窗


class ZoomA(ZoomBase):
    LABEL = "zoom_factor=0.15 display 3x3 corner=UP+RIGHT"   #預設一檔：框 15% 大小
    KW = {"zoom_factor": 0.15,
          "zoomed_display_height": 3, "zoomed_display_width": 3,
          "zoomed_display_corner": UP + RIGHT}


class ZoomB(ZoomBase):
    LABEL = "zoom_factor=0.08 display 4x2.5 corner=DOWN+LEFT"   #更狠的一檔：框 8% = 放大約 12 倍
    KW = {"zoom_factor": 0.08,
          "zoomed_display_height": 2.5, "zoomed_display_width": 4,
          "zoomed_display_corner": DOWN + LEFT, "zoomed_display_corner_buff": 0.3}
```

這段程式碼在做什麼：兩段各放一個小到看不清的目標（小字 + 兩個小圓點），`activate_zooming(animate=False)` 讓小窗瞬間出現，再把放大取景框 `move_to` 套到目標上——小窗裡立刻顯示放大的畫面。接著目標右移滑出取景框（小窗裡變空白），取景框再 `animate.move_to` 追過去重新對準。

兩段唯一區別是構造引數：第一段預設檔 `0.15` / `3×3` / 右上角，第二段 `0.08` / `4×2.5` / 左下角貼邊 `0.3`，放大約 12 倍。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/03-ZoomedScene-zoom.mp4" controls width="560"></video>

> 提醒：`zoom_factor` 是"取景框相對小窗"的比例，**越小放得越大**（`0.15` ≈ 6.7 倍、`0.08` ≈ 12.5 倍），不是"放大 0.15 倍"。
>
> 取景框 `self.zoomed_camera.frame` 就是 `MovingCamera` 的取景框，對它 `.animate.move_to(...)` 就能讓放大鏡跟著目標走（先讓目標滑出、再讓框追上，就是取景框在動的證據）。
>
> 小窗寬高跟主畫幅沒有任何比例關係，隨便填；換角只改 `zoomed_display_corner`。

### ZoomedScene.activate_zooming

```python
def activate_zooming(self, animate: bool = False) -> None:
```

啟用放大：把小窗註冊進主相機、置為前景層、`zoom_activated` 置 `True`。之後 `self.zoomed_camera.frame` 才是"放大鏡的取景框"，對它 `animate` 即可選擇放大哪裡。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `animate` | `bool` | `False` | `False`：小窗一幀出現；`True`：先播"鏡頭推進"再播"小窗彈出"兩個入場動畫（內部 `self.play`，RTM 裡先 `self.play = win.play`） |

> **返回**：無。

#### 樣例：`activate_zooming(animate)`改動

同一場景只換 `animate` 一個引數，各跑一段：瞬間出現 vs 帶入場動畫。

```python
from real_time_manim import ZoomedScene, Text, VGroup, Dot, \
    UP, DOWN, LEFT, RIGHT, YELLOW, GREEN, RED
from real_time_manim.vulkan_bind import MLWindow, Wait

def make_target():   #一個“小而密”的目標：字小、點也小，不放大看不清
    return VGroup(
        Text("RTM", font_size=22, color=YELLOW),   #很小的標題字
        Dot(radius=0.04, color=GREEN),              #兩個小圓點
        Dot(radius=0.04, color=RED).shift(RIGHT * 0.18),
    ).arrange(DOWN, buff=0.1).shift(LEFT * 2 + DOWN * 0.8)   #擺到畫面左下偏中的位置

class ZoomActivateBase(ZoomedScene):
    ANIMATE = False   #子類改 True，看小窗的入場動畫
    LABEL = ""        #子類填本段的標題文字

    def __init__(self, **kwargs):
        super().__init__(zoom_factor=0.15, **kwargs)   #兩個類共用同一 zoom_factor，只比 animate

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #animate=True 時 activate_zooming 內部會調 self.play，先接到視窗上
        target = make_target()   #要放大的小目標
        self.add(target)   #放進場景
        cap = Text(self.LABEL, font_size=28, color=YELLOW).to_edge(UP)   #頂部標題顯示 animate 取值
        self.add(cap)   #放進場景
        self.activate_zooming(animate=self.ANIMATE)   #False=小窗瞬間出現；True=先“推進鏡頭”再讓小窗彈出
        self.zoomed_camera.frame.move_to(target)   #把放大鏡的取景框套到目標上
        win.play(Wait(0.8))   #停 0.8s 看放大結果
        win.close()   #關閉 RTM 視窗


class ZoomNoAnim(ZoomActivateBase):
    ANIMATE = False   #小窗直接出現
    LABEL = "activate_zooming(animate=False)"


class ZoomAnim(ZoomActivateBase):
    ANIMATE = True   #播放入場動畫
    LABEL = "activate_zooming(animate=True)"
```

這段程式碼在做什麼：基類把 `zoom_factor` 固定在 `0.15`，只讓子類切換 `ANIMATE`。第一段 `animate=False`：小窗一幀出現，直接把取景框套到目標上就開始放大；第二段 `animate=True`：先播"鏡頭推進"（取景框從全屏縮回放大尺寸），再播"小窗彈出"（小窗從角上展開出來），動畫放完才對準目標。

兩段最終畫面一致，差別只在小窗怎麼登場。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/03-ZoomedScene-activate.mp4" controls width="560"></video>

> 提醒：`animate=True` 時 `activate_zooming` 內部會連播兩個動畫，RTM 裡必須先寫 `self.play = win.play`，否則動畫不播。
>
> `activate_zooming` 之前小窗還沒註冊進主相機，畫面里根本看不到它，所以 `frame.move_to(target)` 一定要放在它**之後**。兩個子類只差一個布林值，可以對照著改 `ANIMATE` 重跑。

### get_zoom_in_animation / get_zoomed_display_pop_out_animation / get_zoom_factor

分別返回"鏡頭推進"動畫、"小窗彈出"動畫，以及當前縮放比；想自行編排入場節奏時用這三件套替代 `activate_zooming(animate=True)`。

```python
def get_zoom_in_animation(self, run_time: float = 2, **kwargs: Any) -> ApplyMethod:
def get_zoomed_display_pop_out_animation(self, **kwargs: Any) -> ApplyMethod:
def get_zoom_factor(self) -> float:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `run_time` | `float` | `2` | 推進動畫時長（僅 `get_zoom_in_animation`，樣例用 `1.2`） |
| `**kwargs` | `Any` | — | 透傳給 `ApplyMethod`（兩個動畫方法都可加，如 `run_time=0.8`） |

> **返回**：兩個動畫方法返回 `ApplyMethod`（交給 `win.play` 播）；`get_zoom_factor` 返回 `float` 縮放比（無引數），實測 `= 取景框高度 ÷ 小窗高度`，與構造引數 `zoom_factor` 一致。

#### 樣例：`get_zoom_in_animation`手動編排

手動完成 `activate_zooming(animate=True)` 內部的三步，節奏完全自己控制，最後列印 `get_zoom_factor()`。

```python
from real_time_manim import ZoomedScene, Text, VGroup, Dot, \
    UP, DOWN, LEFT, RIGHT, YELLOW, GREEN, RED
from real_time_manim.vulkan_bind import MLWindow, Wait

def make_target():   #一個“小而密”的目標：字小、點也小，不放大看不清
    return VGroup(
        Text("RTM", font_size=22, color=YELLOW),   #很小的標題字
        Dot(radius=0.04, color=GREEN),              #兩個小圓點
        Dot(radius=0.04, color=RED).shift(RIGHT * 0.18),
    ).arrange(DOWN, buff=0.1).shift(LEFT * 2 + DOWN * 0.8)   #擺到畫面左下偏中的位置

class ManualZoomDemo(ZoomedScene):
    def __init__(self, **kwargs):
        super().__init__(zoom_factor=0.15, **kwargs)   #預設 0.15 一檔

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #下面手動編排的動畫全走 win.play
        target = make_target()   #要放大的小目標
        self.add(target)   #放進場景

        #手動完成 activate_zooming(animate=True) 的三步，節奏自己編排：
        self.renderer.camera.add_image_mobject_from_camera(self.zoomed_display)   #① 把小窗註冊進主相機
        win.play(self.get_zoom_in_animation(run_time=1.2))   #② “鏡頭推進”：取景框從全屏縮回放大尺寸
        win.play(self.get_zoomed_display_pop_out_animation(run_time=0.8))   #③ “小窗彈出”：從小窗位置展開
        self.add_foreground_mobjects(self.zoomed_camera.frame, self.zoomed_display)   #把取景框和小窗蓋到最上層

        ratio = self.get_zoom_factor()   #縮放比 = 放大取景框高度 / 小窗高度
        print("get_zoom_factor() =", ratio)   #把縮放比打到控制台
        cap = Text("get_zoom_factor() = %.2f" % ratio,   #頂部也顯示一份
                   font_size=28, color=YELLOW).to_edge(UP)
        self.add(cap)   #放進場景
        self.zoomed_camera.frame.move_to(target)   #把放大鏡的取景框套到目標上
        win.play(Wait(0.8))   #停 0.8s 看放大結果
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：把 `activate_zooming(animate=True)` 拆開自己搭 —— ① `self.renderer.camera.add_image_mobject_from_camera(self.zoomed_display)` 把小窗註冊進主相機（這就是 `activate_zooming` 內部的第一件事），② 播 `get_zoom_in_animation(run_time=1.2)` 讓取景框從全屏縮回放大尺寸，③ 播 `get_zoomed_display_pop_out_animation(run_time=0.8)` 讓小窗從角上彈出，再把取景框和小窗 `add_foreground_mobjects` 蓋到最上層。

然後 `get_zoom_factor()` 把縮放比同時打到控制台和螢幕頂部，最後對準目標看放大結果。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/03-ZoomedScene-manual.mp4" controls width="560"></video>

> 提醒：三步順序不能亂 —— 必須先註冊小窗再播兩個動畫，且最後 `add_foreground_mobjects(...)` 把取景框與小窗蓋到最上層，否則場景內容會壓在小窗上面。
>
> `get_zoom_in_animation` 預設 `run_time=2`，手動編排時按節奏傳自己的值。
>
> `get_zoom_factor()` 實測返回 `0.15`，正是構造引數 `zoom_factor` 的值（取景框高度 ÷ 小窗高度）。

---

相關：[MovingCameraScene](01-MovingCameraScene.md)、[MovingCamera](../相機/02-MovingCamera.md)、[Scene 基礎](../場景/01-Scene基礎.md)
