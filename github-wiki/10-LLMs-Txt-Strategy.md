> **English** · [简体中文](ZH-10-LLMs-Txt-Strategy) · [繁體中文](TW-10-LLMs-Txt-Strategy) · [日本語](JA-10-LLMs-Txt-Strategy) · [한국어](KO-10-LLMs-Txt-Strategy) · [हिन्दी](HI-10-LLMs-Txt-Strategy) · [Español](ES-10-LLMs-Txt-Strategy) · [Português](PT-10-LLMs-Txt-Strategy) · [Français](FR-10-LLMs-Txt-Strategy) · [Deutsch](DE-10-LLMs-Txt-Strategy) · [Русский](RU-10-LLMs-Txt-Strategy)

# 10 The llms.txt Strategy

`llms.txt` is 48 lines and 5.3 KB, in two blocks: a summary plus a **Characteristics** section that lists the facts an agent gets wrong, and the index. The test it is written against is simple: **an agent that reads only this file should already write different code than one that read nothing.** This page walks through the file line by line, so you can see exactly what experience it hands over.

## The summary clause by clause

The blockquote is one sentence with six facts in it. Each clause is there because an agent got it wrong without it.

| Clause in `llms.txt` | What the agent now does | What it prevents |
| --- | --- | --- |
| "drives ManimCE's own Mobject/Animation model" | reuses every ManimCE shape, animation and colour instead of looking for RTM-specific equivalents | inventing an API, or assuming RTM is a fork with its own vocabulary |
| "Output defaults to 1920x1080@60 and is configurable (any even 320-7680 px side, ... any integer 1-240 fps)" | asks for the size it needs, in the scene, and knows an absurd request raises a named error | writing `MLWindow(960, 540)` and getting 1080p (the old behaviour), or assuming a wrong size is silently accepted |
| "1.9–2.8x faster MP4 recording" | treats recording as the normal path, and quotes a range rather than a promise | claiming "10× faster", or avoiding the recorder because it sounds expensive |
| "O(1) frame seeking" | reaches for `FrameServer` when it needs one frame, instead of rendering the film | rendering 300 frames to look at frame 240 |
| "MathTex via an in-process Typst backend" | writes `MathTex` without a LaTeX install, and knows `Tex` is the one that still needs it | refusing to write formulas on a machine without TeX Live |
| "A Python library (no manim CLI); import `real_time_manim`, never `import manim` first" | calls `fast_record_scene(...)` from a script; imports RTM before anything else | shelling out to `manim`, or splitting class identity by importing `manim` first |

The two sentences after it are routing, not facts: which of the three documents to open next, the precedence rule (**source tree > `RTM-Wiki/zh_CN/` > translations**), and where a bug report belongs (an issue with a minimal runnable `Scene`; a wiki error is a PR, not an issue).

## The ten behaviours

After reading the file once, these are the behaviours it has — before opening a single manual page:

1. **Import order** — `import real_time_manim` first; `import manim` silently replaces the bundled copy.
2. **No CLI** — the entry points are functions: `fast_record_scene`, `record_scene`, `FrameServer`, `FramePreview`, `MLWindow`, `Timeline`.
3. **The scene shape** — `MLWindow(...)` → `win.scene = self` → `win.play(...)` → `win.close()`; the last two are mandatory, `atexit` is only a fallback.
4. **Output defaults to 1920×1080 @ 60 fps** and is configurable: pass `w`, `h` and `fps=` (or set `RTM_RESOLUTION`/`RTM_FPS`); an absurd value raises `OutputFormatError` naming the rule, and a non-16:9 aspect moves `config.frame_width` to `8 * w / h`.
5. **The scene owns the format** — a recorder only overrides it when the caller names `width=`/`height=`/`fps=`; a visible window is sized by the window manager and the recorder scales the real drawable back, so sizes the screen cannot hold need `hidden=True`.
6. **Two recorders with two contracts** — `fast_record_scene` is hidden and frame-exact; `record_scene` shows a window and samples wall-clock frames.
7. **Stills are cheap** — `FrameServer.save_frame(t, path)` renders one instant in ~10 ms; `FramePreview` is for scrubbing, not exporting.
8. **Math without LaTeX** — `MathTex` works through the bundled Typst path; `Tex` still needs a TeX install.
9. **ffmpeg is required** for video, and is not bundled.
10. **One window per process** — parallelism is `jobs=N` (processes), not threads.
11. **Where to look next** — `RTM-Wiki/agent/README.md` for constraints and the file map, then one domain file, then the code.

Items 1–10 are the "gotchas" an agent otherwise learns by reading a 200-line error; item 10 is why the file is an index rather than a manual.

## The twenty lines

Each line is `- [Title](path): noun phrase`. The noun phrase is a **menu of what is inside**, not a sentence — enough to decide whether to spend a fetch on it.

