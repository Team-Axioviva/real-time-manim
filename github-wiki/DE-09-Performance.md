> [English](09-Performance) · [简体中文](ZH-09-Performance) · [繁體中文](TW-09-Performance) · [日本語](JA-09-Performance) · [한국어](KO-09-Performance) · [हिन्दी](HI-09-Performance) · [Español](ES-09-Performance) · [Português](PT-09-Performance) · [Français](FR-09-Performance) · **Deutsch** · [Русский](RU-09-Performance)

> Die Leistungstabelle dieser Seite ist die alte Fassung mit 2 Spalten. Die aktuelle Haupttabelle hat 4 (RTM Standard / CE Standard / RTM optimal / CE optimal); maßgeblich sind die englische Fassung [English](09-Performance) und der Quellbaum.

# 09 Performance nach Szenentyp

RTM ist nicht pauschal N× schneller. Eine Szene aus 9.800 Oberflächenflächen und eine aus 10 Labels belasten ganz verschiedene Teile des Stacks, und der Abstand zu ManimCE hängt davon ab, welcher Teil dominiert. Diese Seite misst je Szenentyp einen repräsentativen Workload auf derselben Maschine.

## RTM vs. ManimCE

| Szenentyp | Workload (4 s @ 1080p60) | ManimCE 0.21 | RTM 2.0.12 | Speedup |
| --- | --- | ---: | ---: | ---: |
| Vektor-Primitive | 120 rotierende Quadrate + 2 Labels | 10.1 s · 42 ms/F | 6.6 s · 27 ms/F | **1.5×** |
| Dichte Vektoren | 800 rotierende Kreise | 44.3 s · 184 ms/F | 32.7 s · 136 ms/F | **1.4×** |
| Text | 10 Labels mit Updatern | 6.9 s · 29 ms/F | 5.6 s · 23 ms/F | **1.2×** |
| Statischer Hintergrund | 1.200 Quadrate + 8 Labels, ein Dreher | 4.8 s · 20 ms/F | 3.4 s · 14 ms/F | **1.4×** |
| Bild | 1600×900 starr, langsames Wachstum | 44.9 s · 187 ms/F | 3.3 s · 14 ms/F | **14×** |
| Bild + Maske | Bild + 480×270-Alpha-Maske | 83.4 s · 347 ms/F | 2.6 s · 11 ms/F | **32×** |
| Dichte Oberfläche — Painter | 9.800 Flächen, 60 Frames | 4.5 s/Frame | 3.2 s/Frame | **1.4×** |
| Dichte Oberfläche — Mesh | dieselben Flächen als `MeshBatch` | 4.5 s/Frame | 2.5 ms/Frame | **~1.800×** |

Die ersten sechs Zeilen sind komplette 240-Frame-Aufnahmen (Median aus 3 Läufen). Die letzten beiden sind Einzel-Frame-Renderkosten über einen 60-Frame-Clip: CE bei 1080p60, RTM über `FrameServer`.

## Die Tabelle lesen

- **Bei 2D-Workloads sind Bilder der größte Gewinner.** Eine Textur lädt einmal, die GPU skaliert; CEs Cairo-Pfad malt und skaliert ein wachsendes Bild jeden Frame auf der CPU neu. Die Alpha-Maske ist nach dem ersten Upload praktisch umsonst, eine zweite Vollbildschicht kostet fast nichts.
- **Dichtes 3D hängt am Pfad, nicht am Motor.** Bei 9.800 Flächen ist RTMs Painter-Pfad nur ~1,4× schneller als CE, weil beide Polygone auf der CPU füllen. Der Stufensprung kommt von `MeshBatch` / `MeshMobject`, dieselbe Geometrie landet im GPU-Tiefenbuffer — das ist die ~1.800×-Zeile. Für tausende Flächen den Mesh-Pfad nehmen.
- **Vektor-, Standbild- und Textszenen sind beidseits CPU-limitiert**, deshalb klafft der Abstand nur auf 1.2–1.5×. Die statische Ebene macht RTMs eigenes Neuzeichnen fast umsonst, aber cairo ist, wenn nichts wackelt, ohnehin schnell; Textframes werden auf beiden Motoren von der Rasterung dominiert, und der Text-Cache hilft der Konstruktion, nicht der Rasterung pro Frame.
- **Eine einzige Zahl für "RTM ist schneller" irreführt.** Die 1.9–2.8× im README sind eine Spanne für gemischte 15-Sekunden-Szenen; die Workloads hier sind einförmig, darum landen die schlichten 2D-Zeilen bei 1.2–1.5×, Bild- und Mesh-Zeilen weit darüber.

