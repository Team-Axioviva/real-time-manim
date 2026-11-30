# ThreeDScene（三維場景）

三維視角控制場景：給 `Scene` 換上 `ThreeDCamera`，可以隨時改視角（`phi` / `theta` / `gamma`）、縮放（`zoom`）、換畫面中心，還有環境旋轉、3D 錯覺晃動、把物件釘在螢幕上的 fixed 系列，以及加強版子場景 `SpecialThreeDScene`。角度一律是**弧度**（`70 * DEGREES` 才是 70°）。

RTM 下這些能力全部渲染實測可用；注意兩個"視角類"構造引數都只是存起來、不會自己生效（詳見樣例 1）。

## 引數

### class ThreeDScene

```python
def __init__(self, camera_class: type[ThreeDCamera] = ThreeDCamera, ambient_camera_rotation: dict | None = None, default_angled_camera_orientation_kwargs: dict | None = None, **kwargs: Any) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `camera_class` | `type[ThreeDCamera]` | `ThreeDCamera` | 相機類。**能填**：`ThreeDCamera`（預設）；**不建議**換成別的 —— 下面所有 `phi`/`theta`/`gamma`/`zoom` 都靠 `ThreeDCamera` 的屬性工作 |
| `ambient_camera_rotation` | `dict \| None` | `None` | **存而不用**：形如 `{"theta": 0.15}`，上游只把它掛到 `self.ambient_camera_rotation`，全庫沒有任何地方讀它，實測畫面紋絲不動；要轉請在 `construct` 裡調 `begin_ambient_camera_rotation()`（樣例 3） |
| `default_angled_camera_orientation_kwargs` | `dict \| None` | `{"phi": 70*DEGREES, "theta": -135*DEGREES}` | **只存不用**：同樣先存起來，只有調 `set_to_default_angled_camera_orientation()` 才會被讀取並應用（樣例 1）；想直接擺角度用 `set_camera_orientation` |
| `**kwargs` | `Any` | — | 透傳給 `Scene.__init__`（`random_seed` 等，含義見 [Scene 基礎](../場景/01-Scene基礎.md)） |

> **返回**：無（構造例項）。

配套方法（唯一會讀 `default_angled_camera_orientation_kwargs` 的地方）：

```python
def set_to_default_angled_camera_orientation(self, **kwargs: Any) -> None:
```

把存著的斜視角字典（`kwargs` 可現場覆蓋，如 `set_to_default_angled_camera_orientation(phi=60 * DEGREES)`）交給 `set_camera_orientation` 應用；**返回**：無。

#### 樣例：構造引數改動

什麼都不傳時的起始視角其實是**正面**（`phi=0°`、`theta=0°`，經典斜角並不會自動出現）。兩個視角類構造引數都只存不用 —— `default_angled_camera_orientation_kwargs` 要等 `set_to_default_angled_camera_orientation()` 才應用，`ambient_camera_rotation` 上游根本沒人讀。

```python
from real_time_manim import ThreeDScene, ThreeDAxes, Cube, Text, FadeIn, \
    BLUE, YELLOW, UP, DEGREES
from real_time_manim.vulkan_bind import MLWindow, Wait

def say(cap, text):   #瞬間換掉頂部說明文字，不佔動畫時間
    cap.become(Text(text, font_size=30, color=YELLOW).to_edge(UP))

class CtorDefault(ThreeDScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.5).set_color(BLUE)   #一個藍色立方體當參照物
        cap = Text("", font_size=30, color=YELLOW)   #頂部說明文字（內容後面換）
        self.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上，視角怎麼轉都正對觀眾
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, cube, cap)   #把座標軸、立方體、標題放進場景
        say(cap, "default phi=0° theta=0°")   #什麼都不傳：起始就是正面視角
        win.play(FadeIn(cube), run_time=0.5)   #立方體淡入
        win.play(Wait(1.4))   #停 1.4s 看清預設視角
        self.set_to_default_angled_camera_orientation()   #應用存著的預設斜視角 {phi:70°, theta:-135°}
        say(cap, "set_to_default_angled_camera_orientation()")
        win.play(Wait(1.6))   #跳到 manim 經典斜視角
        win.close()   #關閉 RTM 視窗


