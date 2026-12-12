> [English](10-LLMs-Txt-Strategy) · [简体中文](ZH-10-LLMs-Txt-Strategy) · [繁體中文](TW-10-LLMs-Txt-Strategy) · [日本語](JA-10-LLMs-Txt-Strategy) · [한국어](KO-10-LLMs-Txt-Strategy) · [हिन्दी](HI-10-LLMs-Txt-Strategy) · [Español](ES-10-LLMs-Txt-Strategy) · [Português](PT-10-LLMs-Txt-Strategy) · [Français](FR-10-LLMs-Txt-Strategy) · **Deutsch** · [Русский](RU-10-LLMs-Txt-Strategy)

> Diese Seite beschreibt eine ältere Fassung von `llms.txt` (37–48 Zeilen). Inzwischen sind es 66 Zeilen, dazu `llms-full.txt` und `python -m real_time_manim`; maßgeblich sind die englische Fassung [English](10-LLMs-Txt-Strategy) und der Quellbaum.

# 10 Die llms.txt-Strategie

`llms.txt` sind 37 Zeilen und 3 KB. Der Test, an dem es geschrieben wird, ist schlicht: **ein Agent, der nur diese Datei liest, soll bereits anderen Code schreiben als einer, der nichts gelesen hat.** Diese Seite nimmt die Datei Zeile für Zeile auseinander, damit sichtbar wird, welchen Erfahrungsschatz sie übergibt.

## Das Summary Klausel für Klausel

Das Blockquote ist ein Satz mit sechs Fakten. Jede Klausel ist drin, weil ohne sie ein Agent falsch lag.

| Klausel in `llms.txt` | Was der Agent danach tut | Was sie verhindert |
| --- | --- | --- |
| "drives ManimCE's own Mobject/Animation model" | wiederverwendet ManimCEs Formen, Animationen und Farben, statt nach RTM-eigenen Äquivalenten zu suchen | eine API erfinden, oder RTM für einen Fork mit eigenem Vokabular halten |
| "live 1920x1080@60 window" | hört auf, Auflösung oder Frame-Rate anzugeben | `MLWindow(960, 540)` schreiben und sich über `[rtm] forcing 1920x1080` wundern |
| "1.9–2.8x faster MP4 recording" | behandelt Aufnahme als normalen Weg und zitiert eine Spanne statt eines Versprechens | "10× schneller" behaupten, oder den Recorder meiden, weil er teuer klingt |
| "O(1) frame seeking" | greift zu `FrameServer`, wenn er einen Frame braucht, statt den Film zu rendern | 300 Frames rendern, um Frame 240 zu sehen |
| "MathTex via an in-process Typst backend" | schreibt `MathTex` ohne LaTeX-Installation und weiß, dass `Tex` sie noch braucht | auf einer Maschine ohne TeX Live gar keine Formeln schreiben |
| "A Python library (no manim CLI); import `real_time_manim`, never `import manim` first" | ruft `fast_record_scene(...)` aus einem Skript; importiert RTM zuerst | `manim` in die Shell schreiben, oder durch einen vorangestellten `manim`-Import die Klassidentität spalten |

Die beiden Sätze danach sind Routing, keine Fakten: welches der drei Dokumente als nächstes zu öffnen ist, die Vorrangregel (**Quellbaum > `RTM-Wiki/zh_CN/` > Übersetzungen**), und wohin ein Bugreport gehört (ein Issue mit minimaler lauffähiger `Scene`; Wiki-Fehler werden per PR repariert, nicht per Issue).

## Was der Agent mitnimmt

Nach einem Lesedurchgang — noch bevor eine einzige Handbuchseite offen ist — hat er dieses Verhalten:

