# MovingCameraScene（推拉搖移場景）

相機可移動的場景：取景框 `self.camera.frame` 是一個 `ScreenRectangle`，對它做 `animate` 即可平移、縮放鏡頭。只要 `frame` 在動，全場景都會被當作"運動中"逐幀重繪。

## 引數

### class MovingCameraScene

```python
def __init__(self, camera_class: type[Camera] = MovingCamera, **kwargs: Any) -> None:
```

| 引數             | 型別             | 預設值            | 說明                                                                                                                        |
| -------------- | -------------- | -------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `camera_class` | `type[Camera]` | `MovingCamera` | 相機類。**能填**：`MovingCamera`（預設）、`MultiCamera`（也有 `frame`，還多一個放大相機）、其它 `Camera` 子類；**不建議**填 `Camera` —— 它沒有 `frame`，推拉搖移整段失效 |
| `**kwargs`     | `Any`          | —              | 透傳給 `Scene.__init__`，**只能填**下面四個關鍵字（`camera_class` 已由上一行的同名引數接走），填別的會直接 `TypeError`                                       |

> **返回**：無（構造例項）。

`**kwargs` 能填的四個關鍵字：

| 關鍵字                      | 型別 / 預設值                                           | 能填什麼           | 是否建議改                                                  |
| ------------------------ | -------------------------------------------------- | -------------- | ------------------------------------------------------ |
| `random_seed` | `int \| None` / `None`（取 `config.seed`） | 任意整數 | 可以改，寫死一個數便於復現；畫面差異見下面的樣例 |
| `always_update_mobjects` | `bool` / `False` | `True`、`False` | **不建議改**：RTM 每幀都驅動更新器，實測兩種取值畫面完全相同 |
| `skip_animations` | `bool` / `False` | `True`、`False` | **不建議改**：RTM 不走 manim 的跳過路徑，`animate` 照常執行，實測畫面完全相同 |
| `renderer` | `CairoRenderer \| OpenGLRenderer \| None` / `None` | 一般留空 | **不建議改**：RTM 自己接管視窗與錄製，沒試過傳自定義 renderer，別踩坑 |

#### 樣例：`camera_class`改動

取景框 `self.camera.frame` 只在 `camera_class` 是 `MovingCamera`（預設）時存在；換成普通 `Camera`，`frame` 就沒有了，推拉搖移整段失效。

```python
from real_time_manim import MovingCameraScene, MovingCamera, Camera, Square, Text, VGroup, \
    BLUE, RED, GREEN, YELLOW, DOWN, LEFT, RIGHT, ORIGIN, FadeIn
from real_time_manim.vulkan_bind import MLWindow, Wait

class CameraClassDemo(MovingCameraScene):
    CAM = MovingCamera   #相機類：改成 “Camera” 再跑一次，取景框會消失

    def __init__(self, **kwargs):
        super().__init__(camera_class=self.CAM, **kwargs)   #把 “camera_class” 傳給 Scene.__init__

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        left = Square(color=BLUE, side_length=2).shift(LEFT * 4)   #建立一個藍色方塊，放在畫面左側
        right = Square(color=RED, side_length=2).shift(RIGHT * 4)   #建立一個紅色方塊，放在畫面右側
        head = VGroup(
            Text(type(self.camera).__name__, font_size=28, color=YELLOW),   #第一行：當前相機類名
            Text("frame=%s" % hasattr(self.camera, "frame"), font_size=22, color=GREEN),   #第二行：有沒有取景框
        ).arrange(DOWN, buff=0.1)   #兩行文字上下排好
        head.move_to(left)   #把兩行文字放進左邊方塊裡，鏡頭推近時它們也跟著放大
        self.add(left, right, head)   #把三個物件放進場景
        win.play(FadeIn(left), run_time=0.4)   #淡入左邊的方塊
        if hasattr(self.camera, "frame"):   #只有 “MovingCamera” 才有 “frame”，普通 “Camera” 走不進這個分支
            win.play(self.camera.frame.animate.set(width=4.0).move_to(left), run_time=0.8)   #取景框縮到 4 並移到左邊 = 推近
            win.play(self.camera.frame.animate.set(width=14.0).move_to(ORIGIN), run_time=0.8)   #取景框放大到 14 並回中 = 拉回全景
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：先開一個 RTM 視窗、把當前場景綁上去，然後在畫面左右各放一個方塊，並把「現在用的是哪個相機」和「這個相機有沒有取景框」兩行字放進左邊的方塊裡。

播放時先淡入左邊的方塊，接著判斷 `self.camera` 有沒有 `frame`：有就把取景框縮到 4 並移到左邊方塊（推近），再放大到 14 回到正中（拉回全景）；沒有就什麼都不做，直接等 0.5 秒收工。所以把 `CAM` 改成 `Camera` 再跑一次，推拉會整段不發生，兩行字也從 `frame=True` 變成 `frame=False`。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/01-MovingCameraScene-camera_class.mp4" controls width="560"></video>

> 提醒：`MLWindow(960, 540)` 會被強制糾正成 1920×1080 並列印一行提示，不是報錯，不用改尺寸。
>
> 兩行標籤放在方塊**裡面**（世界座標），鏡頭推近時它們會跟著一起放大，這正是“鏡頭確實在動”的證據。
>
> 另外換成 `Camera` 後 `self.camera.frame` 不存在，樣例靠 `hasattr` 分支兜底——你自己的程式碼如果直接寫 `self.camera.frame`，會直接 `AttributeError`。

#### 樣例：`**kwargs`改動

`**kwargs` 原樣交給 `Scene.__init__`。其中 `random_seed` 會改變隨機序列，能直接看出來；`always_update_mobjects` / `skip_animations` 實測不改變 RTM 的畫面（見本節開頭的 `**kwargs` 表）。

```python
import random

