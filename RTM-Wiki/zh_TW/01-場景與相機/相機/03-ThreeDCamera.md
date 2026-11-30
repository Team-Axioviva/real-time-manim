# ThreeDCamera（三維相機）

三維相機：視角記在 5 個 `ValueTracker`（`phi` / `theta` / `focal_distance` / `gamma` / `zoom`）裡，所以既能整體 `set`/`get`，也能對 tracker 直接做動畫；光照、著色、投影方式也歸它管。

視角通常經 `ThreeDScene` 的 `set_camera_orientation` / `move_camera` 設定（詳見 [ThreeDScene](../專用場景/02-ThreeDScene.md)），本頁講相機**自己**的構造引數與方法。

## 引數

### class ThreeDCamera（構造引數）

```python
def __init__(self, focal_distance: float = 20.0, shading_factor: float = 0.2, default_distance: float = 5.0, light_source_start_point: Point3DLike = 9 * DOWN + 7 * LEFT + 10 * OUT, should_apply_shading: bool = True, exponential_projection: bool = False, phi: float = 0, theta: float = -90 * DEGREES, gamma: float = 0, zoom: float = 1, **kwargs: Any) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `focal_distance` | `float` | `20.0` | 焦距；**能填**任意正數，越大透視越平；執行期用 `set_focal_distance` |
| `shading_factor` | `float` | `0.2` | 明暗著色強度；**別填**：0.21 裡只存不用（全庫沒有讀它的程式碼），填多少畫面都不變 |
| `default_distance` | `float` | `5.0` | 預設距離；**別填**：同上，只存不用 |
| `light_source_start_point` | `Point3DLike` | `9*DOWN + 7*LEFT + 10*OUT` | 光源位置；**能填**任意座標——換到對面，立方體明暗就翻面（樣例第 2 段） |
| `should_apply_shading` | `bool` | `True` | 是否對 3D 物件著色；**能填** `True`/`False`，執行期改屬性同樣生效（樣例第 3 段） |
| `exponential_projection` | `bool` | `False` | 用指數投影減少遠處畸變；**能填** `True`/`False`（樣例見 project 小節） |
| `phi` | `float` | `0` | 初始極角（與 Z 軸夾角，弧度）；**能填**弧度（構造傳入即生效，樣例第 1 段） |
| `theta` | `float` | `-90 * DEGREES` | 初始方位角（繞 Z 軸，弧度）；同上 |
| `gamma` | `float` | `0` | 初始自轉角（弧度）；同上 |
| `zoom` | `float` | `1` | 初始縮放倍數；同上 |
| `**kwargs` | `Any` | — | 透傳給 `Camera.__init__`（見 [Camera](01-Camera.md)） |

**返回**：無（構造例項）。

怎麼把構造引數送進去：`Scene` 的 `camera_class` 只收**類**，渲染器建相機用的是 `camera_class()` 無參呼叫——要塞構造引數得用 `functools.partial(ThreeDCamera, ...)` 或子類覆蓋預設值（樣例用的就是 `partial`）。

另外注意區分：`ThreeDScene` 構造裡那個「預設斜視角」引數（`default_angled_camera_orientation_kwargs`）是**只存不用**的（兩引擎渲染出來都是正面視角，見 [ThreeDScene](../專用場景/02-ThreeDScene.md) 頁），別和 `ThreeDCamera` 自己的 `phi`/`theta` 混為一談。

#### 樣例：class ThreeDCamera（構造引數）

```python
from functools import partial

from real_time_manim import (
    BLUE, GREEN, WHITE, YELLOW,
    DEGREES, DOWN, LEFT, ORIGIN, OUT, RIGHT, UP,
    Cube, FadeIn, Text, ThreeDAxes, ThreeDCamera, ThreeDScene,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class CtorAngleDemo(ThreeDScene):
    def __init__(self, **kwargs):
        #“camera_class” 只收類（渲染器內部會無參呼叫它建相機），
        #構造引數要用 functools.partial 包一層才能送進去
        super().__init__(camera_class=partial(ThreeDCamera, phi=70 * DEGREES, theta=-60 * DEGREES), **kwargs)

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.5).set_color(BLUE)   #藍色立方體當參照物
        cap = Text("ctor phi=70 theta=-60 (no set_camera_orientation)", font_size=26, color=YELLOW)   #頂部說明
        self.camera.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上，不隨相機轉動
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, cube, cap)   #把座標軸、立方體、標題放進場景
        win.play(FadeIn(cube), run_time=0.5)   #立方體淡入：視角直接就是斜的
        win.play(Wait(1.2))   #停 1.2s：構造引數裡的初始視角直接生效
        win.close()   #關閉 RTM 視窗


