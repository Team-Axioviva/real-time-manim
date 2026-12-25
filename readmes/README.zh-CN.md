# Real-Time-Manim (RTM)

<p align="center">
  <img src="../banner.jpg" alt="Real-Time-Manim V2 banner" width="880"/>
</p>

<p align="center"><a href="../README.md">English</a> · <b>简体中文</b> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.hi.md">हिन्दी</a> · <a href="README.es.md">Español</a> · <a href="README.pt-BR.md">Português</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.ru.md">Русский</a></p>

**[ManimCE](https://www.manim.community/) 的 Vulkan 加速实时渲染后端**。RTM 直接驱动
ManimCE 自己的 `Mobject` / `Animation` 数据模型，通过原生 Vulkan 管线渲染，因此同一个场景可以
**实时预览**、瞬间定位到任意一帧，并以比默认渲染器快数倍的速度录制为 MP4。

**PyPI：** [pypi.org/project/real-time-manim](https://pypi.org/project/real-time-manim/)

> **从这里开始：** 先看[项目官网](https://team-axioviva.github.io/real-time-manim_website/)
> （概览、演示和交互式 wiki 图谱），再看
> [GitHub Wiki](https://github.com/Team-Axioviva/real-time-manim/wiki)（源码级讲解）。
> 中文完整手册在 [`RTM-Wiki/zh_CN/`](../RTM-Wiki/zh_CN/README.md)。
>
> **AI agent 请从这里开始：** 先读 [`RTM-Wiki/agent/README.md`](../RTM-Wiki/agent/README.md)
> —— 整套 API 已压缩成一份可 grep 的参考，另有 [`gotchas.md`](../RTM-Wiki/agent/gotchas.md)、
> [`patterns.md`](../RTM-Wiki/agent/patterns.md) 和 [`llms.txt`](../llms.txt)。
> 拍片？[`runbook.md`](../RTM-Wiki/agent/runbook.md) 是经过测试的流程。
> 在一台新机器上，[`setup.md`](../RTM-Wiki/agent/setup.md) 给出检查顺序（显示器、GPU、ffmpeg、字体），
> 并用一秒渲染同时验证这四项。
> 用的是已安装的包而不是克隆仓库？`python -m real_time_manim` 会打印那份索引，
> `--full` 打印合并成单文件的整份 wiki，`--path` 打印这些文件所在目录；在 Python 中可用
> `real_time_manim.agent_docs()` 和 `real_time_manim.llms()` 访问同一批文件。

![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
[![PyPI](https://img.shields.io/pypi/v/real-time-manim.svg)](https://pypi.org/project/real-time-manim/)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2B%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)
![Python](https://img.shields.io/badge/Python-3.11%2B-brightgreen.svg)
[![PyPI downloads since v2](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FTeam-Axioviva%2Freal-time-manim%2Fmain%2Fassets%2Fv2-downloads.json)](https://pypi.org/project/real-time-manim/)
![GitHub stars](https://img.shields.io/github/stars/Team-Axioviva/real-time-manim.svg)
![Last commit](https://img.shields.io/github/last-commit/Team-Axioviva/real-time-manim.svg)
![Backend: Vulkan](https://img.shields.io/badge/Backend-Vulkan-red.svg)
![ManimCE](https://img.shields.io/badge/ManimCE-0.21.0-yellow.svg)
![AI agents](https://img.shields.io/badge/AI%20agents-llms.txt-blueviolet.svg)
![Website](https://img.shields.io/badge/Website-live-brightgreen.svg)
![Wiki](https://img.shields.io/badge/Wiki-GitHub-blue.svg)

---

## 安装

```bash
pip install real-time-manim
pip install "real-time-manim[typst]"   # 可选：进程内 Typst 数学排版后端
```

wheel 内置对应平台的二进制（Windows 为 `vulkan_core.dll`，Apple Silicon 为
`vulkan_core.dylib`），无需本地编译。需要支持
Vulkan 的 GPU/驱动，录制视频还需要 `ffmpeg` 在 `PATH` 中。**macOS** 运行时还需要 MoltenVK
（`brew install molten-vk`）；Intel Mac 可用 `bash native/build_mac.sh` 自行构建 dylib。

**Linux** 通过 XCB 走 X11，所以 XWayland 桌面同样可用。Linux 的 wheel 还没上 PyPI；源码发布包
（sdist）已经自带预编译的 x86-64 `vulkan_core.so`，装好运行时库后 `pip install` 即可使用。 各个 GitHub Release 也附带 Linux x86-64 wheel。

```bash
sudo apt install libvulkan1 libxcb1 ffmpeg   # 运行时（Debian/Ubuntu）
pip install real-time-manim
python -c "import real_time_manim"            # 冒烟测试

# 可选：其他架构或从源码 checkout 重新编译
sudo apt install build-essential libvulkan-dev libxcb1-dev
bash native/build_linux.sh --install          # 生成 real_time_manim/vulkan_core.so
```

**没有桌面的机器**（服务器、容器、纯 SSH 会话）没有可挂载的显示，会抛出
`RuntimeError: no X11 display ...`。需要无头导出帧时用 Xvfb：`Xvfb :99 & DISPLAY=:99 python scene.py`。

---

## 快速开始

```python
from real_time_manim import Scene, Square, Create, Wait, BLUE, MLWindow
from real_time_manim.record import fast_record_scene

class Hello(Scene):
    def construct(self):
        win = MLWindow(960, 540)      # 1920x1080@60 是默认值；w、h、fps= 可选别的
        win.scene = self              # 必须绑定
        win.play(Create(Square(side_length=1.5, color=BLUE).set_fill(BLUE, 0.6)), run_time=1.0)
        win.play(Wait(0.5))
        win.close()                   # 必须调用：写出剩余数据并结束编码器

fast_record_scene(Hello)              # -> ~/Downloads/output.mp4
```

`MLWindow` 也可以作为上下文管理器：`with MLWindow(...) as win:` 会在退出时自动关闭。

> **无需单独安装 ManimCE，也不要 `import manim`。** RTM 内置 ManimCE **0.21.0** 并重新导出
> 整个命名空间。请导入 `real_time_manim`——不要先导入 `manim`，否则类身份会分裂。

---

## 参考影片

标准参考片是一支 38.8 秒、1920×1080 @ 60 fps 的短片：复平面主视觉 → 由轮廓车削出的四元数
3D 切片 → 四维超平面切割 → 片尾卡。它的结构、配色和节奏规则写在 agent 文档
[`RTM-Wiki/agent/filmcraft.md`](../RTM-Wiki/agent/filmcraft.md) 与
[`RTM-Wiki/agent/runbook.md`](../RTM-Wiki/agent/runbook.md) 中。RTM 是库，不是演示宿主——
包内的 `real_time_manim/` 不带演示影片。

---

## 亮点

- **实时窗口** —— 默认 1920×1080 @ 60 fps（可配置），代码和画面之间没有导出步骤。
- **高速录制** —— 混合场景下比 ManimCE Cairo 快约 **1.9–2.8×**。每次 play 的静态根节点会
  烘焙成一张纹理，`Wait` 不需要重绘场景。这个倍率与机器和负载强相关：GPU 密集的场景
  （图片、mesh）收益大得多，纯文字场景在 CPU 很快的机器上可能反而更慢——见
  [性能页](https://github.com/Team-Axioviva/real-time-manim/wiki/ZH-09-Performance)。
  两个引擎都调到各自最佳配置（CE 的 `max_inflight_encoders`、RTM 的 `jobs`）时，同一批负载在 16 核笔记本上可达到 **1.7–7.3×**——见性能页的 *Best of each* 表。
- **并行帧** —— `jobs="auto"` 把长场景拆分到多个 worker；`prepare()` /
  `shared_prepare()` 避免每个 worker 重复做昂贵准备。
- **帧精确跳转** —— 已准备场景的任意一帧都是 O(1)，由 `FrameServer` / `FramePreview` 提供。
- **深度测试 3D** —— `MeshMobject` / `MeshBatch` / `MeshGroup` 使用 GPU 深度缓冲，相交和
  自遮挡表面按像素正确解析；支持 CPU 烘焙的 Manim 着色或原生光照材质。
- **后处理** —— 可选的 native bloom 与 ACES/Reinhard 色调映射。
- **完整 ManimCE** —— 现有场景无需修改，包括仍写着 `from manim import ...` 的代码。
- **无需 LaTeX 的数学** —— `MathTex` 会路由到进程内 **Typst** 后端（`RTM_TYPST=0` 可关闭）。

**2.0.14 新增：** Linux 支持 —— 原生 X11/XCB 后端、`native/build_linux.sh`、`vulkan_core.so`
的加载逻辑，以及没有显示器时明确的 `RuntimeError`。输出尺寸和帧率现在可以配置（默认
1920×1080 @ 60 fps；超出测试矩阵的值会给出警告），文本/图像渲染和密集 `Surface` 旋转增加了 GPU
快速路径，`FramePreview` 换成了硬朗直角黑白控制条（slider 或 input 模式，方形控件、透明底白色
RTM 图标，并常驻显示 `SAVE → <out_dir>` 保存位置）。Windows 与 macOS 保持原有行为。

---

## 3D 与后处理

`MeshMobject` 是真正的 Manim mobject，因此 `shift`、`rotate` 和 `.animate` 都会移动网格：

```python
import numpy as np
from real_time_manim import (
    ThreeDScene, Surface, MeshMobject, BLUE, UP, DEGREES, MLWindow,
)

class Terrain(ThreeDScene):
    def construct(self):
        win = MLWindow(1920, 1080)
        win.scene = self
        self.set_camera_orientation(phi=60 * DEGREES, theta=-45 * DEGREES)

        surf = Surface(
            lambda u, v: np.array([u, v, 0.35 * np.sin(2 * u) * np.cos(2 * v)]),
            u_range=(-2, 2), v_range=(-2, 2), resolution=(48, 48), fill_color=BLUE,
        ).set_stroke(width=0)

        mesh = MeshMobject.from_surface(surf, shade=True)   # Manim 风格光照
        self.add(mesh)
        win.play(mesh.animate.shift(0.4 * UP), run_time=1.0)
        win.close()
```

- 静态网格：先 `surf.set_shade_in_3d(False)`，再
  `win.set_mesh(MeshBatch.from_surface(surf))`。它是世界空间快照，不要再 `add` 这个 Surface。
- 原生材质：`MeshMobject.from_surface(surf, lit=True)` 加
  `win.set_mesh_light(ambient=0.25, diffuse=0.9, specular=0.4, shininess=48)`。
  `shade=True` 与 `lit=True` 互斥。
- Bloom/tonemap：`win.set_post(bloom=0.8, threshold=0.75, tonemap="aces")`；
  `set_post(False)` 关闭，`RTM_POST=1` 全局开启。
- `from_surface()` 只烘焙不透明四边形；mesh 没有逐像素透明排序。`MeshBatch.MAX_QUADS = 131072`，每帧一个原生网格批次。

---

## 三种产出方式

| 产出 | API | 说明 |
| --- | --- | --- |
| **实时窗口** | `MLWindow` | 直接实时渲染观看，不写文件 |
| **MP4** | `fast_record_scene` / `record_scene` | 隐藏离线（最快）或可见实时；`jobs=N` 并行拆帧 |
| **PNG 帧** | `FrameServer` / `FramePreview` | 任意 `t` 的帧 O(1) 导出，或交互式拖动预览 |

```python
from real_time_manim import MLWindow, Square, Create, FrameServer, FramePreview
from real_time_manim.record import fast_record_scene, record_scene

# 1. 实时窗口
win = MLWindow(1920, 1080)
win.scene = MyScene()
win.play(Create(Square()), run_time=1.0)
win.close()

# 2. MP4：隐藏离线（最快）、并行，或可见实时
fast_record_scene(MyScene)
fast_record_scene(MyScene, "out.mp4", jobs=4)
record_scene(MyScene, "live.mp4")

# 3. PNG 帧：单帧、一组时间点，或交互式拖动
fs = FrameServer(MyScene)
fs.save_frame(2.5, "frame.png")
fs.export_frames("frames/", [0.0, 1.5, 3.0])
fs.close()
FramePreview(MyScene).run()
```

录制器都接受 `Scene` 子类 / 实例 / 无参可调用对象，返回
`{out_path, windows, files, with_audio}`。`jobs="auto"` 只对可导入、单窗口且至少 480 帧（60 fps 下 8 秒）的
场景拆分；把昂贵的纯准备逻辑放进 `prepare()`，所有 worker 即可共享。

### 编码器选项

两个录制器接受同一组编码参数；默认值就是所有已发布片段录制时使用的命令（x264 `-crf 18 -preset fast`），
所以不带参数调用与以前逐字节一致。

| 参数 | 环境变量 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `encoder` | `RTM_VIDEO_ENCODER` | `libx264` | 任意 ffmpeg H.264 编码器：`h264_vaapi`、`h264_nvenc`、`h264_qsv`、`h264_videotoolbox` |
| `crf` | `RTM_VIDEO_CRF` | `18` | 质量 0–51（x264 CRF / NVENC CQ / VAAPI QP）；硬件编码时替代码率 |
| `preset` | `RTM_VIDEO_PRESET` | `fast` | x264 / NVENC 速度预设 |
| `bitrate` | `RTM_VIDEO_BITRATE` | 硬件上 `12M` | 用码率控制代替质量数值 |
| `threads` | — | 编码器默认 | 限制编码器线程池 |
| `vaapi_device` | `RTM_VAAPI_DEVICE` | 第一个 `/dev/dri/renderD*` | `*_vaapi` 使用的渲染节点 |

```python
fast_record_scene(MyScene, "gpu.mp4", encoder="h264_vaapi", crf=22)   # Linux 硬件编码
record_scene(MyScene, "gpu-live.mp4", encoder="h264_nvenc", bitrate="20M")
```

在每帧都在变化的 1080p60 下，Intel Arc 核显用 `h264_vaapi` 编码一帧需要 **5.3 ms**，而 x264 在
相近画质下需要 **14.2 ms**，CPU 占用少 6 倍。单个场景通常受渲染限制，所以硬件路径主要换来 CPU
余量（以及 `jobs=N` 可用的核心）；默认仍是 x264。VAAPI 需要 Intel 的 iHD 驱动
（`intel-media-driver`）；编码器不可用时会暴露 ffmpeg 自己的错误，而不是静默回退。

在 **macOS** 上，fast record 默认走 VideoToolbox 而不是 ffmpeg pipe：帧由媒体引擎编码（无需
1080p 读回，也无需 pipe），隐藏录制还会跳过窗口 present（`RTM_NO_PRESENT`）。M4 实测：文本 10 /
静态 8 ms/帧，CE 同为 10 / 8，且输出确定。`RTM_MAC_VT=0` 强制走 x264 pipe（上面的选项在那里生效）；
`RTM_VT_BITRATE`（整数 bit/s，默认 `12000000`，即 12 Mbit/s）设置媒体引擎的目标码率。没有
`Vulkan_VTStart` 的构建会自动回退到 pipe。

### GPU 选择

RTM 优先选择**独立 GPU**，并打印实际使用的显卡
（`[rtm] Vulkan device 1/2: NVIDIA GeForce RTX 5080 (discrete, 16303 MB) [auto]`），所以混合显卡
机器不会再意外用核显录制。可用 `MLWindow`、`fast_record_scene`、`record_scene` 或 `FrameServer` 的
`device=`，或环境变量 `RTM_VULKAN_DEVICE` 另选：索引（`0`）、类型（`"discrete"` / `"integrated"`）
或名称片段（`"5080"`）。匹配不到任何设备的规则会列出设备并失败，而不是静默换卡。

```python
fast_record_scene(MyScene, "gpu.mp4", device="5080")   # 按名称
MLWindow(1920, 1080, device=0)                          # 按索引
record_scene(MyScene, "live.mp4", device="discrete")    # 按类型
```

---

## 约束

- 输出**默认 1920×1080 @ 60 fps**，可配置：`MLWindow(w, h, fps=...)`、`fast_record_scene(..., width=, height=, fps=)`、
  `RTM_RESOLUTION=WxH`、`RTM_FPS=N`。接受任意偶数边长 320–7680 px（面积 ≤ 33.2 Mpx）与任意整数 1–240 fps；
  矩阵外但合法的组合打印一行提示，离谱值抛 `OutputFormatError`。非 16:9 时 `config.frame_width` 跟随像素宽高比（`8 * w / h`）。
- **每个进程只能有一个窗口**；必须设置 `win.scene = self` 并调用 `win.close()`
  （`atexit` 只是尽力而为的回退，无法报告编码器错误）。
- 没有 `manim` CLI——RTM 是库：`MLWindow`、录制器、`FrameServer`、`FramePreview`、`Timeline`。

---

## 联系

Bug 与功能请求：[提交 issue](https://github.com/Team-Axioviva/real-time-manim/issues)。
邮箱：**axioviva@gmail.com**。

---

## 团队

核心人员：

- **Nicky Niu** — 提出 RTM 项目构想，设计 RTM 交互逻辑，确定软件需求和开发方式，完成 RTM 在 macOS 上的适配与测试，完成网站结构与内容设计。
- **Tagin T** — 完成 Real-Time-Manim 核心功能的完整开发，完成网站动效优化，编写项目 Document 和 Wiki，完成项目视频宣传。

致谢名单：Daniel Zhang、Evan Luo、Simon Xia、Jerry Ji、Leon Liang、Fortune Fu、Brian Gao、Rachel Wu 老师、April Zhu 老师 —— 详见 [`CREDITS.md`](CREDITS.md) 与[核心人员页面](https://team-axioviva.github.io/websites/zh-CN/people.html)。

---

## 许可证

[MIT](../LICENSE)。ManimCE、Vulkan 和 Typst 归各自项目所有。

---

## Downloads

![PyPI downloads for real-time-manim](../assets/pypi-downloads.svg)

Refreshed weekly, Mondays 00:00 GMT (UTC), from [pypistats.org](https://pypistats.org/packages/real-time-manim).
The chart counts file downloads, not unique users.