1. **Import-Reihenfolge** — erst `import real_time_manim`; ein vorausgehendes `import manim` ersetzt still die gebündelte Kopie.
2. **Kein CLI** — die Einstiegspunkte sind Funktionen: `fast_record_scene`, `record_scene`, `FrameServer`, `FramePreview`, `MLWindow`, `Timeline`.
3. **Die Scene-Form** — `MLWindow(...)` → `win.scene = self` → `win.play(...)` → `win.close()`; die letzten zwei sind Pflicht, `atexit` nur ein Auffangnetz.
4. **Feste Ausgabe** bei 1920×1080 @ 60 fps; alles andere wird mit ausgedrucktem Hinweis korrigiert.
5. **Zwei Recorder, zwei Verträge** — `fast_record_scene` ist versteckt und frame-exakt; `record_scene` zeigt ein Fenster und sampelt Wanduhr-Frames.
6. **Standbilder sind billig** — `FrameServer.save_frame(t, path)` rendert einen Moment in ~10 ms; `FramePreview` ist zum Scrubben, nicht zum Exportieren.
7. **Mathematik ohne LaTeX** — `MathTex` läuft über den gebündelten Typst-Pfad; für `Tex` braucht es weiterhin eine TeX-Installation.
8. **ffmpeg ist Pflicht** für Video und wird nicht mitgeliefert.
9. **Ein Fenster pro Prozess** — Parallelität ist `jobs=N` (Prozesse), keine Threads.
10. **Wohin als nächstes** — `RTM-Wiki/agent/README.md` für Constraints und Dateikarte, dann eine Domain-Datei, dann der Code.

Punkt 1–9 sind die "Fallen", die man sonst aus einer 200-Zeilen-Fehlermeldung lernt; Punkt 10 ist, warum die Datei ein Index ist und kein Handbuch.

## Die zwanzig Zeilen

Jede Zeile ist `- [Titel](pfad): Nomengruppe`. Die Nomengruppe ist ein **Menü dessen, was innen liegt**, kein Satz — genug, um zu entscheiden, ob sich ein Fetch lohnt.

| # | Sektion | Eintrag | Ziel | Was der Agent bekommt |
| ---: | --- | --- | --- | --- |
| 1 | Documentation | Agent-Wiki (hier anfangen) | `RTM-Wiki/agent/README.md` | Fakten, harte Constraints, Einstiegspunkte, Dateikarte, Lesereihenfolge |
| 2 | Documentation | Runtime | `RTM-Wiki/agent/runtime.md` | Installation, `MLWindow`, Recorder, `Timeline` |
| 3 | Documentation | Szenen & Kameras | `RTM-Wiki/agent/scene-camera.md` | Scene-Lebenszyklus, `play`/`wait`, Kameras, config |
| 4 | Documentation | Rezepte & Patterns | `RTM-Wiki/agent/patterns.md` | lauffähige `construct()`-Gerüste |
| 5 | Documentation | Stil-Spezifikation | `RTM-Wiki/agent/style.md` | gemessene 3b1b-Werte und die editiertbare Tabelle dahinter |
| 6 | Documentation | Fallen & Fehlerkatalog | `RTM-Wiki/agent/gotchas.md` | Fehler → Ursache → Fix |
| 7 | Documentation | Menschliches Handbuch (zh_CN) | `RTM-Wiki/zh_CN/README.md` | 144 Seiten; die Wahrheit |
| 8 | Documentation | Menschliches Handbuch (en_US) | `RTM-Wiki/en_US/README.md` | dasselbe Handbuch auf Englisch |
| 9 | Documentation | quellcodenaher Rundgang | dieses GitHub-Wiki | die 10-Kapitel-Interna-Tour |
| 10 | Getting Started | Installation | `RTM-Wiki/en_US/00-Getting-Started/01-Installation.md` | pip, MoltenVK, ffmpeg, Typst-Extra |
| 11 | Getting Started | Schnellstart | `…/02-Quickstart.md` | erste Szene, Live-Fenster, erste MP4 |
| 12 | Getting Started | Aufnahme-Methoden | `…/03-Recording-Methods.md` | fast vs live, `FrameServer`, `FramePreview` |
| 13 | Getting Started | ManimCE-Nutzerleitfaden | `…/04-ManimCE-Users-Guide.md` | bestehendes manim-Code übersiedeln |
| 14 | Getting Started | ManimGL-Nutzerleitfaden | `…/05-ManimGL-Users-Guide.md` | Migrieren von ManimGL |
| 15 | Building Videos | Schnellstart | `…/02-Quickstart.md` | die kanonische Form, nochmal |
| 16 | Building Videos | Rezepte & Patterns | `RTM-Wiki/agent/patterns.md` | die Gerüste, nochmal |
| 17 | Building Videos | Szenen & Kameras | `RTM-Wiki/agent/scene-camera.md` | play-Grammatik, sections, Subcaptions |
| 18 | Building Videos | MP4 aufnehmen | `RTM-Wiki/agent/runtime.md` | Ausführungsmodi und Recorder-APIs |
| 19 | Reporting Issues | Issue-Vorlagen | `.github/ISSUE_TEMPLATE/` | fünf Vorlagen; die richtige wählen und vollständig ausfüllen |
| 20 | Reporting Issues | Agent-Anleitung für Issues | `AGENTS.md` | minimale Reproduktion, Umgebung, `gh`-Kommando |