| # | Section | Entry | Destination | What the agent gets |
| ---: | --- | --- | --- | --- |
| 1 | Documentation | Agent wiki (start here) | `RTM-Wiki/agent/README.md` | facts, hard constraints, entry points, file map, read order |
| 2 | Documentation | Runtime | `RTM-Wiki/agent/runtime.md` | install, `MLWindow`, the recorders, `Timeline` |
| 3 | Documentation | Scenes & cameras | `RTM-Wiki/agent/scene-camera.md` | scene lifecycle, `play`/`wait`, cameras, config |
| 4 | Documentation | Recipes & patterns | `RTM-Wiki/agent/patterns.md` | runnable `construct()` skeletons |
| 5 | Documentation | Style spec | `RTM-Wiki/agent/style.md` | measured 3b1b values and the editable table behind them |
| 6 | Documentation | Gotchas & error catalogue | `RTM-Wiki/agent/gotchas.md` | error → cause → fix |
| 7 | Documentation | Human manual (zh_CN) | `RTM-Wiki/zh_CN/README.md` | 144 pages; the source of truth |
| 8 | Documentation | Human manual (en_US) | `RTM-Wiki/en_US/README.md` | the same manual in English |
| 9 | Documentation | Source-level walkthrough | this GitHub wiki | the 10-chapter internals tour |
| 10 | Getting Started | Installation | `RTM-Wiki/en_US/00-Getting-Started/01-Installation.md` | pip, MoltenVK, ffmpeg, the Typst extra |
| 11 | Getting Started | Quickstart | `…/02-Quickstart.md` | first scene, live window, first MP4 |
| 12 | Getting Started | Recording methods | `…/03-Recording-Methods.md` | fast vs live, `FrameServer`, `FramePreview` |
| 13 | Getting Started | ManimCE users' guide | `…/04-ManimCE-Users-Guide.md` | porting existing manim code |
| 14 | Getting Started | ManimGL users' guide | `…/05-ManimGL-Users-Guide.md` | porting from ManimGL |
| 15 | Building Videos | Quickstart | `…/02-Quickstart.md` | the canonical shape, again |
| 16 | Building Videos | Recipes & patterns | `RTM-Wiki/agent/patterns.md` | the skeletons, again |
| 17 | Building Videos | Scenes & cameras | `RTM-Wiki/agent/scene-camera.md` | play grammar, sections, subcaptions |
| 18 | Building Videos | Record to MP4 | `RTM-Wiki/agent/runtime.md` | execution modes and recorder APIs |
| 19 | Reporting Issues | Issue templates | `.github/ISSUE_TEMPLATE/` | five templates; pick the right one |
| 20 | Reporting Issues | Agent guidance for issues | `AGENTS.md` | minimal reproduction, environment, `gh` command |

Two deliberate repetitions: `Quickstart`, `patterns` and `scene-camera` appear under both "Getting Started"/"Documentation" and "Building Videos". The file is read by matching a task, not by reading top to bottom, so the same destination is allowed to appear under the task it answers.

## Style rules

- **Trap first, feature second.** The only clause written as a prohibition is the one that silently corrupts behaviour: *"never `import manim` first"*.
- **Numbers instead of adjectives.** `1.9–2.8x`, `1920x1080@60`, `O(1)` — a range, not "blazing fast".
- **Noun phrases after the colon.** `recording methods: fast_record_scene vs record_scene, FrameServer, FramePreview` is a menu; the manual is where sentences live.
- **Imperative for actions.** "Start with the agent-facing condensed reference", "pick the right one and fill it fully".
- **Every line ends in a destination.** No entry describes something the reader cannot open in one fetch.
- **One wording.** Agent-facing text is English only, so there is exactly one sentence to keep true.

## What is not in it

- **API signatures and parameter tables** — they live in `RTM-Wiki/agent/*.md`, and duplicating them here would create a second source of truth that drifts.
- **Per-page summaries of the 144-page manual** — that is the manual's own table of contents.
- **Changelog, benchmarks, marketing** — none of it changes the code an agent writes.
- **Translations** — one wording to maintain.

## Keeping the summary in sync

There is no generator and no CI check. Every path in the file resolves (a dead link is worse than no index, because the agent falls back to guessing), but a *sentence* can go stale: when the Linux backend landed, the summary still said "Windows 10+/macOS" until it was read and corrected. That is the one maintenance rule that matters — **when the platform matrix, the entry points or the hard constraints change, the summary changes in the same commit.**

Adding a page is one line; renaming a page is editing that one line in the same commit. Nothing else in the file needs to move.

## Limits

- It is an index, not a specification: if `llms.txt` and `real_time_manim/` disagree, the code is right.
- It assumes the model can follow links; a model that cannot fetch gets only the summary — which is why the summary carries the six facts that break first.
- The section names fit this repository (one package, one manual, one condensed reference); another project should copy the idea, not the headings.

> The condensed reference it routes to is described in [02 Runtime Model](02-Runtime-Model); the recorder contracts it names are in [06 Recording & Parallelism](06-Recording).