class CtorAngled(ThreeDScene):
    def __init__(self, **kwargs):
        #構造引數只被存進 self.default_angled_camera_orientation_kwargs，沒人主動用它
        super().__init__(
            default_angled_camera_orientation_kwargs=
            {"phi": 60 * DEGREES, "theta": -45 * DEGREES}, **kwargs)

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.5).set_color(BLUE)   #一個藍色立方體當參照物
        cap = Text("", font_size=30, color=YELLOW)   #頂部說明文字（內容後面換）
        self.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, cube, cap)   #把座標軸、立方體、標題放進場景
        say(cap, "ctor kwarg stored ... view unchanged")   #傳了構造引數，但沒人讀它
        win.play(FadeIn(cube), run_time=0.5)   #立方體淡入
        win.play(Wait(1.4))   #仍是正面視角：光傳參不生效
        self.set_to_default_angled_camera_orientation()   #調這個方法才讀取並應用
        say(cap, "set_to_default_angled_camera_orientation()")
        win.play(Wait(1.6))   #這次跳到自定義的 phi=60° theta=-45°
        win.close()   #關閉 RTM 視窗


class CtorAmbient(ThreeDScene):
    def __init__(self, **kwargs):
        #構造引數同樣只被存進 self.ambient_camera_rotation，全庫沒人讀它（上游如此）
        super().__init__(ambient_camera_rotation={"theta": 0.15}, **kwargs)

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.5).set_color(BLUE)   #一個藍色立方體當參照物
        cap = Text("", font_size=30, color=YELLOW)   #頂部說明文字（內容後面換）
        self.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, cube, cap)   #把座標軸、立方體、標題放進場景
        self.set_camera_orientation(phi=65 * DEGREES, theta=-90 * DEGREES)   #先擺個斜視角，才看得出轉不轉
        say(cap, "ambient_camera_rotation ... no effect")
        win.play(FadeIn(cube), run_time=0.5)   #立方體淡入
        win.play(Wait(1.5))   #畫面紋絲不動：這個引數沒人讀
        self.begin_ambient_camera_rotation(rate=0.15)   #要用環境旋轉只能調方法
        say(cap, "begin_ambient_camera_rotation(rate=0.15)")
        win.play(Wait(1.5))   #現在開始轉
        self.stop_ambient_camera_rotation()   #停住
        win.play(Wait(0.3))   #停 0.3s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：三段連著講構造引數。

- 第一段什麼都不傳，起始就是正面視角，再調 `set_to_default_angled_camera_orientation()` 跳到存著的經典斜視角（70° / -135°）。
- 第二段構造時傳自定義的 `{phi: 60°, theta: -45°}`，畫面**依舊不動**（光傳參沒人用），直到同一個方法被呼叫才跳到自定義角度。
- 第三段傳 `ambient_camera_rotation={"theta": 0.15}` 後畫面紋絲不動，改調 `begin_ambient_camera_rotation()` 才開始轉 —— 用對照證明兩個引數都是"存而不用"。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/02-ThreeDScene-ctor.mp4" controls width="560"></video>

> 提醒：構造引數傳了不生效是上游 `manim` 0.21 的既有行為，命令列渲染和 RTM 完全一致，不是 RTM 的問題。
>
> 日常想擺斜視角，最直接是在 `construct` 裡 `set_camera_orientation(phi=70 * DEGREES, theta=-135 * DEGREES)`；`default_angled_camera_orientation_kwargs` 的用途是"預設一檔，後面隨時一鍵調回"。
>
> `ambient_camera_rotation` 這個引數可以直接忽略，環境旋轉的正路是樣例 3 的 `begin_ambient_camera_rotation()`。

### set_camera_orientation / move_camera

`set_camera_orientation` **瞬間**設定視角（不帶動畫、一幀跳變）；`move_camera` **帶動畫地**移動（內部會 `self.play(...)`，RTM 裡必須先 `self.play = win.play`）。兩者引數含義相同，都傳 `None` 的引數保持不變。