Zwei bewusste Wiederholungen: `Quickstart`, `patterns` und `scene-camera` stehen sowohl unter "Getting Started"/"Documentation" wie unter "Building Videos". Die Datei wird nach Task-Treffer gelesen, nicht von oben nach unten, daher darf dasselbe Ziel mehrfach unter den Tasks erscheinen, die es beantwortet.

## Der Stil, in dem sie geschrieben ist

- **Erst die Falle, dann das Feature.** Die einzige Klausel im Verbotsmodus ist genau die, die Verhalten still korrumpiert: *"never `import manim` first"*.
- **Zahlen statt Adjektive.** `1.9–2.8x`, `1920x1080@60`, `O(1)` — eine Spanne, nicht "rasend schnell".
- **Nach dem Doppelpunkt Nomengruppen.** `recording methods: fast_record_scene vs record_scene, FrameServer, FramePreview` ist ein Menü; Sätze leben im Handbuch.
- **Handlungen im Imperativ.** "Start with the agent-facing condensed reference", "pick the right one and fill it fully".
- **Jede Zeile endet an einem Ziel.** Kein Eintrag beschreibt etwas, das der Leser nicht in einem Fetch öffnen kann.
- **Ein Wortlaut.** Agent-Texte sind ausschließlich englisch, es gibt also genau einen Satz, der wahr gehalten werden muss.

## Was bewusst nicht drinsteht

- **API-Signaturen und Parametertabellen** — die gehören in `RTM-Wiki/agent/*.md`; sie hier zu duplizieren erzeugte eine zweite Quelle, die davonläuft.
- **Seitenweise Zusammenfassungen des 144-Seiten-Handbuchs** — das ist dessen eigenes Inhaltsverzeichnis.
- **Changelog, Benchmarks, Marketing** — nichts davon ändert den Code, den ein Agent schreibt.
- **Übersetzungen** — ein Wortlaut zum Pflegen.

## Das Summary mit dem Code synchron halten

Es gibt keinen Generator und keinen CI-Guard. Jeder Pfad in der Datei muss auflösbar sein (ein toter Link ist schlimmer als gar kein Index, weil der Agent aufs Raten zurückfällt), aber ein **Satz** kann veralten: Als das Linux-Backend landete, sagte das Summary noch "Windows 10+/macOS", bis jemand es las und verbesserte. Die eine Regel, die zählt: **ändert sich die Plattformmatrix, die Einstiegspunkte oder die harten Constraints, ändert sich das Summary im selben Commit.**

Eine Seite dazu: eine Zeile; eine Seite umbenennen: genau diese eine Zeile im selben Commit. Der Rest der Datei bleibt, wo er ist.

## Grenzen

- Sie ist ein Index, keine Spezifikation: widersprechen sich `llms.txt` und `real_time_manim/`, hat der Code recht.
- Sie setzt voraus, dass das Modell Links verfolgt; ein Modell ohne Fetch bekommt nur das Summary — deshalb stehen darin die sechs Fakten, die als erstes brechen.
- Die Sektionsnamen passen zur Form dieses Repos (ein Paket, ein Handbuch, ein verdichteter Referenzteil); andere Projekte sollten die Idee kopieren, nicht die Überschriften.

> Das verdichtete Referenzwerk, das sie ansteuert, beschreibt [02 Laufzeitmodell](DE-02-Runtime-Model); die benannten Recorder-Verträge stehen in [06 Aufnahme & Parallelität](DE-06-Recording).
