# Plan: more output resolutions than 1920x1080

Status: **proposal**, nothing implemented. Written 2026-12-12 after auditing
where the 1080p assumption actually lives.

## 1. Where the assumption is today

| layer | what pins 1080p | file |
| --- | --- | --- |
| API | `CoreMixin.SUPPORTED_WIDTH/HEIGHT` and the "forcing 1920x1080" branch that silently ignores `MLWindow(w, h)` | `window/core.py:135-161` |
| offline capture | `FrameServer(scene_cls, width=1920, height=1080)` default | `frames.py:52` |
| live capture | the pipe's `-vf scale=1920:1080` prefix and the readback size | `window/recording.py:352`, `:481` |
| viewport | `_screen_scale` prefers `w / config.frame_width`; at 16:9 both that and `h / 8` give 135 px/unit, so the two never disagreed | `camera_state.py:74-78` |
| native | **no literal 1920/1080 in the renderer** -- it reads `g_swapchain_ext`. The constants that do depend on size are budgets, not geometry | `native/*.c` |
| budgets | `MAX_VERTICES = 4 194 304` (the 1080p fill budget), plus the strip pool and bezier segment pool | `native/draw_common.h:24`, `shared_types.h` |
| style | every px value in `rtm-style-spec.md` (title 72 px, caption 36-48 px, min 24 px, stroke 2 px) is quoted at 1080p | `rtm-style-spec.md` |
| tests | every visual baseline is an md5 of a 1920x1080 frame | `tests/`, `scripts/bench/` |

The native renderer itself is already resolution-agnostic: the swapchain extent
is queried, the projection is in NDC, and the only absolute numbers are pool
sizes.

## 2. What "support" should mean

Proposal (needs a decision, see §7):

* **any even `W x H` with `W, H >= 320`**, 60 fps unchanged. Even because
  yuv420p in ffmpeg requires it; 320 because below that the 24 px minimum text
  in the style spec cannot exist.
* **the window *is* the output**, as today. No offscreen supersampling in this
  plan (that is a separate feature, and it would double the memory and the
  readback).
* **the manim frame follows the pixel aspect**, exactly as ManimCE does:
  `config.frame_width = config.frame_height * W / H`. Layout (`to_edge`,
  `to_corner`, coordinates) then lands where CE puts it at the same size.

## 3. Risk inventory, by what breaks

### 3.1 Aspect ratio (the one that actually changes pictures)

At 16:9 nothing moves. At 4:3, 1:1 or portrait, `frame_width` changes, so:

* every `to_edge` / `to_corner` / `next_to(..., buff=)` lands at a different
  x -- **correct**, but every existing baseline is invalid;
* the check `_screen_scale` must use `w / frame_width` (not `h / 8`) or the
  picture is stretched by the aspect error (the 854x480 comment in
  `camera_state.py` documents exactly this failure: 0.076 % wrong at the edges,
  3641 extra px on grid rules);
* `camera.frame` zooms scale by `frame_height`, unaffected.

### 3.2 Sizes quoted in pixels

`_stroke_width` is `manim_width * 0.01 * (h / unit_frame_height)` -- it already
scales with `h`, so a 2 px stroke at 1080p is 4 px at 2160p and looks the same.
Same for text (`font_size` is in manim units). **No change needed**, but the
style spec must say so, and the 24 px legibility floor becomes "24 px at
1080p-equivalent", i.e. a *fraction of the frame height*, not a pixel count.

### 3.3 Budgets

At 2160p the fill area is 4x, and `draw_common.h` says the vertex budget is
reached past ~1.3 M px. A dense Surface that fits at 1080p would silently drop
fills at 2160p (`PushVertex` returns 0 and the primitive is dropped). Also:

* strip pool `MAX_STRIP_POOL_POINTS`, bezier segment pool -- same class of cap;
* the readback ring: `slots x W x H x 4` bytes; 1080p is ~8 MB/slot, 2160p is
  33 MB/slot, and the slot count is fixed.

### 3.4 Encoder / pipe

* `-video_size` must follow the actual frame (the pipe path already builds it
  from `_fast_w/_fast_h`; the *live* path hardcodes `scale=1920:1080`);
* the `scale=out_range=pc` filter exists for colour range, not size -- it must
  not silently resize;
* VAAPI/NVENC need dimensions aligned to their requirements (NVENC: multiple of
  2, some profiles 4).

### 3.5 Tests and baselines

Every md5 is 1080p. A resolution change must not touch them, and every new
resolution needs its own baseline set. Without that, "supports 1440p" is
unverifiable.

## 4. Phases

