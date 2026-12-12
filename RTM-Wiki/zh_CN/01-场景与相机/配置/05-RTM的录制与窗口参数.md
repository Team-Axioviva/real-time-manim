# RTM 的录制与窗口参数

RTM 没有 `manim` 命令行、也不读 `manim` 的 `config`：**录制**由 `real_time_manim.record` 的两个函数完成（`fast_record_scene` 离线满速 / `record_scene` 实时可见），**窗口与画幅与帧率**由 `MLWindow(w, h, fps=...)` 决定：默认 1920×1080@60，任意偶数边长 320–7680 px（面积 ≤ 33.2 Mpx）和任意整数 1–240 fps 都接受。这页是 RTM 自己的核心参数，逐个出片。

## 参数

### `fast_record_scene(...)`（离线快速录制）

```python
def fast_record_scene(scene, out_path=None, *, fps=60, hidden=True,
                      count_only=False, segment=None, overwrite=True,
                      cleanup=True, verbose=True, jobs=None,
                      encoder=None, crf=None, preset=None, bitrate=None,
                      threads=None, vaapi_device=None) -> dict:
```

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `scene` | `Scene` 类 / 实例 / 无参可调用 | —（必填） | 要跑的场景。**能填**：场景类（最常用）、场景实例、任何不收参数的函数（见样例） |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | 输出 `.mp4` 的**文件路径**（不是目录模板）；子目录自动创建；一个场景开多个窗口时后续窗口追加 `_partN` |
| `fps` | `int \| None` | `None` → 60 | 输出帧率，任意整数 1–240。它同时决定编码器的 `-framerate` 和 play 的帧网格；矩阵外的值打印一行提示，非整数 / <1 / >240 抛 `OutputFormatError`（见样例） |
| `hidden` | `bool` | `True` | **能填** `True`（窗口从不弹出，离线满速）/ `False`（边渲边弹窗） |
| `count_only` | `bool` | `False` | 探测模式：只数帧数，不采集、不做 GPU 渲染、不写文件 |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` 按帧区间导出 **BMP 目录**（`out_path` 变成目录），而不是一个 MP4 |
| `overwrite` | `bool` | `True` | `False` 时目标文件已存在就抛 `FileExistsError` |
| `cleanup` | `bool` | `True` | 录完删本次运行的临时输出；共享的 `media/Tex` / `media/texts` 缓存保留。`False` 连本次临时输出也保留 |
| `verbose` | `bool` | `True` | 打不打每个窗口的进度行 |
| `jobs` | `int \| "auto" \| None` | `None`（`RTM_JOBS` 可改默认） | 并行的 worker 进程数，见下面的「并行录制」 |
| `encoder` / `crf` / `preset` / `bitrate` / `threads` / `vaapi_device` | — | 见「编码器参数」 | 编码器与质量/码率；默认 x264 `-crf 18 -preset fast` |

**返回**：`dict` —— `{"out_path": ..., "windows": [...], "files": [...], "with_audio": [...]}`，`files` 是磁盘上真实存在的输出（`count_only` 时为空）。

**并行录制**（`jobs=N`）会把场景分到多个进程。每个 worker 仍然要重建 mobject（manim 场景不能 pickle），但昂贵的纯数据可以只准备一次：放到 `@classmethod prepare()` 里，用 `prepared()` 读取。父进程算一次，各 worker 直接加载 pickle。

不想每次调用都写 `jobs=`，可以设环境变量：`export RTM_JOBS=auto`（或 `RTM_JOBS=4`），之后这个 shell 里的每次 `fast_record_scene` 都按它来。显式参数优先，包括用 `jobs=1` 在变量开着时强制单进程；写错的值会被忽略，不会让渲染失败。

单进程录制只用一个 Python 核加编码器（16 核机器上约 3 核），**并行是唯一能吃多核的开关**。实测 1080 帧场景：单进程 14.0 s / 3.4 核，`RTM_JOBS=auto` 8.9 s / 8.5 核。

**但短片别开 `jobs`（实测）**：每个 worker 都要重新 import 并重建场景（约 2–4 s），而 `jobs="auto"` 即使最后判定「不拆分」，也已经付了探测成本（建一次 `FrameServer`、试跑几帧计时）。所以 4 s / 240 帧的片子反而更慢：

| 配置 | vector | heavy | static |
| --- | --- | --- | --- |
| `jobs=None`（默认） | 13 ms/帧 | 18 ms/帧 | 9 ms/帧 |
| `jobs="auto"` | 14 | 20 | 12 |
| `jobs=4` | 16 | 19 | 15 |

20 s 的片子才翻转：heavy 单进程 20.9 s → `jobs=4` 17.2 s（1.21×）。经验值：**< 8 s 用 `jobs=None`；8 s 以上用 `auto`；长片、或同一场景要反复重渲，用固定 `jobs=4`。**

**编码参数对速度几乎没有影响**：`crf` 18（默认）和 23 的耗时差在噪声内（4 s 短片：text 3.24 vs 3.07 s，heavy 4.25 vs 4.41 s），`preset` 默认 `fast`。和 ManimCE 比速度时用 `RTM_CRF=23` 对齐 CE 写死的 23，别拿 RTM 的 18 去比 CE 的 23。

**和 ManimCE 比速度**：用 `scripts/bench/compare.py`（每个 case 交替 RTM→CE、取 3 次中位数），不要分两批跑——同一台笔记本前后能漂 ±15%。CE 的 `max_inflight_encoders`（环境变量 `CE_INFLIGHT`）在这里不是杠杆：1→4 实测没有变化（vector 29→30、heavy 105→107、图片 133→145 ms/帧），因为 CE 卡在 CPU 光栅化，不是编码。实测 1080p60、4 s 短片、RTM `crf=23`：vector 13 vs 29（2.2×）、heavy 18 vs 105（5.8×）、text 13 vs 25（1.9×）、static 9 vs 19（2.1×）、图片 10 vs 133（13×）、图片+遮罩 9 vs 236（26×）。

> `jobs=N` 渲染出的**帧**和单进程（`jobs=None`）逐帧一致（240 帧和 1080 帧、带 updater 的场景都验过），但两个 `.mp4` 文件不是逐字节相同：每个 worker 各自编码自己的片段，再用 `-c copy` 拼接，每段都从 IDR 开始，x264 对这些帧的重建会略有差异。要判断「渲染器是否一致」，用无损编码（`crf=0`，此时重建就是输入）再比帧；具体命令见 `tests/README.md`。依赖每个动画 `finish()` 副作用的场景仍然建议用 `jobs=None`。

```python
from real_time_manim import Scene, prepared, shared_prepare

