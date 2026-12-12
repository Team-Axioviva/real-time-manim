# setup — the machine, the first run, and how to prove it works

> scope: everything between "the package is installed" and "a scene renders" — platform support, the
> display, the GPU, `ffmpeg`, fonts, math, the environment variables worth setting, the caches, and a
> container recipe. Read this once per new machine; `runtime.md` assumes it already holds.
> src: `real_time_manim/window/core.py` (native lib + display errors), `native/vulkan_init.c` (device
> picker), `real_time_manim/_ffmpeg.py`, `real_time_manim/window/recording.py` (encoders),
> `real_time_manim/typst_support.py`, `real_time_manim/output_format.py`.

## 0. Ten-second triage (no GPU touched)

Run this first. It tells you which of the four prerequisites is missing **before** a scene prints a
traceback from three layers down.

```python
import importlib.util, os, shutil, sys
from pathlib import Path

import real_time_manim as rtm

pkg = Path(rtm.__file__).parent
name = {"win32": "vulkan_core.dll", "darwin": "vulkan_core.dylib"}.get(sys.platform,
                                                                     "vulkan_core.so")
lib = next((p for p in (pkg / name, pkg.parent / "dist" / "release" / name) if p.exists()), None)

print("python    ", sys.version.split()[0], "| platform", sys.platform)
print("package   ", rtm.__version__, "| bundled ManimCE", rtm.MANIM_BUNDLE_VERSION)
print("native lib", lib or "MISSING")
print("display   ", os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY") or
      ("n/a on this platform" if sys.platform != "linux" else "UNSET (Linux: needs X11/Xvfb)"))
print("ffmpeg    ", shutil.which("ffmpeg") or "MISSING (recording needs it)")
print("typst     ", "yes" if importlib.util.find_spec("typst") else "no (MathTex falls back to LaTeX)")
print("docs      ", rtm.agent_docs())
```

| Line | Must be | If not |
| --- | --- | --- |
| `python` | 3.11 or newer | new venv; pip will refuse, but a system `python3` is often older than the `pip` you used |
| `native lib` | a real path ending in `.dll`/`.so`/`.dylib` | reinstall the wheel, or build it: `native/build_linux.sh --install`, `native/build.ps1`, `native/build_mac.sh` |
| `display` | a value, or `n/a` on Windows/macOS | Linux: start one — `Xvfb :99 & export DISPLAY=:99` |
| `ffmpeg` | a path | `apt install ffmpeg` / `brew install ffmpeg` / `winget install ffmpeg` |
| `typst` | either | `pip install "real-time-manim[typst]"` — matters only for `MathTex`/`Typst` without LaTeX |

## 1. The check that actually matters

The four probes above are necessary, not sufficient: a wrong Vulkan driver or a broken encoder still
fails at the first frame. So render one second and look at the two lines the process prints.

```python
# probe.py
from real_time_manim import Scene, Circle, BLUE, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene

class Probe(Scene):
    def construct(self):
        win = MLWindow(1280, 720, fps=30)
        win.scene = self
        win.play(Create(Circle(color=BLUE)), run_time=1.0)
        win.play(Wait(0.2))
        win.close()

if __name__ == "__main__":
    print(fast_record_scene(Probe, "/tmp/rtm-probe.mp4", overwrite=True)["files"])
```

```bash
python probe.py 2>&1 | grep -E "\[rtm\]|Saved|Error"
```

What you want to see:

| Line | Meaning |
| --- | --- |
| `[rtm] Vulkan device 0/1: <name> (<type>, <N> MB)` | the GPU that was picked; on stderr, once, per process |
| `[FastRecord] Saved: /tmp/rtm-probe.mp4` | frames reached ffmpeg and the file was closed |
| a `files` list with one existing path | the recorder's own answer (it is the only proof the file is complete) |

