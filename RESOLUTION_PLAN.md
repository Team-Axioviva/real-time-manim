# Plan: more output sizes and frame rates

Status: **decided** (policy finalized; nothing implemented). Written 2026-12-12
after auditing where the 1920x1080@60 assumption actually lives. Covers **two
axes**: output resolution and frame rate.

## 1. Where the assumption lives today

### Resolution

| layer | what pins 1080p | file |
| --- | --- | --- |
| API | `CoreMixin.SUPPORTED_WIDTH/HEIGHT` + the branch that silently rewrites `MLWindow(w, h)` | `window/core.py:135-161` |
| offline capture | `FrameServer(scene_cls, width=1920, height=1080)` | `frames.py:52` |
| live capture | hardcoded `-vf scale=1920:1080` in the pipe | `window/recording.py:352` |
| viewport | `_screen_scale` prefers `w / config.frame_width`; at 16:9 that equals `h / 8` (135 px/unit), so the two never disagreed | `camera_state.py:74-78` |
| native | **no literal 1920/1080 in the renderer** -- it reads `g_swapchain_ext` | `native/*.c` |
| budgets | `MAX_VERTICES = 4 194 304` (the 1080p fill budget), strip pool, bezier segment pool | `native/draw_common.h:24` |
| style | px values in `rtm-style-spec.md` (title 72, caption 36-48, min 24, stroke 2) are at 1080p | `rtm-style-spec.md` |
| tests | every visual baseline is an md5 of a 1920x1080 frame | `tests/`, `scripts/bench/` |

### Frame rate

| layer | what pins 60 | file |
| --- | --- | --- |
| API | `CoreMixin.SUPPORTED_FPS = 60` + "forcing 60 fps" | `window/core.py:142`, `window/recording.py:462-465` |
| constant | `TARGET_FPS = 60`, `FRAME_DURATION = 1/60` -- imported by 6 modules | `state.py:29` |
| timeline | `_frame_duration()` falls back to `TARGET_FPS` | `timeline.py:690` |
| play loop | live pacing and frame counting use `TARGET_FPS` | `window/play.py:931, 1375` |
| frame grid | `ce_frame_count(anims, duration, fps)` -- per-play frame counts; frozen waits use `int(duration * fps)` | `window/play.py` |
| encoder | `-framerate {fps}` is parameterised, but the live path also passes a literal `-r 60` | `recording.py:1391-1393` |
| macOS VT | the VideoToolbox path builds its own timebase | `recording.py`, `vt_record.m` |
| preview / wait popup | scrub step and popup timing assume 60 | `preview.py`, `render_wait.py` |

## 2. Policy (decided, per your "a few values, error only on absurd")

Both axes accept a **range** and warn (never silently rewrite) outside the
**tested** set:

### A -- guaranteed (in the baseline matrix)