class Film(Scene):
    @classmethod
    def prepare(cls):
        return {"verts": build_terrain()}      # 只能是 numpy/dict/list 等

    def construct(self):
        data = prepared()                      # 不在录制流程里时返回 None
        world = shared_prepare("world-v3", build_world)   # 同样只算一次
```

`prepared()` 在场景被直接运行（没有录制器）时返回 `None`，所以需要独立运行的话自己留个兜底。`shared_prepare(key, builder, version=...)` 是一个跨进程小缓存，适合不方便改成 classmethod 的调用；builder 的输入变了就递增 `version`。

#### 样例：`scene`（类 / 实例 / 无参可调用）

同一个场景用三种传法各录一段：传类（RTM 自己建实例、跑 `setup()`+`construct()`）、传实例、传一个不收参数的函数。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class SceneFormDemo(Scene):
    TAG = "scene = class"   #传法标签：类 / 实例 / 无参可调用

    def construct(self):
        win = MLWindow(960, 540)   #创建一个 RTM 窗口
        win.scene = self   #将名为 “self” 的 manim 窗口，绑定给名为 “win” 的 RTM 窗口
        label = Text(self.TAG, font_size=40, color=YELLOW).to_edge(UP)   #上屏显示当前的传法
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   #蓝色方块
        self.add(label)   #把标签放进场景
        win.play(Create(sq), run_time=0.8)   #画出方块
        win.play(sq.animate.scale(1.2), run_time=0.6)   #方块放大
        win.play(Wait(0.5))   #进行 0.5s 的等待
        win.close()   #关闭 RTM 窗口


class SceneFormInstance(SceneFormDemo):
    TAG = "scene = instance"   #同一个场景，改成实例形态


class SceneFormCallable(SceneFormDemo):
    TAG = "scene = callable"   #同一个场景，改成无参可调用形态


def run_callable():
    SceneFormCallable().construct()   #无参可调用形态：一个不收参数的函数，把场景跑完


if __name__ == "__main__" and ("scene_forms" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(SceneFormDemo, out_path="scene_class.mp4", verbose=True)   #类：最常用的形态
    fast_record_scene(SceneFormInstance(), out_path="scene_instance.mp4", verbose=True)   #实例：自己先建好再传
    fast_record_scene(run_callable, out_path="scene_callable.mp4", verbose=True)   #无参可调用：流程完全自己写
```

这段代码在做什么：三个子类只是把标签换成了 `scene = class` / `scene = instance` / `scene = callable`，场景内容一模一样；然后用三条 `fast_record_scene` 调用分别以**类、实例、无参可调用**三种形态录制，出来的三段画面对应视频里的三格。

传类时 RTM 会替你建实例并跑 `setup()`+`construct()`；传实例就跑你给的那个；传函数则只调用它，跑什么全由函数自己写（样例里就是 `SceneFormCallable().construct()`）。

<video src="assets/RTM output/05-RTM的录制与窗口参数-scene_forms.mp4" controls width="560"></video>

> 提醒：传无参可调用时 RTM **不会**替你调 `setup()`——如果你的场景依赖 `setup()`（比如 `MovingCameraScene` 的取景框是在 `setup()` 里建的），要么传类/实例，要么在函数里自己调。日常一律传类就好。

