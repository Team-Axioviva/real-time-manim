# Real-Time-Manim (RTM)

![Real-Time-Manim V2 banner](https://raw.githubusercontent.com/Team-Axioviva/real-time-manim/main/banner.jpg)

[![PyPI](https://img.shields.io/pypi/v/real-time-manim.svg)](https://pypi.org/project/real-time-manim/)
[![Python](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://pypi.org/project/real-time-manim/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](https://github.com/Team-Axioviva/real-time-manim#install)
[![Downloads since v2](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FTeam-Axioviva%2Freal-time-manim%2Fmain%2Fassets%2Fv2-downloads.json)](https://pypi.org/project/real-time-manim/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/Team-Axioviva/real-time-manim/blob/main/LICENSE)
[![AI agents](https://img.shields.io/badge/AI%20agents-llms.txt-blueviolet.svg)](https://github.com/Team-Axioviva/real-time-manim/blob/main/llms.txt)

A **Vulkan-accelerated, real-time rendering backend for
[ManimCE](https://www.manim.community/)**. RTM drives ManimCE's own `Mobject` /
`Animation` model through a native Vulkan pipeline, so the same scene can be
watched **live**, seeked to any frame instantly, and recorded to MP4 several
times faster than the default renderer.

```python
from real_time_manim import *          # NOT `import manim` — see below

class Hello(Scene):
    def construct(self):
        win = MLWindow(1920, 1080)     # default 1920x1080@60; w, h, fps= choose another
        win.scene = self               # required
        win.play(Create(Circle()), run_time=1.0)
        win.close()                    # required: flushes the encoder

fast_record_scene(Hello, "hello.mp4")
```

> **Start here:** the [project website](https://team-axioviva.github.io/real-time-manim_website/)
> for demos, the [GitHub Wiki](https://github.com/Team-Axioviva/real-time-manim/wiki)
> for the source-level walkthrough (10 chapters), and the
> [Chinese README](https://github.com/Team-Axioviva/real-time-manim/blob/main/readmes/README.zh-CN.md);
> all translations are in [`readmes/`](https://github.com/Team-Axioviva/real-time-manim/tree/main/readmes).
>
> **AI agents:** start with
> [`RTM-Wiki/agent/README.md`](https://github.com/Team-Axioviva/real-time-manim/blob/main/RTM-Wiki/agent/README.md)
> — the whole API condensed into one greppable reference, with `gotchas.md`,
> `patterns.md` and `llms.txt`.

---

## Install

```bash
pip install real-time-manim
pip install "real-time-manim[typst]"   # optional: in-process Typst math backend
```

| Platform | Wheel on PyPI | Native binary | Extra runtime needs |
| --- | --- | --- | --- |
| **Windows 10+** (x86-64) | yes | bundled `vulkan_core.dll` | a Vulkan driver (comes with the GPU driver) |
| **macOS 12+** (Apple Silicon) | yes | bundled `vulkan_core.dylib` | `brew install molten-vk` |
| **Linux** (x86-64, X11) | **not yet** — use the sdist or the GitHub Releases wheel | bundled x86-64 `vulkan_core.so` (rebuild optional) | `libvulkan1`, `libxcb1` |

**Linux** talks to X11 through XCB, so a Wayland desktop works through XWayland. There is no
Linux wheel on PyPI yet, so `pip install` falls back to the sdist, which includes a prebuilt
x86-64 `vulkan_core.so`; a Linux x86-64 wheel is also attached to each GitHub Release. If the
bundled binary does not fit your system, or you use a source checkout, rebuild it once:

```bash
sudo apt install libvulkan1 libxcb1 ffmpeg                 # runtime (Debian/Ubuntu)
pip install real-time-manim
python -c "import real_time_manim"                         # smoke test

sudo apt install build-essential libvulkan-dev libxcb1-dev # only to rebuild
bash native/build_linux.sh --install                       # -> real_time_manim/vulkan_core.so
```

A machine **without a desktop** (server, container, bare SSH) has no display to attach to and
raises `RuntimeError: no X11 display: DISPLAY is unset …`. Run it under Xvfb for headless frame
export: `Xvfb :99 & DISPLAY=:99 python scene.py`.

---

## Quick start

```python
from real_time_manim import Scene, Square, Create, Wait, BLUE, MLWindow
from real_time_manim.record import fast_record_scene

class Hello(Scene):
    def construct(self):
        win = MLWindow(960, 540)      # default 1920x1080@60; w, h, fps= choose another
        win.scene = self              # required
        win.play(Create(Square(side_length=1.5, color=BLUE).set_fill(BLUE, 0.6)), run_time=1.0)
        win.play(Wait(0.5))
        win.close()                   # required: flushes and finishes the encoder

fast_record_scene(Hello)              # -> ~/Downloads/output.mp4
```

`MLWindow` is also a context manager: `with MLWindow(...) as win:` closes it on
the way out.

> **No separate ManimCE install, and no `import manim`.** RTM bundles ManimCE
> **0.21.0** and re-exports its whole namespace. Import `real_time_manim` — not
> `manim` — or class identity splits.

---

## Three ways to output

| output | API | notes |
| --- | --- | --- |
| **Live window** | `MLWindow` | render and watch in real time; no file |
| **MP4** | `fast_record_scene` / `record_scene` | hidden offline (fastest) or visible real-time; `jobs=N` splits frames |
| **PNG frames** | `FrameServer` / `FramePreview` | any frame at any `t` in O(1), or scrub the timeline |

```python
from real_time_manim import MLWindow, Square, Create, FrameServer, FramePreview
from real_time_manim.record import fast_record_scene, record_scene

# 1. Live window
win = MLWindow(1920, 1080)
win.scene = MyScene()
win.play(Create(Square()), run_time=1.0)
win.close()

# 2. MP4: hidden/offline (fastest), parallel, or visible/real-time
fast_record_scene(MyScene)
fast_record_scene(MyScene, "out.mp4", jobs=4)
record_scene(MyScene, "live.mp4")

# 3. PNG frames: one frame, a list of times, or interactive scrubbing
fs = FrameServer(MyScene)
fs.save_frame(2.5, "frame.png")
fs.export_frames("frames/", [0.0, 1.5, 3.0])
fs.close()
FramePreview(MyScene).run()           # draggable bar by default; controls="input" for the text field
```

The recorders accept a `Scene` subclass / instance / no-arg callable and return
`{out_path, windows, files, with_audio}`. `jobs="auto"` splits only for an
importable single-window scene of at least 480 frames (8 s at 60 fps); move expensive pure setup
into `prepare()` so every worker shares it.

---

### Encoder options

Both recorders take the same codec knobs; the defaults are the command every published clip was
recorded with (x264 `-crf 18 -preset fast`), so an argument-free call is byte-identical to before.

| kwarg | env | default | |
| --- | --- | --- | --- |
| `encoder` | `RTM_VIDEO_ENCODER` | `libx264` | any ffmpeg H.264 encoder: `h264_vaapi`, `h264_nvenc`, `h264_qsv`, `h264_videotoolbox` |
| `crf` | `RTM_VIDEO_CRF` | `18` | quality 0–51 (x264 CRF / NVENC CQ / VAAPI QP); on hardware it replaces the bitrate |
| `preset` | `RTM_VIDEO_PRESET` | `fast` | x264 / NVENC speed preset |
| `bitrate` | `RTM_VIDEO_BITRATE` | `12M` on hardware | rate control instead of a quality number |
| `threads` | — | encoder default | cap the encoder's thread pool |
| `vaapi_device` | `RTM_VAAPI_DEVICE` | first `/dev/dri/renderD*` | render node for `*_vaapi` |

```python
fast_record_scene(MyScene, "gpu.mp4", encoder="h264_vaapi", crf=22)   # Linux hardware encode
record_scene(MyScene, "gpu-live.mp4", encoder="h264_nvenc", bitrate="20M")
```

On an Intel Arc iGPU at 1080p60 with every frame changing, `h264_vaapi` encodes a frame in
**5.3 ms** against x264's **14.2 ms** at comparable quality, with 6× less CPU. A single scene is
usually render-bound, so the hardware path mainly buys CPU headroom (and cores for `jobs=N`); the
default stays x264. VAAPI needs Intel's iHD driver (`intel-media-driver`); an unavailable encoder
surfaces ffmpeg's own error instead of silently falling back.

On **macOS** the fast-record path defaults to VideoToolbox instead of the ffmpeg pipe: the frame is
encoded by the media engine (no 1080p readback, no pipe) and hidden records also skip the window
present (`RTM_NO_PRESENT`). M4 measurements: text 10 / static 8 ms/frame against CE's 10 / 8, with
deterministic output. `RTM_MAC_VT=0` forces the x264 pipe (where the options above apply);
`RTM_VT_BITRATE` (integer bits/s, default `12000000`, i.e. 12 Mbit/s) sets the media engine's
target. A build without `Vulkan_VTStart` falls back to the pipe automatically.

### GPU selection

RTM prefers a **discrete GPU** and prints the card it took
(`[rtm] Vulkan device 1/2: NVIDIA GeForce RTX 5080 (discrete, 16303 MB) [auto]`), so a hybrid
machine no longer records on the integrated GPU by accident. Pick another one with `device=` on
`MLWindow`, `fast_record_scene`, `record_scene` or `FrameServer`, or with `RTM_VULKAN_DEVICE`:
an index (`0`), a type (`"discrete"` / `"integrated"`), or part of the name (`"5080"`). A spec
that matches nothing lists the devices and fails instead of silently using another card.

```python
fast_record_scene(MyScene, "gpu.mp4", device="5080")   # by name
MLWindow(1920, 1080, device=0)                          # by index
record_scene(MyScene, "live.mp4", device="discrete")    # by type
```

---

## What's new in 2.0.14

**Linux support.** The renderer now builds and runs on Linux through an X11/XCB backend:

- `native/platform_linux.c` — XCB window creation (hidden when offline), event pump, swapchain
  rebuild on resize, `WM_DELETE_WINDOW` handling, shutdown;
- `vulkan_init.c` selects `VK_KHR_xcb_surface` on Linux; Windows and macOS keep their existing
  branches;
- the readback ring and the primitive queues are shared by Windows and Linux
  (`readback_common.c`, `draw_state.c`) instead of duplicated per platform;
- `native/build_linux.sh` builds `vulkan_core.so`; `core.py` finds it next to the package;
- a machine with no display fails with an actionable `RuntimeError` that names `Xvfb`.

**Configurable output.** `MLWindow`, `FrameServer` and the recorders accept sizes and frame rates
beyond 1920×1080 @ 60 fps: any even dimensions from 320 to 7680 (up to 33.2 M pixels) and integer
rates from 1 to 240 are accepted, with a warning outside the tested matrix. The 1920×1080 @ 60
default stays byte-identical. `RTM_RESOLUTION` and `RTM_FPS` set process-wide defaults.

**Faster rendering and recording.** Moving text and images take native senders and glyph fast
paths; `jobs=N` workers keep the frame grid identical to a single pass; hidden fast-record skips
window presentation and uses zero-copy readback where available; dense `Surface` roots can be
GPU-batched, and rigid `Rotate` on a dense `Surface` updates one contiguous face array. On the
9,800-face Surface benchmark, the GPU-batched path renders 60 frames in ~0.6 s (9.7 ms/frame)
against 0.729 s for ManimGL and 133.5 s for ManimCE.

**FramePreview redesigned.** Both `controls="slider"` and `controls="input"` share a compact 64 px
hard-edged monochrome bar: pure black/white/grey, square corners, a square scrubber thumb, uppercase
buttons and status row, the transparent-white RTM mark, and a persistent `SAVE → <out_dir>` label
on the bottom right so the PNG destination is visible before clicking `SAVE PNG`. Windows, macOS
and Linux share the layout.

**Fixes.** `AnimationGroup` children are no longer presented when removed, matching ManimCE;
nested submobjects are removed with their remover; 3D fixed-in-frame overlays flush before the
viewport swap; sub-pixel Write outlines and zero-length/disconnected stroke subpaths stay
continuous; `MoveToTarget` works without an explicit `.target`; `TextDecimalNumber.text` follows
`set_value`; malformed inputs are handled without crashes.

**Verification.** CI builds the native libraries on Linux (X11/XCB, with a headless Xvfb + Mesa
lavapipe runtime smoke), Windows (MSVC + export checks) and macOS (dylib + wheel). The Linux
runtime job renders a frame without a GPU and checks that a headless machine gets the clear
`RuntimeError`.

---

## Highlights

- **Real-time window** — 1920x1080 @ 60 fps, no export step.
- **Fast recording** — around **1.9-2.8x** faster than ManimCE Cairo on mixed
  scenes. Static roots are baked into one texture per play; a `Wait` is encoded
  without redrawing the scene. The ratio is machine- and workload-specific:
  GPU-bound scenes (images, meshes) gain far more, while text-only scenes can be
  slower than Cairo on a fast CPU — see the
  [performance page](https://github.com/Team-Axioviva/real-time-manim/wiki/09-Performance).
- **Parallel frames** — `jobs="auto"` splits a long scene across workers;
  `prepare()` / `shared_prepare()` keep expensive setup from being repeated.
- **Frame-accurate seeking** — any frame of a prepared scene in O(1), via
  `FrameServer` / `FramePreview`.
- **Depth-tested 3D** — `MeshMobject` / `MeshBatch` / `MeshGroup` use a GPU depth
  buffer, so intersecting and self-occluding surfaces resolve per pixel.
- **Lighting** — CPU-baked Manim shading (`shade=True`) or a native material
  (`lit=True` + `win.set_mesh_light(...)`).
- **Post-processing** — optional native bloom and ACES/Reinhard tonemapping.
- **Full ManimCE** — existing scenes run unchanged, including
  `from manim import ...` code.
- **Math without LaTeX** — `MathTex` routes to an in-process **Typst** backend
  (`RTM_TYPST=0` disables it).
- **Three platforms** — Windows 10+, macOS (MoltenVK) and Linux (X11/XCB).

---

## 3D and post-processing

`MeshMobject` is a real Manim mobject, so `shift`, `rotate` and `.animate` move
the mesh:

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
        mesh = MeshMobject.from_surface(surf, shade=True)
        self.add(mesh)
        win.play(mesh.animate.shift(0.4 * UP), run_time=1.0)
        win.close()
```

- Static mesh: `win.set_mesh(MeshBatch.from_surface(surf))` after
  `surf.set_shade_in_3d(False)`. It is a world-space snapshot; do not `add` the
  surface too.
- Native material: `MeshMobject.from_surface(surf, lit=True)` plus
  `win.set_mesh_light(ambient=0.25, diffuse=0.9, specular=0.4, shininess=48)`.
  `shade=True` and `lit=True` are mutually exclusive.
- Bloom/tonemap: `win.set_post(bloom=0.8, threshold=0.75, tonemap="aces")`;
  `set_post(False)` disables it, `RTM_POST=1` enables it everywhere.
- `from_surface()` bakes opaque quads only; the mesh has no per-pixel
  transparency sort. `MeshBatch.MAX_QUADS = 131072`, one native mesh per frame.

---

## Constraints

- Output **defaults to 1920×1080 @ 60 fps** and is configurable: `MLWindow(w, h, fps=...)`,
  `fast_record_scene(..., width=, height=, fps=)`, `RTM_RESOLUTION=WxH`, `RTM_FPS=N`. Any even
  side 320–7680 px (area ≤ 33.2 Mpx) and any integer 1–240 fps are honoured; the tested set is
  in `RESOLUTION_PLAN.md`, anything legal but untested prints one warning, and an absurd value
  raises `OutputFormatError` naming the rule (`real_time_manim/output_format.py`). At a
  non-16:9 aspect `config.frame_width` follows the pixel aspect (`8 * w / h`), so layout lands
  where ManimCE puts it.
- **One window per process**; `win.scene = self` and `win.close()` are required
  (`atexit` is only a best-effort fallback and cannot report encoder errors).
- There is no `manim` CLI — RTM is a library: `MLWindow`, the recorders,
  `FrameServer`, `FramePreview`, `Timeline`.
- **Linux needs a display.** No `DISPLAY` means `RuntimeError: no X11 display …`;
  use Xvfb for headless rendering.

---

## Contact

Bug reports and feature requests:
[open an issue](https://github.com/Team-Axioviva/real-time-manim/issues).
Email: **axioviva@gmail.com**.

---

## Team

Core members:

- **Nicky Niu** — proposed the RTM project concept, designed the RTM interaction logic, defined the software requirements and development method, completed the RTM port on macOS and its testing, and designed the structure and content of the website.
- **Tagin T** — completed the full development of Real-Time-Manim's core features, optimized the website motion, wrote the project documentation and wiki, and produced the project's promotional video.

Thanks to Daniel Zhang, Evan Luo, Simon Xia, Jerry Ji, Leon Liang, Fortune Fu, Brian Gao, Mrs. Rachel Wu and Mrs. April Zhu for their guidance and support — the full acknowledgements list is in [`CREDITS.md`](https://github.com/Team-Axioviva/real-time-manim/blob/main/CREDITS.md).

---

## License

MIT. ManimCE, Vulkan and Typst belong to their respective projects.