`ffprobe -v error -show_entries stream=width,height,r_frame_rate -of csv=p=0 /tmp/rtm-probe.mp4`
should print `1280,720,30/1`. If it prints `1920,1080,60/1`, the scene's `MLWindow(1280, 720, 30)`
was overridden — see `llms.txt` → "the scene owns the output format".

## 2. Install

| Platform | What it costs |
| --- | --- |
| Windows 10/11 | `pip install real-time-manim`; the wheel ships `vulkan_core.dll`. No compiler, no Vulkan SDK. |
| Linux | `pip install real-time-manim` on x86-64; the wheel ships `vulkan_core.so`. Needs a Vulkan loader + driver (`libvulkan1`) and an X11/XCB session. |
| macOS 12+ | `brew install molten-vk`, then `pip install real-time-manim`; if the wheel has no `vulkan_core.dylib`, build it (`native/build_mac.sh`) and reinstall. |

```bash
pip install real-time-manim
pip install "real-time-manim[typst]"    # optional: MathTex without LaTeX
```

- **Do not install ManimCE.** RTM bundles 0.21.0 and installs it as `sys.modules["manim"]`; a second
  copy splits class identity. `import real_time_manim` first, always.
- There is **no `manim` CLI**. A scene is a library call.
- Building the native lib from source (only needed on macOS, or when hacking `native/`):

```bash
# Debian/Ubuntu
sudo apt install build-essential libvulkan-dev libxcb1-dev && bash native/build_linux.sh --install
# Nix (what this repo's CI uses)
nix-shell -p gcc vulkan-headers vulkan-loader libxcb --run 'bash native/build_linux.sh --install'
```

`--install` copies the result into `real_time_manim/`. A source checkout also searches
`../dist/release` and `../dist/debug`, and a newer file there wins over the bundled copy — so a
rebuild takes effect without reinstalling.

## 3. A display is required in every mode

`hidden=True` means "never show the window", not "no window": the device and surface are still
created. On Linux with no `DISPLAY`, `MLWindow(...)` raises

```
RuntimeError: no X11 display: DISPLAY is unset, so the renderer cannot open a window.
real-time-manim needs a desktop session; on a headless machine run it under Xvfb
(Xvfb :99 & DISPLAY=:99 python ...) or on a machine with a display.
```

| Situation | What to do |
| --- | --- |
| server, container, CI | `Xvfb :99 -screen 0 1920x1080x24 & export DISPLAY=:99` (one process, one screen) |
| bare SSH | same, or `ssh -X` to a machine with a display (slow: every present goes over the wire) |
| Wayland | works through XWayland (`DISPLAY` is set); check `echo $DISPLAY` |
| screen smaller than the request | the file still gets the requested size, but the window manager can clamp the *drawable* and the recorder scales it back — a 4K render off a 1080p drawable is soft. Make the Xvfb screen at least as large as the output |
| two windows in one process | unsupported; a second `MLWindow` while one is open is the classic source of "it hangs after the first scene" |

`hidden=True` keeps a window off the desktop; it does not change the size rule above.

## 4. The GPU

| Need | How |
| --- | --- |
| see what the driver offers | `vulkaninfo --summary` (package `vulkan-tools`); the renderer prints its pick once per process: `[rtm] Vulkan device 0/1: …` |
| pick a specific GPU | `RTM_VULKAN_DEVICE=<index>`, or `discrete` / `integrated` / `virtual` / `cpu`, or part of the device name (`RTM_VULKAN_DEVICE=Intel`) |
| unset | `auto`: highest `deviceType` rank, then most device-local memory — i.e. a discrete GPU wins automatically |
| a spec that matches nothing | not a fallback: the renderer prints the available list and `Vulkan_Init` fails |
| API form | `MLWindow(..., device="integrated")`, `fast_record_scene(..., device="0")` (a string: index or type); the env var is the same mechanism |

