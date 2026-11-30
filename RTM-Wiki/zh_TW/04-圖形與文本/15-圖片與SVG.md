# 圖片與 SVG

把點陣圖照片與 SVG 向量檔案放進場景的入口類。每個類各一條樣例，樣例裡把該類**全部可填引數**各改一次（`ImageMobjectFromCamera` 與 `VMobjectFromSVGPath` 原本"未單獨出片"，現在補上了）。

> **三個容易踩的點（都在樣例裡驗證過，兩引擎一致）**
> 1. 類名是 **`ImageMobject`**（小寫 `m`），不是舊文件裡的 `ImageMObject`；`real_time_manim` 頂層直接匯出 `ImageMobject`、`ImageMobjectFromCamera`、`SVGMobject`、`VMobjectFromSVGPath`、`Camera`；`AbstractImageMobject` **不在**頂層，要從 `manim.mobject.types.image_mobject` 匯入（一般不直接構造它）。
> 2. `SVGMobject(..., svg_default={...})` 是**整份**預設樣式表：鍵必須齊全（`color` / `fill_color` / `fill_opacity` / `stroke_color` / `stroke_opacity` / `stroke_width` / `opacity`），少一個就 `KeyError: 'color'`。
> 3. `VMobjectFromSVGPath(path_obj, ...)` 要的是**已解析的 `svgelements.Path`**（`se.Path("M 0 0 L 2 0 L 2 2 Z")`），直接傳 `d` 字串會拋 `AttributeError: 'str' object has no attribute 'approximate_arcs_with_quads'`——頁面舊錶格里寫的 `str` 是不對的。

## 引數

### `ImageMobject`

