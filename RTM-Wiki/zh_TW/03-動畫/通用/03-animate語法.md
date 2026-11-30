# .animate 語法與 generate_target() / MoveToTarget

`Mobject.animate` 是"改屬性即動畫"的語法糖；RTM 的 `win.play` / `AnimationGroup` / `Succession` 都顯式識別 `.animate` 構建器並自動轉換，`MoveToTarget` 也已支援。

## 引數

### `Mobject.animate`（`_AnimationBuilder`）

```python
@property
def animate(self) -> _AnimationBuilder: ...

win.play(sq.animate.shift(RIGHT))                    # 平移
win.play(sq.animate.set_fill(RED).set_opacity(0.5))  # 鏈式：多個方法合成一個動畫
win.play(sq.animate(run_time=2).rotate(PI / 2))      # 動畫引數緊跟 .animate(...)，只能傳一次
win.play(sq.animate(rate_func=there_and_back).shift(RIGHT))
```

`Mobject.animate` 是一個 property，返回 `_AnimationBuilder`：它內部先 `generate_target()`，鏈上的每個方法都記到列表裡，`win.play` 時合成**一個**動畫。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `**kwargs`（緊跟 `.animate(...)`） | `Any` | — | **能填**可以 `setattr` 到動畫物件上的屬性：`run_time`、`rate_func`、`reverse_rate_function`…。**只能在訪問任何方法之前傳一次**，寫在鏈式方法之後或傳兩次都拋 `ValueError`。`lag_ratio=...` 並未被丟棄：構建時會 `setattr` 到動畫物件上——含 submobject 時按 family 錯峰、RTM 正常渲染；單個動畫無子物件時該引數無效，但現在會打 `UserWarning` 顯式提示，不再靜默 |
| 鏈式方法呼叫 | — | — | 如 `.shift(RIGHT)`、`.set_fill(RED)`、`.rotate(PI/2)`：本身不是引數，全部記入列表，`win.play` 時合成一個動畫 |

> **返回**：`_AnimationBuilder`，交給 `win.play(...)` 時自動轉成動畫。

### `generate_target` / `MoveToTarget`

```python
def generate_target(self) -> None: ...
MoveToTarget(mobject, **kwargs)
```

`.animate` 是 `generate_target()` + `MoveToTarget` 的語法糖；當**目標狀態需要複雜計算**（先對 `target` 排版、對齊，再播放）時，用顯式寫法：`c.generate_target()` 複製一份到 `c.target`，隨便改 `c.target`，最後 `win.play(MoveToTarget(c))`。

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `mobject` | `Mobject` | —（必填） | 要奔向自己 `target` 的物件；先調過 `generate_target()` 才有 `target`。沒調就播：ManimCE 版構造期拋 `ValueError`，RTM 自有版會在 `begin()` 拋 `AttributeError: 'NoneType' object has no attribute 'copy'`（`Mobject` 自帶的 `.target` 是 `None`） |
| `**kwargs` | `Any` | — | `Animation` 通用引數（`run_time`、`rate_func`、`lag_ratio`…），無額外形參 |

> **返回**：`generate_target()` 無返回（把複製體掛到 `mobject.target`）；`MoveToTarget(...)` 返回動畫例項，交給 `win.play(...)`。

#### 樣例：.animate 三種寫法 + generate_target / MoveToTarget

樣例演示三種 `.animate` 寫法，外加顯式的 `generate_target()` + `MoveToTarget`：

- 鏈式 `.animate.shift(...)`；
- `.animate(run_time=1.3).set_color(RED).rotate(PI/5)`（kwargs 緊跟 `.animate(...)`、多個方法合成一個動畫）；
- `.animate(rate_func=there_and_back).scale(0.55)`；
- 顯式 `ci.generate_target()` + `MoveToTarget(ci, run_time=1.2)`。

