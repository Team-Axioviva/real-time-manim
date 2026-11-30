# 文本 Text

`Text` / `MarkupText` / `Paragraph` 三個文本類，加上 `register_font`（臨時註冊字型檔案）。四者各一條樣例。

> **`remove_invisible_chars` 不可用**：當前版本沒有從 `real_time_manim` 匯出這個函式（`from real_time_manim import remove_invisible_chars` 直接 `ImportError`），需要清理不可見字元時自己按字形過濾。

## 引數

### `Text` 

```python
def __init__(self, text: str, fill_opacity: float = 1, stroke_width: float = 0, color: ParsableManimColor | None = None, font_size: float = 48, line_spacing: float = -1, font: str = "", slant: str = "NORMAL", weight: str = "NORMAL", t2c: dict | None = None, t2f: dict | None = None, t2w: dict | None = None, t2s: dict | None = None, disable_ligatures: bool = False, **kwargs) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `text` | `str` | 必填 | 文本內容，`\n` 換行 |
| `font` | `str` | `""`（預設字型） | 字型族名；樣例 `"Arial"` |
| `font_size` | `float` | `48` | 字號；樣例 40 / 34 |
| `weight` | `str` | `"NORMAL"` | 字重；樣例 `"BOLD"` |
| `slant` | `str` | `"NORMAL"` | 斜體；樣例 `"ITALIC"` |
| `color` | `ManimColor \| None` | `None` | 整體顏色；樣例 `TEAL` |
| `line_spacing` | `float` | `-1`（自動） | 行距；樣例 `1.2` |
| `t2c` | `dict \| None` | `None` | 子串→顏色（`{"red": RED}`） |
| `t2f` / `t2w` / `t2s` | `dict \| None` | `None` | 子串→字型 / 字重 / 斜體 |
| `fill_opacity` / `stroke_width` | `float` | `1` / `0` | 填充與描邊 |

#### 樣例：字型 / 字號 / 粗細 / 斜體 / 行距 / 子串分色

```python
import os
import subprocess
import sys
from real_time_manim import (
    Scene, Text, MarkupText, Paragraph, register_font,
    BLUE, GREEN, RED, ORANGE, YELLOW, TEAL, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT,
    FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class TextDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("08-Text", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— 預設：單行文本 ——
        t1 = Text("Hello RTM").move_to([0, 1.6, 0])   #引數 “text”
        win.play(Write(t1), FadeIn(cap('Text("Hello RTM")', t1)), run_time=0.6)

        # —— font / font_size / weight / slant ——
        t2 = Text("Arial 40 bold italic", font="Arial", font_size=40,
                  weight="BOLD", slant="ITALIC").move_to([0, 0.5, 0])   #引數 “font / font_size / weight / slant”
        win.play(Write(t2), FadeIn(cap('font="Arial" weight=BOLD slant=ITALIC', t2)), run_time=0.7)

        # —— color / line_spacing：兩行文本的整體顏色與行距 ——
        t3 = Text("first line\nsecond line", font_size=34, color=TEAL,
                  line_spacing=1.2).move_to([0, -1.0, 0])   #引數 “color / line_spacing”
        win.play(Write(t3), FadeIn(cap("color=TEAL, line_spacing=1.2", t3)), run_time=0.7)

        # —— t2c：把指定子串單獨上色 ——
        t4 = Text("red green blue", font_size=34,
                  t2c={"red": RED, "green": GREEN, "blue": BLUE}).move_to([0, -2.3, 0])   #引數 “t2c”
        win.play(Write(t4), FadeIn(cap('t2c={"red": RED, …}', t4)), run_time=0.7)
        win.play(Wait(0.5))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 2：MarkupText —— Pango 標記文本 ===============================
```

這段程式碼在做什麼：四行文本各演示一組引數。

- 第一行是預設文本。
- 第二行把 `font="Arial"`、`font_size=40`、`weight="BOLD"`、`slant="ITALIC"` 一起給上。
- 第三行是兩行文本，用 `color=TEAL` 與 `line_spacing=1.2` 看行距。
- 第四行用 `t2c` 把 `red`/`green`/`blue` 三個詞分別染紅綠藍。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/08-文本Text-text.mp4" controls width="560"></video>

> 提醒：`t2c`/`t2f`/`t2w`/`t2s` 的鍵是**子串**、按出現順序匹配；`line_spacing=-1` 是"自動"，顯式給正數才按倍數走。

### `MarkupText` 

```python
def __init__(self, text: str, fill_opacity: float = 1, stroke_width: float = 0, color: ParsableManimColor | None = None, font_size: float = DEFAULT_FONT_SIZE, line_spacing: float = -1, font: str = "", slant: str = NORMAL, weight: str = NORMAL, justify: bool = False, gradient: Iterable[ParsableManimColor] | None = None, tab_width: int = 4, height: int | None = None, width: int | None = None, should_center: bool = True, disable_ligatures: bool = False, warn_missing_font: bool = True, **kwargs: Any) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `text` | `str` | 必填 | Pango 標記文本；樣例只用了 `<b>` / `<i>` |
| `font_size` | `float` | `48` | 字號；樣例 36 / 32 / 30 |
| `color` | `ManimColor \| None` | `None` | 整體顏色；樣例 `TEAL` |
| `line_spacing` | `float` | `-1` | 行距；樣例 `1.4` |
| `font` / `weight` / `slant` | `str` | 預設 / `NORMAL` | 同 `Text` |
| `justify` | `bool` | `False` | Pango 兩端對齊（多行時拉滿行寬） |
| `gradient` | `Iterable[color] \| None` | `None` | 整體顏色漸變 |
| `height` / `width` | `int \| None` | `None` | 把文本框進給定尺寸（`should_center` 控制是否居中） |
| `tab_width` | `int` | `4` | 每個 `\t` 展開的空格數 |
| `warn_missing_font` | `bool` | `True` | `font` 載入不到時打警告 |

#### 樣例：`<b>`/`<i>` / 整體顏色 / 行距

```python
import os
import subprocess
import sys
from real_time_manim import (
    Scene, Text, MarkupText, Paragraph, register_font,
    BLUE, GREEN, RED, ORANGE, YELLOW, TEAL, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT,
    FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class MarkupDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("08-MarkupText", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— 標記語法：<b> / <i> / <span foreground=…> ——
        m1 = MarkupText('<b>bold</b> and <i>italic</i>',
                        font_size=36).move_to([0, 1.3, 0])   #引數 “text（Pango 標記）”
        win.play(Write(m1), FadeIn(cap('MarkupText("<b>…</b> <i>…</i>")', m1)), run_time=0.8)

        # —— color / font_size：整體顏色與字號（標記裡的顏色優先）——
        m2 = MarkupText('colored markup text',
                        font_size=32, color=TEAL).move_to([0, 0.0, 0])   #引數 “color / font_size”
        win.play(Write(m2), FadeIn(cap("color=TEAL", m2)), run_time=0.8)

        # —— line_spacing / justify：多行與對齊 ——
        m3 = MarkupText("line one\nline two is longer", font_size=30,
                        line_spacing=1.4).move_to([0, -1.5, 0])   #引數 “line_spacing”
        win.play(Write(m3), FadeIn(cap("line_spacing=1.4", m3)), run_time=0.8)
        win.play(Wait(0.5))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 3：Paragraph —— 多段文本，逐行對齊 ============================
```

這段程式碼在做什麼：第一行用 `<b>` 與 `<i>` 標記出粗體、斜體；第二行整串染成 `TEAL`；第三行是兩行文本，`line_spacing=1.4` 拉開行距。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/08-文本Text-markup.mp4" controls width="560"></video>

> 提醒：RTM 的標記解析走 Pango→SVG 通道，**`<span foreground=…>` 這類屬性會解析失敗**（`ElementTree.ParseError: no element found`，樣例因此只用 `<b>`/`<i>`）；要單獨上色請給整串一個 `color`，或用 `Text` 的 `t2c`。

### `Paragraph` 

```python
def __init__(self, *text: str, line_spacing: float = -1, alignment: str | None = None, **kwargs) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `*text` | `str...` | 必填 | 每個位置引數是一段；樣例 3 段 / 2 段 |
| `line_spacing` | `float` | `-1` | 段間距；樣例 `0.6` |
| `alignment` | `str \| None` | `None` | 整塊對齊（`left`/`center`/`right`）；樣例 `"left"` / `"center"` |
| `**kwargs` | `Any` | — | 傳給文本（`font_size` / `color` / `font`）；樣例 `color=ORANGE, font="Arial"` |

#### 樣例：三段左對齊 / 段距 0.6 / 顏色與字型透傳

```python
import os
import subprocess
import sys
from real_time_manim import (
    Scene, Text, MarkupText, Paragraph, register_font,
    BLUE, GREEN, RED, ORANGE, YELLOW, TEAL, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT,
    FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class ParagraphDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("08-Paragraph", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— 每個位置引數是一段；alignment 控制整塊對齊 ——
        p1 = Paragraph("first paragraph", "second paragraph", "third",
                       alignment="left", font_size=32).move_to([-0.6, 0.9, 0])   #引數 “*text / alignment”
        win.play(Write(p1), FadeIn(cap('alignment="left"', p1)), run_time=0.8)

        # —— line_spacing：段間距 ——
        p2 = Paragraph("tight", "spacing", line_spacing=0.6,
                       alignment="center", font_size=32).move_to([-0.6, -1.4, 0])   #引數 “line_spacing”
        win.play(Write(p2), FadeIn(cap("line_spacing=0.6", p2)), run_time=0.8)

        # —— **kwargs 透傳：顏色 / 字型 ——
        p3 = Paragraph("colored", "paragraph", font_size=32, color=ORANGE,
                       font="Arial").move_to([2.6, -1.4, 0])   #引數 “**kwargs（color / font）”
        win.play(Write(p3), FadeIn(cap("color=ORANGE, font=Arial", p3)), run_time=0.8)
        win.play(Wait(0.5))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 4：register_font —— 臨時註冊字型檔案 ==========================
```

這段程式碼在做什麼：左邊上面是三段文本、`alignment="left"`；下面兩段把 `line_spacing` 收到 0.6、改成居中；右邊第二塊用 `**kwargs` 把 `color=ORANGE` 與 `font="Arial"` 透傳給整段文本。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/08-文本Text-paragraph.mp4" controls width="560"></video>

> 提醒：`alignment` 是**整塊**的對齊，不是每段獨立對齊；段與段之間用 `line_spacing` 控制，不是 `\n`（`\n` 會變成同一段裡的換行）。

### `register_font` ✅

```python
@contextmanager
def register_font(font_file: str | Path) -> Iterator[None]:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `font_file` | `str \| Path` | 必填 | 字型檔案路徑；樣例 `C:\Windows\Fonts\arial.ttf` |

**上下文管理器**：`with register_font(路徑):` 塊內註冊，塊內構造的 `Text` 就能按字型族名使用它。

#### 樣例：`with` 塊內註冊 + 塊外沿用 + 未註冊回退

```python
import os
import subprocess
import sys
from real_time_manim import (
    Scene, Text, MarkupText, Paragraph, register_font,
    BLUE, GREEN, RED, ORANGE, YELLOW, TEAL, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT,
    FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class RegisterFontDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("08-register_font", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— 用法：with 塊內註冊字型檔案，塊內構造的 Text 就能用這個族名 ——
        font_file = r"C:\Windows\Fonts\arial.ttf"   #引數 “font_file”：字型檔案路徑
        with register_font(font_file):   #引數 “font_file”
            t1 = Text("Registered: Arial", font="Arial", font_size=44).move_to([0, 0.9, 0])
            win.play(Write(t1), FadeIn(cap("with register_font(arial.ttf): Text(..., font=\"Arial\")", t1)), run_time=0.8)

        # —— 塊外用同一族名：字型快取裡已有，照常能排 ——
        t2 = Text("outside the with-block", font="Arial", font_size=36,
                  color=TEAL).move_to([0, -0.8, 0])
        win.play(Write(t2), FadeIn(cap("塊外沿用同一族名", t2)), run_time=0.8)

        # —— 不註冊時的對照：用系統裡沒有的族名會打警告並回退 ——
        t3 = Text("fallback family", font_size=36, color=GREY_B).move_to([0, -2.2, 0])
        win.play(Write(t3), FadeIn(cap("未註冊的族名會回退到預設字型", t3)), run_time=0.8)
        win.play(Wait(0.5))   #停留看結果
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：`with register_font(r"C:\Windows\Fonts\arial.ttf"):` 裡用 `font="Arial"` 排一行字；退出 `with` 後再用同一族名仍能排（字型快取已登記）；最後一行不給 `font`，用預設字型做對照——說明註冊的是"族名到檔案"的對映。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/08-文本Text-registerfont.mp4" controls width="560"></video>

> 提醒：註冊是按**字型檔案裡的族名**生效的（不是檔名）；`with` 塊隻影響註冊時機、不影響之後使用（同一程序內快取），換程序要重新註冊。

---

相關：[LaTeX 公式](09-LaTeX公式.md) · [Typst](10-Typst.md) · [容器與組合](06-容器與組合.md)