| spec | use |
| --- | --- |
| 1920x1080 @ 60 | the only one supported today; must stay byte-identical |
| 1280x720 @ 60 | draft / preview |
| 2560x1440 @ 60 | 2K |
| 3840x2160 @ 30 | 4K (@60 exceeds a laptop iGPU's readback + x264) |
| 1280x960 @ 60 | 4:3 |
| 1080x1080 @ 60 | 1:1 |
| 1080x1920 @ 60 | portrait |
| 1920x1080 @ 24/25/30/50/120 | frame-rate axis |

### B -- accepted with a warning

Any even `W, H` such that `320 <= W,H <= 7680` and area `<= 33.2 M`; any integer
`1 <= fps <= 240`.

### C -- error

Odd side (yuv420p needs even dimensions), any side < 320, > 7680, area > 8K,
non-integer fps / < 1 / > 240.

Overrides: `MLWindow(w, h, fps=...)`, `frame_server(fps=...)`,
`fast_record_scene(fps=...)`, and the env defaults `RTM_RESOLUTION=WxH` /
`RTM_FPS=N`.

The error message names the rule ("odd height: yuv420p needs even dimensions"),
because the current "forcing 1920x1080" line hides *why*.

**Aspect ratio rule**: `config.frame_width = config.frame_height * W / H`, i.e.
the pixel aspect decides the framing, exactly as ManimCE does. 16:9 sizes
therefore keep today's 14.22 x 8 frame.

## 3. What actually breaks

### 3.1 Aspect ratio (changes the picture)

At 4:3 / 1:1 / portrait, `frame_width` changes, so every `to_edge`,
`to_corner` and `next_to` lands elsewhere -- correct, but **every existing
baseline is invalid for those sizes**. `_screen_scale` must be
`w / frame_width`; using `h / 8` stretches the picture by the aspect error (the
854x480 comment in `camera_state.py` documents this exact failure: 0.076 % at
the edges, 3641 extra px on grid rules).

### 3.2 Timebase (changes frame counts, not just timing)

* `ce_frame_count` builds a **per-play** frame grid; at 30 fps a 0.8 s play is
  24 frames, at 60 it is 48 -- so the *schedule* changes, not only the
  timestamps;
* frozen waits count `int(duration * fps)`;
* the `jobs` split (`frame_times`, `frame_block`) is a function of the grid, so
  its exactness argument must be re-verified per fps;
* `scene.time` advances once per emitted frame (`CairoRenderer.add_frame`
  semantics), so an fps change rescales everything that reads `self.time`;
* subcaptions and sounds are in seconds (fine), but the `.srt` and the audio
  mux must be checked at 24/30 fps.

### 3.3 Sizes quoted in pixels

`_stroke_width = manim_width * 0.01 * (h / unit_frame_height)` already scales
with `h`; text sizes are manim units. **No change needed**, but the style spec
must say the px values are quoted at 1080p, and the 24 px legibility floor
becomes a fraction of the frame height.

### 3.4 Budgets

At 2160p the fill area is 4x and `draw_common.h` says the vertex budget is
reached past ~1.3 M px: a dense Surface that fits at 1080p would silently drop
fills (`PushVertex` returns 0). Same class of cap for the strip pool and the
bezier segment pool. The readback ring is `slots x W x H x 4` (8 MB/slot at
1080p, 33 MB at 2160p).

### 3.5 Encoder / pipe

`-video_size` and `-framerate` must follow the actual frame; the live path's
`scale=1920:1080` and `-r 60` must go; `scale=out_range=pc` must not resize;
NVENC/VAAPI have alignment rules (multiple of 2, some profiles 4). x264's
quality-per-bit changes with both size and fps, so the CRF advice in the wiki
needs a note.

### 3.6 Tests

Every visual baseline is 1080p60. A size/fps change must leave those
byte-identical, and each new pair in the matrix needs its own baseline.

## 4. Phases

Each phase ships on its own and leaves 1920x1080@60 byte-identical.

### S0 -- Harness first (no behaviour change)

* `tests/test_output_format.py` (headless): both axes accept/reject exactly per
  §2; the size and fps are threaded into `MLWindow` / `FrameServer` / the
  encoder argv; `frame_width` derivation; `frame_times` at 24/30/50/60/120.
* `--size WxH --fps N` on `scene_types_rtm.py` and `release_compare.py`.
* Freeze today's four 1080p60 md5s in `tests/` as the regression gate.

**Accept:** suite green; `--size 1920x1080 --fps 60` reproduces them exactly.

### S1 -- Plumbing (identical output at 1080p60)

* `MLWindow(w, h, fps=...)` accepts per §2; the "forcing" branch becomes a
  named error for absurd values and a one-line warning for untested ones.
* Thread `(w, h, fps)` explicitly into `FrameServer`, `record_*`,
  `_record_worker`, the segment encoder and the concat (segments must agree).
* `RTM_RESOLUTION` / `RTM_FPS` as shell defaults.

**Accept:** 1080p60 clips byte-identical; `jobs=4` still concatenates.

### S2 -- Layout at other aspects (resolution only)

* Derive and restore `config.frame_width` per window.
* `_screen_scale` unconditionally `w / frame_width`.
* Compare against ManimCE at 1280x720, 1280x960 (4:3), 1080x1080, 720x1280,
  2560x1440 with the `parity` buckets.

**Accept:** `missing <= 2 %`, `psnr >= 22` per size; 16:9 sizes byte-identical.

### S3 -- Timebase (frame rate only)

* Replace the `TARGET_FPS` reads with the window's rate (keep the constant as
  the default), including the live pacing, `_frame_duration`, the preview step
  and the wait popup.