class CtorLightDemo(ThreeDScene):
    def __init__(self, **kwargs):
        #把 “light_source_start_point” 也用 partial 送進構造：光源翻到右上前方
        super().__init__(camera_class=partial(
            ThreeDCamera, light_source_start_point=9 * UP + 7 * RIGHT + 10 * OUT), **kwargs)

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.5).set_color(BLUE)   #藍色立方體當參照物
        cap = Text("ctor light=9U+7R+10O", font_size=30, color=YELLOW)   #頂部說明
        self.camera.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, cube, cap)   #把座標軸、立方體、標題放進場景
        self.set_camera_orientation(phi=70 * DEGREES, theta=-60 * DEGREES)   #視角顯式調回前一段的角度，只比光照
        win.play(FadeIn(cube), run_time=0.5)   #立方體淡入：明暗和前一段相反
        win.play(Wait(1.0))   #停 1.0s
        win.close()   #關閉 RTM 視窗


class CtorShadingDemo(ThreeDScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.5).set_color(BLUE)   #藍色立方體當參照物
        cap = Text("should_apply_shading=True", font_size=30, color=YELLOW)   #頂部說明
        self.camera.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, cube, cap)   #把座標軸、立方體、標題放進場景
        self.set_camera_orientation(phi=70 * DEGREES, theta=-60 * DEGREES)   #視角顯式設好
        win.play(FadeIn(cube), run_time=0.5)   #立方體淡入：各個面深淺不同
        win.play(Wait(0.7))   #停 0.7s
        self.camera.should_apply_shading = False   #關掉著色：所有面變成同一個顏色
        cap.become(Text("should_apply_shading=False", font_size=30, color=YELLOW).to_edge(UP))   #說明文字跟著換
        win.play(Wait(1.0))   #停 1.0s 看清平色
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：三段對比。

- 第 1 段只靠構造引數 `partial(ThreeDCamera, phi=70°, theta=-60°)` 擺出斜視角——**沒有任何** `set_camera_orientation` 呼叫，畫面直接就是斜的，證明 `ThreeDCamera` 的視角構造引數真生效。
- 第 2 段把光源從預設的「左下後」翻到「右上前」（`9*UP + 7*RIGHT + 10*OUT`），視角用顯式呼叫擺回同一角度，只比光照：立方體的明暗面整個翻轉。
- 第 3 段演示 `should_apply_shading`：前半段各個面深淺不同（著色開），中途關掉後所有面變成同一個藍色（平色）。

<video src="../../../zh_CN/01-场景与相机/相机/assets/RTM output/03-ThreeDCamera-ctor.mp4" controls width="560"></video>

> 提醒：
>
> - 抽幀驗證過的結論：`ThreeDCamera` 自己的 `phi`/`theta`/`gamma`/`zoom` 構造引數在 RTM 與 ManimCE 兩個引擎下**都生效**（第 1 段）；真正「只存不用」的是 `ThreeDScene` 那邊的 `default_angled_camera_orientation_kwargs`/`ambient_camera_rotation`。
> - 即便如此，日常還是建議在 `construct` 裡顯式 `self.set_camera_orientation(...)`——不依賴構造鏈路，最直觀也最好改。
> - `shading_factor`/`default_distance` 兩個引數在 0.21 裡是死引數，別費勁調。
> - `MLWindow(960, 540)` 被強制糾正成 1920×1080 屬正常提示。

### ThreeDCamera 視角引數（get_* / set_* / get_value_trackers）

