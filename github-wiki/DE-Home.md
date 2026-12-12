> [English](Home) · [简体中文](ZH-Home) · [繁體中文](TW-Home) · [日本語](JA-Home) · [한국어](KO-Home) · [हिन्दी](HI-Home) · [Español](ES-Home) · [Português](PT-Home) · [Français](FR-Home) · **Deutsch** · [Русский](RU-Home)

> Diese Seite ist eine Übersetzung; maßgeblich sind die englische Fassung [English](Home) und der Quellbaum.

# Wie RTM funktioniert

RTM (`real-time-manim`) ist ein **Vulkan-beschleunigtes Echtzeit-Rendering-Backend für ManimCE**, kein Manim-Fork. Es behält ManimCEs eigenes `Mobject` / `Animation`-Datenmodell und ersetzt nur die Schicht, die eine Szene auf den Bildschirm bringt.

Der Hauptpfad:

```text
construct()
   │  win.play(...) / self.add(...)
   ▼
Timeline (global, adressierbar)
   │  evaluate(t)
   ▼
MLWindow.sync(scene)
   │  Kamera / Hintergrund / Zeichenreihenfolge / Mesh
   ▼
native Kommandoliste (AddRect / AddPolygon / AddImageQuad / AddMesh...)
   │  Render_DrawScene → Vertex-Buffer
   ▼
Vulkan-Renderpass
   │  Meshes → Painter → Bilder → Post
   ▼
Swapchain → Present / Rücklesen → ffmpeg / PNG
```

## Kapitel

| Kapitel | Worum es geht |
| --- | --- |
| [01 Überblick & Architektur](DE-01-Overview) | RTM vs. ManimCE, Komponenten, Ausführungsmodi, Codekarte |
| [02 Laufzeitmodell](DE-02-Runtime-Model) | `Scene`-Lebenszyklus, `MLWindow`, `play()`, Planungsmodus |
| [03 Timeline & Frame-Adressierung](DE-03-Timeline) | `Timeline`, `begin/evaluate/finalize`, O(1) auf jeden Frame |
| [04 Zeichen-Queue & Reihenfolge](DE-04-Paint-Pipeline) | CE-Zeichenreihenfolge, `z_index`, 3D-Tiefe, statische Ebene, Kommandoliste |
| [05 Die native Vulkan-Schicht](DE-05-Native-Layer) | Swapchain, MSAA, native Pipelines, Tiefe, Post, Rücklesen |
| [06 Aufnahme & Parallelität](DE-06-Recording) | fast record, `FrameServer`, ffmpeg-Pipe, `jobs=N`, `prepare()` |
| [07 Meshes & 3D](DE-07-Mesh-And-3D) | `MeshBatch`, `MeshMobject`, indexierte Meshes, Beleuchtung, Painter-Tiefe |
| [08 Caches, Performance & Grenzen](DE-08-Caching-and-Limits) | Cache-Ebenen, Performanzmodell, harte Constraints, Diagnose |
| [09 Performance nach Szenentyp](DE-09-Performance) | gemessene Beschleunigungen pro Workload, vor/nach den Optimierungen, Methode |
| [10 Die llms.txt-Strategie](DE-10-LLMs-Txt-Strategy) | die eine Datei für Modelle: Aufbau, Regeln, Pflege, und warum sie kein zweites Handbuch ist |

## Schlüsselfakten

- **Das Datenmodell ist ManimCE**: RTM ruft `setup()` / `construct()` / `tear_down()` und treibt niemals `Scene.render()`.
- **Ausgabe fest auf 1920×1080@60**, ein `MLWindow` pro Prozess.
- **Szenen sind adressierbar**: `FrameServer` führt `construct()` einmal aus, danach ist `render_frame(t)` O(1).
- **Aufnahme teilt den Rendering-Pfad**: `fast_record_scene` schiebt nur die zurückgelesenen Pixel zu ffmpeg.
- **Der Quellcode ist die Dokumentation**: jedes Kapitel endet bei den Dateien, die zählen; im Zweifel lies den Code.

> Installation: `pip install -U real-time-manim`. Unter macOS zusätzlich `brew install molten-vk`; zum Aufnehmen braucht es `ffmpeg`.
