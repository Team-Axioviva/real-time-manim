# .animate 動畫語法

把「對物件呼叫的任意方法」轉換成過渡動畫，是即時預覽裡最常用的寫法。

## 引數

### .animate（屬性）

```python
def animate(**play_kwargs) -> _AnimationBuilder
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `**play_kwargs` | `Any` | — | 緊跟 `.animate(...)` 的關鍵字**不是 `Scene.play` 的形參**，而是構建完動畫後 `setattr` 到動畫物件上（`run_time=`、`rate_func=`、`lag_ratio=`…）；**必須緊跟在 `.animate` 之後、方法呼叫之前** |

> **返回**：`_AnimationBuilder`，最終由 `Scene.play` 轉成動畫。`mob.set_fill(RED)` 是瞬間改，`mob.animate.set_fill(RED)` 是播放過渡動畫；多個方法可以鏈起來合成**一個**動畫。

**三條常見坑**

1. 同一個物件在一次 `play` 裡只能出現一次：寫 `m.animate.shift(RIGHT).rotate(PI)`，不要分成兩個動畫。
2. `.animate` 是**點之間線性插值**，不是路徑動畫；要沿路徑或按角度連續旋轉請用 `MoveAlongPath` / `Rotate` / `Rotating`。
3. 要配合 `ValueTracker` 的連續變化，請用 updater 而不是 `.animate`。

#### 樣例：平移、鏈式、play 引數與 `set`

紅方塊普通平移、鏈式「放大+旋轉」兩步合一，再用 `animate(run_time=..., rate_func=there_and_back)` 傳 play 引數。

橙矩形則演示 `set` 配合 `animate`。

```python
from real_time_manim import Scene, Square, Rectangle, \
    RED, ORANGE, DOWN, LEFT, RIGHT, PI, FadeIn
from real_time_manim.vulkan_bind import MLWindow, Wait

class AnimateBasicDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        s = Square(color=RED, side_length=1.2, fill_opacity=0.6).shift(LEFT * 3.5)   #紅色方塊
        self.add(s)   #進場景
        win.play(s.animate.shift(RIGHT * 1.6), run_time=0.5)   #最普通的 “.animate”：平移
        win.play(s.animate.scale(1.5).rotate(PI / 6), run_time=0.6)   #鏈式：一個動畫兩步
        win.play(s.animate(run_time=0.8, rate_func=there_and_back).shift(DOWN), run_time=0.8)   #play 引數緊跟 “.animate”
        rect = Rectangle(width=2.0, height=1.0, color=ORANGE, fill_opacity=0.6).shift(RIGHT * 3.5)   #橙色矩形
        self.add(rect)   #進場景
        win.play(rect.animate.set(width=5.0), run_time=0.5)   #set 配合 animate：按目標尺寸調
        win.play(Wait(0.4))   #進行 0.4s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：紅方塊走了三步。

- `animate.shift`：最普通的用法，平移。
- `animate.scale(1.5).rotate(PI / 6)`：把放大和旋轉**鏈在一起**，由一個動畫平滑完成（分成兩次 play 會先轉再放大，觀感完全不同）。
- `animate(run_time=0.8, rate_func=there_and_back).shift(DOWN)`：在 `.animate` 後緊跟 play 引數，方塊下去又回到原位。

右邊橙矩形演示 `rect.animate.set(width=5.0)`：按**目標尺寸**調（而不是倍數）的過渡動畫。

<video src="../../zh_CN/02-Mobject通用/assets/RTM output/07-animate语法-animate.mp4" controls width="560"></video>

> 提醒：
>
> - `.animate(...)` 的括號引數**只認** `setattr` 到動畫物件上有效的屬性（`run_time` / `rate_func` / `lag_ratio` / `reverse_rate_function`…）；寫在方法引數的位置就變成了方法引數——`animate.shift(2)` 和 `animate(run_time=2)` 完全兩回事。
> - 被鏈起來的方法按順序執行，`run_time` 是**整條鏈**的總時長。
> - `lag_ratio=0.3` 傳在**沒有子物件**的物件上無效，RTM 現在會打 `UserWarning` 顯式提示而非靜默。

### override_animate（模組級裝飾器）

```python
def override_animate(method: types.MethodType) -> Callable[[types.MethodType], types.MethodType]
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `method` | 未繫結方法 | — | 被覆蓋的那個方法（定義在 `Mobject` 子類上） |

> **返回**：裝飾器。給自定義方法指定「用 `.animate` 呼叫時應播放哪個動畫」：被裝飾的方法返回一個 `Animation`，`.animate.method(...)` 就會播放它而不是「直接執行再插值」。**限制**：被覆蓋的方法**不能**和其他方法鏈式出現在同一個 `.animate` 裡。

#### 樣例：普通呼叫 vs `.animate` 呼叫

`PulseSquare` 定義普通方法 `pulse`（直接放大、瞬時），並用 `@override_animate(pulse)` 給它配一個 `Transform` 動畫。

左塊直接呼叫，瞬間變大；右塊 `.animate` 呼叫，平滑變大。

```python
from real_time_manim import Scene, Square, \
    PURPLE, LEFT, RIGHT, Transform, override_animate
from real_time_manim.vulkan_bind import MLWindow, Wait