```python
def get_phi(self) -> float:
def get_theta(self) -> float:
def get_gamma(self) -> float:
def get_zoom(self) -> float:
def get_focal_distance(self) -> float:
def set_phi(self, value: float) -> None:
def set_theta(self, value: float) -> None:
def set_gamma(self, value: float) -> None:
def set_zoom(self, value: float) -> None:
def set_focal_distance(self, value: float) -> None:
def get_value_trackers(self) -> list[ValueTracker]:
```

| 引數 / 返回 | 型別 | 說明 |
| --- | --- | --- |
| `value`（五個 `set_*`） | `float` | **能填**任意數：`set_phi`/`set_theta`/`set_gamma` 弧度（配 `DEGREES` 常用），`set_zoom` 倍數，`set_focal_distance` 長度單位；都**立即生效**（無動畫） |
| 五個 `get_*` | `float` | 讀回當前視角，返回 `float` |
| `get_value_trackers()` | `list[ValueTracker]` | 返回 `[phi, theta, focal_distance, gamma, zoom]` 5 個 tracker；對 tracker 做 `animate` 就是帶動畫的視角變化 |

#### 樣例：get_* / set_* / get_value_trackers

```python
from functools import partial

from real_time_manim import (
    BLUE, GREEN, WHITE, YELLOW,
    DEGREES, DOWN, LEFT, ORIGIN, OUT, RIGHT, UP,
    Cube, FadeIn, Text, ThreeDAxes, ThreeDCamera, ThreeDScene,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class ViewZoomDemo(ThreeDScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        cam = self.camera   #ThreeDScene 自帶的 ThreeDCamera
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.5).set_color(BLUE)   #藍色立方體當參照物
        cap = Text("get_phi / get_theta / get_gamma / get_zoom / get_focal_distance", font_size=22, color=YELLOW)   #頂部說明
        cam.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        info = Text("phi=%.2f theta=%.2f gamma=%.2f zoom=%.2f focal=%.1f" % (
            cam.get_phi(), cam.get_theta(), cam.get_gamma(), cam.get_zoom(), cam.get_focal_distance()),
            font_size=24, color=WHITE).next_to(cap, DOWN)   #五個視角引數的讀數
        cam.add_fixed_in_frame_mobjects(info)   #讀數也釘在螢幕上
        self.add(axes, cube, cap, info)   #把座標軸、立方體、標題、讀數放進場景
        self.set_camera_orientation(phi=70 * DEGREES, theta=-60 * DEGREES)   #視角顯式設好
        win.play(FadeIn(cube), run_time=0.5)   #立方體淡入
        cam.set_focal_distance(18.0)   #改焦距：立即生效
        cam.set_zoom(1.15)   #改縮放：立即生效
        info.become(Text("phi=%.2f theta=%.2f gamma=%.2f zoom=%.2f focal=%.1f" % (
            cam.get_phi(), cam.get_theta(), cam.get_gamma(), cam.get_zoom(), cam.get_focal_distance()),
            font_size=24, color=WHITE).next_to(cap, DOWN))   #讀數重新整理
        win.play(Wait(1.2))   #停 1.2s 看清推近後的畫面
        win.close()   #關閉 RTM 視窗


class ViewTrackerDemo(ThreeDScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        cam = self.camera   #ThreeDScene 自帶的 ThreeDCamera
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.5).set_color(BLUE)   #藍色立方體當參照物
        cap = Text("get_value_trackers()[1].animate.set_value(-1.2)", font_size=26, color=YELLOW)   #頂部說明
        cam.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, cube, cap)   #把座標軸、立方體、標題放進場景
        self.set_camera_orientation(phi=70 * DEGREES, theta=-60 * DEGREES)   #視角顯式設好
        trackers = cam.get_value_trackers()   #5 個 ValueTracker：phi、theta、focal_distance、gamma、zoom
        win.play(FadeIn(cube), run_time=0.5)   #立方體淡入
        win.play(trackers[1].animate.set_value(-1.2), run_time=1.0)   #對 theta 的 tracker 做動畫：相機環繞
        win.play(Wait(0.6))   #停 0.6s 收工
        win.close()   #關閉 RTM 視窗


class ViewAngleDemo(ThreeDScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        cam = self.camera   #ThreeDScene 自帶的 ThreeDCamera
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.5).set_color(BLUE)   #藍色立方體當參照物
        cap = Text("set_phi(0.6) / set_gamma(0.25)", font_size=28, color=YELLOW)   #頂部說明
        cam.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, cube, cap)   #把座標軸、立方體、標題放進場景
        self.set_camera_orientation(phi=70 * DEGREES, theta=-60 * DEGREES)   #視角顯式設好
        win.play(FadeIn(cube), run_time=0.5)   #立方體淡入
        cam.set_phi(0.6)   #改極角：立即生效，俯視一些
        cam.set_gamma(0.25)   #改自轉角：立即生效，畫面繞視軸轉動
        win.play(Wait(1.2))   #停 1.2s 看清跳變後的視角
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：三段各演示一類玩法。

- 第 1 段把五個視角引數讀出來打在螢幕上，`set_focal_distance(18.0)` + `set_zoom(1.15)` 兩行**立即**把畫面推近——讀數同步重新整理成 `zoom=1.15 focal=18.0`。
- 第 2 段玩 tracker：`get_value_trackers()` 返回 `[phi, theta, focal_distance, gamma, zoom]` 順序的 5 個 `ValueTracker`，對下標 1 的 theta tracker 做動畫，相機就平滑地繞場景環繞。
- 第 3 段演示瞬時視角跳變：`set_phi(0.6)` 讓鏡頭俯得淺一些、`set_gamma(0.25)` 讓畫面繞視軸滾轉，兩行都是一步到位、沒有過渡動畫。

<video src="../../../zh_CN/01-场景与相机/相机/assets/RTM output/03-ThreeDCamera-view.mp4" controls width="560"></video>

> 提醒：
>
> - `set_*` 全是瞬間跳變，想要平滑過渡要麼對 tracker 做 `animate`（第 2 段），要麼用 `ThreeDScene` 的 `move_camera`（見 [ThreeDScene](../專用場景/02-ThreeDScene.md) 頁）。
> - tracker 就是普通 `ValueTracker`，也可以塞進 `AnimationGroup` 和別的動畫並排播。
> - 角度一律是弧度——手寫 `0.6` 也好，`70 * DEGREES` 也好，都是弧度值。

### ThreeDCamera.add_fixed_in_frame_mobjects / add_fixed_orientation_mobjects

```python
def add_fixed_in_frame_mobjects(self, *mobjects: Mobject) -> None:
def remove_fixed_in_frame_mobjects(self, *mobjects: Mobject) -> None:
def add_fixed_orientation_mobjects(self, *mobjects: Mobject, use_static_center_func: bool = False, center_func: Callable[[], Point3D] | None = None) -> None:
def remove_fixed_orientation_mobjects(self, *mobjects: Mobject) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `*mobjects` | `Mobject` | — | 要固定（或解除固定）的物件 |
| `use_static_center_func` | `bool` | `False` | 僅 `add_fixed_orientation_mobjects`：把旋轉中心定死為呼叫時刻的中心（省每幀一次 `get_center` 計算） |
| `center_func` | `Callable[[], Point3D] \| None` | `None` | 僅 `add_fixed_orientation_mobjects`：自定義朝向鎖定的旋轉中心 |

