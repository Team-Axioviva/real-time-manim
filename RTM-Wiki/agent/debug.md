# debug — looking at what you produced

> scope: the loop from "something is wrong" to "I know which layer it is". Which artifact answers
> which question, how to get one frame out, how to review motion with the slider, how to bisect a
> render, the env-gated traces, the parity numbers, and the visual symptom catalogue. API signatures
> live in `runtime.md` / `scene-camera.md`; this page is about looking.
> src: `real_time_manim/{frames,preview,record}.py`, `real_time_manim/window/{play,paint,scene}.py`,
> `real_time_manim/render/image.py`, `tests/parity/metrics.py`, `tests/parity/README.md`.

## 1. Choose the artifact before the tool

| Question | Artifact | Cost |
| --- | --- | --- |
| "how long is it, how many frames?" | `fast_record_scene(..., count_only=True)` | no capture, no GPU render |
| "does *this frame* look right?" | one PNG: `FrameServer.save_frame(t, path)` | one scene build, then ~10 ms |
| "how does it read across the beat?" | 5–8 stills, or one `contact_sheet` | one build + ~10 ms/frame |
| "does the *motion* look right?" | **`FramePreview(controls="slider")`** | one build, then O(1) per seek |
| "does the file play?" | `ffprobe`, plus `[FastRecord] Saved:` | a whole render |
| "why is it slow?" | `RTM_DIAGNOSTICS=1` | a render, timed per play |

**Rule: the default review artifact for motion is the slider, not an MP4.** A 40 s MP4 makes the
person hunt for the beat; the slider lands on it, frame-exact, and costs one scene build. Record the
MP4 when the question is "does the whole thing play", or when delivering.

**Rule: never re-render an MP4 to answer a still question.** A still costs seconds; a render costs
minutes. After a colour, caption or camera change, regenerate the stills and nothing else.

## 2. One still, then a set of them

```python
from real_time_manim import (Scene, Square, Text, UP, BLUE, Create, FadeIn,
                             FrameServer, contact_sheet)
from real_time_manim.vulkan_bind import MLWindow, Wait

class Demo(Scene):
    def construct(self):
        win = MLWindow(1920, 1080)      # a FrameServer still needs the scene's own window
        win.scene = self
        win.play(Create(Square(color=BLUE)), run_time=1.0)
        win.play(FadeIn(Text("hi").shift(UP)), run_time=0.5)
        win.play(Wait(0.5))
        win.close()

fs = FrameServer(Demo)                  # one construct() pass; nothing is drawn yet
fs.save_frame(1.0, "shot-1.png")        # synchronous: render → read → PNG
fs.export_frames("stills", [0.0, 0.5, 1.5])   # f_00000_t0.000.png, …
fs.close()

# the artifact to send a person: one labelled grid
contact_sheet(Demo, times=[0.2, 1.0, 1.8], cols=3, out_path="sheet.png")
```

- `fs.duration` is seconds; `fs.frame_times(fps)[i]` is the evaluation time of frame `i`; frame
  `i` of a play is `t = i / fps`.
- `save_frame_async` returns a `Future` (encode/write off the main thread); `flush()` waits.
- From a shell: `python -m real_time_manim.frames 1 0 1.5 3.0 --out frames/` (positional times in
  seconds; `--sync` disables the async writer).
- `contact_sheet` prints `[contact_sheet] N frames, RxC cells -> path`; a 4×2 grid of 640 px cells
  is the readable default and the cheapest thing to put in front of a reviewer.

## 3. The slider (the default for motion)

```python
from real_time_manim import FramePreview
FramePreview(Demo, controls="slider").run()
```

```bash
python -m real_time_manim.preview my_film:Film --controls slider --at 120 --pos 100,80
```

- Drag the scrubber, or type in the input mode: `120` / `120f` frame, `1.5` / `1.5s` seconds,
  `+10` / `-1` step, `s` save PNG, `p` play from here, `?` help, `q` quit.
- The bar is a second, native window docked under the video (`Win32Bar`, `MacBar`); on Linux it is
  one X11 window from pyglet + Pillow, and a tiling compositor can place it in the layout. With no
  GUI toolkit or no TTY it falls back to terminal input — check `--no-bar` if a bar fails to open.
