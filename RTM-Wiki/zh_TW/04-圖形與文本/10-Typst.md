# Typst

RTM 內建 **Typst** 渲染通道：不用裝 LaTeX 也能排公式與文本。三個樣例分別是 `Typst`（排整段內容）、`TypstMath`（只寫數學表示式）、以及 `MathTex` 的**自動路由**（照常寫 LaTeX，內部轉 Typst 排版）。

> **RTM 特有**：`Typst` / `TypstMath` 是 RTM 的排版類，ManimCE 0.21 **沒有** `TypstMath`，所以本節三條樣例都是 **RTM 單邊成片**（沒有 ManimCE 對照件）。
>
> **首次渲染會等編譯器**：冷快取時 Typst（或回退的 LaTeX）編譯要幾百毫秒到一兩秒；可見視窗下 RTM 會彈一個「正在編譯公式」的提示小窗（見[快速開始](../00-新手入門/02-快速開始.md)），不是卡死。

## 引數

### `Typst` 

```python
def __init__(self, typst_code: str, *, font_size: float = 48, typst_preamble: str = "", color: ParsableManimColor | None = None, stroke_width: float | None = None, font_paths: list[str | Path] | None = None, track_baselines: bool = False, should_center: bool = True, height: float | None = None) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `typst_code` | `str` | 必填 | Typst 原始碼；數學寫進 `$...$`（如 `"The area is $pi r^2$"`） |
| `font_size` | `float` | `48` | 字號；樣例 40 / 36 |
| `typst_preamble` | `str` | `""` | 拼在原始碼前的**前置定義**（`#set`、`#let` 等）；樣例裡用它設定文字大小 |
| `color` | `ManimColor \| None` | `None` | 整體顏色；樣例 `TEAL` |
| `stroke_width` | `float \| None` | `None` | 描邊寬度；樣例 `1` |
| `font_paths` | `list \| None` | `None` | 額外字型目錄（自定義字型時用） |
| `track_baselines` | `bool` | `False` | 是否按基線排列（多行混排時有用） |
| `should_center` | `bool` | `True` | 是否把結果移到原點居中；樣例 `False` 保留原始位置 |
| `height` | `float \| None` | `None` | 按給定高度縮放（與 `font_size` 二選一） |

#### 樣例：字號 / 顏色描邊 / 前置定義 / 不居中 + 高度

```python
import os
import subprocess
import sys
from real_time_manim import (
    Scene, Typst, TypstMath, MathTex, Text,
    BLUE, GREEN, RED, ORANGE, YELLOW, TEAL, GREY_B,
    UP, DOWN, LEFT, RIGHT,
    FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class TypstDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("10-Typst", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— 預設：font_size=48、居中；Typst 語法（$...$ 裡是數學）——
        t1 = Typst("The area is $pi r^2$", font_size=40).move_to([0, 1.4, 0])   #引數 “typst_code / font_size”
        win.play(Write(t1), FadeIn(cap("Typst(...font_size=40)", t1)), run_time=0.7)

        # —— color / stroke_width：整體顏色與描邊 ——
        t2 = Typst("bold text #text(fill: red)[red]", font_size=40,
                   color=TEAL, stroke_width=1).move_to([0, -0.2, 0])   #引數 “color / stroke_width”
        win.play(Write(t2), FadeIn(cap("color=TEAL, stroke_width=1", t2)), run_time=0.7)

        # —— typst_preamble：給整塊程式碼加前置定義（這裡定義顏色）——
        t3 = Typst("#let hot = rgb(\"#ff6600\")\nA #text(fill: hot)[hot] word",
                   font_size=36, typst_preamble='#set text(size: 12pt)')   #引數 “typst_preamble”
        t3.move_to([0, -1.8, 0])
        win.play(Write(t3), FadeIn(cap("typst_preamble 前置定義", t3)), run_time=0.7)

        # —— should_center / height：不居中、按高度縮放 ——
        t4 = Typst("H", font_size=72, should_center=False, height=1.2)   #引數 “should_center / height”
        t4.move_to([4.6, 1.4, 0])
        win.play(Write(t4), FadeIn(cap("height=1.2", t4)), run_time=0.6)
        win.play(Wait(0.5))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 2：TypstMath —— 只寫數學表示式 =================================
```

這段程式碼在做什麼：四個 `Typst` 物件各演示一組引數。

- 第一段最普通的 Typst 文本（`$pi r^2$` 是數學）。
- 第二段加 `color=TEAL` 與 `stroke_width=1`。
- 第三段用 `typst_preamble` 先寫 `#set text(size: 12pt)`，再讓正文裡的 `#text(fill: hot)[hot]` 生效。
- 右上把 `should_center=False` 且 `height=1.2`，只看縮放結果、不回到原點。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/10-Typst-typst.mp4" controls width="560"></video>

> 提醒：Typst 的數學是 `$...$` 包起來的（不像 LaTeX 的 `$` 需要成對寫在字串裡），`#let` 定義的顏色之類必須放在 `typst_preamble` 或正文前面；`height` 與 `font_size` 同時給時以 `height` 為準。

### `TypstMath` 