**返回**：均無返回。`add_fixed_in_frame_mobjects` 把物件**釘在螢幕上**（位置和朝向都鎖死，相機怎麼轉它都不動，適合 3D 場景裡的標題、公式）；`add_fixed_orientation_mobjects` 只鎖**朝向**（物件仍待在 3D 空間裡跟著透視走，但不會像普通 3D 物件那樣整個翻過去）；`remove_*` 解除。

#### 樣例：add_fixed_in_frame_mobjects / add_fixed_orientation_mobjects

```python
from functools import partial

from real_time_manim import (
    BLUE, GREEN, WHITE, YELLOW,
    DEGREES, DOWN, LEFT, ORIGIN, OUT, RIGHT, UP,
    Cube, FadeIn, Text, ThreeDAxes, ThreeDCamera, ThreeDScene,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class FixedDemo(ThreeDScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #move_camera 內部會調 self.play，先接到視窗上
        cam = self.camera   #ThreeDScene 自帶的 ThreeDCamera
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.2).set_color(BLUE)   #藍色立方體當參照物
        title = Text("fixed_in_frame", font_size=34, color=YELLOW)   #演示螢幕釘扎的標題
        tag = Text("fixed_orientation", font_size=26, color=GREEN)   #演示朝向鎖定的標籤
        tag.next_to(cube, UP)   #標籤擺在立方體上方的 3D 空間裡
        cam.add_fixed_in_frame_mobjects(title)   #標題：位置和朝向都鎖死在螢幕上
        title.to_edge(UP)   #標題挪到畫面頂端
        cam.add_fixed_orientation_mobjects(tag)   #標籤：只鎖朝向，位置仍在 3D 空間
        self.add(axes, cube, tag, title)   #把四個物件放進場景：相機的 add_fixed_* 只登記繪製方式，不替你 add
        self.set_camera_orientation(phi=65 * DEGREES, theta=-50 * DEGREES)   #視角顯式設好
        win.play(Wait(0.8))   #停 0.8s 看清兩個物件的位置
        self.move_camera(theta=-140 * DEGREES, run_time=1.6)   #環繞 90°：標題紋絲不動，標籤跟著立方體在畫面裡移動
        win.play(Wait(0.4))   #停 0.4s
        cam.remove_fixed_in_frame_mobjects(title)   #解除螢幕釘扎
        cam.remove_fixed_orientation_mobjects(tag)   #解除朝向鎖定
        self.move_camera(theta=-190 * DEGREES, run_time=1.4)   #再環繞一次：兩個物件都變成普通 3D 物件
        win.play(Wait(0.4))   #停 0.4s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：立方體上方 3D 空間裡放一個綠色標籤、螢幕頂端釘一個黃色標題，然後 `move_camera` 環繞 90°：標題紋絲不動、標籤跟著立方體在畫面裡移動但保持朝向不翻倒。

接著 `remove_fixed_*` 解除兩者的鎖定，再環繞一次——這回兩個文字都變成普通 3D 物件，跟著視角一起歪過去。鎖定與否的差別一目瞭然。

<video src="../../../zh_CN/01-场景与相机/相机/assets/RTM output/03-ThreeDCamera-fixed.mp4" controls width="560"></video>

> 提醒：
>
> - **相機的 `add_fixed_*` 只登記繪製方式，不會替你把物件加進場景**——忘了 `self.add` 它就整個不出現（樣例特意把標題也放進 `self.add` 就是這個原因）；`ThreeDScene` 也有同名的場景方法，那版會順手替你 `add`，兩個入口二選一。
> - 朝向鎖定的物件位置仍在 3D 空間，透視斜切會讓它看著有點歪，這是正常現象。

### ThreeDCamera.project_point / project_points

```python
def project_point(self, point: Point3D) -> Point3D:
def project_points(self, points: Point3D_Array) -> Point3D_Array:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `point` / `points` | `Point3D` / `Point3D_Array` | — | 要投影的 3D 點（單個座標或座標陣列） |

