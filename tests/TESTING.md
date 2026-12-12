# How RTM is tested

Every kind of test in this repository, how it is built, and how to run it.
Read [`README.md`](README.md) first for the dependencies (TeX, ffmpeg, typst).

**The short version:** three doubles make almost everything testable without a
GPU, and two "real" paths cover what a double cannot.

| double | what it replaces | lets us test |
| --- | --- | --- |
| `_StubWindow` (`sync`/`tick`/`request_readback`) | the Vulkan window | timelines, updaters, animation evaluation, `finish()` hooks, frame grids |
| `_Recorder` (a DLL whose every attribute records its call) | the native library | exactly which primitive was submitted, with which colours |
| pure decision functions | hot-path code | `frame_block`, `_stroke_layers`, `is_animation_stateful`, `manifest.validate`, `metrics.compare`, `_jobs_from_env` |

| real path | what it gives | used by |
| --- | --- | --- |
| `FrameServer` -- construct once, `grab_pixels(t)` in O(1) | frame-exact pixels, no ffmpeg, no clock | visual, parity, stress, perf, smoke |
| `fast_record_scene` -- the real recorder | the whole pipeline: readback, pipe, encoder, segments | end-to-end, `jobs`, encoder |

---

## 1. Unit / regression (`tests/test_*.py`, ~1200 cases, 50 s)

One file per *defect that actually happened*. The docstring states the report,
the root cause and the fix; the assertions pin the numbers after the fix.

```bash
pytest -q tests                        # everything
pytest -q tests/test_paint_order.py    # one file
pytest -q tests -k "gap or timeline"   # by keyword
```

Typical shape:

```python
def test_traced_point_accumulates_rotation():
    pts = _rtm_loop(suspend=False)          # _StubWindow, no GPU
    assert float(pts[:, 1].max() - pts[:, 1].min()) > 0.5
```

**`tests/test_gap_*.py`** (7 files) are a sub-genre: each one compares RTM
against ManimCE's *documented* behaviour for one area (window/play,
transform/motion, composition, interop, wait/timeline, indication/fade, camera
frame). The docstring names the wiki page and the gap id (`A6`, `A31`, ...).

## 2. Integration

Two or three real components wired together, still no GPU. The `jobs` decision
chain is the canonical example -- `_parallel_plan` → `_planned_jobs` →
`frame_block` → `_concat_segments` -- with the probe replaced by a fake server
and each hop's input/output pinned (`test_record_parallel_spec.py`).

## 3. End-to-end / acceptance

Record a real MP4 and judge the *artifact*: it exists, it has the right frame
count, and `ffmpeg -f framemd5` matches a baseline. The studio's case packs are
the user-facing version of this (`tests/studio/`).

## 4. Visual regression and parity

Two kinds, and the difference matters:

* **Exact** -- `md5` of the rendered frame. Only ever true RTM-vs-RTM, and it is
  what every performance PR in this repository is required to preserve.
* **Tolerance** -- `tests/parity/metrics.py` compares two frames bucket by
  bucket, because Cairo and RTM can never be bit-identical:

| bucket | means | default |
| --- | --- | ---: |
| `missing` | share of the reference's lit pixels that are dark here | ≤ 2 % |
| `extra` | lit here but dark in the reference | ≤ 5 % |
| `ink` | total lit-pixel ratio | 1 ± 0.12 |
| `psnr` | whole-frame dB | ≥ 22 |

A pixel is lit above luma 55. `missing` is tighter than `extra` on purpose:
losing ink (a dropped shape, a vanished label) is the failure that matters.

* **Whole-wiki parity** -- `scripts/wiki_parity.py` pairs every clip the manual
  embeds (`RTM-Wiki/<lang>/**/assets/RTM output/*.mp4`) with its ManimCE twin,
  checks the two are *frame-aligned* (size, frame count, rate) and diffs them
  frame by frame at 480x270. The number is the mean absolute RGB difference the
  wiki README quotes, and a frame over **4.0** is counted as bad. The twins
  (`ManimCE output/`) are gitignored, so this runs against a working tree that
  has them (`--wiki DIR`), not in CI; `--fill` renders a missing twin through
  the dev-only `tools/wiki/` checkout (twin scripts + `manimce_shim`).

  ```bash
  python scripts/wiki_parity.py --wiki /path/to/RTM-Wiki --json out/parity.json
  python scripts/wiki_parity.py --tree zh_CN --only 04-图形 --worst-dir out/parity
  ```

  Measured 2026-12-12 on the reference laptop: 407 pairs per tree (431 zh_CN
  clips, 6 legacy `sample.mp4` excluded), **0** frame-count or size mismatches,
  median 0.21, and only two clips with any frame over 4.0. Both are the same
  phenomenon and neither is a rendering defect: a dense `NumberPlane`/`Surface`
  drawn as thousands of 1-px curves, where a sub-pixel rasterisation difference
  lands on almost every line. Checked by hand on the worst one
  (`05-线性变换场景-nonlinear`, mean 4.88): the caption's strong-yellow row
  profile is identical in RTM and CE (79-113 in both), and the per-row diff is
  spread over the plane, not the text. The unpaired clips are reported with a
  reason (`sample.mp4`, stray, no CE twin script, or "twin script produced no
  file"), because a silent 5 % coverage loss is exactly how "the wiki matches
  CE" becomes untrue.
  `tests/test_wiki_parity.py` pins the three twin-naming rules and the metric
  without needing the wiki.

## 5. Performance

* **The table** -- `scripts/bench/compare.py` runs RTM and ManimCE
  **interleaved** (`RTM → CE → RTM → CE`, case by case) and reports medians and
  ratios; back-to-back batches would give each engine a different thermal state.
  `best_of.py` additionally sweeps each side's tunables (`jobs`, CE's
  `max_inflight_encoders`).