```python
def __init__(self, math_expression: str, **kwargs) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `math_expression` | `str` | 必填 | 只寫數學表示式（內部自動包 `$ ... $`）；樣例 `sum_(i=1)^n i = (n(n+1))/2`、`mat(1, 2; 3, 4)` |
| `**kwargs` | `Any` | — | 透傳給 `Typst`（`font_size` / `color` / `stroke_width` …）；樣例給了 `color=ORANGE` |

#### 樣例：求和 / 積分 / 矩陣 / 根號

```python
import os
import subprocess
import sys
from real_time_manim import (
    Scene, Typst, TypstMath, MathTex, Text,
    BLUE, GREEN, RED, ORANGE, YELLOW, TEAL, GREY_B,
    UP, DOWN, LEFT, RIGHT,
    FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class TypstMathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("10-TypstMath", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— 預設：直接寫表示式（會自動包進 $ ... $）——
        m1 = TypstMath("sum_(i=1)^n i = (n(n+1))/2", font_size=44).move_to([0, 1.4, 0])   #引數 “math_expression”
        win.play(Write(m1), FadeIn(cap("TypstMath(求和公式)", m1)), run_time=0.8)

        # —— 其餘引數透傳給 Typst：color / font_size ——
        m2 = TypstMath("integral_0^1 x^2 dif x = 1/3", font_size=44,
                       color=ORANGE).move_to([0, -0.4, 0])   #引數 “**kwargs（color）”
        win.play(Write(m2), FadeIn(cap("color=ORANGE", m2)), run_time=0.8)

        # —— 分式/根號/矩陣 ——
        m3 = TypstMath("mat(1, 2; 3, 4)", font_size=40).move_to([-3.4, -2.2, 0])
        m4 = TypstMath("sqrt(2) approx 1.414", font_size=40).move_to([2.6, -2.2, 0])
        win.play(Write(m3), FadeIn(cap("mat(1, 2; 3, 4)", m3)), run_time=0.7)
        win.play(Write(m4), FadeIn(cap("sqrt(2)", m4)), run_time=0.7)
        win.play(Wait(0.5))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 3：自動路由 —— MathTex 在 RTM 下走 Typst ======================
```

這段程式碼在做什麼：

- 上面是求和公式（預設字號 44）。
- 中間是定積分並給 `color=ORANGE`（引數透傳）。
- 下面一行左邊 `mat(1, 2; 3, 4)` 排矩陣、右邊 `sqrt(2) approx 1.414`，說明 Typst 的數學函式寫法（`mat` / `sqrt` / `integral` / `approx`）。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/10-Typst-typstmath.mp4" controls width="560"></video>

> 提醒：Typst 數學的寫法與 LaTeX 不同（`sqrt(x)` 不是 `\sqrt{x}`、分式用 `a/b`、矩陣用 `mat(...)`）；`TypstMath` 裡**不要**再自己寫 `$`，否則會套兩層。

### 自動路由：`MathTex` 照常寫 LaTeX 

```python
MathTex(r"\frac{a}{b} + \sqrt{x}")   # RTM 下內部轉 Typst 排版
```

| 專案 | 說明 |
| --- | --- |
| `MathTex` | 寫法與 LaTeX 一致（`\frac`、`\sqrt`…），RTM 內部**轉成 Typst** 排版，所以本機不需要裝 LaTeX |
| 片段介面 | `MathTex` 的片段上色/取件（`set_color_by_tex`、`get_part_by_tex` 等）照常可用，見 [片段方法](09b-片段方法與列表.md) |
| `TypstMath` 對照 | 同一個公式用 Typst 語法寫（`a/b + sqrt(x)`），形狀與位置一致 |

#### 樣例：`MathTex` / `TypstMath` 同式對照 / 片段上色

```python
import os
import subprocess
import sys
from real_time_manim import (
    Scene, Typst, TypstMath, MathTex, Text,
    BLUE, GREEN, RED, ORANGE, YELLOW, TEAL, GREY_B,
    UP, DOWN, LEFT, RIGHT,
    FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class AutoRouteDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("10-Typst 自動路由", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— MathTex 照常寫 LaTeX，RTM 內部轉成 Typst 排版（無需本機 LaTeX）——
        mt = MathTex(r"\frac{a}{b} + \sqrt{x}").move_to([0, 1.0, 0])   #引數 “MathTex（自動路由）”
        win.play(Write(mt), FadeIn(cap("MathTex(\\frac{a}{b}+\\sqrt{x})", mt)), run_time=0.8)

        # —— 同一公式用 TypstMath 寫，形狀與位置一致 ——
        tm = TypstMath("a/b + sqrt(x)", font_size=48).move_to([0, -0.6, 0])
        win.play(Write(tm), FadeIn(cap("TypstMath(a/b + sqrt(x))", tm)), run_time=0.8)

        # —— MathTex 的片段上色等介面照常可用 ——
        mt2 = MathTex(r"E = mc^2").move_to([0, -2.2, 0])
        mt2[0].set_color(YELLOW)
        win.play(Write(mt2), FadeIn(cap("MathTex 片段上色照常", mt2)), run_time=0.8)
        win.play(Wait(0.5))   #停留看結果
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：上面用 `MathTex(r"\frac{a}{b} + \sqrt{x}")` 寫 LaTeX；下面用 `TypstMath("a/b + sqrt(x)")` 寫同一個式子，兩者排出來幾乎一樣——說明 LaTeX 寫法在 RTM 下會被轉成 Typst；最後 `MathTex(r"E = mc^2")` 並用 `mt2[0].set_color(YELLOW)` 給片段上色，證明片段介面仍然可用。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/10-Typst-autoroute.mp4" controls width="560"></video>

> 提醒：自動路由對**常規 LaTeX 命令**有效，但極少數宏（自定義 `\newcommand`、複雜 `tikz` 類）沒有對應實現；遇到排不出來時改用 `TypstMath` 直接寫 Typst 語法。

---

相關：[LaTeX 公式](09-LaTeX公式.md) · [文本 Text](08-文本Text.md) · [片段方法](09b-片段方法與列表.md)