**返回**：按**當前視角**投影后的螢幕座標（`[x, y, z]` 陣列；`project_points` 返回逐行一組）。常用於把 3D 位置換算成螢幕座標做標註。

#### 樣例：project_point / project_points、exponential_projection

```python
from functools import partial

from real_time_manim import (
    BLUE, GREEN, WHITE, YELLOW,
    DEGREES, DOWN, LEFT, ORIGIN, OUT, RIGHT, UP,
    Cube, FadeIn, Text, ThreeDAxes, ThreeDCamera, ThreeDScene,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class ProjectDemo(ThreeDScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        cam = self.camera   #ThreeDScene 自帶的 ThreeDCamera
        axes = ThreeDAxes()   #預設的三維座標軸
        cap = Text("project_point(ORIGIN) / project_points([ORIGIN, RIGHT, UP])", font_size=22, color=YELLOW)   #頂部說明
        cam.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, cap)   #把座標軸和標題放進場景
        self.set_camera_orientation(phi=70 * DEGREES, theta=-60 * DEGREES)   #視角顯式設好
        p1 = cam.project_point(ORIGIN)   #原點的投影座標
        pts = cam.project_points([ORIGIN, RIGHT, UP])   #三個點的投影座標
        info = Text("origin=(%.2f, %.2f)  right=(%.2f, %.2f)  up=(%.2f, %.2f)" % (
            p1[0], p1[1], pts[1][0], pts[1][1], pts[2][0], pts[2][1]),
            font_size=24, color=WHITE).next_to(cap, DOWN)   #投影結果上屏
        cam.add_fixed_in_frame_mobjects(info)   #讀數釘在螢幕上
        self.add(info)   #把讀數放進場景
        win.play(Wait(1.2))   #停 1.2s 看清投影數值
        win.close()   #關閉 RTM 視窗


class ExponentialDemo(ThreeDScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        cam = self.camera   #ThreeDScene 自帶的 ThreeDCamera
        axes = ThreeDAxes()   #預設的三維座標軸
        near = Cube(side_length=1.2).set_color(BLUE)   #近處的立方體
        far = Cube(side_length=1.2).set_color(GREEN).shift(DOWN * 2.5 + RIGHT * 2.5)   #遠處的立方體
        cap = Text("exponential_projection=False", font_size=28, color=YELLOW)   #頂部說明
        cam.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, near, far, cap)   #把座標軸、兩個立方體、標題放進場景
        self.set_camera_orientation(phi=70 * DEGREES, theta=-60 * DEGREES)   #視角顯式設好
        cam.set_focal_distance(6.0)   #焦距拉近：透視變強，才看得出兩種投影的區別
        win.play(FadeIn(near, far), run_time=0.5)   #兩個立方體淡入
        win.play(Wait(0.8))   #停 0.8s 看普通投影
        cam.exponential_projection = True   #切到指數投影：遠處物體不再被過度放大
        cap.become(Text("exponential_projection=True", font_size=28, color=YELLOW).to_edge(UP))   #說明文字跟著換
        win.play(Wait(1.0))   #停 1.0s 對比
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：第 1 段把原點和 `RIGHT`、`UP` 兩個單位向量投影成螢幕座標打到螢幕上——注意投影是按**當前視角**算的，所以在擺好斜視角之後再問才有意義。

第 2 段把焦距拉到 6.0 強化透視，前半段是普通投影（線性透視，遠處的綠方塊被放大得很誇張），中途把 `exponential_projection` 切成 `True`，遠處物體立刻縮回正常大小——這就是兩種投影公式的差別。

<video src="../../../zh_CN/01-场景与相机/相机/assets/RTM output/03-ThreeDCamera-project.mp4" controls width="560"></video>

> 提醒：
>
> - `project_*` 返回的是當前投影矩陣下的座標，視角一轉數值就變——讀數和畫面永遠對得上。
> - `exponential_projection` 執行期賦值即生效，焦距越小（透視越強）兩種投影的差別越明顯；預設線性投影就夠用，超廣角深景再考慮指數投影。

### ThreeDCamera.capture_mobjects

```python
def capture_mobjects(self, mobjects: Iterable[Mobject], **kwargs: Any) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobjects` | `Iterable[Mobject]` | — | 要捕獲的物件 |
| `**kwargs` | `Any` | — | 透傳給 `get_mobjects_to_display` |

**返回**：無。上游語義：先按當前視角重新整理旋轉矩陣，再把物件「拍」進相機的畫素陣列。

**無影片**：這是 Cairo 畫素捕獲管線的入口，RTM 走 Vulkan 向量渲染、沒有可拍的畫素陣列，同 [Camera](01-Camera.md) 頁的 `capture_*` 一族。

其餘低頻方法裡，`get_rotation_matrix`（當前 3×3 旋轉矩陣）和上面的 `project_*` 都是純計算、隨時可用；`add_fixed_*` 見對應小節。

---

相關：[ThreeDScene](../專用場景/02-ThreeDScene.md)、[Camera](01-Camera.md)、[MovingCamera](02-MovingCamera.md)、[Scene 基礎](../場景/01-Scene基礎.md)