## Vorher / nachher

Das sind die internen Gewinne hinter den Zahlen oben (aus den Optimierungsprotokollen; nicht alle heute nachgemessen):

| Optimierung | Workload | Vorher | Nachher |
| --- | --- | ---: | ---: |
| Statische-Ebenen-Backen | 1.200 statische Formen + ein Dreher | 160 ms/Frame Neuzeichnen | ein Quad pro Frame |
| Bildtextur-Cache | 8 unsichtbare 1600×900-Bilder | 82 ms/Frame (67 ms Bildarbeit) | Basis ~15 ms/Frame |
| wiederholter `Text`-Aufbau | 50-Zeichen-Label, zweiter Aufbau | 36 ms | 18 ms |
| indexierter Batch-Aufbau | 18.432 Quads, View unverändert | 13.4 ms | 0.04 ms (Cache) |
| belichtetes `MeshMobject` | 9.800-Flächen-Drehteil, Orbit | 3.4–4.2 s/Frame | 38–41 ms/Frame |
| Mesh-Backen | 9.800 Flächen | 0.50 s | 0.137 s |

Die ersten zwei Zeilen sind Einzel-Frame-Kosten und skalieren mit der Cliplänge. `Text` und der indexierte Aufbau sind einmalige Konstruktionskosten; die Zeile des belichteten `MeshMobject` ist pro Frame; das Mesh-Backen passiert einmal.

## Methode

- **Maschine**: Intel Core Ultra 7 356H (16C), Intel Arc iGPU, 31.4 GB RAM, Windows 11 26200, Python 3.12.4.
- **Versionen**: `real-time-manim` 2.0.12, ManimCE 0.21.0 (Cairo), derselbe Quellbaum.
- **Workloads**: 1920×1080 @ 60 fps, 240 Frames (4.0 s), ein Prozess; ManimCE-Cache abgeschaltet (`disable_caching`), RTM mit den normalen prozessinternen Caches. Beide Seiten verwenden dieselben Formen, Fonts, Farben und Updater; nur der Renderer unterscheidet sich.
- **Aufnahme**: RTM mit `fast_record_scene` (verstecktes Fenster, Frame-Rücklesen → ffmpeg); ManimCE mit `Scene.render` (Cairo → PyAV). Beide kodieren H.264 mit gleicher Auflösung und Rate.
- **Läufe**: drei Pässe pro Workload; die Tabelle zeigt das Median. Auf diesem Laptop können leichte Szenen, wenn andere Arbeit läuft, 2–3× streuen; eine Zeile ist ein Anhalt, kein exakter Wert.
- **Oberflächen**: RTMs Painter- und `MeshBatch`-Zeiten stammen aus `FrameServer.render_frame` (ohne Enkodierung, Median aus 3); CEs 4.5 s/Frame sind ein einziger 60-Frame-Vollrender. Das benachteiligt RTM leicht (seine Zahl enthält keine Enkodierung) und ist die konservative Wahl.

## Caveats

- Ergebnisse sind workloadabhängig. Andere Geometriedichte, Transparenz oder Textmenge bewegen die Zahlen auf denselben Achsen, aber nicht auf dieselben Werte.
- Beide Renderer liefern nicht byteidentische Bilder (Antialiasing, MSAA, Text-Rasterung unterscheiden sich), verglichen wird hier Durchsatz, nicht Pixel.
- Laptop-Takte und iGPU-Speicherbandbreite schwanken mit der Thermik; vor dem Zitieren einer Zahl auf der Zielmaschine nachmessen.
- `jobs=N` steht nicht in dieser Tabelle: es tauscht Prozessstart- und Enkodierungs-Overhead gegen parallele Frames — hilft langen Szenen, nicht 4-Sekunden-Clips.

> Die Cache-Schichten hinter diesen Zahlen beschreibt [08 Caches, Performance & Grenzen](DE-08-Caching-and-Limits).