Each phase is independently shippable and leaves 1080p byte-identical.

### S0 -- Harness first (no behaviour change)

* Add `tests/test_resolution.py` (headless): the size is threaded into
  `MLWindow`/`FrameServer`/the encoder argv; even/odd and minimum-size
  validation; `config.frame_width` derivation.
* Add a benchmark row: `scripts/bench/scene_types_rtm.py --size WxH`, and a
  `--size` to `release_compare.py`.
* Freeze today's four 1080p md5s in `tests/` so every later phase is checked
  against them.

**Accept:** suite green, 1080p md5s unchanged, `--size 1920x1080` reproduces
them exactly.

### S1 -- Plumbing (identical output at 1080p)

* `MLWindow(w, h)`: accept any even size >= 320; keep the "forcing" print only
  for a *rejected* size and name the reason.
* Thread the size into `FrameServer`, `record_*`, `_record_worker`, the segment
  encoder and the concat (all four already carry it implicitly through the
  window; make it explicit and validated in one place).
* `RTM_RESOLUTION=WxH` as the default for a shell.

**Accept:** at 1920x1080 the four clips are byte-identical; a `jobs=4` split
still concatenates (segments must share the size).

### S2 -- Layout correctness at other aspects

* Derive `config.frame_width = frame_height * W / H` when the window is created
  (and restore it on close), so `to_edge`/`to_corner` match CE.
* Make `_screen_scale` unconditionally `w / frame_width`.
* Verify against ManimCE at 1280x720, 1280x960 (4:3), 1080x1080, 720x1280
  (portrait), 2560x1440: same scene, `parity` metrics within the usual buckets.

**Accept:** `missing <= 2 %`, `psnr >= 22` against CE for a layout-heavy scene
at each size; 16:9 sizes still byte-identical to before.

### S3 -- Native budgets

* Replace the fixed caps with ones derived from the surface size at init
  (`MAX_VERTICES` etc. allocated as `f(pixels)`), with a documented worst case.
* Readback ring: slot count from a memory budget, not a constant.
* MSAA sample count: keep 4x, verify at 4K that the memory is acceptable.

**Accept:** the `stress` profiles run at 2160p without dropping fills (compare
ink against 1080p scaled, or a per-face count).

### S4 -- Encoder

* Use the real size everywhere (kill the live path's `scale=1920:1080`).
* Even-dimension guard with a named error; NVENC/VAAPI alignment notes.
* Verify `jobs=N` segments concat at 1440p/4K.

**Accept:** `fast_record_scene(..., )` at 2560x1440 produces a 1440p mp4 with
the right frame count; `jobs=4` too.

### S5 -- Baselines, style spec, wiki

* Baseline matrix: 4 scenes x {720p, 1080p, 1440p, 4K} (and one portrait).
* `rtm-style-spec.md`: state that px values are at 1080p and scale with `h`.
* Wiki: the recording page's "1080p only" claim, and `RTM_RESOLUTION`.

**Accept:** the baseline matrix is checked in CI at 1080p, and a documented
manual run covers the rest.

## 5. Verification matrix

| size | aspect | what it proves |
| --- | --- | --- |
| 1920x1080 | 16:9 | nothing regressed (byte-identical to today) |
| 1280x720 | 16:9 | pure scale, no layout change |
| 2560x1440 | 16:9 | budgets and memory at 1.8x pixels |
| 3840x2160 | 16:9 | budgets at 4x, readback memory, encoder |
| 1280x960 | 4:3 | frame_width derivation, `to_edge` |
| 1080x1080 | 1:1 | frame_width derivation, text wrapping |
| 720x1280 | portrait | frame_width, camera, `Text` layout |

Scenes: `vector`/`heavy`/`text`/`static` (the bench rows), plus the `parity`
metrics against CE at each size, plus `surface_rtm.py` at 1440p (the budget
case).

## 6. Non-goals

* Variable frame rate (60 only, as today).
* Resolution changes *while* a scene runs.
* Offscreen supersampling / render-at-2x-downscale.
* Per-window resolution (the native context is process-global; one window).

## 7. Decisions needed

1. **Which sizes?** Proposal: any even `WxH >= 320`, with the matrix in §5 as
   the tested set. Alternative: a whitelist (720p/1080p/1440p/4K) that is
   cheaper to guarantee.
2. **Does the visible window have to match the output?** Proposal: yes (today's
   behaviour). Decoupling needs an offscreen target and is a separate plan.
3. **Style spec**: are the px values "at 1080p" (scale with `h`), or absolute?
   Proposal: at 1080p, scale with `h` -- that is what the code already does.
