> **English** · [简体中文](ZH-Home) · [繁體中文](TW-Home) · [日本語](JA-Home) · [한국어](KO-Home) · [हिन्दी](HI-Home) · [Español](ES-Home) · [Português](PT-Home) · [Français](FR-Home) · [Deutsch](DE-Home) · [Русский](RU-Home)

# How RTM Works

RTM (`real-time-manim`) is a **Vulkan-accelerated real-time rendering backend for ManimCE**, not a Manim fork. It keeps ManimCE's `Mobject` / `Animation` data model and replaces only the layer that puts a scene on screen.

The main path:

```text
construct()
   │  win.play(...) / self.add(...)
   ▼
Timeline (global, seekable)
   │  evaluate(t)
   ▼
MLWindow.sync(scene)
   │  camera / background / paint order / mesh
   ▼
native command list (AddRect / AddPolygon / AddImageQuad / AddMesh...)
   │  Render_DrawScene → vertex buffers
   ▼
Vulkan render pass
   │  mesh → painter → images → post
   ▼
swapchain → present / readback → ffmpeg / PNG
```

## Chapters

| Chapter | What it covers |
| --- | --- |
| [01 Overview & Architecture](01-Overview) | RTM vs. ManimCE, components, execution modes, code map |
| [02 Runtime Model](02-Runtime-Model) | `Scene` lifecycle, `MLWindow`, `play()`, scheduling mode |
| [03 Timeline & Frame Addressing](03-Timeline) | `Timeline`, `begin/evaluate/finalize`, O(1) access to any frame |
| [04 Paint Queue & Ordering](04-Paint-Pipeline) | CE paint order, `z_index`, 3D depth, static layer, command list |
| [05 The Native Vulkan Layer](05-Native-Layer) | swapchain, MSAA, native pipelines, depth, post, readback |
| [06 Recording & Parallelism](06-Recording) | fast record, `FrameServer`, ffmpeg pipe, `jobs=N`, `prepare()` |
| [07 Meshes & 3D](07-Mesh-And-3D) | `MeshBatch`, `MeshMobject`, indexed meshes, lighting, painter depth |
| [08 Caching, Performance & Limits](08-Caching-and-Limits) | cache layers, performance model, hard constraints, diagnostics |
| [09 Performance by Scene Type](09-Performance) | measured RTM-vs-CE speedups per workload, before/after, method |
| [10 The llms.txt Strategy](10-LLMs-Txt-Strategy) | the one file written for a model: structure, rules, maintenance, and why it is not a second manual |

## Key facts

- **The data model is ManimCE**: RTM calls `setup()` / `construct()` / `tear_down()` and never drives `Scene.render()`.
- **Output defaults to 1920×1080@60** and is configurable (any even 320–7680 px side, area ≤ 33.2 Mpx, integer 1–240 fps), with one `MLWindow` per process.
- **Scenes are addressable**: `FrameServer` runs `construct()` once, then `render_frame(t)` is O(1).
- **Recording shares the render path**: `fast_record_scene` simply feeds readback pixels to ffmpeg.
- **The source is the documentation**: each chapter ends with the files that matter; when in doubt, read the code.

> Install: `pip install -U real-time-manim`. On macOS also `brew install molten-vk`; recording needs `ffmpeg`.
