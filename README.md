# Real-Time-Manim (RTM)

<p align="center">
  <img src="banner.jpg" alt="Real-Time-Manim V2 banner" width="880"/>
</p>

<p align="center"><b>English</b> · <a href="readmes/README.zh-CN.md">简体中文</a> · <a href="readmes/README.zh-TW.md">繁體中文</a> · <a href="readmes/README.ja.md">日本語</a> · <a href="readmes/README.ko.md">한국어</a> · <a href="readmes/README.hi.md">हिन्दी</a> · <a href="readmes/README.es.md">Español</a> · <a href="readmes/README.pt-BR.md">Português</a> · <a href="readmes/README.fr.md">Français</a> · <a href="readmes/README.de.md">Deutsch</a> · <a href="readmes/README.ru.md">Русский</a></p>

A **Vulkan-accelerated, real-time rendering backend for [ManimCE](https://www.manim.community/)**.
RTM drives ManimCE's own `Mobject` / `Animation` model through a native Vulkan pipeline, so you can
watch the same scene **live**, seek to any frame instantly, and record it to MP4 several times
faster than the default renderer.

**PyPI:** [pypi.org/project/real-time-manim](https://pypi.org/project/real-time-manim/)

> **Start here:** the [project website](https://team-axioviva.github.io/real-time-manim_website/)
> for an overview, demos and the interactive wiki graph, and the
> [GitHub Wiki](https://github.com/Team-Axioviva/real-time-manim/wiki) for the source-level walkthrough.
> The complete English manual lives in [`RTM-Wiki/en_US/`](RTM-Wiki/en_US/README.md).
>
> **AI agents:** read [`RTM-Wiki/agent/README.md`](RTM-Wiki/agent/README.md) first — the whole API
> condensed into one greppable reference, with [`gotchas.md`](RTM-Wiki/agent/gotchas.md),
> [`patterns.md`](RTM-Wiki/agent/patterns.md) and [`llms.txt`](llms.txt).
> Making a film? [`runbook.md`](RTM-Wiki/agent/runbook.md) is the tested pipeline.
> On a new machine, [`setup.md`](RTM-Wiki/agent/setup.md) is the order to check things in
> (display, GPU, ffmpeg, fonts) with a one-second render that proves all four.
> Working from an installed package instead of a clone? `python -m real_time_manim` prints that
> index, `--full` the whole wiki in one file, `--path` the directory holding them; in Python,
> `real_time_manim.agent_docs()` and `real_time_manim.llms()` reach the same files.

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

## Install

```bash
pip install real-time-manim
pip install "real-time-manim[typst]"   # optional: in-process Typst math backend
```

The wheel bundles the platform binary (`vulkan_core.dll` on Windows, `vulkan_core.dylib` on Apple
Silicon); no native build step.
You need a Vulkan GPU/driver, and `ffmpeg` on `PATH` to record. **macOS** also needs MoltenVK at
runtime (`brew install molten-vk`); Intel Macs can build the dylib with `bash native/build_mac.sh`.

**Linux** talks to X11 through XCB, so an XWayland desktop works too. There is no Linux wheel on
PyPI yet; the source distribution includes a prebuilt x86-64 `vulkan_core.so`, so `pip install`
works after installing the runtime libraries. A Linux x86-64 wheel is also attached to each GitHub
Release.

```bash
sudo apt install libvulkan1 libxcb1 ffmpeg   # runtime (Debian/Ubuntu)
pip install real-time-manim
python -c "import real_time_manim"            # smoke test

# optional: rebuild for another architecture or from a source checkout
sudo apt install build-essential libvulkan-dev libxcb1-dev
bash native/build_linux.sh --install          # -> real_time_manim/vulkan_core.so
```

A machine **without a desktop** (a server, a container, a bare SSH session) has no display to
attach to and raises `RuntimeError: no X11 display ...`. Run it under Xvfb for headless frame
export (`Xvfb :99 & DISPLAY=:99 python scene.py`).

---

## Quick start

```python
from real_time_manim import Scene, Square, Create, Wait, BLUE, MLWindow
from real_time_manim.record import fast_record_scene

class Hello(Scene):
    def construct(self):
        win = MLWindow(960, 540)      # 1920x1080@60 is the default; w, h, fps= choose another
        win.scene = self              # required
        win.play(Create(Square(side_length=1.5, color=BLUE).set_fill(BLUE, 0.6)), run_time=1.0)
        win.play(Wait(0.5))
        win.close()                   # required: flushes and finishes the encoder

fast_record_scene(Hello)              # -> ~/Downloads/output.mp4
```

`MLWindow` is also a context manager: `with MLWindow(...) as win:` closes it on the way out.

> **No separate ManimCE install, and no `import manim`.** RTM bundles ManimCE **0.21.0** and
> re-exports its whole namespace. Import `real_time_manim` — not `manim` — or class identity splits.

---

## Reference film

The house reference is a 38.8 s short at 1920×1080 @ 60 fps: complex-plane hero image → quaternion
3D slice lathed out of the outline → 4D hyperplane slicing → end card. Its structure, palette and
pacing rules live in the agent docs [`RTM-Wiki/agent/filmcraft.md`](RTM-Wiki/agent/filmcraft.md)
and [`RTM-Wiki/agent/runbook.md`](RTM-Wiki/agent/runbook.md). RTM is a library, not a demo host —
the package ships no demo films inside `real_time_manim/`.

---

## Highlights

- **Real-time window** — 1920×1080 @ 60 fps by default, no export step between code and picture.
- **Fast recording** — around **1.9–2.8×** faster than ManimCE Cairo on mixed scenes. Static
  roots are baked into one texture per play, and a `Wait` is encoded without redrawing the scene.
  The ratio is machine- and workload-specific: GPU-bound scenes (images, meshes) gain far more,
  while text-only scenes can be slower than Cairo on a fast CPU. With both engines tuned to their
  own best configuration (CE `max_inflight_encoders`, RTM `jobs`) the same workloads land at
  **1.7–7.3×** on a 16-core laptop — see the performance page's *Best of each* table.
- **Parallel frames** — `jobs="auto"` splits a long scene across workers; `prepare()` /
  `shared_prepare()` keep expensive setup from being repeated in each worker.
- **Frame-accurate seeking** — any frame of a prepared scene in O(1), via `FrameServer` /
  `FramePreview`.
- **Depth-tested 3D** — `MeshMobject` / `MeshBatch` / `MeshGroup` use a GPU depth buffer, so
  intersecting and self-occluding surfaces resolve per pixel. CPU-baked Manim shading or a native
  lit material.
- **Post-processing** — optional native bloom and ACES/Reinhard tonemapping.
- **Full ManimCE** — existing scenes run unchanged, including `from manim import ...` code.
- **Math without LaTeX** — `MathTex` routes to an in-process **Typst** backend (`RTM_TYPST=0` to
  disable).

**New in 2.0.14:** Linux support — a native X11/XCB backend, `native/build_linux.sh`, a loader
for `vulkan_core.so`, and a clear `RuntimeError` where no display exists. Output size and frame
rate are now configurable (default 1920×1080 @ 60 fps; values outside the tested matrix are
accepted with a warning), text/image rendering and dense `Surface` rotation have GPU-friendly fast
paths, and `FramePreview` uses a hard-edged monochrome bar (slider or input; square controls,
transparent-white RTM mark, and a persistent `SAVE → <out_dir>` label showing where PNGs go).
Windows and macOS keep their existing behaviour.

---

## 3D and post-processing

`MeshMobject` is a real Manim mobject, so `shift`, `rotate` and `.animate` move the mesh:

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

        mesh = MeshMobject.from_surface(surf, shade=True)   # Manim-style lighting
        self.add(mesh)
        win.play(mesh.animate.shift(0.4 * UP), run_time=1.0)
        win.close()
```

- Static mesh: `win.set_mesh(MeshBatch.from_surface(surf))` after `surf.set_shade_in_3d(False)`.
  It is a world-space snapshot; do not `add` the surface too.
- Native material: `MeshMobject.from_surface(surf, lit=True)` plus
  `win.set_mesh_light(ambient=0.25, diffuse=0.9, specular=0.4, shininess=48)`.
  `shade=True` and `lit=True` are mutually exclusive.
- Bloom/tonemap: `win.set_post(bloom=0.8, threshold=0.75, tonemap="aces")`; `set_post(False)`
  disables it, `RTM_POST=1` enables it everywhere.
- `from_surface()` bakes opaque quads only; the mesh has no per-pixel transparency sort.
  `MeshBatch.MAX_QUADS = 131072`, one native mesh per frame.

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
FramePreview(MyScene).run()
```

The recorders accept a `Scene` subclass / instance / no-arg callable and return
`{out_path, windows, files, with_audio}`. `jobs="auto"` splits only for an importable single-window
scene of at least 480 frames (8 s at 60 fps); move expensive pure setup into `prepare()` so every
worker shares it.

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

## Constraints

- Output **defaults to 1920×1080 @ 60 fps** and is configurable: `MLWindow(w, h, fps=...)`,
  `fast_record_scene(..., width=, height=, fps=)`, `RTM_RESOLUTION=WxH`, `RTM_FPS=N`. Any even
  side 320–7680 px (area ≤ 33.2 Mpx) and any integer 1–240 fps are honoured; the tested set is
  in `RESOLUTION_PLAN.md`, anything legal but untested prints one warning, and an absurd value
  raises `OutputFormatError` naming the rule (`real_time_manim/output_format.py`). At a
  non-16:9 aspect `config.frame_width` follows the pixel aspect (`8 * w / h`), so layout lands
  where ManimCE puts it.
- **One window per process**; `win.scene = self` and `win.close()` are required (`atexit` is only a
  best-effort fallback and cannot report encoder errors).
- There is no `manim` CLI — RTM is a library: `MLWindow`, the recorders, `FrameServer`,
  `FramePreview`, `Timeline`.

---

## Contact

Bug reports and feature requests: [open an issue](https://github.com/Team-Axioviva/real-time-manim/issues).
Email: **axioviva@gmail.com**.

---

## Team

Core members:

- **Nicky Niu** — proposed the RTM project concept, designed the RTM interaction logic, defined the software requirements and development method, completed the RTM port on macOS and its testing, and designed the structure and content of the website.
- **Tagin T** — completed the full development of Real-Time-Manim's core features, optimized the website motion, wrote the project documentation and wiki, and produced the project's promotional video.

Thanks to Daniel Zhang, Evan Luo, Simon Xia, Jerry Ji, Leon Liang, Fortune Fu, Brian Gao, Mrs. Rachel Wu and Mrs. April Zhu for their guidance and support — the full acknowledgements list is in [`CREDITS.md`](CREDITS.md) and on the [People page](https://team-axioviva.github.io/websites/en_US/people.html).

---

## License

[MIT](LICENSE). ManimCE, Vulkan and Typst belong to their respective projects.

---

## Downloads

![PyPI downloads for real-time-manim](assets/pypi-downloads.svg)

Refreshed weekly, Mondays 00:00 GMT (UTC), from [pypistats.org](https://pypistats.org/packages/real-time-manim).
The chart counts file downloads, not unique users.