* **The guards** -- `tests/test_perf_budget.py`, opt-in with `RTM_PERF=1`: a
  per-scene frame-cost ceiling (~2x the measured cost) that catches a *lost fast
  path*, not a few percent.

Timings come from `RTM_DIAGNOSTICS=1` (`render=` / `write=` per frame), not from
wall clock minus startup.

## 6. Stress (`tests/stress/`)

A profile is a **plan** (a dict) plus a builder; `profiles.py` contains no
window, so the plans are tested headless. The runner renders through
`FrameServer` and judges mean ms/frame, peak RSS and the frame count against the
profile's ceilings.

```bash
python tests/stress/run.py --list
python tests/stress/run.py --profile many_mobjects --count 4000
python tests/stress/run.py --profile deep_nesting --depth 8   # pathological probe
```

| profile | dimension | measured (dev laptop) |
| --- | --- | ---: |
| `many_mobjects` | 4000 flat leaves | 42.5 ms/f, 215 MB |
| `deep_nesting` | 243 leaves under one root | 66.0 ms/f, 295 MB |
| `churn` | add/remove 40 mobjects per frame | 7.9 ms/f, 208 MB |
| `degenerate` | zero radius/stroke, 200 px stroke, empty text | 2.0 ms/f, 194 MB |
| `long_timeline` | 40 plays in one schedule | 2.2 ms/f, 194 MB |

## 7. Robustness / fuzz (`tests/test_robustness.py`)

Malformed input a user can produce by accident -- a NaN from a division, a
negative radius, a colour row with three channels, `jobs=-1` -- must either be
handled or raise a *named* error, never crash inside a frame. Pure Python, so it
runs everywhere.

The first version of this suite found four real defects, all fixed with it:

| input | was | now |
| --- | --- | --- |
| `_stroke_layers(nan, 1.0)` | `ValueError: cannot convert float NaN to integer` | returns `[]` |
| `_stroke_layers(2.5, nan)` | a NaN alpha reached native | alpha sanitised to 0 |
| `alpha_max([[r, g, b]])` | `IndexError` (no fourth channel) | treated as opaque |
| `frame_block(-5, ...)` | returned a backwards range | `n_frames` clamped to ≥ 0 |

## 8. Compatibility

* **Namespace** -- `test_bundled_manim.py` asserts `real_time_manim.X is manim.X`
  (two copies of the bundled ManimCE would split class identity).
* **Bindings** -- `test_check_bindings.py` runs `tools/check_bindings.py`, which
  diffs the C exports, the ctypes `argtypes` and every call site. The checker
  itself has 14 deliberately-broken fixture projects (`--selftest`), so a
  checker that stops detecting cannot pass silently.
* **Platform** -- `pytest.mark.skipif` on `sys.platform` (VideoToolbox is macOS
  only); the macOS workflow builds the dylib on every PR that touches `native/`.

## 9. Input validation

Schema first: `manifest.validate()` returns human sentences, `save()` refuses to
write an invalid pack. `tests/test_studio_manifest.py` covers each rule
(duplicate id, bad scene spec, unknown check, missing budget, invalid frames,
wrong version).

## 10. Smoke

`scripts/linux_smoke.py` -- build a window under Xvfb, run a 3 s scene, assert the
frame has pixels (not the black default). Not part of pytest: it answers "can
this machine run RTM at all" in a minute.

---

## Still missing

| type | how it should work | why not yet |
| --- | --- | --- |
| **Leak** | `construct → close` N times in one process, assert RSS does not climb | needs a long run; `stress` only measures one peak |
| **Concurrency** | two `jobs` workers writing the same media cache / TeX file at once | only the decision layer is tested today |
| **Parity runner** | paired *bench* scenes (one `manim.Scene`, one RTM) + `metrics.compare` in `run.py` | needs a CE environment and the paired scenes written. The wiki samples are already covered by `scripts/wiki_parity.py` |

## Adding a test

1. Put it in the file that owns the area (`test_paint_order.py`, `test_gap_*.py`).
2. If it needs a frame, use `FrameServer`; if it needs the timeline only, use
   `_StubWindow`; if it asserts what was submitted, swap in `_Recorder`.
3. Write the docstring as *report → cause → fix*; future readers debug from it.
4. If it guards a pixel-level property, say which baseline it must preserve.
5. **Never `import` a helper by bare name if the suite has two of them.** Three
   suites carry a `run.py` (studio / stress / leak); `import run` returns
   whichever was imported first, so `test_studio_manifest.py` got the *stress*
   runner and lost `resolve_scene` -- green when run alone, red in the full
   suite. Load it by path under a suite-specific name instead:

   ```python
   spec = importlib.util.spec_from_file_location("studio_run", path)
   module = importlib.util.module_from_spec(spec)
   spec.loader.exec_module(module)
   ```

   The same trap applies to any helper a test puts on `sys.path`
   (`manifest.py`, `metrics.py`, `profiles.py`, `probe.py` are all unique today,
   and must stay that way). When adding a helper, check
   `ls tests/**/*.py | xargs -n1 basename | sort | uniq -d` first.