```python
def set_camera_orientation(self, phi: float | None = None, theta: float | None = None, gamma: float | None = None, zoom: float | None = None, focal_distance: float | None = None, frame_center: Mobject | Sequence[float] | None = None, **kwargs: Any) -> None:
def move_camera(self, phi: float | None = None, theta: float | None = None, gamma: float | None = None, zoom: float | None = None, focal_distance: float | None = None, frame_center: Mobject | Sequence[float] | None = None, added_anims: Iterable[Animation] = [], **kwargs: Any) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `phi` | `float \| None` | `None`（不改） | 極角（弧度）：`0` = 正面俯視，`70 * DEGREES` ≈ 經典斜視角；**能填**任意弧度 |
| `theta` | `float \| None` | `None`（不改） | 方位角（弧度）：繞豎直軸轉多少，經典值 `-135 * DEGREES` |
| `gamma` | `float \| None` | `None`（不改） | 自轉角（弧度）：畫面繞視軸"歪頭"；**不建議**給太大，文字會倒過來 |
| `zoom` | `float \| None` | `None`（不改，即 `1.0`） | 縮放倍數：`>1` 推近、`<1` 拉遠；**能填**常用 `0.5` ~ `3`，太大會只剩黑屏 |
| `focal_distance` | `float \| None` | `None`（不改） | 焦距（透視強度），一般留空，和 `zoom` 配合時才調 |
| `frame_center` | `Mobject \| Sequence[float] \| None` | `None`（畫面正中） | 畫面中心挪到某個物件或座標，**能填** mobject 或 `[x, y, z]` |
| `added_anims` | `Iterable[Animation]` | `[]` | 僅 `move_camera`：與鏡頭運動**同時**播放的其它動畫 |
| `**kwargs` | `Any` | — | 僅 `move_camera`：透傳給 `self.play`（如 `run_time=1.2`）；`set_camera_orientation` 沒有動畫，傳了也沒用 |

> **返回**：無。

#### 樣例：`set_camera_orientation` / `move_camera`改動

`set_camera_orientation` 一步到位、`move_camera` 平滑繞過去；一個樣例連著演示 `phi`/`theta` → `gamma` → `zoom` → `frame_center` 五個入口，最後一步全部復位。

```python
from real_time_manim import ThreeDScene, ThreeDAxes, Cube, Text, \
    BLUE, YELLOW, UP, ORIGIN, DEGREES
from real_time_manim.vulkan_bind import MLWindow, Wait

def say(cap, text):   #瞬間換掉頂部說明文字，不佔動畫時間
    cap.become(Text(text, font_size=30, color=YELLOW).to_edge(UP))

class OrientationDemo(ThreeDScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #move_camera 內部會調 self.play，先接到視窗上
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.5).set_color(BLUE)   #藍色立方體當參照物
        cap = Text("", font_size=30, color=YELLOW)   #頂部說明文字（內容後面換）
        self.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, cube, cap)   #把三個物件放進場景

        say(cap, "set_camera_orientation phi=30° theta=-60°")
        self.set_camera_orientation(phi=30 * DEGREES, theta=-60 * DEGREES)   #瞬間跳到新視角，沒有動畫
        win.play(Wait(0.8))   #停 0.8s 看清結果

        say(cap, "move_camera phi=70° theta=-45°")
        self.move_camera(phi=70 * DEGREES, theta=-45 * DEGREES, run_time=1.2)   #帶動畫地繞到新 phi/theta
        win.play(Wait(0.3))   #停 0.3s

        say(cap, "move_camera gamma=25°")
        self.move_camera(gamma=25 * DEGREES, run_time=0.8)   #畫面繞視軸自轉 25°
        win.play(Wait(0.3))   #停 0.3s

        say(cap, "move_camera zoom=1.8")
        self.move_camera(zoom=1.8, run_time=0.8)   #推近到 1.8 倍
        win.play(Wait(0.3))   #停 0.3s

        say(cap, "move_camera frame_center=cube")
        self.move_camera(frame_center=cube, run_time=0.8)   #把畫面中心挪到立方體上
        win.play(Wait(0.6))   #停 0.6s

        say(cap, "set_camera_orientation 全部復位")
        self.set_camera_orientation(phi=70 * DEGREES, theta=-135 * DEGREES,   #一步復位 phi/theta/gamma/zoom
                                    gamma=0, zoom=1, frame_center=ORIGIN)
        win.play(Wait(0.5))   #停 0.5s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：先用 `set_camera_orientation` 一幀跳到 `phi=30°` 的俯視角，再用 `move_camera` 平滑繞到 `70°/-45°`，接著同一條 `move_camera` 依次演示三個"區域性"引數：`gamma` 讓畫面歪 25°、`zoom=1.8` 推近、`frame_center=cube` 把畫面中心挪到立方體上（前兩步不動中心、這一步不動縮放）。

