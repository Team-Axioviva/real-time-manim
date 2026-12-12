> **English** · [简体中文](ZH-09-Performance) · [繁體中文](TW-09-Performance) · [日本語](JA-09-Performance) · [한국어](KO-09-Performance) · [हिन्दी](HI-09-Performance) · [Español](ES-09-Performance) · [Português](PT-09-Performance) · [Français](FR-09-Performance) · [Deutsch](DE-09-Performance) · [Русский](RU-09-Performance)

# 09 Performance by Scene Type

RTM is not uniformly N× faster. A scene made of 9,800 surface faces and a scene made of 10 labels stress different parts of the stack, and the gap against ManimCE depends on which part dominates. This page measures one representative workload per scene type on four machines. The **main table** is the latest full run — four configurations (each engine's defaults and its best tuning) interleaved on one Linux box — followed by the Windows/Arc reference table (RTM 2.0.12), a fanless Apple M4 Air, and an earlier Linux/XWayland run. Every table states which number is divided by which.

## RTM vs. ManimCE

Measured 2026-12-13 on Linux/X11 (16 cores, Intel PTL iGPU), Python 3.14, ffmpeg 9.0.2,
`real-time-manim` 2.0.13 and ManimCE 0.21.0 from PyPI (Cairo). The four configurations of one case
run back to back, so both engines see the same machine state; 4 s rows are the median of 2 runs, the
20 s row 1 run.

| Scene type | Workload | RTM default | ManimCE default | RTM best | ManimCE best | Speedup<br>(CE default ÷ RTM default) | Speedup<br>(CE best ÷ RTM best) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Vector primitives | 120 rotating squares + 2 labels (4 s) | **3.4 s** · 14 ms/f | 7.2 s · 30 ms/f | 3.6 s · 15 ms/f | 7.2 s · 30 ms/f | **2.1×** | 2.0× |
| Dense vector | 800 rotating circles (4 s) | **4.6 s** · 19 ms/f | 26.0 s · 108 ms/f | 4.8 s · 20 ms/f | 26.2 s · 109 ms/f | **5.7×** | 5.3× |
| Text | 10 labels with updaters (4 s) | **3.4 s** · 14 ms/f | 6.2 s · 26 ms/f | 3.8 s · 16 ms/f | 6.0 s · 25 ms/f | **1.8×** | 1.6× |
| Static backdrop | 1,200 squares + 8 labels, one rotor (4 s) | **2.4 s** · 10 ms/f | 4.8 s · 20 ms/f | 2.9 s · 12 ms/f | 5.3 s · 22 ms/f | **2.0×** | 1.8× |
| Image | 1600×900 still, slow growth (4 s) | **2.4 s** · 10 ms/f | 33.6 s · 140 ms/f | 2.4 s · 10 ms/f | 33.6 s · 140 ms/f | **14.0×** | 14.0× |
| Image + scrim | image + 480×270 alpha scrim (4 s) | **2.4 s** · 10 ms/f | 60.5 s · 252 ms/f | 2.4 s · 10 ms/f | 60.0 s · 250 ms/f | **25.2×** | 25.0× |
| **Long clip — dense vector** | 800 rotating circles (**20 s, 1,200 frames**) | 21.6 s · 18 ms/f | 129.6 s · 108 ms/f | **15.6 s** · 13 ms/f | 126.0 s · 105 ms/f | **6.0×** | **8.1×** |
| Dense surface — painter | 9,800 faces, 60 frames | 22.6 s · 376 ms/f | 141 s · 2.35 s/f | 22.6 s | 141 s | **6.3×** | 6.3× |
| Dense surface — mesh | same faces via `MeshBatch` | 0.08 s · 1.4 ms/f | 141 s · 2.35 s/f | 0.08 s | 141 s | **~1,680×** | ~1,680× |

### What the four columns are

| Column | Exact settings |
| --- | --- |
| **RTM default** | `fast_record_scene(scene, out)`: hidden window, one process, `crf 18`, static-layer bake on |
| **RTM best** | the same call plus `RTM_JOBS=auto` (frame-parallel; it only splits past 480 frames = 8 s) |
| **ManimCE default** | Cairo renderer, 1920×1080@60, `max_inflight_encoders=1`, `crf 23` (CE hardcodes it) |
| **ManimCE best** | the same render plus `CE_INFLIGHT=8` (`config.max_inflight_encoders`) — CE's only wall-clock knob |

### How to read the two right-hand columns

- **The ratio is always CE ÷ RTM** for the matching configuration: column 7 is "ManimCE
  out-of-the-box divided by RTM out-of-the-box", column 8 is "ManimCE best divided by RTM best".
  A number above 1 means RTM is faster; the number of seconds above each cell is that
  configuration's own wall-clock for the clip.
- **Tuning buys nothing at 4 s.** `RTM_JOBS=auto` probes the scene first (an extra window
  bring-up) and refuses to split below 480 frames, so "best" is **7 % slower** than "default" on
  those rows; CE's `inflight` has no encode to overlap in a 4 s clip, so its best column is noise.
- **The 20 s row is where `jobs` pays**: four workers take RTM from 18 to 13 ms/frame (1.38× on the
  RTM side), and the CE ratio moves from 6.0× to 8.1× because CE gains nothing from `inflight` at
  any length (1.03×).
- **The surface rows have no parallel knob** — they are per-frame render costs, so default = best.
  RTM measures render-only through `FrameServer` (10 samples); CE is a full 60-frame `manim -qh`
  render including startup, so CE's per-frame cost is if anything overstated.

## The Windows reference table (RTM 2.0.12)

The published baseline, kept for continuity: the same harness on a Windows 11 laptop (Intel Core
Ultra 7 356H, Arc iGPU, Python 3.12.4, 2026-11). Both columns are **defaults**; the ratio is
**ManimCE ÷ RTM**, median of 3 runs.

| Scene type | Workload (4 s @ 1080p60) | ManimCE 0.21 | RTM 2.0.12 | CE ÷ RTM |
| --- | --- | ---: | ---: | ---: |
| Vector primitives | 120 rotating squares + 2 labels | 10.1 s · 42 ms/f | 6.6 s · 27 ms/f | **1.5×** |
| Dense vector | 800 rotating circles | 44.3 s · 184 ms/f | 32.7 s · 136 ms/f | **1.4×** |
| Text | 10 labels with updaters | 6.9 s · 29 ms/f | 5.6 s · 23 ms/f | **1.2×** |
| Static backdrop | 1,200 squares + 8 labels, one rotor | 4.8 s · 20 ms/f | 3.4 s · 14 ms/f | **1.4×** |
| Image | 1600×900 still, slow growth | 44.9 s · 187 ms/f | 3.3 s · 14 ms/f | **14×** |
| Image + scrim | image + 480×270 alpha scrim | 83.4 s · 347 ms/f | 2.6 s · 11 ms/f | **32×** |
| Dense surface — painter | 9,800 faces, 60 frames | 4.5 s/frame | 3.2 s/frame | **1.4×** |
| Dense surface — mesh | same faces via `MeshBatch` | 4.5 s/frame | 2.5 ms/frame | **~1,800×** |

The first six rows are complete 240-frame records (median of 3 runs). The last two rows are
per-frame render cost over a 60-frame clip: CE at 1080p60, RTM through `FrameServer`.

## Reading the table

- **Images are the biggest win among 2D workloads: 14×, and 25× with the scrim** (33.6 s → 2.4 s and 60.5 s → 2.4 s). A texture uploads once and the GPU scales it; ManimCE's Cairo path redraws and rescales the image on the CPU every frame while it grows. The alpha scrim is free after its first upload, so adding a second full-screen layer costs almost nothing.
- **Dense 3D depends on the route, not the engine.** The painter is **6.3×** faster here (376 ms/f vs 2.35 s/f), and the Windows reference measured 1.4× on 2.0.12 — same order, different build and machine. The step change is `MeshBatch` / `MeshMobject`, which hands the same geometry to the GPU depth buffer: 1.4 ms/f, ~**1,680×** CE's per-frame cost. Use the mesh route for anything with thousands of faces.
- **Vector work scales with the GPU; text and static scenes are encode-bound.** The light rows land at **1.8–2.0×** here, and at 1.2–1.5× on the Windows reference — but that is a property of the machine, not of RTM: on the M4 Air the same harness measures 1.33× (vector) and 1.47× (dense) but **0.77× (text) and 0.58× (static)**. A light scene is dominated by the recorder, not the renderer — RTM reads back and encodes every 1080p frame, while Cairo draws into the buffer PyAV encodes, so a fast CPU can beat the GPU path when there is almost nothing to draw. On Linux the same floor exists, but overlapping the encoder with the next frame removes the serialization, so text and static land at 1.57× and 1.72× (third machine below).
- **A single number for "RTM is faster" is misleading.** The README's 1.9–2.8× is a range for mixed 15-second scenes. Per-row numbers are machine-specific (the M4 mix below still averages ~2×, but its light rows invert), so quote the row and the machine, not one multiplier.

## A second machine: macOS M4 (default settings)

The same harness (`scripts/bench/`), the same workloads, measured 2026-12-03 on a MacBook Air M4
(10-core CPU, 10-core GPU, 16 GB, fanless, battery), macOS 27.3, MoltenVK 1.4.2, Python 3.12:

| Row | RTM default | ManimCE 0.21 default | CE default ÷ RTM default |
| --- | ---: | ---: | ---: |
| Vector | 12 ms/f | 16 ms/f | **1.33×** |
| Dense vector | 47 ms/f | 69 ms/f | **1.47×** |
| Text | 13 ms/f | 10 ms/f | **0.77×** |
| Static backdrop | 12 ms/f | 7 ms/f | **0.58×** |
| Image | 10 ms/f | 90 ms/f | **9.0×** |
| Image + scrim | 10 ms/f | 165 ms/f | **16.5×** |
| Surface — painter | 1,293 ms/f | 1,885 ms/f | **1.46×** |
| Surface — mesh | 10.2 ms/f | — | — |

What travels and what does not:

- **The order of magnitude travels for GPU-bound rows.** Images stay at 9–16×, the painter at
  ~1.5×, dense vector at ~1.5×.
- **The sign does not travel for light rows.** Text and static backdrop run at **77 % and 58 % of
  CE's frame rate** on this Mac (13 vs 10 and 12 vs 7 ms/frame). Both are dominated by the fixed
  cost of reading back and encoding a 1080p frame; the M4 encodes H.264 fast enough that Cairo's
  CPU drawing - which needs no readback at all - wins.
- **Absolute numbers travel even less.** RTM was faster on every row than on the reference laptop
  (vector 27 → 12 ms/f), but CE gained more on the light rows (static 20 → 7 ms/f).

## A third machine: Linux (NixOS, XWayland, default settings)

The same harness (`scripts/bench/`) and workloads, measured 2026-12-08 on the same Intel Core
Ultra 7 356H + Arc iGPU as the reference laptop, but running NixOS (niri 26.04 through
XWayland), Python 3.14, ffmpeg 9.0.2, and RTM with the encoder-overlap + per-frame predicate
cache from PR #105 (`perf/linux-pipe-overlap`). ManimCE is 0.21.0 from PyPI:

| Row | RTM default | ManimCE 0.21 default | CE default ÷ RTM default |
| --- | ---: | ---: | ---: |
| Vector | 18 ms/f | 28 ms/f | **1.57×** |
| Dense vector | 76 ms/f | 106 ms/f | **1.41×** |
| Text | 15 ms/f | 24 ms/f | **1.57×** |
| Static backdrop | 9 ms/f | 16 ms/f | **1.72×** |
| Image | 8 ms/f | 136 ms/f | **17×** |
| Image + scrim | 8 ms/f | 254 ms/f | **32×** |
| Dense surface — painter | 1,586 ms/f | 2,277 ms/f | **1.44×** |
| Dense surface — mesh | 1.4 ms/f | — | — |

ManimCE 0.21's image path calls `PIL.Image.fromarray(..., mode="RGBA")`, which Pillow 13 removed;
the first Linux run had Pillow 13 and the CE image rows failed. Pinning Pillow 11.3.0 (the version
the Windows table used) makes both image rows run — this is a dependency incompatibility, not a
Linux limitation. RTM is unaffected (it uses Pillow only for keyframes and the preview bar). The painter row is the same
9,800-face surface over 60 frames (RTM through `FrameServer`, median of three runs after the
vectorised shading pass in #105; CE through `manim -qh`, two runs of 136–137 s); the mesh row is one `MeshBatch` at 1.4 ms/frame, about
**1,600×** CE's per-frame cost.

**In absolute terms Linux is faster than the Windows reference on every row**, including these
two: vector 27 → 18, dense 136 → 76, text 23 → 15, static 14 → 9, image 14 → 8,
scrim 11 → 8 ms/f; painter 3.2 → 1.59 s/f; mesh 2.5 → 1.4 ms/f. With the shading pass the painter ratio (1.44×) also clears the Windows
reference's 1.4×; the remaining mesh ratio is lower only because **CE also gets faster on
Linux** (painter 4.5 → 2.28 s/f), not because RTM regressed.

**The encode inversion does not happen here.** Without PR #105 the same machine measured
vector 22, dense 85, text 22 and static 12 ms/f (1.27×, 1.25×, 1.09×, 1.33× against CE). The
missing 7–9 ms was the synchronous `ffmpeg.stdin.write`: Linux x264 `-preset fast` falls behind
the renderer at 1080p60, so the frame loop waited for the encoder. Feeding the pipe from a
background thread once it stalls — and answering the leaf-kind predicates once per frame —
brings text and static to 1.6×/1.7×, the opposite of the M4 Air result. The readback floor is
still there; it is just no longer serialized with rendering.

## Before / after the optimisation

These are the internal wins that produced the numbers above (from the optimisation records, not all re-measured today):

| Optimisation | Workload | Before | After |
| --- | --- | ---: | ---: |
| Static-layer baking | 1,200 static shapes + one rotor | 160 ms/frame of redraw | one quad per frame |
| Image texture cache | 8 invisible 1600×900 images | 82 ms/frame (67 ms image work) | baseline ~15 ms/frame |
| Repeated `Text` build | 50-character label, second build | 36 ms | 18 ms |
| Indexed batch build | 18,432 quads, unchanged view | 13.4 ms | 0.04 ms (cached) |
| Shaded `MeshMobject` | 9,800-face lathe, orbiting | 3.4–4.2 s/frame | 38–41 ms/frame |
| Mesh bake | 9,800 faces | 0.50 s | 0.137 s |
| Vectorised 3D face shading | 9,800-face rotating `Surface` | 1.82 s/frame | 1.59 s/frame |

The first two rows are per-frame costs and scale with clip length. `Text` and the indexed build are one-off construction costs; the shaded `MeshMobject` row is per-frame; the mesh bake happens once.

## Method

- **Machine**: the main table was measured on Linux/X11 (16 cores, Intel PTL iGPU, Python 3.14.10, ffmpeg 9.0.2, `real-time-manim` 2.0.13). The Windows reference table is a separate run on an Intel Core Ultra 7 356H (16C), Intel Arc iGPU, 31.4 GB RAM, Windows 11 26200, Python 3.12.4. The macOS M4 numbers above come from the same harness on a different machine, not from this one. The Linux numbers are the same laptop running NixOS (niri 26.04 through XWayland), Python 3.14, ffmpeg 9.0.2, RTM `perf/linux-pipe-overlap` (PR #105) and ManimCE 0.21.0.
- **Harness**: `scripts/bench/` in the repository — the scene-type, image and surface cases behind every row, so the table can be re-run on another machine.
- **Versions**: the main table is `real-time-manim` 2.0.13; the Windows reference table is 2.0.12. ManimCE 0.21.0 (Cairo) on both, from the same source tree. The Linux CE side pins Pillow 11.3.0: ManimCE 0.21 calls `Image.fromarray(..., mode=...)`, which Pillow 13 removed, so image rows fail on 13 regardless of OS.
- **Workloads**: 1920×1080 @ 60 fps, 240 frames (4.0 s), single process; ManimCE caching is disabled (`disable_caching`), RTM runs with its normal in-process caches. Each side runs the same shapes, fonts, colours and updaters; only the renderer differs.
- **Recording**: RTM uses `fast_record_scene` (hidden window, per-frame readback → ffmpeg); ManimCE uses `Scene.render` (Cairo → PyAV). Both encode H.264 at the same resolution and frame rate.
- **Runs**: the main table runs the four configurations of one case back to back (RTM default → CE default → RTM best → CE best) and reports the median of 2 passes; the 20 s row is one pass. Spread on a laptop can reach 2–3× for the lighter scenes when other work is running, so treat a single row as indicative rather than exact.
- **Surface**: RTM painter and `MeshBatch` timings come from `FrameServer.render_frame` (no encode, median of 3 runs); CE's 4.5 s/frame is a single 60-frame render. This slightly disadvantages RTM (no encode in its figure) and is the conservative choice. The Linux painter row is the same `FrameServer` method; CE's `CESurf` under `manim -qh` rendered 60 frames in 136–137 s (2,277 ms/frame median). The shading batch is bit-identical to the scalar path (Surface and Cube frames compare maxdiff 0).

## Caveats

- Results are workload-specific. A scene with different geometry density, transparency or text volume will move along the same axes but not to the same numbers.
- The two renderers do not produce byte-identical images (antialiasing, MSAA and text rasterisation differ), so this is a throughput comparison, not a pixel-diff.
- Laptop clocks and integrated-GPU memory bandwidth vary with thermals; rerun the harness on the target machine before quoting a number.
- `RTM_JOBS` is only in the *best* columns, and only pays on the 20 s row: the probe costs one extra window bring-up and the split needs ≥ 480 frames (8 s), so on every 4 s row the tuned RTM is 7 % slower than the default. That is the point of the long row, not a defect.

> The caching layers behind these numbers are described in [08 Caching, Performance & Limits](08-Caching-and-Limits).