```python
def __init__(self, filename_or_array: StrPath | np.ndarray, scale_to_resolution: int = 1080, invert: bool = False, image_mode: str = "RGBA", **kwargs) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `filename_or_array` | `str \| Path \| np.ndarray` | 必填 | 圖片路徑（png/jpg…）或畫素陣列；樣例用 `../../zh_CN/04-图形与文本/assets/demo_photo.png` |
| `scale_to_resolution` | `int` | `1080` | 把圖片縮放到的目標解析度高度；調成 `120` 再配 `NEAREST` 會明顯畫素化 |
| `invert` | `bool` | `False` | 顏色反轉（掃描件/暗底圖常用） |
| `image_mode` | `str` | `'RGBA'` | 畫素模式（`'RGBA'` 帶透明通道，`'RGB'` 不帶） |

方法：`set_opacity(alpha)`、`get_pixel_array()`（返回 `(H, W, 4)` 的 `uint8` 陣列）、`set_resampling_algorithm(演算法)`。

#### 樣例：預設 / 低解析度+NEAREST / `invert` / `set_opacity`+`image_mode` / 讀畫素陣列

```python
import os
import sys
import svgelements as se
from PIL import Image
from real_time_manim import (
    Scene, ImageMobject, ImageMobjectFromCamera, SVGMobject, VMobjectFromSVGPath,
    Square, Circle, Triangle, Dot, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN,
    Create, FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class ImageDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("15-ImageMobject", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題
        photo = os.path.join(ASSETS, "demo_photo.png")   #引數 “filename_or_array”：圖片路徑

        # —— 預設：scale_to_resolution=1080 ——
        a = ImageMobject(photo).scale(1.1).move_to([-4.4, 0.9, 0])
        cap = Text("default", font_size=18, color=GREY_B).next_to(a, DOWN, buff=0.3)
        win.play(FadeIn(a), FadeIn(cap), run_time=0.5)

        # —— scale_to_resolution 調小 + NEAREST 重取樣：畫素化 ——
        b = ImageMobject(photo, scale_to_resolution=120)   #引數 “scale_to_resolution”
        b.set_resampling_algorithm(Image.Resampling.NEAREST)   #方法 “set_resampling_algorithm”
        b.scale(1.1).move_to([0, 0.9, 0])
        cap2 = Text("scale_to_resolution=120 + NEAREST", font_size=18, color=GREY_B).next_to(b, DOWN, buff=0.3)
        win.play(FadeIn(b), FadeIn(cap2), run_time=0.5)

        # —— invert=True：顏色反轉 ——
        c = ImageMobject(photo, invert=True).scale(1.1).move_to([4.4, 0.9, 0])   #引數 “invert”
        cap3 = Text("invert=True", font_size=18, color=GREY_B).next_to(c, DOWN, buff=0.3)
        win.play(FadeIn(c), FadeIn(cap3), run_time=0.5)

        # —— set_opacity + image_mode：半透明疊在另一張上 ——
        d = ImageMobject(photo, image_mode="RGB").scale(1.1).move_to([-1.4, -1.9, 0])   #引數 “image_mode”
        e = ImageMobject(photo).scale(1.1).move_to([-0.2, -1.9, 0])   #墊在下面的一張
        d.set_opacity(0.5)   #方法 “set_opacity(alpha)”
        cap4 = Text("set_opacity(0.5)  image_mode='RGB'", font_size=18, color=GREY_B).next_to(d, DOWN, buff=0.3)
        win.play(FadeIn(e), FadeIn(d), FadeIn(cap4), run_time=0.6)

        # —— get_pixel_array：把畫素陣列的形狀打成讀數 ——
        arr = d.get_pixel_array()   #方法 “get_pixel_array()”
        cap5 = Text("pixel_array %s %s" % (arr.shape, arr.dtype),
                    font_size=18, color=GREY_B).next_to(e, DOWN, buff=1.0)
        win.play(FadeIn(cap5), run_time=0.4)
        win.play(Wait(0.4))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 2：ImageMobjectFromCamera —— 把相機畫面當圖片 ==================
```

這段程式碼在做什麼：同一個檔案渲染五遍。

- 第一張預設（`scale_to_resolution=1080`）。
- 第二張把解析度壓到 120，並把重取樣演算法換成 `NEAREST`，放大看就是馬賽克。
- 第三張 `invert=True`，顏色整體反轉。
- 第四張 `image_mode='RGB'` 並 `set_opacity(0.5)`，半透明地疊在另一張同圖上，能看到下面那張透出來。
- 最後把 `get_pixel_array()` 的形狀與 dtype 打成讀數。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/15-图片与SVG-image.mp4" controls width="560"></video>

> 提醒：`scale_to_resolution` 決定"載入時把畫素降到多少"，影像在螢幕上顯示多大由 `.scale()`/`.set(height=…)` 決定；兩者都小的時候才看得出馬賽克，所以樣例特意把兩個方向都調小。

### `ImageMobjectFromCamera`

```python
def __init__(self, camera: MovingCamera, default_display_frame_config: dict | None = None, **kwargs) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `camera` | `Camera` | 必填 | 來源相機；場景裡就是 `self.camera`，要先 `capture_mobject(...)` 把畫面拍進 `pixel_array` 才有內容 |
| `default_display_frame_config` | `dict \| None` | `{"stroke_width": 3, "stroke_color": WHITE, "buff": 0}` | 外框預設樣式；樣例給了粗黃框 `{"stroke_width": 6, "stroke_color": YELLOW, "buff": 0}` |

方法：`add_display_frame(**kwargs)`（事後加/換外框，kwargs 覆蓋 `default_display_frame_config`）、`get_pixel_array()`。

#### 樣例：`capture_mobject` + 構造引數外框 + `add_display_frame`

```python
import os
import sys
import svgelements as se
from PIL import Image
from real_time_manim import (
    Scene, ImageMobject, ImageMobjectFromCamera, SVGMobject, VMobjectFromSVGPath,
    Square, Circle, Triangle, Dot, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN,
    Create, FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class ImageFromCameraDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("15-ImageMobjectFromCamera", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— 先在場景裡擺幾個物件，再用相機把它們“拍”下來 ——
        sq = Square(side_length=1.5, color=BLUE).move_to([-2.4, 1.4, 0])
        tri = Triangle(color=GREEN).scale(0.9).move_to([0.4, 1.4, 0])
        dot = Dot([2.6, 1.4, 0], color=ORANGE, radius=0.35)
        win.play(Create(sq), Create(tri), FadeIn(dot), run_time=0.5)
        self.camera.capture_mobject(VGroup(sq, tri, dot))   #把這三個物件畫進相機的畫素陣列

        # —— default_display_frame_config：構造時就指定外框樣式 ——
        img = ImageMobjectFromCamera(self.camera,
                                     default_display_frame_config={"stroke_width": 6, "stroke_color": YELLOW, "buff": 0})   #引數 “camera / default_display_frame_config”
        img.set(height=2.4).move_to([-3.6, -1.3, 0])
        win.play(FadeIn(img), run_time=0.7)   #外框是粗黃框

        # —— add_display_frame：事後加外框（可覆蓋樣式）——
        img2 = ImageMobjectFromCamera(self.camera)   #引數 “camera”
        img2.set(height=2.4).move_to([0.8, -1.3, 0])
        img2.add_display_frame(stroke_color=TEAL, buff=0.1)   #方法 “add_display_frame(**kwargs)”
        win.play(FadeIn(img2), run_time=0.7)
        win.play(Wait(0.4))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 3：AbstractImageMobject —— 畫素陣列三個方法 ====================
```

這段程式碼在做什麼：先在場景裡擺三個物件（方、三角、點），並用 `self.camera.capture_mobject(...)` 把它們"拍"進相機。然後用同一張相機畫面做兩個圖片物件——左邊那個在構造時就給了粗黃外框（`default_display_frame_config`），右邊那個用預設外框，並在事後 `add_display_frame(stroke_color=TEAL, buff=0.1)` 換成青色框。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/15-图片与SVG-imagefromcamera.mp4" controls width="560"></video>

> 提醒：它拿的是相機**當下**的 `pixel_array`，所以順序是"先擺物件 → `capture_mobject` → 再構造圖片物件"；之後再改場景不會回寫這張圖（它是靜態快照）。

### `AbstractImageMobject`

```python
def __init__(self, scale_to_resolution: int, pixel_array_dtype: str = "uint8", resampling_algorithm: Resampling = Resampling.BICUBIC, **kwargs) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `scale_to_resolution` | `int` | 必填 | 目標解析度高度（具體類 `ImageMobject` 已代填 `1080`） |
| `pixel_array_dtype` | `str` | `'uint8'` | 畫素陣列型別；樣例寫 `"uint8"` 並把它打成讀數 |
| `resampling_algorithm` | `Resampling` | `BICUBIC` | 縮放時的重取樣演算法；樣例 `Image.Resampling.BICUBIC` 與 `NEAREST` 對比 |

**不直接構造**（抽象基類，頂層也不匯出）：關心畫素陣列與重取樣時用它的方法——`get_pixel_array()`、`set_resampling_algorithm(...)`、`set_color(...)`。

#### 樣例：`NEAREST` + `set_color` + `BICUBIC` 對比

```python
import os
import sys
import svgelements as se
from PIL import Image
from real_time_manim import (
    Scene, ImageMobject, ImageMobjectFromCamera, SVGMobject, VMobjectFromSVGPath,
    Square, Circle, Triangle, Dot, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN,
    Create, FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class AbstractImageDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("15-AbstractImageMobject", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題
        photo = os.path.join(ASSETS, "demo_photo.png")

        # —— 抽象基類不直接構造：拿一個具體例項來用它的方法 ——
        img = ImageMobject(photo, scale_to_resolution=200, pixel_array_dtype="uint8")   #引數 “scale_to_resolution / pixel_array_dtype”
        img.set_resampling_algorithm(Image.Resampling.NEAREST)   #方法 “set_resampling_algorithm”
        img.scale(1.3).move_to([-3.4, 0.4, 0])
        arr = img.get_pixel_array()   #方法 “get_pixel_array()”
        cap = Text("dtype=%s shape=%s" % (arr.dtype, arr.shape),
                   font_size=18, color=GREY_B).next_to(img, DOWN, buff=0.35)
        win.play(FadeIn(img), FadeIn(cap), run_time=0.6)

        # —— set_color：整體染色 ——
        img.set_color(RED)   #方法 “set_color(color)”
        cap2 = Text("set_color(RED)", font_size=18, color=GREY_B).next_to(cap, DOWN, buff=0.2)
        win.play(FadeIn(cap2), run_time=0.4)

        # —— 同一張圖換個重取樣演算法（BICUBIC）：邊緣更平滑 ——
        img2 = ImageMobject(photo, scale_to_resolution=200, resampling_algorithm=Image.Resampling.BICUBIC)   #引數 “resampling_algorithm”
        img2.set(height=img.height).move_to([2.6, 0.4, 0])
        cap3 = Text("resampling=BICUBIC", font_size=18, color=GREY_B).next_to(img2, DOWN, buff=0.35)
        win.play(FadeIn(img2), FadeIn(cap3), run_time=0.5)
        win.play(Wait(0.4))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 4：SVGMobject —— 向量檔案 ======================================
```

這段程式碼在做什麼：拿一個 `ImageMobject` 例項來演示基類介面。

- 先給 `scale_to_resolution=200`、`pixel_array_dtype="uint8"` 並用 `NEAREST` 重取樣，讀一次 `get_pixel_array()` 的 dtype/形狀打在下面。
- 再呼叫 `set_color(RED)` 把整張圖染色。
- 右側放同一張圖，但用 `resampling_algorithm=BICUBIC`，邊緣比左側平滑。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/15-图片与SVG-abstractimage.mp4" controls width="560"></video>

> 提醒：`set_color()` 是把整張圖"染一層色"（乘算），不是調色盤替換；要淡入淡出用 `set_opacity()` 更自然。

### `SVGMobject`

```python
def __init__(self, file_name: str | Path | None = None, should_center: bool = True, height: float | None = 2, width: float | None = None, color: ManimColor | None = None, opacity: float | None = None, fill_color: ManimColor | None = None, fill_opacity: float | None = None, stroke_color: ManimColor | None = None, stroke_opacity: float | None = None, stroke_width: float | None = None, svg_default: dict | None = None, path_string_config: dict | None = None, use_svg_cache: bool = True, **kwargs) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `file_name` | `str \| Path \| None` | `None` | SVG 檔案路徑（樣例 `../../zh_CN/04-图形与文本/assets/demo_icon.svg`） |
| `should_center` | `bool` | `True` | 是否把圖形移到原點居中；`False` 保留檔案裡的座標原點 |
| `height` | `float \| None` | `2` | 載入後的高度（樣例 `1.1`、`1.5`） |
| `width` | `float \| None` | `None` | 按寬度縮放（與 `height` 二選一；樣例 `2.2`） |
| `color` | `ManimColor \| None` | `None` | 統一顏色（填充與描邊都變）；樣例 `WHITE` |
| `opacity` | `float \| None` | `None` | 整體不透明度；樣例 `0.6` |
| `fill_color` | `ManimColor \| None` | `None` | 填充色；樣例 `TEAL` |
| `fill_opacity` | `float \| None` | `None` | 填充不透明度；樣例 `0.8` |
| `stroke_color` | `ManimColor \| None` | `None` | 描邊色；樣例 `ORANGE` |
| `stroke_opacity` | `float \| None` | `None` | 描邊不透明度；樣例 `1.0` |
| `stroke_width` | `float \| None` | `None` | 描邊寬度；樣例 `8` |
| `svg_default` | `dict \| None` | `None` | **整份**預設樣式表（鍵要齊全，否則 `KeyError: 'color'`）；一般用上面那些 `fill_*`/`stroke_*` 引數更省事 |
| `path_string_config` | `dict \| None` | `None` | 傳給每條路徑解析的配置（如 `{"long_lines": True}`） |
| `use_svg_cache` | `bool` | `True` | 複用同文件的解析快取；作圖對比時可關掉 |

返回 `SVGMobject`（子物件是各條路徑，可逐個變色/動畫）；`Text` 本身就是它的子類。

#### 樣例：預設 / `height`+`color` / `width` / `should_center` / 填充描邊六件套 / `svg_default` / 逐路徑變色

```python
import os
import sys
import svgelements as se
from PIL import Image
from real_time_manim import (
    Scene, ImageMobject, ImageMobjectFromCamera, SVGMobject, VMobjectFromSVGPath,
    Square, Circle, Triangle, Dot, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN,
    Create, FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class SVGDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("15-SVGMobject", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題
        icon_path = os.path.join(ASSETS, "demo_icon.svg")   #引數 “file_name”

        # —— 預設：height=2、should_center=True ——
        i1 = SVGMobject(icon_path).move_to([-5.4, 0.9, 0])
        win.play(FadeIn(i1), FadeIn(Text("default", font_size=18, color=GREY_B).next_to(i1, DOWN, buff=0.2)), run_time=0.5)

        # —— height / color：只想變高和統一顏色 ——
        i2 = SVGMobject(icon_path, height=1.1, color=WHITE).move_to([-2.8, 0.9, 0])   #引數 “height / color”
        win.play(FadeIn(i2), FadeIn(Text("height=1.1 color=WHITE", font_size=18, color=GREY_B).next_to(i2, DOWN, buff=0.2)), run_time=0.5)

        # —— width：按寬度縮放（與 height 二選一）——
        i3 = SVGMobject(icon_path, width=2.2).move_to([0.2, 0.9, 0])   #引數 “width”
        win.play(FadeIn(i3), FadeIn(Text("width=2.2", font_size=18, color=GREY_B).next_to(i3, DOWN, buff=0.2)), run_time=0.5)

        # —— should_center=False：不再居中（原點保持在檔案原點）——
        i4 = SVGMobject(icon_path, height=1.1, should_center=False).move_to([2.6, 0.9, 0])   #引數 “should_center”
        win.play(FadeIn(i4), FadeIn(Text("should_center=False", font_size=18, color=GREY_B).next_to(i4, DOWN, buff=0.2)), run_time=0.5)

        # —— 填充/描邊六件套 + opacity ——
        i5 = SVGMobject(icon_path, height=1.5, opacity=0.6, fill_color=TEAL, fill_opacity=0.8,
                        stroke_color=ORANGE, stroke_opacity=1.0, stroke_width=8,
                        use_svg_cache=False).move_to([-4.6, -2.0, 0])   #引數 “opacity / fill_* / stroke_* / use_svg_cache”
        win.play(FadeIn(i5), FadeIn(Text("fill/stroke 六件套", font_size=18, color=GREY_B).next_to(i5, DOWN, buff=0.2)), run_time=0.6)

        # —— svg_default / path_string_config：覆蓋檔案內部預設樣式 ——
        # svg_default 是**整份**預設樣式表（鍵必須齊全，缺一個就 KeyError）
        i6 = SVGMobject(icon_path, height=1.5,
                        svg_default={"color": None, "fill_color": RED, "fill_opacity": 1.0,
                                     "stroke_color": YELLOW, "stroke_opacity": 1.0,
                                     "stroke_width": 6, "opacity": None},
                        path_string_config={"long_lines": True}).move_to([-1.4, -2.0, 0])   #引數 “svg_default / path_string_config”
        win.play(FadeIn(i6), FadeIn(Text("svg_default={整份樣式表}", font_size=18, color=GREY_B).next_to(i6, DOWN, buff=0.2)), run_time=0.6)

        # —— 子物件是各條路徑：可以逐個變色 ——
        i7 = SVGMobject(icon_path, height=1.5).move_to([2.2, -2.0, 0])
        i7[0].set_color(PURPLE)   #第一條路徑（星形）
        i7[1].set_color(GREEN)   #第二條路徑（圓）
        win.play(FadeIn(i7), FadeIn(Text("i7[0] / i7[1] 分別變色", font_size=18, color=GREY_B).next_to(i7, DOWN, buff=0.2)), run_time=0.6)
        win.play(Wait(0.4))   #停留看結果
        win.close()   #關閉 RTM 視窗


# ===== 樣例 5：VMobjectFromSVGPath —— 手頭的 path 資料 =====================
```

這段程式碼在做什麼：同一個圖示七連拍。

- 預設：高 2、居中。
- `height=1.1` 加 `color=WHITE`。
- `width=2.2`。
- `should_center=False`：能看到它沒被搬回原點。
- `opacity` + `fill_color/fill_opacity` + `stroke_color/stroke_opacity/stroke_width` 一起給，並 `use_svg_cache=False`。
- `svg_default` 給一整份樣式表（紅填充黃描邊），並配 `path_string_config`。
- 最後把 `i7[0]`（星形）和 `i7[1]`（圓）分別染成紫色和綠色，證明子物件就是一條條路徑。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/15-图片与SVG-svg.mp4" controls width="560"></video>

> 提醒：`color` 會同時蓋掉填充與描邊，想讓填充和描邊不同色就別用 `color`，改用 `fill_color` + `stroke_color`；`svg_default` 一旦給了就會**替換**整套預設樣式（不是合併），所以樣例裡七個鍵全寫上了。

### `VMobjectFromSVGPath`

```python
def __init__(self, path_obj: svgelements.Path, long_lines: bool = False, should_subdivide_sharp_curves: bool = False, should_remove_null_curves: bool = False, **kwargs) -> None:
```

| 引數 | 型別 | 預設值 | 說明 |
| --- | --- | --- | --- |
| `path_obj` | `svgelements.Path` | 必填 | **已解析**的路徑物件：`se.Path("M 0 0 L 2 0 L 2 2 Z")`； 傳 `str` 拋 `AttributeError: 'str' object has no attribute 'approximate_arcs_with_quads'` |
| `long_lines` | `bool` | `False` | 長直線段的拆分方式（樣例 `True` 對比） |
| `should_subdivide_sharp_curves` | `bool` | `False` | 尖角處細分（樣例 `True`） |
| `should_remove_null_curves` | `bool` | `False` | 移除零長度線段（樣例 `True`，路徑裡特意塞了兩個重複點） |

`Text` / `MathTex` 的每個字形葉子就是這類物件（所以它其實一直在被常態渲染）；只有"手頭只有 `d` 資料、沒有 SVG 檔案"時才需要自己構造。

#### 樣例：三角形 / `long_lines` / 三個開關 / 從 SVG 檔案抄來的 `d`

```python
import os
import sys
import svgelements as se
from PIL import Image
from real_time_manim import (
    Scene, ImageMobject, ImageMobjectFromCamera, SVGMobject, VMobjectFromSVGPath,
    Square, Circle, Triangle, Dot, Text, VGroup,
    BLUE, GREEN, RED, ORANGE, YELLOW, PURPLE, TEAL, GOLD, GREY_B, WHITE,
    UP, DOWN, LEFT, RIGHT, ORIGIN,
    Create, FadeIn, FadeOut, Write,
)
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class SVGPathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #建立一個 RTM 視窗
        win.scene = self   #將名為 “self” 的 manim 視窗，繫結給名為 “win” 的 RTM 視窗
        title = Text("15-VMobjectFromSVGPath", font_size=30, color=YELLOW).to_edge(UP)   #頁面標題
        win.play(Write(title), run_time=0.4)   #寫出標題

        # —— path_obj 必須是已解析的 svgelements.Path（直接傳字串會拋錯）——
        tri = VMobjectFromSVGPath(se.Path("M 0 0 L 2 0 L 2 2 Z"), color=TEAL).move_to([-4.4, 1.0, 0])   #引數 “path_obj”
        win.play(Create(tri), FadeIn(Text("se.Path(\"M 0 0 L 2 0 L 2 2 Z\")", font_size=18, color=GREY_B).next_to(tri, DOWN, buff=0.25)), run_time=0.6)

        # —— long_lines：長直線段的拆分方式 ——
        curve = VMobjectFromSVGPath(se.Path("M 0 0 C 1 0 2 1 2 2 L 5 2 Z"),
                                    long_lines=True, color=GOLD).move_to([-0.9, 1.0, 0])   #引數 “long_lines”
        win.play(Create(curve), FadeIn(Text("long_lines=True", font_size=18, color=GREY_B).next_to(curve, DOWN, buff=0.25)), run_time=0.6)

        # —— should_subdivide_sharp_curves：尖角處細分 ——
        sharp = VMobjectFromSVGPath(se.Path("M 0 0 L 2 0 L 2 2 L 0 2 Z"),
                                    should_subdivide_sharp_curves=True, color=ORANGE).move_to([2.8, 1.0, 0])   #引數 “should_subdivide_sharp_curves”
        win.play(Create(sharp), FadeIn(Text("should_subdivide_sharp_curves=True", font_size=18, color=GREY_B).next_to(sharp, DOWN, buff=0.25)), run_time=0.6)

        # —— should_remove_null_curves：丟掉零長度線段 ——
        nulls = VMobjectFromSVGPath(se.Path("M 0 0 L 0 0 L 2 0 L 2 0 L 2 2 Z"),
                                    should_remove_null_curves=True, color=PURPLE).move_to([-3.0, -2.0, 0])   #引數 “should_remove_null_curves”
        win.play(Create(nulls), FadeIn(Text("should_remove_null_curves=True", font_size=18, color=GREY_B).next_to(nulls, DOWN, buff=0.25)), run_time=0.6)

        # —— 從 SVG 檔案裡抄一條 d 也能這樣用 ——
        star = VMobjectFromSVGPath(se.Path("M 60 8 L 74 45 L 114 45 L 82 68 L 94 106 L 60 82 L 26 106 L 38 68 L 6 45 L 46 45 Z"),
                                   color=YELLOW).scale(0.02).move_to([1.2, -2.0, 0])
        win.play(Create(star), FadeIn(Text("從 demo_icon.svg 抄來的 d", font_size=18, color=GREY_B).next_to(star, DOWN, buff=0.25)), run_time=0.6)
        win.play(Wait(0.4))   #停留看結果
        win.close()   #關閉 RTM 視窗
```

這段程式碼在做什麼：把四個 `d` 字串交給 `se.Path(...)` 解析後，再餵給 `VMobjectFromSVGPath`。

- 三角形：最基本用法。
- 帶曲線的路徑：配 `long_lines=True`。
- 正方形：配 `should_subdivide_sharp_curves=True`。
- 帶重複點的路徑：配 `should_remove_null_curves=True`。

最後從 `demo_icon.svg` 裡抄出星形的 `d`，用同樣的方式畫出來。

<video src="../../zh_CN/04-图形与文本/assets/RTM output/15-图片与SVG-svgpath.mp4" controls width="560"></video>

> 提醒：`long_lines` / `should_subdivide_sharp_curves` / `should_remove_null_curves` 這三個開關的註釋裡寫著"只在 OpenGL 渲染器下生效"——非 OpenGL 路徑下傳了也**不會報錯**，只是形狀不變，樣例把它們都畫出來便於對照。

---

相關：[文本 Text](08-文本Text.md) · [花括號標註](16-花括號標註.md) · [容器與組合](06-容器與組合.md)