最後用一個 `set_camera_orientation` 把 `phi`/`theta`/`gamma`/`zoom`/`frame_center` 五項一次性復位，鏡頭回到經典斜視角全景。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/02-ThreeDScene-camera.mp4" controls width="560"></video>

> 提醒：`set_camera_orientation` 沒有動畫（一幀跳變），要平滑過渡就用 `move_camera`。`move_camera` 內部會調 `self.play`，在 RTM 裡必須先寫 `self.play = win.play`，否則鏡頭不動。角度都按弧度算，寫 `25 * DEGREES` 才是 25°。
>
> 復位時 `frame_center=ORIGIN` 別忘了 —— 只寫 `phi/theta` 的話，之前挪走的畫面中心還在。
>
> 另外：`zoom` **構造引數**一直生效，但執行時的 `move_camera(zoom=…)` / `set_zoom` 到 2026-10-17 才在 RTM 裡真正起作用（此前 `camera_state` 讀的是 `ThreeDCamera` 只寫一次的死屬性 `camera.zoom`，而動畫驅動的是 `zoom_tracker`／`get_zoom`），因此本段的 `zoom=1.8` 推近當時是無效的；修復後本條。

### begin/stop_ambient_camera_rotation、begin/stop_3dillusion_camera_rotation

環境旋轉繞軸勻速轉動（負值反向），轉動只在"播放中"前進，配合 `Wait` 就是常見的環繞轉場；3D 錯覺旋轉在當前視角附近小幅晃動，製造立體感。

```python
def begin_ambient_camera_rotation(self, rate: float = 0.02, about: str = "theta") -> None:
def stop_ambient_camera_rotation(self, about: str = "theta") -> None:
def begin_3dillusion_camera_rotation(self, rate: float = 1, origin_phi: float | None = None, origin_theta: float | None = None) -> None:
def stop_3dillusion_camera_rotation(self) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `rate` | `float` | `0.02`（錯覺旋轉 `1`） | 每秒轉的弧度 / 晃動速率；**能填**任意實數，樣例用 `0.15`、`0.2`；負值反向 |
| `about` | `str` | `"theta"` | 轉哪根軸：`"theta"`（繞豎直軸環繞）、`"phi"`（俯仰）、`"gamma"`（自轉）三選一 |
| `origin_phi` | `float \| None` | `None`（取當前值） | 錯覺晃動圍繞的極角，一般留空 |
| `origin_theta` | `float \| None` | `None`（取當前值） | 錯覺晃動圍繞的方位角，一般留空 |

> **返回**：無（`stop_*` 與 `begin_*` 的 `about` 必須成對）。

#### 樣例：環境旋轉 / 3D 錯覺改動

環境旋轉勻速繞軸，轉的時候畫面必須在"播放中"（RTM 裡就是 `win.play(Wait(...))` 期間）；3D 錯覺在當前視角附近小幅晃動。

```python
from real_time_manim import ThreeDScene, ThreeDAxes, Cube, Text, \
    BLUE, YELLOW, UP, DEGREES
from real_time_manim.vulkan_bind import MLWindow, Wait

def say(cap, text):   #瞬間換掉頂部說明文字，不佔動畫時間
    cap.become(Text(text, font_size=30, color=YELLOW).to_edge(UP))

class RotationDemo(ThreeDScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #場景方法內部會調 self.play，先接到視窗上
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.5).set_color(BLUE)   #藍色立方體當參照物
        cap = Text("", font_size=30, color=YELLOW)   #頂部說明文字（內容後面換）
        self.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, cube, cap)   #把三個物件放進場景
        self.set_camera_orientation(phi=60 * DEGREES, theta=-90 * DEGREES)   #先擺好一個斜視角

        say(cap, "ambient rate=0.15 about=theta")
        self.begin_ambient_camera_rotation(rate=0.15, about="theta")   #繞豎直軸勻速環繞，每秒 0.15 弧度
        win.play(Wait(1.6))   #旋轉期間一直 wait，畫面持續轉動
        self.stop_ambient_camera_rotation()   #停住（about 要和 begin 時一致）

        say(cap, "ambient rate=0.2 about=phi")
        self.begin_ambient_camera_rotation(rate=0.2, about="phi")   #改繞極角方向轉
        win.play(Wait(1.6))   #旋轉期間一直 wait
        self.stop_ambient_camera_rotation(about="phi")   #停住

        say(cap, "3dillusion rate=1")
        self.begin_3dillusion_camera_rotation(rate=1)   #在當前視角附近小幅晃動，造立體感
        win.play(Wait(1.6))   #晃動期間一直 wait
        self.stop_3dillusion_camera_rotation()   #停住
        win.play(Wait(0.3))   #停 0.3s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：先把鏡頭擺到斜視角，然後開三段旋轉：第一段繞豎直軸（`about="theta"`）勻速環繞 1.6 秒後停；第二段換 `about="phi"` 俯仰方向再轉 1.6 秒，`stop` 時把同樣的 `about` 傳回去；第三段開 3D 錯覺旋轉（`rate=1`），畫面在當前視角附近小幅晃動出立體感，最後停住收工。