- **Seek semantics**: a seek replays *animation* state. Forward is exact; backwards is approximate
  for custom updaters and `TracedPath`-only objects. If a backwards seek disagrees with a forward
  one, step forward from 0 before believing the backwards frame.
- A slider frame and a recorded frame use the same timeline, so a bug you can see while scrubbing
  is a bug in the film — not in the preview.

## 4. Counting and slicing instead of re-rendering

| Need | Call | Notes |
| --- | --- | --- |
| frame count, no rendering | `fast_record_scene(Demo, "x.mp4", count_only=True)` | prints `[FastRecord] Count: 45 frames`; **writes nothing** — the returned `files` list is not evidence a file exists |
| one bad stretch | `fast_record_scene(Demo, "seg/", segment=(120, 240))` | `(start_frame, end_frame)` → a directory of `frame_000000.bmp`, not an MP4 |
| the file, faster | `fast_record_scene(Demo, "out.mp4", jobs=4)` | only pays above ~480 frames; below that it is slower |

`count_only` is the cheapest way to answer "did my `Wait` get scheduled" and "how many frames does
`jobs` see". `segment` is the cheapest way to prove a fix at one beat without paying for the film —
BMP frames are also what you diff pixel-by-pixel when a PNG still is not enough.

## 5. Verify the file, not the hope

```bash
grep -E "\[rtm\]|Saved|Count|Error" run.log
ffprobe -v error -show_entries stream=width,height,r_frame_rate,nb_frames -of csv=p=0 out.mp4
```

| What you see | What it means |
| --- | --- |
| `[FastRecord] Saved: … (N frames, K KB)` / `[Record] Saved: …` | the encoder was finished, with the frame count it wrote |
| a 0-byte or ~1 KB `.mp4`, no error | `win.close()` never ran, or the encoder died (retry `RTM_VIDEO_ENCODER=libx264`) |
| `ffprobe` disagrees on size or rate | the recorder was told `width=`/`height=`/`fps=` and overrode the scene — see `llms.txt` "the scene owns the format" |
| the dict's `files` list is empty | nothing was written; with `count_only=True` that is expected |
| `with_audio` non-empty | an audio track was muxed (scene audio / `add_sound`) |

## 6. Traces: only when a frame is wrong and you cannot tell which side

All of these append to a file you name; delete the file before the run, because nothing rotates it.

| Variable | Appends | Answers |
| --- | --- | --- |
| `RTM_TEX_DEBUG=/tmp/tex.log` | every submitted image/text quad: corners, opacity, window size | "did Python send the wrong geometry, or did native draw it wrong?" |
| `RTM_VIEWPORT_DEBUG=/tmp/vp.log` | one line **per frame**: camera class, frame centre, frame height, published viewport | is the camera where you think it is? (large file on a long film) |
| `RTM_ARROW_DEBUG=/tmp/arrow.log` | one line per Arrow dispatch: branch, transform/progress flags, double-headed | a missing or doubled arrow tip |
| `RTM_RASTER_DEBUG=/tmp/raster.log` | camera-fallback raster path decisions | a camera scene that silently rasterised |
| `RTM_AUTO_DEPTH_DEBUG=1` | stderr: eligible roots, vertex count | whether the painter→depth promotion fired |
| `RTM_TYPST_DEBUG=1` | stderr: each LaTeX→Typst fallback | a formula that went to LaTeX when you expected Typst |
| `RTM_DIAGNOSTICS=1` | stderr, one line per play | where the time went (§7) |

Read them with the frame already in hand: a trace without the still that prompted it is noise.

## 7. When it is slow: the diagnostics line

```
[rtm] play 3: 300f 8.42s | render=24.1ms write=3.8ms static=on mesh=1204v tex_uploads=0 post=on
```

| Field | Meaning |
| --- | --- |
| `300f 8.42s` | frames in this play, wall time |
| `render` | per-frame evaluate + paint + tick |
| `write` | per-frame readback + pipe into the encoder |
| `static=on` | the play's unchanging roots were baked once (`RTM_NO_STATIC_LAYER=1` to compare) |
| `mesh` | mesh vertices submitted |
| `tex_uploads` | new image/text textures this play (0 is the healthy steady state) |
| `post` | the post-processing chain is on (`RTM_POST=…`) |

Compare runs **back to back** on one machine: ±15 % drift is normal on a desktop, so an absolute
number from another session proves nothing.

