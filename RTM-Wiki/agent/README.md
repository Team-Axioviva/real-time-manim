# RTM agent wiki

> Reference for AI agents / bots. **Not optimized for human reading**: dense, structured, greppable.
> Human-facing version: [`../zh_CN/`](../zh_CN/README.md) (Chinese). This folder is its compressed reformat.
> Source of truth: the `real_time_manim/` source tree + `../zh_CN/`. On conflict, the source wins.
> **This folder is English only, on purpose.** It is written to be read by an agent, not
> translated for a reader: the other `RTM-Wiki/<lang>/` trees are translations of the *human*
> manual and may lag a revision. Do not go looking for a localized copy of these pages.
> **This wiki could have errors.** If you found one, please PR a fix to [`real-time-manim`](https://github.com/Team-Axioviva/real-time-manim).

> **No repository clone?** The wheel carries this folder at `real_time_manim/_agent/`:
> `import real_time_manim; real_time_manim.agent_docs()` returns the path,
> `real_time_manim.llms()` the index as text, and `python -m real_time_manim`
> prints it (`--full` for every page concatenated, `--path` for the folder).
> Nothing below requires network access once the package is installed.

> **Making a video a person will watch? Follow [`runbook.md`](runbook.md) top to bottom.** It is the tested pipeline: fifteen-minute preflight with a storyboard table, a complete copy-paste scaffold, a beat sheet with exact timings, HUD zones and sizes, the stills QA thresholds, recording/verification commands, and a symptom→fix table. The five-line scene below is the *smallest runnable scene*, not a film.

## 0. TL;DR — minimal runnable

```python
from real_time_manim import Scene, Square, Create, Wait, BLUE, YELLOW, Text, UP
from real_time_manim.vulkan_bind import MLWindow

class MyScene(Scene):
    def construct(self):
        win = MLWindow(960, 540)      # 1920x1080@60 is the default; w, h and fps= choose another format
        win.scene = self              # required: bind the manim Scene to the window
        win.play(Text("hi", color=YELLOW).to_edge(UP), run_time=0.5)
        win.play(Create(Square(color=BLUE)), run_time=1.0)
        win.play(Wait(0.5))
        win.close()                   # required: otherwise nothing is flushed / the run may not exit

# Offline render (no window, fastest, best for scripts/CI)
from real_time_manim.record import fast_record_scene
fast_record_scene(MyScene, "out.mp4")
```

## 1. What RTM is (facts)

- Package `real-time-manim`; import name `real_time_manim`; version `2.0.13` (`pyproject.toml`).
- A **Vulkan real-time rendering backend** for ManimCE. Not a Manim fork: it **drives** ManimCE's `Mobject`/`VMobject`/`Animation` data model.
- **Bundles ManimCE 0.21.0** (`real_time_manim/manim/`, `MANIM_BUNDLE_VERSION`). `import real_time_manim` re-exports the whole ManimCE namespace.
- **No `manim` CLI**. pip library + Python API only.
- Python `>=3.11`. Windows 10/11 out of the box; macOS needs a native lib build first (see `runtime.md`).

## 1b. What is different from ManimCE (the part that bites)

Read this before writing your first line: every item is a place where a ManimCE habit produces a
wrong or silent result.

| ManimCE habit | What RTM does instead | Consequence if ignored |
| --- | --- | --- |
| `manim scene.py Scene` CLI | **no CLI**: a `Scene` subclass + `MLWindow` + a recorder call | nothing renders |
| `self.play(...)` | `win.play(...)` drives the frame loop; `self.play` is only wired inside scenes that call it themselves (`self.play = win.play`) | the animation is scheduled and never drawn |
| `self.add(X)` then `self.play(X.animate...)` | adding is fine, but a *bare* `Mobject` cannot be the argument of `play` | `play()` warns and drops it; wrap in `Create`/`FadeIn`/`Write` |
| `Scene.render()` writes the file | RTM never calls `render()`: it runs `setup()` → `construct()` → `tear_down()` and the **recorder** owns the encoder | a missing `win.close()` leaves an empty/absent file |
| one `play` = a queue of animations | **one `play` = one parallel timeline**; sequence with `Succession` / `LaggedStart` | later animations start at the same instant |
| output size from `config` | `MLWindow(w, h, fps=...)` owns it; the **scene's own** size wins unless the recorder is told (`fast_record_scene(width=, height=, fps=)`) | a `--size`-style request that the scene overrides looks ignored |
| 16:9 always | any even 320–7680 px side; `config.frame_width = 8 * w / h` | `to_edge`/`to_corner` land where CE puts them **only** if this rule is kept |
| `MathTex` compiles with LaTeX | `MathTex`/`Typst` route to the **in-process Typst** backend (no LaTeX install); `Tex` still needs LaTeX | a missing `typst` turns formulas into an error, not a fallback |
| visible recording = the output | a visible window is sized by the **window manager**; the recorder scales the real drawable back to the requested size | a size the screen cannot hold needs `hidden=True` (and a visible 4K window cannot exist on a 1080p screen) |
| more `jobs` = faster | `jobs="auto"` only splits at ≥ `_AUTO_MIN_FRAMES` (480 frames ≈ 8 s); below that the probe/startup makes it **slower** | 4 s clips lose 10–60 % with `jobs` |
| default 1080p budget is fine | native per-frame budgets scale with the surface (`rtm_budget.h`); the 1080p constants are the floor | shipping a dense Surface above 1080p is safe, but 1080p output is the only byte-checked baseline |

Two more RTM-specific behaviours worth knowing:

* **Static layer**: a hidden fast record bakes the play's unchanging roots into one texture per play
  (`#85`). `RTM_NO_STATIC_LAYER=1` opts out and reproduces an older build bit-for-bit.
* **`import manim` first splits class identity**: always `import real_time_manim` first; it
  re-exports the bundled ManimCE 0.21 namespace.

## 2. Hard constraints (read before writing code)

| Constraint | Value | Notes |
| --- | --- | --- |
| Output resolution | **1920×1080 by default** | `MLWindow(w, h)` honours any even side 320–7680 px, area ≤ 33.2 Mpx (`output_format.py`); the manim frame becomes `8 * w / h`, so layout follows CE's aspect rule |
| Frame rate | **60 fps by default** | `MLWindow(w, h, fps=)` / `fast_record_scene(..., fps=)` take an integer 1–240; live pacing and the frame grid both follow it |
| Window | each Scene creates its own `MLWindow` | No global window; `win.scene = self` is a required binding |
| Teardown | must call `win.close()` | Without it nothing is flushed and the run may not exit |
| `import manim` | works, but **do not import it first** | If the process imports `manim` first, RTM uses that external copy and may warn (`RuntimeWarning`); import `real_time_manim` first to keep class identity |
| Runtime deps | see `pyproject.toml` | Needs a Vulkan GPU+driver; recording also needs `ffmpeg` on PATH |
| Who owns the size | **the scene's `MLWindow(w, h, fps=)`** | `fast_record_scene`/`record_scene` only override it when the caller names `width=`/`height=`/`fps=` (or `RTM_RESOLUTION`/`RTM_FPS`). A recorder default never rewrites a scene's request |
| Visible window ≠ the output | the WM sizes a visible window | the recorder scales the real drawable back to the requested size; use `hidden=True` for sizes the screen cannot hold |

## 2b. Caches (three layers, cleared differently)

| cache | key | storage | saves | clear / opt out |
| --- | --- | --- | --- | --- |
| LaTeX / Typst formulas | content hash | `media/Tex` + `tex_cache/` | recompiling math | `clear_tex_cache()` (`dry_run=True` to preview); `restore_tex_cache` / `save_tex_cache` for a persistent stash |
| **text → SVG** (Pango) | sha256 of text + font + size + colour + `t2c/t2f/t2s/t2w` + line spacing + ligatures | `media/texts/<hash>.svg` | Pango layout (~2 ms/string) | `clear_media()`; recorders' `cleanup=True` (default) deletes `media/` after every render |
| parsed SVG → mobjects | `SVG_HASH_TO_MOB_MAP` key = `(class, svg_default, path_string_config, file_name, renderer)` | process memory | `svgelements` parse + one `VMobjectFromSVGPath` per glyph (**4–20 ms/string**) | process exit; `Text(use_svg_cache=False)` per object |

- `Text` now caches by default (it was the only text class with `use_svg_cache=False`); the cache is FIFO-capped at **256** entries and only stores from the **second** build of a string, so one-off strings (`DecimalNumber` values) pay nothing extra. Repeated labels: ~2.5× faster construction (18 ms vs 36 ms for 50 chars).
- `clear_tex_cache` only touches `<media>/Tex`; text SVGs live in `<media>/texts` and need `clear_media()`.
- `config.get_dir("text_dir")` = `{media_dir}/texts` (default `./media/texts`); the in-memory cache is not configurable.

## 3. Entry points / import paths

| Symbol | import | Notes |
| --- | --- | --- |
| All ManimCE classes (`Scene`/`Square`/`Create`/colors/rate funcs/…) | `from real_time_manim import ...` | Full namespace at top level |
| `MLWindow` | `from real_time_manim import MLWindow` or `from real_time_manim.vulkan_bind import MLWindow` | Lazy export; `vulkan_bind` is the legacy entry |
| Animations/shapes/utils (`Create`/`Wait`/`Square`/`ORIGIN`…) | `from real_time_manim.vulkan_bind import ...` | `vulkan_bind` re-exports common symbols |
| `fast_record_scene` / `record_scene` | `from real_time_manim.record import ...` | Also lazily available at top level |
| `FrameServer` | `from real_time_manim.frames import FrameServer` | Arbitrary-frame export |
| `FramePreview` | `from real_time_manim.preview import FramePreview` | Frame-scrub preview |
| `MeshBatch` | `from real_time_manim import MeshBatch` | Depth-tested quads; attach with `win.set_mesh(mesh)` |
| `MeshGroup` | `from real_time_manim import MeshGroup` | Several batches as one mesh; list order = draw order |
| `Timeline` | `from real_time_manim.timeline import Timeline` | Schedule mode (record first, render later) |
| `Typst` / `TypstMath` / `MathTypst` | `from real_time_manim import Typst, TypstMath` | Typst typesetting |
| RTM rate functions | `from real_time_manim import rate_functions` (module) | Shadows the ManimCE export of the same name |

## 4. Execution modes

| Use case | API | Traits |
| --- | --- | --- |
| Offline render (batch/CI/scripts) | `fast_record_scene(SceneCls, out, hidden=True)` | Vulkan framebuffer readback → ffmpeg; fastest; no window. `width=`/`height=`/`fps=` pin the format; omitted, the scene's own `MLWindow` decides |
| Real-time render (interactive) | `record_scene(SceneCls, out)` | Visible window + background capture thread; same format rule |
| Live preview | run `MLWindow(...)` directly | Watch the animation on screen |
| Arbitrary-frame export | `FrameServer` | Per-frame PNGs |
| Frame-scrub preview | `FramePreview` | Scrub the timeline |

## 5. Mental model (agent must-know)

- **Data model = ManimCE**: `Mobject`/`VMobject`/`Animation` are the single source of truth; RTM only rasterizes them to Vulkan. ManimCE geometry/color/animation semantics apply directly.
- **Two drivers**:
  - `win.play(*anims, run_time=..., subcaption=...)` — per-frame real-time render (`window/play.py`).
  - Schedule mode (`_schedule_mode=True`) — `play()` only **records** onto a timeline; later `build_timeline()` evaluates any frame on demand (`timeline.py`).
- **Paint order**: document order by default; `z_index` participates; under `ThreeDCamera` it is re-sorted by camera-space depth; `Camera(use_z_index=False)` disables the z sort (`window/paint_order.py`).
- **Custom-camera fallback**: a camera that overrides `capture_mobjects`/`get_frame` (and is not one of the handled ones: `MovingCamera`/`ThreeDCamera`/…) falls back to **per-frame full-screen rasterization** — correct but slow (`core.py::_rasterise_custom_camera`).
- **RTM vs CE**: RTM uses its own `play()` and does **not** drive ManimCE's `Scene.render()`/file-writer. It calls `Scene.setup()` → `construct()` → `tear_down()` itself, in order.
- **First formula render blocks**: `MathTex`/`Tex`/`Typst` compile synchronously at construction (~1–2 s cold). On a cold cache a **visible** window shows a small "compiling formula" popup (hidden/offline runs stay silent); the output is unaffected. See `runtime.md` → *Compile-wait popup*.
- **Param-table semantics** (from zh_CN): `能填` = allowed values; `不建议` = allowed but discouraged; `不接线 / 未接线` = RTM ignores it.

## 6. File map

| File | Covers | zh_CN source |
| --- | --- | --- |
| `debug.md` | **Looking at what you produced**: artifact per question (still / contact sheet / slider / `count_only` / `segment`), the slider as the default for motion, seek semantics, env-gated traces, parity metrics, the bisect loop, visual symptom catalogue | this repo's probes |
| `setup.md` | **The machine before the scene**: install per platform, display/Xvfb, GPU pick, ffmpeg/encoders, fonts, math, env vars, caches, container recipe, setup symptom→fix | `00-新手入门/01-安装` |
| `runtime.md` | Install, run, `MLWindow`, recording, arbitrary frames, Timeline | `00-新手入门/` |
| `scene-camera.md` | Scene lifecycle, play/wait, add-to-screen, sections/audio, dedicated scenes, cameras, config | `01-场景与相机/` |
| `mobject.md` | Construct/containers, placement, measure, transform, style, copy, updaters, animate syntax, ValueTracker | `02-Mobject通用/` |
| `animation-transform.md` | Create/erase, transforms, matching transforms, emphasis, grow, fade | `03-动画/` (first half) |
| `animation-motion.md` | Move/rotate, wait/rate, grouping, common params, updater animations, text/number | `03-动画/` (second half) |
| `geometry.md` | Basic shapes, lines/arrows, arrow tips, polygons, rectangles, angle/box annotations, labels, boolean ops, containers, VMobject style | `04-图形与文本/` (geometry) |
| `text.md` | Text, LaTeX, fragments, Typst, code block, numbers, matrix, table, image/SVG, braces | `04-图形与文本/` (text) |
| `coords-charts.md` | NumberLine, Axes, coordinate conversion, grid/complex plane, curves, area, polar/3D, BarChart, probability, ticks | `05-坐标系与图表/` |
| `three-d.md` | 3D primitives, surfaces, polyhedra, 3D utils | `06-三维/` |
| `graph-vector.md` | Graph/DiGraph, vector field, streamlines | `07-图论与向量场/` |
| `utils.md` | Colors, rate functions, direction constants, vector/geometry utils, path/sequence utils | `08-工具/` |
| `gotchas.md` | Cross-domain pitfalls + error→cause→fix catalog | site-wide `提醒`/`无法演示` |
| `patterns.md` | Idiomatic recipes (scene skeleton, common tasks) | site-wide samples |
| `runbook.md` | **The pipeline from prompt to MP4**: preflight/storyboard, working with the person (stills → preview → record), tested scaffold, beat sheet, HUD numbers, QA thresholds, verification, symptom→fix, delivery | measured on the 38.8 s reference film |
| `filmcraft.md` | Finish-a-short craft: palette, typography/HUD zones, beat timing, 3D presentation, stills QA loop, failure modes | measured on the 38.8 s Mandelbrot reference film |
| `style.md` | Video style spec: canvas, colour, fonts, layout, timelines, motion, 3D material, 2D texture, ship gates | repo-root `rtm-style-spec.md` + 3b1b measurements |

## 7. Entry schema (uniform across this folder)

```text
### `Name`
```python
<exact signature, verbatim from source / zh_CN>
```
- `ret`: return value (type + key methods)
- `args`:
  - `name: type = default` — meaning / constraint (range, required?, RTM deviation)
- `notes`:
  - pitfalls, RTM-specific behavior, differences from CE
- `errs`:
  - `ErrorType: "raw message"` — cause → fix
- `see`: ../zh_CN/<path>.md
- `eg`: (optional) ≤6-line minimal snippet
```

Conventions: **write everything in English**; keep identifiers/code/error strings verbatim; no marketing prose; if a detail is unknown, omit it or mark `TODO` — **do not invent**.

## 8. Suggested read order (bot)

1. Read this README for the global picture and constraints.
   **New machine or a traceback before the first frame?** Read `setup.md` first — display, GPU,
   ffmpeg, fonts and the one-second probe that proves all four.
2. **If the task is “make a video”, read `runbook.md` now and follow it in order.** It includes the scaffold and every threshold; the domain files are only needed when you replace the subject.
3. Read the domain file for the task (see file map).
4. When a frame is wrong, read `debug.md` (artifact per question, then the trace that names the layer).
5. For errors/edge behavior, read `gotchas.md`.
6. For "how do I combine these", read `patterns.md`.
7. Before recording a finished piece, read `filmcraft.md` (the reasons behind the runbook's numbers).
8. For fuller prose / complete sample code, fall back to the matching `../zh_CN/` page (each entry gives a `see` path).
