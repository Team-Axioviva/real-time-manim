> [English](Home) · **简体中文** · [繁體中文](TW-Home) · [日本語](JA-Home) · [한국어](KO-Home) · [हिन्दी](HI-Home) · [Español](ES-Home) · [Português](PT-Home) · [Français](FR-Home) · [Deutsch](DE-Home) · [Русский](RU-Home)

> 本页是翻译，可能落后于英文版；以 [English](Home) 与源码树为准。

# RTM 运行原理

RTM（`real-time-manim`）是 ManimCE 的 **Vulkan 实时渲染后端**，不是 Manim 的分支。它保留 ManimCE 的 `Mobject` / `Animation` 数据模型，只替换“把场景画到屏幕上”的那一层。

一条主线：

```text
construct()
   │  win.play(...) / self.add(...)
   ▼
Timeline（全局时间轴，可寻址）
   │  evaluate(t)
   ▼
MLWindow.sync(scene)
   │  camera / background / paint order / mesh
   ▼
native command list（AddRect / AddPolygon / AddImageQuad / AddMesh...）
   │  Render_DrawScene → vertex buffers
   ▼
Vulkan render pass
   │  mesh → painter → images → post
   ▼
swapchain → present / readback → ffmpeg / PNG
```

## 板块

| 章节 | 讲什么 |
| --- | --- |
| [01 总览与架构](ZH-01-Overview) | RTM 与 ManimCE 的关系、组件、执行模式、代码地图 |
| [02 运行模型](ZH-02-Runtime-Model) | `Scene` 生命周期、`MLWindow`、`play()`、调度模式 |
| [03 时间线与帧寻址](ZH-03-Timeline) | `Timeline`、`begin/evaluate/finalize`、O(1) 取任意帧 |
| [04 绘制队列与顺序](ZH-04-Paint-Pipeline) | CE 绘制顺序、z_index、3D 深度、静态层、命令列表 |
| [05 原生 Vulkan 层](ZH-05-Native-Layer) | swapchain、MSAA、原生管线、深度、后处理、回读 |
| [06 录制与并行](ZH-06-Recording) | fast record、FrameServer、ffmpeg pipe、jobs、prepare |
| [07 网格与 3D](ZH-07-Mesh-And-3D) | `MeshBatch`、`MeshMobject`、索引网格、光照、画家深度 |
| [08 缓存、性能与边界](ZH-08-Caching-and-Limits) | 缓存层次、性能模型、硬约束、诊断 |
| [09 场景类型性能基准](ZH-09-Performance) | 各负载实测 RTM vs CE 加速比、优化前后、测试方法 |
| [10 llms.txt 的策略](ZH-10-LLMs-Txt-Strategy) | 唯一写给模型的文档：结构、规则、维护方式，以及为什么它不是第二本手册 |

## 几个关键事实

- **数据模型是 ManimCE**：RTM 调用 `setup()` / `construct()` / `tear_down()`，不驱动 `Scene.render()`。
- **输出固定 1920×1080@60**，一个进程一个 `MLWindow`。
- **场景可寻址**：`FrameServer` 只跑一次 `construct()`，之后 `render_frame(t)` 是 O(1)。
- **记录与渲染共用同一套绘制路径**：`fast_record_scene` 只是把读回的像素接到 ffmpeg。
- **源码即文档**：每章末尾给出关键文件，遇到实现细节以源码为准。

> 安装：`pip install -U real-time-manim`。macOS 另需 `brew install molten-vk`；录制需要 `ffmpeg`。