* Re-verify `ce_frame_count` and frozen waits at 24/30/50/120.
* Re-verify `jobs` exactness (`tests/README.md`'s lossless comparison) at 30
  and 120 fps.
* macOS VT: check the timebase it builds.

**Accept:** at 24/30/50/120 the clip has the expected frame count, `scene.time`
tracks wall time, and `jobs=4` is frame-identical to one pass.

### S4 -- Native budgets

* Derive `MAX_VERTICES`, the strip pool and the segment pool from the surface
  size at init; document the worst case.
* Readback ring: slot count from a memory budget.

**Accept:** the `stress` profiles at 2160p keep every fill (per-face count or
ink comparison).

### S5 -- Encoder

* Real size/rate everywhere (kill `scale=1920:1080` and `-r 60`).
* Even-dimension and fps guards with named errors; NVENC/VAAPI alignment notes.
* `jobs=N` segments concat at 1440p and at 30 fps.

### S6 -- Baselines, style spec, wiki

* Baseline matrix in §5 for the four bench scenes; 1080p60 in CI, the rest
  documented as a manual run.
* `rtm-style-spec.md`: px values are at 1080p and scale with `h`.
* Wiki: the "1080p only" claim, `RTM_RESOLUTION`, `RTM_FPS`, and the CRF note.

## 5. Verification matrix

| size | aspect | fps | proves |
| --- | --- | --- | --- |
| 1920x1080 | 16:9 | 60 | nothing regressed (byte-identical) |
| 1280x720 | 16:9 | 60 | pure scale |
| 2560x1440 | 16:9 | 60 | budgets/memory at 1.8x px |
| 3840x2160 | 16:9 | 60 | budgets at 4x, readback, encoder |
| 1280x960 | 4:3 | 60 | `frame_width` derivation |
| 1080x1080 | 1:1 | 60 | `frame_width`, text wrapping |
| 720x1280 | portrait | 60 | `frame_width`, camera |
| 1920x1080 | 16:9 | 24 / 30 / 50 / 120 | frame grid, `scene.time`, jobs exactness, srt/audio |

Scenes: the four bench rows, plus `parity` against CE at each size, plus
`surface_rtm.py` at 1440p (the budget case) and at 30 fps (the grid case).

## 6. Non-goals

* Resolution or fps changes *while* a scene runs.
* Per-window format (the native context is process-global; one window).
* Offscreen supersampling / render-at-2x-downscale.
* Variable frame rate, non-integer fps.

## 7. Decided

1. **Wide range + warning, not a hard whitelist**: §2 accepts a wide range and
   warns outside the guaranteed matrix. A hard whitelist
   (`{720p, 1080p, 1440p, 2160p} x {24, 25, 30, 50, 60, 120}`) would be cheaper
   to guarantee but refuses legitimate asks like 1080x1080.
2. **The visible window matches the output**: yes (as today). Decoupling needs
   an offscreen target and is a separate plan.
3. **Style spec**: the px values are "at 1080p, scale with `h`".

## 8. Status after the first landing (2026-12-12)

Landed: S0 (validator + argv tests + the four 1080p60 md5s frozen in
`tests/output_baselines.py`), S1 (plumbing: `MLWindow(w, h, fps=)`,
`FrameServer(..., width=, height=, fps=)`, the recorders, the worker/segment
format sidecar, `RTM_RESOLUTION` / `RTM_FPS`), S2 (`config.frame_width =
frame_height * w / h`, restored on close), S3 for the render path (live pacing
and the frame grid use the window's rate; before that a 2 s scene recorded at
30 fps came out as a 4 s mp4), S4 (`native/rtm_budget.h`), S5 for the pipe
(the live `scale=1920:1080` and `-r 60` literals are gone; the concat refuses
mismatched segments).

Measured on the Linux reference machine after merging the series:

| size | layout: ink bbox of a square at `to_corner(UL)` | verdict |
| --- | --- | --- |
| 1920x1080 | 67..202 px, predicted 67.5..202.5 | ok |
| 1280x720 | 45..134, predicted 45..135 | ok |
| 2560x1440 | 90..269, predicted 90..270 | ok |
| 1280x960 (4:3) | 60..179, predicted 60..180 | ok |
| 1080x1080 (1:1) | 67..202, predicted 67.5..202.5 | ok |
| 1080x1920 (portrait) | 120..359, predicted 120..360 | ok |
| 3840x2160 (4K) | 135..404, predicted 135..405 | ok |

A 2.000 s scene fast-recorded at 24 / 25 / 30 / 50 / 60 / 120 fps decodes to
48 / 50 / 60 / 100 / 120 / 240 frames, duration 2.000 s each.  `jobs=4` is
decoded-frame identical to one pass at 1280x720@30 and 1080x1920@60 (compare
with `crf=0`; the mp4 bytes differ because the segments are encoded and
joined separately).  The four 1080p60 bench clips stay byte-identical to the
frozen md5s.

Still open: the preview scrub step and the wait popup still hardcode 60 (S3
tail); NVENC/VAAPI alignment notes (S5 tail); a checked-in baseline per matrix
row rather than the ad-hoc run above, and the `RTM-Wiki/zh_CN/` pages that say
"1080p only" (S6).

Cross-engine check (RTM vs ManimCE, same pixel size and the same
`frame_width = 8 * w / h`, geometry only -- squares/circle/line, no text,
since the two engines rasterise text differently): every aspect passes the
repository's parity buckets.

| size | psnr | missing | extra | ink |
| --- | --- | --- | --- | --- |
| 1920x1080 | 43.9 dB | 0.83 % | 1.36 % | x1.005 |
| 1280x960 (4:3) | 44.0 dB | 0.90 % | 0.45 % | x0.995 |
| 1080x1080 (1:1) | 41.3 dB | 0.78 % | 1.39 % | x1.006 |
| 1080x1920 (portrait) | 41.3 dB | 0.34 % | 1.68 % | x1.013 |

The 9 800-face Surface at 2160p keeps the 1080p render's ink (0.11 % of it
absent after downscaling, ink x1.08 -- the extra is the 2x-thicker face
borders at 4K, not a lost fill), and the S4 unit test pins the direct
evidence: 1080p still clips at exactly 4 194 304 vertices while 2160p writes
20 736 000 and reaches the bottom row.