整個過程中頂部標題因為被釘在螢幕上，始終正對觀眾不動。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/02-ThreeDScene-rotation.mp4" controls width="560"></video>

> 提醒：`stop_*` 的 `about` 要和 `begin_*` 時一致（`theta` 和 `phi` 各停各的，寫錯會停不掉）。
>
> 旋轉只在"播放中"前進，RTM 裡就是 `win.play(Wait(1.6))` 這類等待期間在轉 —— 別換成不進播放迴圈的寫法。構造引數 `ambient_camera_rotation` 沒有這個效果（見樣例 1），要轉必須調方法。

### add/remove_fixed_in_frame_mobjects、add/remove_fixed_orientation_mobjects

`add_fixed_in_frame_mobjects` 把物件"釘"在螢幕上（位置和朝向都鎖死，相機怎麼轉它都不動，適合 3D 場景裡的標題、公式）；`add_fixed_orientation_mobjects` 只鎖**朝向**（文字始終正對鏡頭，但位置仍在 3D 空間裡、會跟著相機透視平移）；`remove_*` 解除對應鎖定。

```python
def add_fixed_in_frame_mobjects(self, *mobjects: Mobject) -> None:
def remove_fixed_in_frame_mobjects(self, *mobjects: Mobject) -> None:
def add_fixed_orientation_mobjects(self, *mobjects: Mobject, **kwargs: Any) -> None:
def remove_fixed_orientation_mobjects(self, *mobjects: Mobject) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `*mobjects` | `Mobject` | — | 要釘住（或解除）的物件，可一次傳多個 |
| `**kwargs` | `Any` | — | 僅 `add_fixed_orientation_mobjects`：`use_static_center_func: bool`、`center_func: Callable`，控制朝向鎖定的中心點演算法，一般留空 |

> **返回**：無。

#### 樣例：`add_fixed_in_frame_mobjects`改動

同一個場景裡放兩個物件：標題用 `fixed_in_frame`（位置+朝向全鎖），標籤用 `fixed_orientation`（只鎖朝向）；環繞一週後解除，兩者立刻變回普通 3D 物件。

```python
from real_time_manim import ThreeDScene, ThreeDAxes, Cube, Text, \
    BLUE, GREEN, YELLOW, UP, DEGREES
from real_time_manim.vulkan_bind import MLWindow, Wait