- **Software Vulkan** (Mesa lavapipe) presents itself as a `cpu` device; pin it with
  `RTM_VULKAN_DEVICE=cpu`. It is roughly an order of magnitude slower — fine for a still, painful for
  a film — but it is the honest way to prove the rest of the pipeline in a container.
- **Containers** need `--device /dev/dri` (plus the host's Mesa/Vulkan ICDs). Without it you get
  `No GPU found!` on stderr and `RuntimeError: Vulkan_Init failed`.
- **iGPU + dGPU laptops**: the default may pick either, depending on driver enumeration. Pin it once
  with `RTM_VULKAN_DEVICE` rather than wondering why timings moved.

## 5. ffmpeg, and which encoder

`ffmpeg` is needed **only** to record video; stills (`FrameServer.save_frame`) need none. If it is
missing, the recorder raises before spawning anything:

```
FileNotFoundError: ffmpeg is required to record 'x.mp4' but was not found on PATH.
Install it (macOS: brew install ffmpeg | Windows: winget install ffmpeg |
Debian/Ubuntu: sudo apt install ffmpeg) and re-run.
```

| Encoder | When | Knobs |
| --- | --- | --- |
| `libx264` (default) | always works, CPU | `-crf 18 -preset fast`; `crf=`/`preset=` on the recorder, `RTM_VIDEO_CRF`/`RTM_VIDEO_PRESET` |
| `h264_nvenc` | NVIDIA | quality knob is `cq` |
| `h264_vaapi` | Intel/AMD on Linux | auto-detects the first `/dev/dri/renderD*`; override with `RTM_VAAPI_DEVICE=`. No render node at all is an error naming both escapes |
| `h264_videotoolbox` | macOS (default there) | `RTM_MAC_VT=0` falls back to the x264 pipe |

Set with `RTM_VIDEO_ENCODER=h264_nvenc` or `fast_record_scene(..., encoder="h264_nvenc")`; bitrate
with `RTM_VIDEO_BITRATE`. Hardware encoders default to a `12M` bitrate, not CRF, and passing `crf=`
to an encoder without a CRF-style option raises `ValueError` instead of being ignored. If a hardware
encoder fails, fall back to `libx264` **before** debugging further — a hardware encoder that cannot
see the device fails at the first frame, not at startup.

## 6. Fonts and math

- `Text`/`MarkupText` lay out through Pango (`manimpango`), using **system fonts** — there is no
  bundled font. `font=""` (the default) takes the system default family; `font="CMU Serif"` needs
  that family installed, and a name Pango cannot resolve warns (`warn_missing_font=True`).
- A custom font file: `register_font("assets/fonts/X.ttf")` (absolute path, `assets/fonts/`, `fonts/`,
  or the current directory), used as a context manager.
- CJK text with no CJK font installed renders as boxes, not an error. On a minimal container install
  one (`fonts-noto-cjk`) before blaming RTM.
- Math: `MathTex`/`Typst`/`TypstMath` compile in-process with the `typst` wheel — **no LaTeX needed**.
  `Tex` still shells out to LaTeX and needs `standalone.cls`, `preview.sty` and `dvisvgm`.
  `RTM_TYPST=0` disables the Typst layer (everything goes to LaTeX); `RTM_TYPST_DEBUG=1` prints each
  fallback to stderr.

## 7. Environment variables worth knowing

| Variable | Effect |
| --- | --- |
| `RTM_RESOLUTION=1280x720` | default output size for recorders (a scene's own `MLWindow` still wins unless the recorder is told `width=`/`height=`) |
| `RTM_FPS=30` | same for the frame rate (integer 1–240) |
| `RTM_JOBS=auto` / `4` | default for `fast_record_scene(jobs=)`; only pays above ~480 frames (~8 s) |
| `RTM_VULKAN_DEVICE=` | GPU picker (§4) |
| `RTM_VIDEO_ENCODER`, `RTM_VIDEO_CRF`, `RTM_VIDEO_PRESET`, `RTM_VIDEO_BITRATE` | encoder settings (§5) |
| `RTM_VAAPI_DEVICE` | render node for `*_vaapi` |
| `RTM_NO_STATIC_LAYER=1` | opt out of the per-play static-root bake (reproduces an older build bit-for-bit) |
| `RTM_DIAGNOSTICS=1` | one timing summary per play, to stderr |
| `RTM_WAIT_POPUP=0` | no "compiling formula…" popup (it only exists with a visible window; `RTM_WAIT_POPUP_DELAY` changes the delay) |
| `RTM_LANG=zh\|en\|ja\|ko` | that popup's language |

Format limits, in one place: an **even** side 320–7680 px, area ≤ 33.2 Mpx, an integer 1–240 fps.
A legal but untested pair prints one `[rtm] ... is outside the tested ...` line and is honoured; an
absurd value raises `OutputFormatError` naming the rule.

## 8. Caches and disk

Three layers, cleared differently (`README.md` §2b): formulas in `media/Tex` (+ `tex_cache/`),
text→SVG in `media/texts`, parsed SVG mobjects in process memory. Recorders default to
`cleanup=True`, which deletes `media/` after every render — so a render is not faster on the second
run unless you pass `cleanup=False`. A container that runs many renders wants
`cleanup=False` + a persistent `media/` mount, or it pays the Pango/TeX cost every time.

## 9. CI / container recipe

```bash
python -m venv .venv && . .venv/bin/activate
pip install real-time-manim            # ffmpeg: apt install ffmpeg / brew install ffmpeg
Xvfb :99 -screen 0 1920x1080x24 &
export DISPLAY=:99
export RTM_VULKAN_DEVICE=cpu          # lavapipe; drop it if /dev/dri is passed through
export RTM_WAIT_POPUP=0
python probe.py                        # must print [rtm] Vulkan device ... and Saved:
```

Minimum image contents: `libvulkan1` + a Vulkan ICD (Mesa lavapipe is enough), `libxcb1`,
`ffmpeg`, a font package, and an X server (`xvfb`). Add `fonts-noto-cjk` only if the film has CJK
text. Recording is CPU-bound on lavapipe; budget by frames, not by wall-clock hope.

## 10. Symptom → cause → fix

| Symptom | Cause | Fix |
| --- | --- | --- |
| `RuntimeError: no X11 display ...` | no `DISPLAY` on Linux | Xvfb (§3) |
| `FileNotFoundError: vulkan_core.so not found ...` | source checkout without a build, or a broken install | `native/build_linux.sh --install` / reinstall the wheel |
| `RuntimeError: Vulkan_Init failed`, stderr `No GPU found!` | no Vulkan ICD in the container, or no `/dev/dri` | install Mesa/lavapipe or pass the GPU through; `RTM_VULKAN_DEVICE=cpu` to prove the rest of the pipeline |
| `FileNotFoundError: ffmpeg is required to record ...` | no ffmpeg on `PATH` | install it; stills still work without it |
| a 0-byte or 1 KB `.mp4`, no error | `win.close()` was not called (encoder never finished), or the hardware encoder died | call `win.close()`; retry with `RTM_VIDEO_ENCODER=libx264` |
| first scene renders, second hangs | two `MLWindow`s in one process | one window per process; `win.close()` before the next |
| text renders as boxes | missing font family (CJK, or a named font) | install the family, or `register_font()` |
| math raises a LaTeX error | `Tex` (not `MathTex`) without a TeX install | install TeX with `standalone`+`preview`+`dvisvgm`, or use `MathTex` |
| every frame ~10× slower than the README numbers | software Vulkan, or the iGPU was picked | check `[rtm] Vulkan device ...`; pin `RTM_VULKAN_DEVICE` |
| `RuntimeError: scene did not create an MLWindow` | `construct()` never opened a window | canonical shape: `win = MLWindow(...); win.scene = self; …; win.close()` |