from real_time_manim import MovingCameraScene, Square, Text, VGroup, \
    BLUE, RED, GREEN, YELLOW, WHITE, UP, DOWN, LEFT, RIGHT, FadeIn
from real_time_manim.vulkan_bind import MLWindow, Wait

class RandomSeedDemo(MovingCameraScene):
    SEED = 1   #隨機種子：改成 7 再跑一次，一排方塊的顏色順序會變

    def __init__(self, **kwargs):
        super().__init__(random_seed=self.SEED, **kwargs)   #把 “random_seed” 透傳給 Scene.__init__

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        tag = Text("random_seed=%d" % self.SEED, font_size=40, color=YELLOW).to_edge(UP)   #在螢幕頂端顯示當前種子
        order = [0, 1, 2, 3, 4]   #準備一個 0~4 的下標列表
        random.shuffle(order)   #洗牌；洗牌結果由構造引數 “random_seed” 決定
        colors = [BLUE, RED, GREEN, YELLOW, WHITE]   #五種顏色
        g = VGroup(*[Square(color=colors[i], side_length=0.9) for i in order])   #按洗牌後的下標建立方塊
        g.arrange(RIGHT, buff=0.3).to_edge(DOWN)   #從左到右排成一行，顏色順序 = 洗牌順序
        self.add(tag, g)   #把標籤和這一行方塊放進場景
        print("random_seed=%d 洗牌順序 =" % self.SEED, order)   #把順序打到控制台，方便對照
        win.play(FadeIn(g), run_time=0.5)   #整行淡入
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：用 `random_seed` 決定的隨機序列把 `[0, 1, 2, 3, 4]` 洗一次牌，再按洗好的順序把五個顏色的方塊從左到右排成一行淡入，螢幕頂端同時顯示當前的種子值，控制台也列印洗牌結果。

整個場景沒有別的隨機來源，所以這一排方塊的顏色順序完全由 `random_seed` 這一個數字決定。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/01-MovingCameraScene-random_seed.mp4" controls width="560"></video>

> 提醒：`random_seed` 隻影響隨機數，不影響動畫本身；想每次跑出來都一樣就把 `SEED` 寫死，換成別的整數會得到另一種排列。另外 `Square` 預設只有描邊、沒有填充，想要實心得自己加 `.set_fill(顏色, 0.6)`。

同一個場景只改這一個數字，兩段影片的畫素級內容不同——只改別的引數（如 `always_update_mobjects`、`skip_animations`）時，RTM 輸出的兩幀位元組完全相同：

| `**kwargs` | RTM 實測 |
| --- | --- |
| `random_seed` | 畫面隨種子改變（上表） |
| `always_update_mobjects` | 無差異：RTM 每幀都驅動更新器，與 manim 的"靜止 Wait 凍結"不同 |
| `skip_animations` | 無差異：RTM 不走 manim 的跳過路徑，`animate` 照常執行 |

### self.camera.frame（取景框）

**作用**：相機的取景框 mobject（`ScreenRectangle`）。對它 `save_state()` / `animate.set(width=...)` / `Restore(...)` 即可實現鏡頭推拉；它由 `MovingCamera` 提供，沒有獨立構造引數。

可以直接讀寫的屬性如下（用 `.animate` 改就會產生鏡頭運動）：

