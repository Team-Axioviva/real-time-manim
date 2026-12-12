> **English** · [简体中文](ZH-09-Performance) · [繁體中文](TW-09-Performance) · [日本語](JA-09-Performance) · [한국어](KO-09-Performance) · [हिन्दी](HI-09-Performance) · [Español](ES-09-Performance) · [Português](PT-09-Performance) · [Français](FR-09-Performance) · [Deutsch](DE-09-Performance) · [Русский](RU-09-Performance)

# 09 Performance by Scene Type

RTM is not uniformly N× faster. A scene made of 9,800 surface faces and a scene made of 10 labels stress different parts of the stack, and the gap against ManimCE depends on which part dominates. This page measures one representative workload per scene type on three machines — a Windows/Arc laptop (the reference table), a fanless Apple M4 Air, and the same Arc laptop running Linux under XWayland.

## RTM vs. ManimCE

| Scene type | Workload (4 s @ 1080p60) | ManimCE 0.21 | RTM 2.0.12 | Speedup |
| --- | --- | ---: | ---: | ---: |
| Vector primitives | 120 rotating squares + 2 labels | 10.1 s · 42 ms/f | 6.6 s · 27 ms/f | **1.5×** |
| Dense vector | 800 rotating circles | 44.3 s · 184 ms/f | 32.7 s · 136 ms/f | **1.4×** |
| Text | 10 labels with updaters | 6.9 s · 29 ms/f | 5.6 s · 23 ms/f | **1.2×** |
| Static backdrop | 1,200 squares + 8 labels, one rotor | 4.8 s · 20 ms/f | 3.4 s · 14 ms/f | **1.4×** |
| Image | 1600×900 still, slow growth | 44.9 s · 187 ms/f | 3.3 s · 14 ms/f | **14×** |
| Image + scrim | image + 480×270 alpha scrim | 83.4 s · 347 ms/f | 2.6 s · 11 ms/f | **32×** |
| Dense surface — painter | 9,800 faces, 60 frames | 4.5 s/frame | 3.2 s/frame | **1.4×** |
| Dense surface — mesh | same faces via `MeshBatch` | 4.5 s/frame | 2.5 ms/frame | **~1,800×** |

The first six rows are complete 240-frame records (median of 3 runs). The last two rows are per-frame render cost over a 60-frame clip: CE at 1080p60, RTM through `FrameServer`.

## Reading the table

- **Images are the biggest win among 2D workloads.** A texture uploads once and the GPU scales it; ManimCE's Cairo path redraws and rescales the image on the CPU every frame while it grows. The alpha scrim is free after its first upload, so adding a second full-screen layer costs almost nothing.
- **Dense 3D depends on the route, not the engine.** RTM's painter path is only ~1.4× faster than CE on 9,800 faces, because both are filling polygons on the CPU. The step change is `MeshBatch` / `MeshMobject`, which hands the same geometry to the GPU depth buffer — that is the ~1,800× row. Use the mesh route for anything with thousands of faces.
- **Vector work scales with the GPU; text and static scenes are encode-bound.** On the reference laptop the light rows land at 1.2–1.5×, but that is a property of the machine, not of RTM: on the M4 Air the same harness measures 1.33× (vector) and 1.47× (dense) but **0.77× (text) and 0.58× (static)**. A light scene is dominated by the recorder, not the renderer — RTM reads back and encodes every 1080p frame, while Cairo draws into the buffer PyAV encodes, so a fast CPU can beat the GPU path when there is almost nothing to draw. On Linux the same floor exists, but overlapping the encoder with the next frame removes the serialization, so text and static land at 1.57× and 1.72× (third machine below).
- **A single number for "RTM is faster" is misleading.** The README's 1.9–2.8× is a range for mixed 15-second scenes. Per-row numbers are machine-specific (the M4 mix below still averages ~2×, but its light rows invert), so quote the row and the machine, not one multiplier.

## A second machine: macOS M4

The same harness (`scripts/bench/`), the same workloads, measured 2026-12-03 on a MacBook Air M4
(10-core CPU, 10-core GPU, 16 GB, fanless, battery), macOS 27.3, MoltenVK 1.4.2, Python 3.12:

| Row | RTM | ManimCE 0.21 | CE ÷ RTM |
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

## A third machine: Linux (NixOS, XWayland)

The same harness (`scripts/bench/`) and workloads, measured 2026-12-08 on the same Intel Core
Ultra 7 356H + Arc iGPU as the reference laptop, but running NixOS (niri 26.04 through
XWayland), Python 3.14, ffmpeg 9.0.2, and RTM with the encoder-overlap + per-frame predicate
cache from PR #105 (`perf/linux-pipe-overlap`). ManimCE is 0.21.0 from PyPI:

| Row | RTM | ManimCE 0.21 | CE ÷ RTM |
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

- **Machine**: Intel Core Ultra 7 356H (16C), Intel Arc integrated GPU, 31.4 GB RAM, Windows 11 26200, Python 3.12.4. The macOS M4 numbers above come from the same harness on a different machine, not from this one. The Linux numbers are the same laptop running NixOS (niri 26.04 through XWayland), Python 3.14, ffmpeg 9.0.2, RTM `perf/linux-pipe-overlap` (PR #105) and ManimCE 0.21.0.
- **Harness**: `scripts/bench/` in the repository — the scene-type, image and surface cases behind every row, so the table can be re-run on another machine.
- **Versions**: `real-time-manim` 2.0.12, ManimCE 0.21.0 (Cairo), same source tree. The Linux CE side pins Pillow 11.3.0: ManimCE 0.21 calls `Image.fromarray(..., mode=...)`, which Pillow 13 removed, so image rows fail on 13 regardless of OS.
- **Workloads**: 1920×1080 @ 60 fps, 240 frames (4.0 s), single process; ManimCE caching is disabled (`disable_caching`), RTM runs with its normal in-process caches. Each side runs the same shapes, fonts, colours and updaters; only the renderer differs.
- **Recording**: RTM uses `fast_record_scene` (hidden window, per-frame readback → ffmpeg); ManimCE uses `Scene.render` (Cairo → PyAV). Both encode H.264 at the same resolution and frame rate.
- **Runs**: three passes per workload; the table reports the median. Spread on this laptop can reach 2–3× for the lighter scenes when other work is running, so treat a single row as indicative rather than exact.
- **Surface**: RTM painter and `MeshBatch` timings come from `FrameServer.render_frame` (no encode, median of 3 runs); CE's 4.5 s/frame is a single 60-frame render. This slightly disadvantages RTM (no encode in its figure) and is the conservative choice. The Linux painter row is the same `FrameServer` method; CE's `CESurf` under `manim -qh` rendered 60 frames in 136–137 s (2,277 ms/frame median). The shading batch is bit-identical to the scalar path (Surface and Cube frames compare maxdiff 0).

## Caveats

- Results are workload-specific. A scene with different geometry density, transparency or text volume will move along the same axes but not to the same numbers.
- The two renderers do not produce byte-identical images (antialiasing, MSAA and text rasterisation differ), so this is a throughput comparison, not a pixel-diff.
- Laptop clocks and integrated-GPU memory bandwidth vary with thermals; rerun the harness on the target machine before quoting a number.
- `jobs=N` is not part of this table: it trades process startup and encode overhead for parallel frames, and helps long scenes, not 4-second ones.

> The caching layers behind these numbers are described in [08 Caching, Performance & Limits](08-Caching-and-Limits).
