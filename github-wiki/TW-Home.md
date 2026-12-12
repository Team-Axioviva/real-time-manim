> [English](Home) · [简体中文](ZH-Home) · **繁體中文** · [日本語](JA-Home) · [한국어](KO-Home) · [हिन्दी](HI-Home) · [Español](ES-Home) · [Português](PT-Home) · [Français](FR-Home) · [Deutsch](DE-Home) · [Русский](RU-Home)

> 本頁是翻譯，可能落後於英文版；以 [English](Home) 與原始碼樹為準。

# RTM 運行原理

RTM（`real-time-manim`）是 ManimCE 的 **Vulkan 實時渲染後端**，不是 Manim 的分支。它保留 ManimCE 的 `Mobject` / `Animation` 數據模型，只替換「把場景畫到屏幕上」的那一層。

一條主線：

```text
construct()
   │  win.play(...) / self.add(...)
   ▼
Timeline（全局時間軸，可尋址）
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

## 板塊

| 章節 | 講什麼 |
| --- | --- |
| [01 總覽與架構](TW-01-Overview) | RTM 與 ManimCE 的關係、組件、執行模式、代碼地圖 |
| [02 運行模型](TW-02-Runtime-Model) | `Scene` 生命週期、`MLWindow`、`play()`、調度模式 |
| [03 時間線與幀尋址](TW-03-Timeline) | `Timeline`、`begin/evaluate/finalize`、O(1) 取任意幀 |
| [04 繪製隊列與順序](TW-04-Paint-Pipeline) | CE 繪製順序、z_index、3D 深度、靜態層、命令列表 |
| [05 原生 Vulkan 層](TW-05-Native-Layer) | swapchain、MSAA、原生管線、深度、後處理、回讀 |
| [06 錄製與並行](TW-06-Recording) | fast record、FrameServer、ffmpeg pipe、jobs、prepare |
| [07 網格與 3D](TW-07-Mesh-And-3D) | `MeshBatch`、`MeshMobject`、索引網格、光照、畫家深度 |
| [08 緩存、性能與邊界](TW-08-Caching-and-Limits) | 緩存層次、性能模型、硬約束、診斷 |
| [09 場景類型性能基準](TW-09-Performance) | 各負載實測 RTM vs CE 加速比、優化前後、測試方法 |
| [10 llms.txt 的策略](TW-10-LLMs-Txt-Strategy) | 唯一寫給模型的文檔：結構、規則、維護方式，以及為什麼它不是第二本手冊 |

## 幾個關鍵事實

- **數據模型是 ManimCE**：RTM 調用 `setup()` / `construct()` / `tear_down()`，不驅動 `Scene.render()`。
- **輸出固定 1920×1080@60**，一個進程一個 `MLWindow`。
- **場景可尋址**：`FrameServer` 只跑一次 `construct()`，之後 `render_frame(t)` 是 O(1)。
- **記錄與渲染共用同一套繪製路徑**：`fast_record_scene` 只是把讀回的像素接到 ffmpeg。
- **源碼即文檔**：每章末尾給出關鍵文件，遇到實現細節以源碼為準。

> 安裝：`pip install -U real-time-manim`。macOS 另需 `brew install molten-vk`；錄製需要 `ffmpeg`。