class PulseSquare(Square):   #自定義子類：給普通方法配專用動畫
    def pulse(self, scale_factor):   #普通呼叫：直接放大（瞬時）
        self.scale(scale_factor)

    @override_animate(pulse)   #給 “pulse” 指定 “.animate” 呼叫時該播的動畫
    def _pulse_animation(self, scale_factor, anim_args=None):   #引數與原方法一致，外加 anim_args
        if anim_args is None:
            anim_args = {}
        target = self.copy().scale(scale_factor)   #目標形態
        return Transform(self, target, **anim_args)   #返回動畫：平滑變形過去


class OverrideDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        ds = PulseSquare(color=PURPLE, side_length=1.2, fill_opacity=0.6).shift(LEFT * 3.5)   #左邊：直接呼叫
        ds2 = PulseSquare(color=PURPLE, side_length=1.2, fill_opacity=0.6).shift(RIGHT * 3.5)   #右邊：animate 呼叫
        self.add(ds, ds2)   #進場景
        ds.pulse(1.4)   #直接呼叫 → 走普通方法（瞬間變大）
        win.play(Wait(0.5))   #看清瞬間變化
        win.play(ds2.animate.pulse(1.4), run_time=0.6)   #“.animate” 呼叫 → 被替換成返回的動畫（平滑）
        win.play(Wait(0.4))   #進行 0.4s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：`PulseSquare.pulse(1.4)` 平時就是「直接 `scale` 一下」——左塊直接呼叫，一幀之內變大。

同一個類上 `@override_animate(pulse)` 裝飾的方法，定義了「`.animate` 呼叫時該播什麼」：右塊 `ds2.animate.pulse(1.4)` 觸發它，它返回一個 `Transform`（放大後快照），於是右塊**平滑地**變大。同一個方法、兩種呼叫方式、兩種行為——這就是 override 的意義。

<video src="../../zh_CN/02-Mobject通用/assets/RTM output/07-animate语法-override.mp4" controls width="560"></video>

> 提醒：
>
> - 裝飾器方法（下劃線開頭的 `_xxx_animation`）的簽名 = 原方法引數 + `anim_args`（`.animate(...)` 括號裡的 play 引數）；返回值必須是 `Animation`。
> - 被覆蓋的方法**不能**與其它方法混在同一條 `.animate` 鏈上（會報錯/繞過覆蓋）。
> - 直接呼叫永遠走原始實現；想兩種行為都留著，就靠這個裝飾器區分。

### add_animation_override / animation_override_for（類方法）

```python
def add_animation_override(animation_class: type[Animation],
                           override_func: FunctionOverride) -> None
def animation_override_for(animation_class: type[Animation]) -> FunctionOverride | None
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `animation_class` | `type[Animation]` | — | 被替換的動畫類，如 `FadeIn` |
| `override_func` | 可呼叫 | — | 返回新動畫的函式，接收構造引數 |

> **返回**：前者 `None`，後者註冊的函式或 `None`。以程式設計方式註冊/查詢「某動畫類對該子類的替換實現」，等價於 `@override_animate` 的底層。**只作用於當前類**（不應用到子類）；同一動畫類重複註冊拋 `MultiAnimationOverrideException`。

#### 樣例：註冊 FadeIn → FadeOut

給 `FlashSquare` 註冊「`FadeIn` 換成 `FadeOut`」：查表列印註冊結果，播放 `FadeIn(sq)` 實際執行的是淡出——可見的方塊當場消失。

```python
from real_time_manim import Scene, Square, \
    TEAL, FadeIn, FadeOut, Transform
from real_time_manim.vulkan_bind import MLWindow, Wait

class FlashSquare(Square):   #只是掛登錄檔的載體類
    pass


class AddOverrideDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        FlashSquare.add_animation_override(FadeIn, lambda mobject, **kwargs: FadeOut(mobject))   #註冊：FadeIn 換成 FadeOut
        print("override_for(FadeIn) =", FlashSquare.animation_override_for(FadeIn))   #查表：拿到註冊的函式
        print("override_for(Transform) =", FlashSquare.animation_override_for(Transform))   #沒註冊過：None
        sq = FlashSquare(color=TEAL, side_length=1.4, fill_opacity=0.7)   #青色方塊
        self.add(sq)   #進場景
        win.play(FadeIn(sq), run_time=0.6)   #寫的是 FadeIn，登錄檔把它換成了 FadeOut（可見物件當場淡出）
        win.play(Wait(0.4))   #進行 0.4s 的等待
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：整個過程分三步。

- 先給 `FlashSquare` 類註冊一條規則——「這個類遇到 `FadeIn` 就換成返回 `FadeOut` 的函式」。
- `animation_override_for(FadeIn)` 查表拿回剛註冊的函式，`animation_override_for(Transform)` 查不到，返回 `None`。
- 然後把一個**已經在畫面裡**的青色方塊用 `win.play(FadeIn(sq))` 播放——登錄檔生效，實際執行的是 `FadeOut`，方塊當場淡出消失。

<video src="../../zh_CN/02-Mobject通用/assets/RTM output/07-animate语法-add_override.mp4" controls width="560"></video>

> 提醒：註冊是**類級別**且**不繼承到子類**；重複註冊同一個動畫類會拋 `MultiAnimationOverrideException`（要改先刪舊的）。
>
> 這個 API 比 `@override_animate` 更底層——它是「按動畫類」替換，`@override_animate` 是「按方法」替換，日常自定義動畫優先用後者。

---

相關：[複製派生與狀態](06-複製派生與狀態.md)｜[更新器動畫](09-更新器動畫.md)