## 8. Comparing against ManimCE (when "is this a bug" is the question)

`tests/parity/metrics.py` is arithmetic only — no GPU, no window:

```python
import sys; sys.path.insert(0, "tests/parity")
import numpy as np
from PIL import Image
from metrics import compare, verdict

ref  = np.asarray(Image.open("ce.png").convert("RGB"))    # plain manim.Cairo scene
cand = np.asarray(Image.open("rtm.png").convert("RGB"))   # the same picture, RTM
numbers = compare(ref, cand)
ok, buckets = verdict(numbers)          # default tolerances
```

| Bucket | Means | Default |
| --- | --- | --- |
| `missing` | share of the reference's lit pixels that are dark here | ≤ 2 % |
| `extra` | lit here, dark in the reference (overdraw) | ≤ 5 % |
| `ink` | total lit-pixel ratio | 1 ± 0.12 |
| `psnr` | dB over the whole frame | ≥ 22 |

"Lit" is luma > 55, the threshold the project's probes have always used. `missing` is tighter than
`extra` on purpose: a dropped shape matters more than overdraw.

Honest limit: the **renderer-side** harness is not wired. You have to produce the two frames
yourself — a plain `manim.Scene` cannot share a process with an `MLWindow` scene, so render the CE
reference in a separate environment and compare PNGs. A one-frame difference is not automatically a
bug: dense 1-px strokes rasterise differently (see issue #162, closed as invalid).

## 9. The bisect loop (method, not API)

1. **Get the bad frame.** One `save_frame` at the `t` where it goes wrong. If you cannot name the
   `t`, `contact_sheet` at 8–12 samples usually can.
2. **Shrink the scene.** Delete everything except the failing element. A bug that survives a
   three-mobject scene has a name; one that needs the whole film is usually an ordering problem.
3. **Bracket the time.** Stills at `t` just before and just after the `play` that changes things.
   The transition, not the steady state, is where most bugs live.
4. **Pick the trace** by what you see: geometry → `RTM_TEX_DEBUG`; camera → `RTM_VIEWPORT_DEBUG`;
   arrow tips → `RTM_ARROW_DEBUG`; paint order → remove the static layer
   (`RTM_NO_STATIC_LAYER=1`) and compare; math → `RTM_TYPST_DEBUG=1`.
5. **Prove the fix cheaply.** `segment=(a, b)` for the affected beat, or 5 stills. Record the film
   only after the stills are right.

If two runs of the *same* scene disagree, suspect state, not rendering: a second `MLWindow` in the
process, an updater that ran once more, or a cache keyed on stale text.

## 10. Visual symptom catalogue

| Symptom | First check | Tool |
| --- | --- | --- |
| a shape is missing entirely | was it played bare (`play(mob)` drops it) or only `add`ed? | still at that `t` |
| a shape appears one frame late | `Succession` vs `LaggedStart`; a `Wait` before the play | `frame_times` + stills around the boundary |
| z-order is wrong | `z_index`, `Camera(use_z_index=False)`, or a background rectangle over it | still, then `RTM_NO_STATIC_LAYER=1` |
| a frame flickers only while recording | the static bake holding a stale root | `RTM_NO_STATIC_LAYER=1` |
| text is boxes | the font family does not exist (CJK needs a CJK font) | `setup.md` §6 |
| text overflows the frame | measure it (`get_left()`/`get_width()`), do not eyeball | still |
| the camera is off by a little | the published viewport vs the camera frame | `RTM_VIEWPORT_DEBUG` |
| an arrow head is missing/doubled | which dispatch branch ran | `RTM_ARROW_DEBUG` |
| a formula renders with LaTeX spacing | it fell back to LaTeX | `RTM_TYPST_DEBUG=1` |
| everything is soft | the drawable was clamped by the screen and scaled back | record `hidden=True`, screen ≥ output (`setup.md` §3) |
| the last frame is black | a fade-out with no `Wait` after it, or `win.close()` too early | stills at `duration` |
| the same scene is 2× slower today | another GPU was picked | `[rtm] Vulkan device …` in stderr (`setup.md` §4) |

When the answer is "RTM and ManimCE disagree", check `gotchas.md` before filing: the catalogue there
is error-text-first, this one is symptom-first.