| 引數 | 型別 | 預設值 | 能填什麼 | 是否建議改 |
| --- | --- | --- | --- | --- |
| `width` | `float` | `14.222` | 任意正數，常用 `2` ~ `14` | 可以改（推拉就是改它）；別小到畫面裡一個物件都裝不下，否則整屏全黑 |
| `height` | `float` | `8.0` | 任意正數 | **不建議直接填**：`width` / `height` 鎖死 16:9，改一個另一個自動跟著變（`width=4` → `height=2.25`） |
| 位置（`move_to()` / `shift()`） | `Point3DLike` | `[0, 0, 0]`（畫面正中） | 任意座標 | 可以改（搖移就是改它）；注意 `center()` 是個方法，不能拿來賦值 |

**返回**：屬性本身是 `ScreenRectangle`，可讀寫其位置與尺寸（預設 `height=8.0`、`width=14.222`）。

#### 樣例：`self.camera.frame`

`set(width=...)` 只改縮放、`move_to(...)` 只改中心，兩者分工明確；`save_state()` + `Restore(...)` 把鏡頭拉回初始全景。

```python
from real_time_manim import MovingCameraScene, Square, Text, \
    BLUE, RED, WHITE, UP, DOWN, LEFT, RIGHT, Restore
from real_time_manim.vulkan_bind import MLWindow, Wait

class FrameDemo(MovingCameraScene):
    WIDTH = 4.0   #取景框寬度：改成 2.0 看更近的一檔，改成 14.0 就是全景

    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        a = Square(color=BLUE, side_length=1.5).shift(LEFT * 1.5)   #左邊的目標
        b = Square(color=RED, side_length=1.5).shift(RIGHT * 1.5)   #右邊的目標
        t = Text("width=%.1f" % self.WIDTH, font_size=32, color=WHITE)   #顯示當前取景框寬度

        def pin(m):   #讓標籤跟著取景框底部走，並按取景框寬度縮放，螢幕上大小始終不變
            m.width = self.camera.frame.width * 0.28
            m.move_to(self.camera.frame.get_bottom() + UP * (
                m.height * 0.5 + self.camera.frame.height * 0.08))

        t.add_updater(pin)   #把寬度標籤釘在取景框底部
        self.add(a, b, t)   #把三個物件放進場景
        print("初始 frame：height=%.3f width=%.3f" % (
            self.camera.frame.height, self.camera.frame.width))   #預設高度 8.0、寬度 14.222
        self.camera.frame.save_state()   #記住當前（全景）狀態，供後面 Restore 復原
        win.play(self.camera.frame.animate.set(width=self.WIDTH), run_time=0.8)   #只改寬度 = 只推拉，畫面中心不動
        win.play(self.camera.frame.animate.move_to(a), run_time=0.8)   #只改中心 = 只搖移，縮放比例不動
        print("之後 frame：height=%.3f width=%.3f" % (
            self.camera.frame.height, self.camera.frame.width))   #寬度仍是上面設的值，中心已移到 a
        win.play(Restore(self.camera.frame), run_time=0.8)   #回到 save_state 時的全景
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：先在左右各放一個方塊、底部放一個跟著鏡頭走的寬度標籤，列印取景框的初始尺寸（`height=8.0`、`width=14.222`），然後 `save_state()` 記住全景。

之後依次走三步——只改 `width`（畫面中心不動，只推拉）、只改 `move_to`（縮放比例不變，只搖移）、`Restore` 一次性回到最初的全景，最後等 0.5 秒收工。控制台會列印推拉前後的尺寸，能看到寬度變成了 `WIDTH`，高度按 16:9 自動跟著變。

<video src="../../../zh_CN/01-场景与相机/专用场景/assets/RTM output/01-MovingCameraScene-camera_frame.mp4" controls width="560"></video>

> 提醒：取景框是 16:9，`set(width=...)` 會自動算好 `height`（`width=4` → `height=2.25`），所以**不要**自己去改 `height`，否則畫幅比例會亂。
>
> 推近也別太狠——`width` 小到一個物件都裝不下時，整屏就是黑的；樣例把兩個方塊放在 `±1.5`，就是為了讓 `width=2.0` 時畫面裡還有東西。
>
> 寬度標籤釘在取景框底部、並按取景框寬度縮放，所以無論怎麼推拉，它在螢幕上看起來一樣大。

三種取景框寬度渲染出的畫面內容各不相同；每段裡 `move_to(a)` 只移動中心，`Restore` 再把縮放和中心一起復位。

---

相關：[MovingCamera](../相機/02-MovingCamera.md)、[ZoomedScene](03-ZoomedScene.md)、[Scene 基礎](../場景/01-Scene基礎.md)
