# `tools/` — development tooling

Not part of the wheel and not imported by `real_time_manim`; this directory
exists because the manual (`RTM-Wiki/`), the benchmarks and the RTM-vs-ManimCE
checks are maintained from a working tree. Everything runs from the repo root:

```bash
python tools/wiki/wiki_render.py "RTM-Wiki/zh_CN/.../assets/RTM code/10-Typst.py"
python tools/wiki/wiki_audit.py
python scripts/wiki_parity.py --wiki RTM-Wiki        # the checked-in sweep
```

The one rule that bites: **the ManimCE side is generated, and its output is
gitignored** (`RTM-Wiki/**/assets/ManimCE code|output/`). `make_ce_twin.py`
writes the twin *scripts*, `manimce_shim.py` renders them, and both are
imported by the generated scripts through an absolute `sys.path` entry — so
after moving or renaming either file, re-run
`python tools/wiki/make_ce_twin.py --all --wiki RTM-Wiki/zh_CN --write`.

## `wiki/` — the manual pipeline

Render one page, then the page video; audit the result; compare it with CE.

```bash
python tools/wiki/wiki_render.py "<assets>/RTM code/<page>.py" [fragment]   # render + publish
python tools/wiki/wiki_render_all.py                                        # whole manual
python tools/wiki/wiki_concat.py --check                                    # stale page videos
python tools/wiki/wiki_audit.py --report out/audit.txt                      # spec + links + twins
python tools/wiki/wiki_sweep.py --jobs 6                                    # diff every pair
```

| file | what |
| --- | --- |
| `wiki_render.py` | Re-render a page's fragments and refresh `RTM output/` (uses the page's `SCENES`/`PAIRS`). |
| `wiki_render_all.py` | The same for every page script in a tree. |
| `wiki_concat.py` | Rebuild page-level concat videos from their fragments; `--check` reports stale ones. |
| `wiki_audit.py` | Whole-wiki spec audit: sources present, links resolve, every clip referenced and twinned. |
| `wiki_sweep.py` | Older whole-wiki diff (pairs one naming convention); prefer `scripts/wiki_parity.py`. |
| `wiki_diff.py` | One pair, frame by frame, with worst frames and optional PNG dumps. |
| `wiki_fence_check.py` | Markdown fence/format audit. |
| `wiki_spec_check.py` | Spec check against `99-写作规范.md` plus the clarified rules. |
| `wiki_repair_structure.py` | Fix the mechanical spec gaps (no editorial judgement). |
| `wiki_sync_codeblocks.py` | Make a page's `python` blocks byte-identical to its demo file. |
| `wiki_readme_section.py` | Refresh a chapter README's per-page comparison section. |
| `wiki_move_status.py` | Move a page's `> 状态：` block into `assets/README.md`. |
| `wiki_check_videos.py` | `<video src>` existence check for one page (superseded by `wiki_audit.py`). |
| `make_ce_twin.py` | Generate the CE twin script for a page (`--all` for a tree). |
| `manimce_shim.py` | The CE runtime the twins import: `MLWindow`, `render`, `concat`. |

## `probes/` — one-off diagnostics

Each file answers one question that a bug report needed ("where exactly do RTM
and CE disagree?", "does the homotopy deform every point?"). They are text-only
by design — no images, no GUI — so the numbers can be pasted into an issue.
Kept because the next regression on the same page starts from the same probe.

| file | what |
| --- | --- |
| `issues_baseline.py` | Numeric baseline for every entry of the old `issues.txt` list. |
| `issues_where.py` | Per-issue ASCII diagnosis of where the two engines differ. |
| `brightness_curve.py` | Mean frame brightness over time for a clip pair. |
| `paint_order_probe.py` | RTM's paint order vs the order ManimCE paints in. |
| `updater_trace.py` | Frame-by-frame trace of what a sample actually displays. |
| `_measure_folder.py` | Measure every fragment of one chapter against its twin. |
| `_sweep_utf8.py` | Windows-only wrapper: run the sweep and write UTF-8 to a file. |
| `_repro_07_surface.py` | Reconstruction of the archived `07 plot_surface` sample. |
| `_probe_*.py` | Per-question probes (frames, columns, rows, scanlines, diff maps, homotopy, surfaces, play02 layout...). |

## `bench/` — benchmark extras

| file | what |
| --- | --- |
| `bench_dense_cases.py` | Several dense-geometry cases, one engine per run. |
| `bench_dense_dynamic.py` | Dense scenes whose geometry changes every frame. |
| `bench_dense_path.py` | One dense VMobject path, RTM or CE. |
| `render_demo_videos.py` | Demo clips for each newly-verified feature domain. |

The measured table lives in `scripts/bench/` (that is the one the wiki quotes).

## `verify/` — bindings and feature checks

| file | what |
| --- | --- |
| `check_bindings.py` | Static checker for the native DLL parameter bindings (the pytest version is `tests/test_check_bindings.py`). |
| `rtm_verify.py` | Render a scene to BMPs and report frame count / non-blank / motion. |

## Conventions

* **Run from the repo root.** Tools derive the repo root from their own
  `__file__`; a tool invoked through a symlink will look in the wrong tree.
* **ffmpeg 9**: `-vsync` is gone, use `-fps_mode passthrough`. `wiki_diff.py`
  and `scripts/wiki_parity.py` already do.
* **The CE side is generated.** `ManimCE code/`, `ManimCE output/` and
  `RTM code/final/` are gitignored; a fresh clone has the RTM clips only, so
  `wiki_sweep.py` / `scripts/wiki_parity.py` report every clip as unpaired until
  the twins are rendered (`make_ce_twin.py` + the twin scripts).
* **Don't commit generated media here.** `tools/media/` is scratch space.