#### 样例：`out_path`（输出路径）

`out_path` 就是「文件落在哪」：直接给文件路径，不存在的子目录自动创建，不走 `media_dir` 那套目录模板。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class OutPathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #创建一个 RTM 窗口
        win.scene = self   #将名为 “self” 的 manim 窗口，绑定给名为 “win” 的 RTM 窗口
        label = Text("out_path = clips/demo.mp4", font_size=38,
                     color=YELLOW).to_edge(UP)   #上屏显示输出路径
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   #蓝色方块
        self.add(label)   #把标签放进场景
        win.play(Create(sq), run_time=0.8)   #画出方块
        win.play(sq.animate.scale(1.2), run_time=0.6)   #方块放大
        win.play(Wait(0.5))   #进行 0.5s 的等待
        win.close()   #关闭 RTM 窗口


if __name__ == "__main__" and ("out_path" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(OutPathDemo, out_path="clips/demo.mp4", verbose=True)   #out_path 直接给文件路径，子目录自动创建
```

这段代码在做什么：场景内容和上一个样例一样，只是调用里 `out_path="clips/demo.mp4"` ——输出直接落到 `clips/` 子目录下的 `demo.mp4`，`clips/` 不存在会自动建。

页面里嵌的这条视频就是这个文件本身（最终按命名规范发布为 `assets/RTM output/05-RTM的录制与窗口参数-out_path.mp4`）。

<video src="assets/RTM output/05-RTM的录制与窗口参数-out_path.mp4" controls width="560"></video>

> 提醒：
>
> - 不传 `out_path` 时默认写到 `~/Downloads/output.mp4`，一不小心就把桌面下载目录塞满了——建议每次都显式给路径。
> - 多窗口场景第二个窗口会写 `xxx_part2.mp4`，别和自己给的文件名打架。

#### 样例：`fps`（帧率可配）

同一个场景分别请求 `fps=30` 和 `fps=60` 各录一段：**两段都按请求出片**——30 fps 是 57 帧，60 fps 是 114 帧，时长都是 1.90 s。帧网格（`ce_frame_count`）也按该帧率排，所以 `scene.time` 的推进和动画节奏跟着帧率走，不是把 60 fps 的片子快放/慢放。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class FpsDemo(Scene):
    FPS = 30   #请求的帧率：30 就真的出 30 fps（帧数是 60 fps 的一半）

    def construct(self):
        win = MLWindow(960, 540)   #创建一个 RTM 窗口
        win.scene = self   #将名为 “self” 的 manim 窗口，绑定给名为 “win” 的 RTM 窗口
        label = Text("fps = %d" % self.FPS, font_size=40, color=YELLOW).to_edge(UP)   #上屏显示请求的帧率
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   #蓝色方块
        self.add(label)   #把标签放进场景
        win.play(Create(sq), run_time=0.8)   #画出方块
        win.play(sq.animate.scale(1.2), run_time=0.6)   #方块放大
        win.play(Wait(0.5))   #进行 0.5s 的等待
        win.close()   #关闭 RTM 窗口


class FpsDemo60(FpsDemo):
    FPS = 60   #同一个场景，请求 60 fps


if __name__ == "__main__" and ("fps" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(FpsDemo, out_path="fps_30.mp4", fps=30, verbose=True)   #fps=30：按 30 fps 出片（帧网格也跟着改成 30）
    fast_record_scene(FpsDemo60, out_path="fps_60.mp4", fps=60, verbose=True)   #fps=60：同一场景，114 帧
```

这段代码在做什么：两段只差调用里的 `fps=30` / `fps=60`（场景里只是把数字打到标签上）。区别全在时间轴上：30 fps 那段 1.90 s 只有 57 帧，60 fps 那段是 114 帧，动作在屏幕上的速度一样。

30 fps（1920×1080，57 帧）：

<video src="assets/RTM output/05-RTM的录制与窗口参数-fps-30.mp4" controls width="560"></video>

60 fps（1920×1080，114 帧）：

<video src="assets/RTM output/05-RTM的录制与窗口参数-fps-60.mp4" controls width="560"></video>

> 提醒：矩阵外的整数（例如 75）仍然照渲，只打印一行 `[rtm] 75 fps is outside the tested rates ...`；非整数、<1、>240 会抛 `OutputFormatError`，不会悄悄改成 60。

#### 样例：`count_only` / `segment` / `overwrite` / `cleanup` / `verbose`（不出片）

这五个参数改的是「录不录、录到哪、覆盖不覆盖、留不留临时目录、说不说话」，画面内容一模一样（甚至不产视频），所以只给代码和实测输出，不贴视频。下面这段探针在 demo 脚本里，跑 `python 05-RTM的录制与窗口参数.py probes` 可复现：

```python
if __name__ == "__main__" and "probes" in sys.argv[1:]:
    result = fast_record_scene(FpsDemo, out_path="probe_count.mp4", count_only=True, verbose=True)   #count_only：只数帧，不采集也不写文件
    print("count_only 的返回值：", result)   #out_path 照常返回，但磁盘上没有这个文件
    fast_record_scene(FpsDemo, out_path="probe_bmp", segment=(0, 30), verbose=True)   #segment：按帧区间导出 BMP 目录，不是 MP4
    fast_record_scene(FpsDemo, out_path="probe_clean.mp4", cleanup=False, verbose=True)   #cleanup=False：保留本次运行的临时输出
    try:
        fast_record_scene(FpsDemo, out_path="probe_clean.mp4", overwrite=False, verbose=True)   #overwrite=False：目标已存在就报错
    except FileExistsError as exc:
        print("overwrite=False 的报错：", exc)   #FileExistsError：target already exists
    fast_record_scene(FpsDemo, out_path="probe_quiet.mp4", verbose=False)   #verbose=False：不打进度行
```

实测输出（依次）：

| 参数 | 实测行为 |
| --- | --- |
| `count_only=True` | 打印 `[FastRecord] Count: 114 frames`，不写任何文件；返回值的 `files` 是空列表 |
| `segment=(0, 30)` | 打印 `[FastRecord] BMP mode (0, 30)` 和 `[FastRecord] BMP: 30 frames in ...`，目录里是 `frame_000000.bmp` ~ `frame_000029.bmp` |
| `cleanup=False` | 本次运行的临时输出保留在原地（默认只删它；共享缓存始终保留） |
| `overwrite=False` | 目标已存在时抛 `FileExistsError: target already exists: ... (pass overwrite=True to replace it)` |
| `verbose=False` | 不打 `[record] window #1 -> ...` / `[FastRecord] ...` 这些进度行 |

> 提醒：
>
> - `segment` 导出的是**BMP 序列**（未压缩，很占盘），拿它对接逐帧工具链；只想知道「这段动画有多少帧」就用 `count_only=True`，最快。
> - `overwrite=False` 的保护只看文件存不存在，不比内容——批量脚本里很适合用来防覆盖。

### `record_scene(...)`（实时可见窗口录制）

```python
def record_scene(scene, out_path=None, *, fps=60, overwrite=True,
                 cleanup=True, verbose=True, encoder=None, crf=None,
                 preset=None, bitrate=None, threads=None,
                 vaapi_device=None) -> dict:
```

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `scene` | `Scene` 类 / 实例 / 无参可调用 | —（必填） | 要跑的场景，三种形态同 `fast_record_scene` |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | 输出 `.mp4` 文件路径，同上 |
| `fps` | `int` | `60` | 采集帧率（后台线程按它抓窗口）；同样只支持 60 |
| `overwrite` | `bool` | `True` | 同 `fast_record_scene` |
| `cleanup` | `bool` | `True` | 同 `fast_record_scene` |
| `verbose` | `bool` | `True` | 同 `fast_record_scene` |
| `encoder` 等 | — | 见「编码器参数」 | 同 `fast_record_scene`（实时管道同样直接送 ffmpeg） |

和 `fast_record_scene` 的区别只有一条：**窗口必须可见**，动画按真实时间播放，后台线程边看边抓屏（底层是 `win.start_record(...)` … `win.stop_record()`）。适合「渲染的同时给人看」的场合；批量出片用 `fast_record_scene` 快得多。

#### 样例：`record_scene`

同一个动画走实时录制：弹出可见窗口、按墙钟播完、后台抓屏合成 mp4。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class RecordSceneDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #创建一个 RTM 窗口
        win.scene = self   #将名为 “self” 的 manim 窗口，绑定给名为 “win” 的 RTM 窗口
        label = Text("record_scene = live window", font_size=38,
                     color=YELLOW).to_edge(UP)   #实时录制：窗口可见
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   #蓝色方块
        self.add(label)   #把标签放进场景
        win.play(Create(sq), run_time=0.8)   #画出方块
        win.play(sq.animate.scale(1.2), run_time=0.6)   #方块放大
        win.play(Wait(0.5))   #进行 0.5s 的等待
        win.close()   #关闭 RTM 窗口


if __name__ == "__main__" and ("record_scene" in sys.argv[1:] or not sys.argv[1:]):
    record_scene(RecordSceneDemo, out_path="record_scene.mp4", fps=60, verbose=True)   #实时可见窗口录制：弹窗、按真实时间跑
```

这段代码在做什么：场景内容和前面一样（标签换成 `record_scene = live window`），但录制走的是 `record_scene`——你会看到窗口真的弹出来把动画播完，控制台打印 `[Record] Recording to ... at 60 fps`，收尾时报告 `Captured N frames in X.Xs (... fps), encoding ...`。

输出视频的时间和真实播放一致。

<video src="assets/RTM output/05-RTM的录制与窗口参数-record_scene.mp4" controls width="560"></video>

> 提醒：实时录制的**帧数不保证和离线渲染对齐**——它按墙钟走（含窗口启动/收尾时间），抓屏速度还受机器性能限制（本机实测约 6.5 帧/秒抓屏，成片按实际时长重排到 60fps，画面略卡但节奏正确：130 帧 / 2.17s，对比离线的 114 帧 / 1.90s）。
>
> 要帧级可复现的输出，用 `fast_record_scene`。

### 编码器参数（`encoder` / `crf` / `preset` / `bitrate` / `threads` / `vaapi_device`）

两个录制函数都接受同一组编码参数，默认值就是文档里所有数据、所有成片的出处：**x264 `-crf 18 -preset fast`**。一个都不传时，ffmpeg 命令与之前逐字节相同。

| 参数 | 环境变量 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `encoder` | `RTM_VIDEO_ENCODER` | `libx264` | 任意 ffmpeg H.264 编码器：`h264_vaapi`（Linux 核显/独显）、`h264_nvenc`（NVIDIA）、`h264_qsv`（Intel QSV）、`h264_videotoolbox`（macOS） |
| `crf` | `RTM_VIDEO_CRF` | `18` | 质量 0–51（越小越好）：x264 的 CRF、NVENC 的 CQ、VAAPI 的 QP、QSV 的 global_quality。给硬件编码器时用它替代码率 |
| `preset` | `RTM_VIDEO_PRESET` | `fast` | x264 / NVENC 的速度档（`ultrafast` … `veryslow`）；没有该选项的编码器忽略它 |
| `bitrate` | `RTM_VIDEO_BITRATE` | 硬件默认 `12M` | 用码率而不是质量；`-bufsize` 取 2 倍码率 |
| `threads` | — | 编码器自选 | 限制编码线程数；`jobs=N` 并行时按 `(cpu - jobs) / jobs` 自动算 |
| `vaapi_device` | `RTM_VAAPI_DEVICE` | 第一个 `/dev/dri/renderD*` | `*_vaapi` 的渲染节点；机器上没有时抛 `ValueError` 并提示换回 `libx264` |

```python
fast_record_scene(MyScene, "gpu.mp4", encoder="h264_vaapi", crf=22)   #Linux 硬件编码
record_scene(MyScene, "gpu-live.mp4", encoder="h264_nvenc", bitrate="20M")   #NVIDIA 实时
```

实测（Intel Arc 核显，1080p60、画面每帧都在变）：`h264_vaapi` 编码一帧 **5.3 ms**，x264 同等质量要 **14.2 ms**，CPU 时间少 6 倍（`crf=20` 时对源 PSNR 47 dB）。但 RTM 单个场景通常先受渲染限制，所以硬件编码主要省 CPU、给 `jobs=N` 腾出核心；默认仍是 x264，已有成片和基准数据都不变。

> VAAPI 需要系统装 Intel 的 iHD 驱动（`intel-media-driver`），否则 ffmpeg 报 `Failed to initialise VAAPI connection`。编码器不可用时报的是 ffmpeg 自己的错误（`Unknown encoder ...`），**不会静默退回 x264**。

### macOS：VideoToolbox（默认）

macOS 上的离线录制**默认不再走 ffmpeg 管道**：帧在 GPU 上直接交给 VideoToolbox（AVAssetWriter），没有 1080p 回读、没有管道；隐藏录制同时跳过窗口 present（`RTM_NO_PRESENT`，macOS 默认开）。M4 实测（1080p60，240 帧，5 次）：

| 场景 | CE 0.21 | RTM 默认（VT） | 强制 pipe（`RTM_MAC_VT=0`） |
| --- | ---: | ---: | ---: |
| text | 10 ms/帧 | **10** | 12 |
| static | 8 | **8** | 8 |

- **`RTM_MAC_VT=0`** 回到 x264 管道；上面的「编码器参数」只作用于管道，对 VT 无效。
- **`RTM_VT_BITRATE`**（默认 `12000000`）设置媒体引擎的目标码率。
- 构建里没有 `Vulkan_VTStart`（旧 dylib）或机器没有硬件编码器时，**自动回退**到管道，不会报错。
- 回归检查：`python scripts/bench/mac_vt_verify.py`（frozen hold 240 帧、present/no-present 的 framemd5 一致、pipe 逐字节一致）。

### 运行开关（诊断 / 静帧层 / 编译提示）

这几个开关不进函数签名，直接设环境变量，设成非空即生效：

| 环境变量 | 默认 | 作用 |
| --- | --- | --- |
| `RTM_DIAGNOSTICS` | 未设置 | 非空：每次 `play` 结束打印一行统计（见下） |
| `RTM_NO_STATIC_LAYER` | 未设置（静帧层开着） | 非空：关掉静帧层，逐帧全绘 |
| `RTM_NO_PRESENT` | 隐藏录制 + macOS 时自动开 | `1` / `0` 强制开或关（X11、Windows 默认不强开） |
| `RTM_WAIT_POPUP` | `1` | `0`：关掉公式编译的等待提示窗 |
| `RTM_WAIT_POPUP_DELAY` | `0.35` | 提示窗出现前等多久（秒） |
| `RTM_WAIT_ICON` | 内置 `wait.ico` | 自定义提示窗图标 |
| `RTM_LANG` | 跟随系统 | 提示窗语言：`zh` / `en` / `ja` / `ko` |

#### `RTM_DIAGNOSTICS=1`：每次 `play` 一行

```text
[rtm] play 1: 240f 1.79s | static=on mesh=0v tex_uploads=0 post=off
```

| 字段 | 含义 |
| --- | --- |
| `240f` / `1.79s` | 这段 `play` 的帧数与墙钟时间 |
| `static=on` / `off` | 静帧层有没有在这段生效 |
| `mesh=0v` | 这段里最大的一次三维网格批的顶点数 |
| `tex_uploads` | 这段新上传的纹理张数 |
| `post=off` | 辉光 / 色调映射（`set_post`）是否开着 |

定位「哪一段慢」用它最直接：渲染慢看 `static`，贴图换得勤看 `tex_uploads`，三维场景看 `mesh`。

#### 静帧层（默认开，`RTM_NO_STATIC_LAYER` 关）

离线隐藏录制（`fast_record_scene`，默认 `hidden=True`）里，只要这段 `play` 能证明某部分**不会变**（没有 updater、没有三维网格、没有自定义相机 / 相机图像），RTM 就把它烘焙成一张图，后面每帧只重画会动的 mobject。`RTM_DIAGNOSTICS` 里的 `static=on` 表示它在工作。

**烘焙的永远是「第一个会动的根之前」那段**：静帧层是当作背景一次画上去的，所以排在会动物体后面的静态物体（比如盖在动画上的标题板）不会进烘焙，仍然按原顺序后画——这和 ManimCE 的 `static_mobjects` 后缀规则一致。`static=off` 也可能只是因为没有这样一段静态前缀。

本机 static 基准（1200 个方块 + 8 个标签 + 一个旋转方块，240 帧）：**15 ms/帧**，用 `RTM_NO_STATIC_LAYER=1` 关掉后 **70 ms/帧**。

> 开与关**不是逐字节相同**：用无损编码（`encoder="ffv1"`）逐帧比，本机这个场景约 **0.15%** 的像素不同（最多的差 20 级左右），全部落在「会动物体的抗锯齿边压在静态物的抗锯齿边上」的位置——静帧层是先把静态内容解析（resolve）成一张图再合成，这两层 AA 的先后顺序没法复现。ManimCE 的 `static_image` 也是同样的做法，所以这不是 RTM 独有的偏差。`mp4` 的 md5 会因为编码器把这点残差传下去而整体不同，别拿它当渲染差异的度量。要严格复现某个已有文件时，用 `RTM_NO_STATIC_LAYER=1` 重录。

### `MLWindow(w, h, hidden, device)`（窗口与画幅）

```python
def __init__(self, w=None, h=None, hidden=None, *, fps=None, device=None):
```

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `w` | `int \| None` | `None` → 1920 | 输出宽度（像素）。任意偶数 320–7680 都接受；奇数、<320、>7680、面积 >33.2 Mpx 抛 `OutputFormatError` |
| `h` | `int \| None` | `None` → 1080 | 输出高度，同上；`w*h` 决定 `config.frame_width = frame_height * w / h` |
| `fps` | `int \| None` | `None` → 60 | 输出帧率，整数 1–240（关键字参数） |
| `hidden` | `bool \| None` | `None` → 跟随类属性 `_hidden_default` | **能填** `True`（构建为隐藏窗口）/ `False` / `None`（跟随默认）。一般不直接传：`fast_record_scene(hidden=...)` 已经替你设好 |
| `device` | `int \| str \| None` | `None` → 自动 | 用哪张显卡，见下面的「选择显卡」 |

#### 选择显卡（`device` / `RTM_VULKAN_DEVICE`）

默认**优先独显**：混合显卡机器上不会再默默拿枚举到的第一张（通常是核显）。窗口初始化时会打印实际用的卡：

```text
[rtm] Vulkan device 1/2: NVIDIA GeForce RTX 5080 (discrete, 16303 MB) [auto]
```

| 写法 | 含义 |
| --- | --- |
| 不传 / `None` / `"auto"` | 优先 `discrete`，没有就选显存最大的设备 |
| `0`、`1` … | `vkEnumeratePhysicalDevices` 的序号 |
| `"discrete"` / `"integrated"` / `"virtual"` / `"cpu"` | 该类型里显存最大的设备 |
| `"5080"`、`"nvidia"`、`"radeon"` | 设备名的**不分大小写子串** |

`MLWindow`、`fast_record_scene`、`record_scene`、`FrameServer` 都接受 `device=`，也可以直接设环境变量 `RTM_VULKAN_DEVICE`。**匹配不到会列出所有设备并报错**，不会悄悄换一张卡：

```python
fast_record_scene(MyScene, "gpu.mp4", device="5080")   #按名字
MLWindow(1920, 1080, device=0)                          #按序号
record_scene(MyScene, "live.mp4", device="discrete")    #按类型
```

**输出规格**：默认 `1920×1080@60`（`SUPPORTED_WIDTH/HEIGHT/FPS` 只是默认值，不是上限）。请求的尺寸/帧率会照做，校验集中在 `real_time_manim/output_format.py`：偶数边长 320–7680 px、面积 ≤ 33.2 Mpx、整数帧率 1–240；矩阵外的合法组合打印一行提示，离谱值抛 `OutputFormatError` 并点名规则。非 16:9 时 `config.frame_width` 跟随像素宽高比（`8 * w / h`），所以 `to_edge`/`to_corner` 落点和 ManimCE 一致。

窗口建好后 `win.scene = self` 把 manim 场景绑上去，`win.play(...)` 驱动播放，`win.close()` 收尾（**经录制助手包装**时顺带结束编码：`record._AutoRecord` 会在真正的 `MLWindow.close()` 之前先跑 `_finish_fast_record()` / `stop_record()`，见本页 `enable_fast_record` 小节）。

#### 样例：`w` / `h` / `hidden`（一组强相关参数）

两段各请求一个尺寸（960×540 / 1080×1080），输出就是这两个尺寸——窗口不再参与决定输出大小，显隐只影响桌面弹不弹窗。1:1 那段同时演示了新的宽高比规则：`frame_width` 变成 8，居中和 `to_edge(UP)` 的位置与 ManimCE 一致。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class MLWindowDemo(Scene):
    SIZE = "MLWindow(960, 540)  hidden=True"   #窗口参数：尺寸 + 是否隐藏
    W, H = 960, 540   #窗口尺寸：请求多少就出多少（偶数边长，320–7680）

    def construct(self):
        win = MLWindow(self.W, self.H)   #创建一个 RTM 窗口：“w” / “h” 就是这两个参数
        win.scene = self   #将名为 “self” 的 manim 窗口，绑定给名为 “win” 的 RTM 窗口
        label = Text(self.SIZE, font_size=38, color=YELLOW).to_edge(UP)   #上屏显示这组窗口参数
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   #蓝色方块
        self.add(label)   #把标签放进场景
        win.play(Create(sq), run_time=0.8)   #画出方块
        win.play(sq.animate.scale(1.2), run_time=0.6)   #方块放大
        win.play(Wait(0.5))   #进行 0.5s 的等待
        win.close()   #关闭 RTM 窗口


class MLWindowBig(MLWindowDemo):
    SIZE = "MLWindow(1080, 1080)"   #换成 1:1：画面宽度随像素宽高比变成 8（frame_width = 8 * w / h）
    W, H = 1080, 1080   #正方形输出：to_edge(UP) / 居中 依然和 ManimCE 一致


if __name__ == "__main__" and ("mlwindow" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(MLWindowDemo, out_path="mlwin_small.mp4", hidden=True, verbose=True)   #hidden=True：窗口从不弹出（屏幕放不下的尺寸一律用它）
    fast_record_scene(MLWindowBig, out_path="mlwin_big.mp4", hidden=True, verbose=True)   #1:1 输出：居中元素的位置由 frame_width 决定
```

这段代码在做什么：`MLWindowDemo` 请求 `MLWindow(960, 540)`、`MLWindowBig` 请求 `MLWindow(1080, 1080)`；两段都 `hidden=True`（离线满速、不弹窗），标签把请求的尺寸写在画面上。

960×540（16:9）：

<video src="assets/RTM output/05-RTM的录制与窗口参数-mlwindow-540.mp4" controls width="560"></video>

1080×1080（1:1，`frame_width` = 8）：

<video src="assets/RTM output/05-RTM的录制与窗口参数-mlwindow-1080.mp4" controls width="560"></video>

> 提醒：
>
> - 可见窗口（`hidden=False`）的尺寸由窗口管理器决定：屏幕装不下的尺寸会被它改写，录制会按真实 drawable 尺寸缩放回请求大小；要精确的大尺寸就用 `hidden=True`。
> - `hidden=False` 时窗口会抢焦点，录完自动关。

### `MLWindow.set_post(...)`（辉光 / 色调映射）

```python
def set_post(self, enabled=True, *, bloom=None, threshold=None, knee=None,
             exposure=None, radius=None, tonemap=None)
```

打开这个窗口的原生后处理。参数都是可选的，没传的沿用当前值。

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `enabled` | `bool` | `True` | `False` 跳过拷贝和所有后处理 pass，画面与不开后处理完全一致 |
| `bloom` | `float` | `0.6` | 叠加的模糊高光强度（`0` 关闭辉光） |
| `threshold` | `float` | `0.82` | 亮度阈值，高于它才进入亮部提取 |
| `knee` | `float` | `0.12` | 阈值附近的软过渡宽度 |
| `exposure` | `float` | `1.0` | 色调曲线前的曝光倍数 |
| `radius` | `float` | `1.6` | 半分辨率下的模糊半径（texel） |
| `tonemap` | `str` | `"none"` | `"none"`、`"aces"` 或 `"reinhard"` |

```python
class BloomDemo(Scene):
    def construct(self):
        win = MLWindow()
        win.scene = self
        win.set_post(bloom=0.9, threshold=0.65, tonemap="aces")
        self.add(Circle(radius=1.2, color=WHITE, fill_opacity=1, stroke_width=0))
        win.play(Wait(1.0))
        win.close()
```

说明：

- 后处理在场景 resolve 之后、截屏/呈现之前执行，所以 `win.screenshot(...)`、`fast_record_scene` 和 `record_scene` 都会带上效果。
- `set_post(bloom=0, tonemap="none")` 与不开后处理逐像素一致。
- `tonemap="aces"` 是真正的调色（白色 255 变成约 204，中间调被提亮）。本身已经很亮的画面建议配合 `exposure` 调整；`"none"` 只加辉光、不动原图。
- 成本是一次全分辨率拷贝加几个 1/4 分辨率 pass；1080p 实测落在帧时间噪声内。
- 不想改代码：`RTM_POST=1`（或 `RTM_POST=aces`）对所有窗口启用；`RTM_POST_BLOOM`、`RTM_POST_THRESHOLD`、`RTM_POST_KNEE`、`RTM_POST_EXPOSURE`、`RTM_POST_RADIUS`、`RTM_POST_TONEMAP` 可覆盖各项数值。

### `MLWindow.enable_fast_record(...)`（录制的底层入口）

```python
def enable_fast_record(self, path, fps=60, segment=None, hidden=True,
                       count_only=False, encoder=None, crf=None, preset=None,
                       bitrate=None, threads=None, vaapi_device=None):
```

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `path` | `str` | —（必填） | MP4 输出路径（管道模式），或 `segment` 模式下的 BMP 帧目录 |
| `fps` | `int \| None` | `None` → 60 | 帧率；整数 1–240，矩阵外打印一行提示 |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` → BMP 目录模式 |
| `hidden` | `bool` | `True` | 隐藏窗口（win32 下 `ShowWindow(SW_HIDE)`） |
| `count_only` | `bool` | `False` | 只数帧：不采集、不做 GPU 渲染 |

`fast_record_scene` 内部就是创建 `MLWindow` 后调它；**编码收尾由 `fast_record_scene` / `record_scene` 安装的 `record._AutoRecord` 包装的 `close` 先调 `_finish_fast_record()`（或 `stop_record()`），再执行真正的 `MLWindow.close()`**（`record.py:181-186`、`window/recording.py:217-221`）。

日常用 `fast_record_scene` 即可，需要直接控制窗口时才用这一层。实时录像对应的底层是 `win.start_record(path, fps=60)` … `win.stop_record()`（`record_scene` 用的就是这对）。

本小节不出片：它的每个参数都和 `fast_record_scene` 同名同义，画面效果见上面的对应样例。

> 提醒：直接用这一层要自己负责收尾——`MLWindow.close()` 本身**不做录制编码收尾**，**直接手调 `enable_fast_record(...)` + `win.close()` 不会收尾**，必须调用内部收尾方法 `win._finish_fast_record()`（内部 API，普通场景不需要）；忘调它（走 `fast_record_scene` 时即忘调 `win.close()`）ffmpeg 管道就不关，视频不完整/不存在。
>
> 另外 `segment` 模式写出的 BMP 文件名是 `frame_000000.bmp` 起步，自己按需排序。

**总结**：出片三件事——场景传给 `fast_record_scene`（或要可见窗口就 `record_scene`），文件给 `out_path`，格式（宽、高、帧率）由 `MLWindow(w, h, fps=...)` 或录制函数的 `width=/height=/fps=` 决定；其余 `config`/命令行的习惯一律改掉。

背景色是唯一接线的 config 键，见 [01-画质与输出](01-画质与输出.md)。

出片情况：`scene_forms` 342 帧 / 5.70s、`out_path` 114 帧 / 1.90s、`fps-30` 57 帧 / 1.90s（30 fps）、`fps-60` 114 帧 / 1.90s、`mlwindow-540` 与 `mlwindow-1080` 各 114 帧 / 1.90s；`record_scene` 130 帧 / 2.17s。两段 fps 的画面逐帧对齐，只有帧数不同——这正是帧率被真正采纳的证据。

---

相关：[01-画质与输出](01-画质与输出.md) ｜ [03-路径与窗口](03-路径与窗口.md) ｜ [04-ManimCE 命令行速查](04-ManimCE命令行速查.md)