```python
import os
from real_time_manim import (
    BLUE,
    DOWN,
    GREEN,
    GREY_B,
    LEFT,
    RED,
    RIGHT,
    UP,
    YELLOW,
    PI,
    Circle,
    Scene,
    Square,
    Text,
    VGroup,
    there_and_back,
)
from real_time_manim.vulkan_bind import (
    MLWindow,
    FadeIn,
    FadeOut,
    MoveToTarget,
    Wait,
    Write,
)
from real_time_manim.record import fast_record_scene  # noqa: F401

class Page_03_animate語法(Scene):
    def construct(self):
        win = MLWindow(1280, 720, hidden=True)   # 引數 w / h / hidden
        win.scene = self                          # 引數 win.scene

        title = Text("03-.animate 語法與 MoveToTarget", font_size=44, color=YELLOW).to_edge(UP)
        win.play(Write(title), run_time=0.8)

        sq = Square(side_length=1.4, color=BLUE).set_fill(BLUE, 0.5).shift(LEFT * 3.2 + DOWN * 1.9)
        ci = Circle(radius=0.7, color=GREEN).set_fill(GREEN, 0.5).shift(RIGHT * 3.2 + DOWN * 1.9)

        # —— 步驟 1：sq.animate.shift(...) ——
        l1 = Text("win.play(sq.animate.shift(RIGHT * 1.6))", font_size=30, color=GREY_B)
        l1.to_edge(UP).shift(DOWN * 1.05)
        win.play(FadeIn(l1, shift=DOWN), FadeIn(sq), FadeIn(ci), run_time=0.4)
        win.play(sq.animate.shift(RIGHT * 1.6))                  # 引數 .animate + 鏈式方法 shift
        win.play(Wait(0.2))

        # —— 步驟 2：kwargs 緊跟 .animate(...)，鏈式多個方法 ——
        win.play(FadeOut(l1), run_time=0.3)
        l2 = Text("win.play(sq.animate(run_time=1.3)", font_size=30, color=GREY_B)
        l3 = Text("              .set_color(RED).rotate(PI/5))", font_size=30, color=GREY_B)
        sig2 = VGroup(l2, l3).arrange(DOWN, buff=0.06).to_edge(UP).shift(DOWN * 1.05)
        win.play(FadeIn(sig2, shift=DOWN), run_time=0.4)
        win.play(sq.animate(run_time=1.3)                         # 引數 .animate(run_time=…)（只能傳一次）
                 .set_color(RED)                                  # 鏈式方法 1
                 .rotate(PI / 5))                                 # 鏈式方法 2（合成一個動畫）
        win.play(Wait(0.2))

        # —— 步驟 3：rate_func 寫進 .animate(...) ——
        win.play(FadeOut(sig2), run_time=0.3)
        l4 = Text("win.play(sq.animate(rate_func=there_and_back).scale(0.55))",
                  font_size=30, color=GREY_B).to_edge(UP).shift(DOWN * 1.05)
        win.play(FadeIn(l4, shift=DOWN), run_time=0.4)
        win.play(sq.animate(rate_func=there_and_back).scale(0.55))   # 引數 rate_func（出去又回來）
        win.play(Wait(0.2))

        # —— 步驟 4：顯式 generate_target() + MoveToTarget ——
        win.play(FadeOut(l4), run_time=0.3)
        l5 = Text("ci.generate_target();  ci.target.set_fill(RED, 0.4)", font_size=28, color=GREY_B)
        l6 = Text("                 .shift(2 * RIGHT + UP).scale(0.5)", font_size=28, color=GREY_B)
        l7 = Text("win.play(MoveToTarget(ci, run_time=1.2))", font_size=28, color=GREY_B)
        sig4 = VGroup(l5, l6, l7).arrange(DOWN, buff=0.06).to_edge(UP).shift(DOWN * 1.05)
        win.play(FadeIn(sig4, shift=DOWN), run_time=0.4)
        ci.generate_target()                                      # 引數 generate_target()
        ci.target.set_fill(RED, 0.4).shift(2 * RIGHT + UP).scale(0.5)
        win.play(MoveToTarget(ci, run_time=1.2))                  # 引數 MoveToTarget(mobject, run_time)
        win.play(Wait(0.3))

        win.play(FadeOut(VGroup(title, sq, ci, sig4)), run_time=0.6)
        win.close()


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    fast_record_scene(Page_03_animate語法,
                      out_path=os.path.join(os.path.dirname(here), "RTM output", "03-animate語法.mp4"),
                      fps=60, hidden=True, overwrite=True, cleanup=True, verbose=True)
```

這段程式碼在做什麼：四步演示——

- ① `sq.animate.shift(RIGHT * 1.6)`，最樸素的"改屬性即動畫"；
- ② `sq.animate(run_time=1.3).set_color(RED).rotate(PI / 5)`，把動畫引數緊跟在 `.animate(...)` 後面、再鏈兩個方法，合成一個 1.3 秒的變色+旋轉動畫；
- ③ `sq.animate(rate_func=there_and_back).scale(0.55)`，把速率函式寫進 `.animate(...)`，縮放"出去又回來"；
- ④ 給圓 `ci.generate_target()` 生成目標副本，改好 `ci.target` 的顏色/位置/大小後，用 `MoveToTarget(ci, run_time=1.2)` 一次變過去。

<video src="../../../zh_CN/03-动画/通用/assets/RTM output/03-animate语法.mp4" controls width="560"></video>

> 提醒：同一個 mobject 在一次 `play` 裡只能有一個 `.animate`，要多步就鏈式寫。`.animate` 是在"變更前的點集 ↔ 變更後的點集"之間插值，沿複雜路徑、繞遠的旋轉會走直線而非弧線——這類需求用 `Rotate`、`MoveAlongPath` 或 `ValueTracker + updater`。目標狀態要先算再播的場景，用 `generate_target()` + `MoveToTarget` 更直觀。

無法演示：.animate(lag_ratio=...) —— 無影片：調查結論——該引數並未被丟棄（構建時 `setattr` 到動畫物件上），含 submobject 時按 family 錯峰且 RTM 正常渲染；單個動畫無子物件時無效，但現在會打 `UserWarning` 顯式提示，不再靜默；`@override_animate` / `@override_animation` —— 已接線（`Animation.__new__` 查重寫登錄檔 + `animation_override_for` 跨名稱空間同名回退，`use_override=False` 保原類，`.animate` 走 `@override_animate` 迴歸鎖），仍不演示：需要自定義 Mobject 子類。

---

相關：[生命週期與公共引數](01-生命週期與公共引數.md) · [play 與 wait 引數](02-play與wait引數.md) · [Create 與畫線族](../建立與擦除/01-Create與畫線族.md)