class FixedDemo(ThreeDScene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #move_camera 內部會調 self.play，先接到視窗上
        axes = ThreeDAxes()   #預設的三維座標軸
        cube = Cube(side_length=1.2).set_color(BLUE)   #藍色立方體當參照物
        title = Text("fixed_in_frame", font_size=34, color=YELLOW)   #演示螢幕釘扎的標題
        tag = Text("fixed_orientation", font_size=26, color=GREEN)   #演示朝向鎖定的標籤
        tag.next_to(cube, UP)   #標籤擺在立方體上方的 3D 空間裡
        self.add_fixed_in_frame_mobjects(title)   #標題：位置和朝向都鎖死在螢幕上
        title.to_edge(UP)   #標題挪到畫面頂端
        self.add_fixed_orientation_mobjects(tag)   #標籤：只鎖朝向，位置仍在 3D 空間
        self.add(axes, cube, tag)   #把座標軸、立方體、標籤放進場景（標題已被釘扎）
        self.set_camera_orientation(phi=65 * DEGREES, theta=-50 * DEGREES)   #擺好斜視角
        win.play(Wait(0.8))   #停 0.8s 看清兩個物件的位置

        self.move_camera(theta=-140 * DEGREES, run_time=1.6)   #環繞 90°：標題紋絲不動，標籤跟著立方體在畫面裡移動
        win.play(Wait(0.4))   #停 0.4s

        self.remove_fixed_in_frame_mobjects(title)   #解除螢幕釘扎
        self.remove_fixed_orientation_mobjects(tag)   #解除朝向鎖定
        self.move_camera(theta=-190 * DEGREES, run_time=1.4)   #再環繞一次：兩個物件都變成普通 3D 物件，跟著視角一起歪
        win.play(Wait(0.4))   #停 0.4s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：先擺好斜視角看兩個物件的初始狀態 —— 黃色標題貼在螢幕頂端，綠色標籤懸在立方體上方的 3D 空間裡。

第一次 `move_camera` 環繞 90°：標題紋絲不動（釘死了），標籤卻跟著立方體在畫面裡挪了位置（因為它的位置還在 3D 空間）。然後把兩種鎖定都解除，第二次環繞時兩者都變成普通 3D 物件，跟著視角一起歪、一起轉到背面去。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/02-ThreeDScene-fixed.mp4" controls width="560"></video>

> 提醒：`add_fixed_in_frame_mobjects` 會把物件**直接加進場景**，不用再 `self.add(...)`（樣例裡標題沒出現在 `self.add` 的引數裡，就是這個原因）；`remove_*` 只解除鎖定，物件仍留在場景中。
>
> 想讓文字"始終正對鏡頭但還能被透視推著走"（如貼著物件的標註）用 `fixed_orientation`，想完全靜止（標題、字幕）用 `fixed_in_frame`。

### class SpecialThreeDScene

`ThreeDScene` 的加強版：預設開著色與指數投影，並帶一套 3D 座標軸、球體的預設引數。

配套方法：`get_axes()` 生成 3D 座標軸、`get_sphere(**kwargs)` 生成球體、`get_default_camera_position()` 返回預設視角 dict、`set_camera_to_default_position()` 把相機設回預設斜視角。

> 上游 `manim` 0.21 在這個子類上有**三處 bug**（構造期讀 `self.renderer`、預設 `three_d_axes_config` 含已刪除的 `tick_frequency`、`get_axes` 用已刪除的 `axis.tick_marks`），原樣繼承在命令列渲染下同樣崩潰。
>
> 樣例裡給出三處繞法，照抄即可正常出片。

```python
def __init__(self, cut_axes_at_radius: bool = True, camera_config: dict = {"should_apply_shading": True, "exponential_projection": True}, three_d_axes_config: dict = {...}, sphere_config: dict = {"radius": 2, "resolution": (24, 48)}, default_angled_camera_position: dict = {"phi": 70 * DEGREES, "theta": -110 * DEGREES}, low_quality_config: dict = {...}, **kwargs: Any) -> None:
def get_axes(self) -> ThreeDAxes:
def get_sphere(self, **kwargs: Any) -> Surface:
def get_default_camera_position(self) -> dict:
def set_camera_to_default_position(self) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `cut_axes_at_radius` | `bool` | `True` | 座標軸在球面半徑處截斷（不無限延伸）；**能填** `False` 讓軸貫穿球體 |
| `camera_config` | `dict` | `{"should_apply_shading": True, "exponential_projection": True}` | 開著色 + 指數投影；一般不改 |
| `three_d_axes_config` | `dict` | 見原始碼 | `get_axes()` 的引數；上游預設值裡有已失效的 `tick_frequency`，樣例換成自己的 `AXIS_CFG` |
| `sphere_config` | `dict` | `{"radius": 2, "resolution": (24, 48)}` | `get_sphere()` 的預設引數，`get_sphere(**kwargs)` 可現場覆蓋 |
| `default_angled_camera_position` | `dict` | `{"phi": 70*DEGREES, "theta": -110*DEGREES}` | 專屬預設斜視角（注意是 `-110°`，不是 `ThreeDScene` 存的 `-135°`） |
| `low_quality_config` | `dict` | 見原始碼 | **不建議管**：RTM 恆為 1080p60，這個低畫質覆蓋永遠不會觸發 |
| `**kwargs` | `Any` | — | 透傳給 `ThreeDScene.__init__` |

> **返回**：無（構造例項）。

#### 樣例：`SpecialThreeDScene`改動

`SpecialThreeDScene` 自帶截斷座標軸、半透明球體與專屬預設視角；三處繞法分別對應上游三處 bug，寫在註釋裡。

```python
from types import SimpleNamespace

from real_time_manim import SpecialThreeDScene, ThreeDAxes, VGroup, Line, \
    VectorizedPoint, Text, config, BLUE, YELLOW, UP, DEGREES
from real_time_manim.vulkan_bind import MLWindow, Wait

#上游 manim 0.21 bug 2：預設 three_d_axes_config 裡的 tick_frequency
#在 0.21 的 NumberLine 裡已不存在，原樣傳進去 TypeError，刪掉這一項
AXIS_CFG = {
    "num_axis_pieces": 1,
    "axis_config": {
        "unit_size": 2,
        "numbers_with_elongated_ticks": [0, 1, 2],
        "stroke_width": 2,
    },
}


class SpecialDemo(SpecialThreeDScene):
    def __init__(self, **kwargs):
        #上游 manim 0.21 bug 1：SpecialThreeDScene 在 super().__init__() 之前
        #就讀 self.renderer，先塞一個只帶 camera_config 的替身繞過去
        self.renderer = SimpleNamespace(
            camera_config={"pixel_width": config.pixel_width})
        super().__init__(three_d_axes_config=AXIS_CFG, **kwargs)   #換掉帶 tick_frequency 的預設座標軸配置

    def get_axes(self):
        #上游 manim 0.21 bug 3：NumberLine 沒有 tick_marks 屬性了，
        #改用 get_tick_marks()，其餘與 manim 原始碼逐字一致
        axes = ThreeDAxes(**self.three_d_axes_config)
        for axis in axes:
            if self.cut_axes_at_radius:
                p0 = axis.get_start()
                p1 = axis.number_to_point(-1)
                p2 = axis.number_to_point(1)
                p3 = axis.get_end()
                new_pieces = VGroup(Line(p0, p1), Line(p1, p2), Line(p2, p3))
                for piece in new_pieces:
                    piece.shade_in_3d = True
                new_pieces.match_style(axis.pieces)
                axis.pieces.submobjects = new_pieces.submobjects
            for tick in axis.get_tick_marks():
                tick.add(VectorizedPoint(1.5 * tick.get_center()))
        return axes

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        self.play = win.play   #move_camera 內部會調 self.play，先接到視窗上
        axes = self.get_axes()   #按 three_d_axes_config 生成，座標軸在球面半徑處截斷
        sphere = self.get_sphere(color=BLUE, fill_opacity=0.55)   #sphere_config 預設 radius=2、resolution=(24, 48)
        cap = Text("SpecialThreeDScene", font_size=32, color=YELLOW)   #頂部標題
        self.add_fixed_in_frame_mobjects(cap)   #標題釘在螢幕上
        cap.to_edge(UP)   #標題挪到畫面頂端
        self.add(axes, sphere, cap)   #把座標軸、球體、標題放進場景
        self.set_camera_to_default_position()   #回到 default_angled_camera_position（phi=70° theta=-110°）
        print("預設視角：", self.get_default_camera_position())   #把預設視角打到控制台
        win.play(Wait(0.8))   #停 0.8s 看清預設斜視角
        self.move_camera(phi=50 * DEGREES, theta=-150 * DEGREES, run_time=1.4)   #環繞展示立體感
        win.play(Wait(0.4))   #停 0.4s 收工
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：先用三處繞法把上游 bug 墊掉（替身 `renderer`、刪 `tick_frequency`、覆寫 `get_axes`），然後按配置生成"在球面半徑處截斷"的座標軸和半透明球體，釘上標題。

`set_camera_to_default_position()` 回到這個子類專屬的預設斜視角（控制台同時列印 `get_default_camera_position()` 的內容），停 0.8 秒後再 `move_camera` 環繞一圈展示立體感。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/02-ThreeDScene-special.mp4" controls width="560"></video>

> 提醒：三處繞法（`self.renderer` 替身、刪 `tick_frequency`、`get_tick_marks()`）缺一個都會崩，照抄即可；它們不是 RTM 特有的補丁，純命令列渲染同樣需要。
>
> `SpecialThreeDScene` 的預設視角是 `phi=70° theta=-110°`，和 `ThreeDScene` 構造裡存的 `-135°` 不是同一個，別混用。
>
> `low_quality_config` 是給 `-ql` 低畫質渲染準備的，RTM 恆為 1080p60，永遠走不到。

---

相關：[ThreeDCamera](../相機/03-ThreeDCamera.md)、[MovingCameraScene](01-MovingCameraScene.md)、[Scene 基礎](../場景/01-Scene基礎.md)
