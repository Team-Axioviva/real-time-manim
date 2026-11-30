# LaTeX 公式

本節講 `Tex` / `MathTex` / `SingleStringMathTex` 三個排版類：分別用於混排正文與公式、純公式（可拆片段），以及最輕量的單串公式。三個類各配一條樣例。

> **RTM 與 ManimCE 都走 LaTeX**：`Tex` / `MathTex` 需要本機有可用的 LaTeX 發行版；不想裝 LaTeX 就用 [Typst](10-Typst.md)（`Typst` / `TypstMath`，或直接寫 `MathTex` 由 RTM 自動路由）。
>
> **首次渲染會等編譯器**：冷快取時 LaTeX 編譯可能卡 1~2 秒；可見視窗下 RTM 會彈一個「正在編譯公式」的提示小窗（見[快速開始](../00-新手入門/02-快速開始.md)），不是卡死。

## 引數

### `Tex` 

```python
def __init__(self, *tex_strings: str, font_size: float = 48, color: ParsableManimColor | None = None, tex_environment: str = "document", **kwargs) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `*tex_strings` | `str...` | 必填 | 正文與公式混排；公式寫在 `$...$` 裡，樣例 `r"The area is $A = \pi r^2$."` |
| `font_size` | `float` | `48` | 字號；樣例 40 / 48 / 36 |
| `color` | `ManimColor \| None` | `None` | 整體顏色（正文與公式一起變）；樣例 `TEAL` |
| `tex_environment` | `str` | `"document"` | 外層 LaTeX 環境；樣例換成 `"align*"`（數學環境） |

#### 樣例：字號 / 顏色 / 換環境

```python
import os
import subprocess
import sys
from real_time_manim import (
    Scene, Tex, MathTex, SingleStringMathTex, Text,
    BLUE, GREEN, RED, ORANGE, YELLOW, TEAL, GREY_B,
    UP, DOWN, LEFT, RIGHT,
    FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class TexDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("09-Tex", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— 預設：正文裡用 $...$ 寫公式，font_size 控制整體字號 ——
        t1 = Tex(r"The area is $A = \pi r^2$.", font_size=40).move_to([0, 1.5, 0])   #引數 “*tex_strings / font_size”
        win.play(Write(t1), FadeIn(cap("Tex(...font_size=40)", t1)), run_time=0.7)

        # —— color：整體顏色（正文與公式一起變）——
        t2 = Tex(r"$E = mc^2$", font_size=48, color=TEAL).move_to([0, 0.2, 0])   #引數 “color”
        win.play(Write(t2), FadeIn(cap("color=TEAL", t2)), run_time=0.7)

        # —— tex_environment：換一個數學環境（預設是 document）——
        t3 = Tex(r"a + b = c", font_size=36,
                 tex_environment="align*").move_to([0, -1.4, 0])   #引數 “tex_environment”
        win.play(Write(t3), FadeIn(cap('tex_environment="align*"', t3)), run_time=0.7)
        win.play(Wait(0.5))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 2：MathTex —— 純公式、可拆片段 =================================
```

這段程式碼在做什麼：

- 第一段是正文混排（`$A = \pi r^2$` 是行內公式、字號 40）。
- 第二段只放一個公式並整體染 `TEAL`。
- 第三段把 `tex_environment` 換成 `"align*"`，看同一段內容在數學環境下的排版差異。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/09-LaTeX公式-tex.mp4" controls width="560"></video>

> 提醒：`tex_environment="document"` 下**不要**用 `\\` 手動換行（會編譯失敗，實測兩引擎一致）；要換行就拆成多個 `Tex` 或改用 `align*`/`gather*` 這類環境。

### `MathTex` 

```python
def __init__(self, *tex_strings: str, font_size: float = 48, color: ParsableManimColor | None = None, **kwargs) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `*tex_strings` | `str...` | 必填 | 每個位置引數是一個片段；`{{ }}` 再把一片拆成多片（見 [片段方法](09b-片段方法與列表.md)） |
| `font_size` | `float` | `48` | 字號；樣例 48 / 44 |
| `color` | `ManimColor \| None` | `None` | 整體顏色；樣例 `ORANGE` |

#### 樣例：整串公式 / 顯式分片上色 / 整體樣式

```python
import os
import subprocess
import sys
from real_time_manim import (
    Scene, Tex, MathTex, SingleStringMathTex, Text,
    BLUE, GREEN, RED, ORANGE, YELLOW, TEAL, GREY_B,
    UP, DOWN, LEFT, RIGHT,
    FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class MathTexDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("09-MathTex", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— 預設：每個位置引數是一個片段，單個字串可含多個 $...$ ——
        m1 = MathTex(r"x^2 + y^2 = z^2", font_size=48).move_to([0, 1.4, 0])   #引數 “*tex_strings”
        win.play(Write(m1), FadeIn(cap("MathTex(r\"x^2 + y^2 = z^2\")", m1)), run_time=0.8)

        # —— 顯式分片：每片獨立單位，便於後面單片上色 ——
        m2 = MathTex("{{x}}^2", "+", "{{y}}^2", "=", "{{z}}^2", font_size=48).move_to([0, 0.0, 0])   #引數 “{{ }} 分片”
        m2[0].set_color(RED)
        m2[2].set_color(GREEN)
        m2[4].set_color(BLUE)
        win.play(Write(m2), FadeIn(cap("每片獨立上色", m2)), run_time=0.8)

        # —— color / font_size：整體樣式 ——
        m3 = MathTex(r"\int_0^1 x^2\,dx = \frac{1}{3}", font_size=44,
                     color=ORANGE).move_to([0, -1.6, 0])   #引數 “color / font_size”
        win.play(Write(m3), FadeIn(cap("color=ORANGE, font_size=44", m3)), run_time=0.8)
        win.play(Wait(0.5))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 3：SingleStringMathTex —— 單個公式串 ===========================
```

這段程式碼在做什麼：第一段直接寫一整串公式；第二段用 `{{ }}` 把 `x^2+y^2=z^2` 拆成五片並給 `x`/`y`/`z` 三片分別上紅綠藍；第三段是定積分，給 `color=ORANGE` 與 44 號字號。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/09-LaTeX公式-mathtex.mp4" controls width="560"></video>

> 提醒：`MathTex` 裡的 `$` 不用再寫（它本身就是數學模式）；要按片段取件就顯式分片，單個字串裡的 `{{ }}` 只會拆出第一段（實測兩引擎一致）。

### `SingleStringMathTex` 

```python
def __init__(self, tex_string: str, font_size: float = 48, color: ParsableManimColor | None = None, **kwargs) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `tex_string` | `str` | 必填 | 只接**一個**字串、不拆片段；`Text` / `MathTex` 的字形葉子就是它 |
| `font_size` | `float` | `48` | 字號；樣例 44 / 64 |
| `color` | `ManimColor \| None` | `None` | 整體顏色；樣例 `TEAL` |

#### 樣例：求和 / 整串上色 / 放大字號

```python
import os
import subprocess
import sys
from real_time_manim import (
    Scene, Tex, MathTex, SingleStringMathTex, Text,
    BLUE, GREEN, RED, ORANGE, YELLOW, TEAL, GREY_B,
    UP, DOWN, LEFT, RIGHT,
    FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class SingleStringDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("09-SingleStringMathTex", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— 只接一個字串：不拆片段，最輕量的公式物件 ——
        s1 = SingleStringMathTex(r"\sum_{i=1}^{n} i = \frac{n(n+1)}{2}",
                                 font_size=44).move_to([0, 1.2, 0])   #引數 “tex_string”
        win.play(Write(s1), FadeIn(cap("SingleStringMathTex(求和)", s1)), run_time=0.8)

        # —— 與 MathTex 的差別：它只有一片，不能按片段取 ——
        s2 = SingleStringMathTex(r"[a, b] = [c, d]", font_size=44,
                                 color=TEAL).move_to([0, -0.4, 0])
        win.play(Write(s2), FadeIn(cap("整串一個物件（color=TEAL）", s2)), run_time=0.8)

        # —— font_size 再變一次，看縮放 ——
        s3 = SingleStringMathTex(r"f(x) = e^{-x^2}", font_size=64).move_to([0, -2.2, 0])
        win.play(Write(s3), FadeIn(cap("font_size=64", s3)), run_time=0.8)
        win.play(Wait(0.5))   #停留看結果
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：

- 第一段是求和公式（44 號）。
- 第二段給整串文字染 `TEAL`。
- 第三段把 `font_size` 提到 64，看等比放大——三個都是"一整片"，沒有可拆的子片段。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/09-LaTeX公式-singlestring.mp4" controls width="560"></video>

> 提醒：`SingleStringMathTex` 是三個類裡最輕量的（只有一層字形葉子），適合"公式不需要拆片段、只要顯示"的場景；要按項上色就用 `MathTex` 並顯式分片。

---

相關：[片段方法與列表](09b-片段方法與列表.md) · [Typst](10-Typst.md) · [文本 Text](08-文本Text.md)
