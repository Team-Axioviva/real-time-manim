# RTM's Record and Window Options

RTM has no `manim` command line and does not read manim's `config`: **recording** is done by the two functions in `real_time_manim.record` (`fast_record_scene` offline at full speed / `record_scene` live and visible), **window and frame** are determined by `MLWindow(w, h, hidden)`, and **frame rate** only supports 60. This page covers RTM's own core parameters, with a clip for each.

## Parameters

### `fast_record_scene(...)` (offline fast recording)

```python
def fast_record_scene(scene, out_path=None, *, fps=60, hidden=True,
                      count_only=False, segment=None, overwrite=True,
                      cleanup=True, verbose=True, jobs=None,
                      encoder=None, crf=None, preset=None, bitrate=None,
                      threads=None, vaapi_device=None) -> dict:
```

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `scene` | `Scene` class / instance / no-arg callable | —(required) | the scene to run. **Accepts**: a scene class (most common), a scene instance, any function that takes no arguments (see sample) |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | the **file path** of the output `.mp4` (not a directory template); subdirectories are created automatically; when one scene opens several windows, later windows get `_partN` appended |
| `fps` | `int \| None` | `None` → 60 | output frame rate, any integer 1–240. It drives both the encoder's `-framerate` and the per-play frame grid; a rate outside the tested set prints one warning, a non-integer / <1 / >240 raises `OutputFormatError` (see sample) |
| `hidden` | `bool` | `True` | **Accepts** `True` (the window never pops up, offline at full speed) / `False` (pop up a window while rendering) |
| `count_only` | `bool` | `False` | probe mode: count frames only, no capture, no GPU rendering, no files written |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` exports a **BMP directory** by frame range (`out_path` becomes a directory), instead of a single MP4 |
| `overwrite` | `bool` | `True` | when `False`, a target file that already exists raises `FileExistsError` |
| `cleanup` | `bool` | `True` | remove this run's transient output after recording; shared `media/Tex` / `media/texts` caches survive. `False` keeps this run's transient output too |
| `verbose` | `bool` | `True` | whether to print the progress line for each window |
| `jobs` | `int \| "auto" \| None` | `None` (`RTM_JOBS` changes the default) | worker processes, see "Parallel recording" below |
| `encoder` / `crf` / `preset` / `bitrate` / `threads` / `vaapi_device` | — | see "Encoder options" | codec and quality/rate; default x264 `-crf 18 -preset fast` |

**Returns**: `dict` — `{"out_path": ..., "windows": [...], "files": [...], "with_audio": [...]}`; `files` is the output that really exists on disk (empty when `count_only`).

**Parallel records** (`jobs=N`) run the scene in several processes. Every worker still has to rebuild the mobjects (manim scenes are not picklable), but expensive pure data can be prepared once: put it in a `@classmethod prepare()` and read it with `prepared()`. The parent computes it once and each worker loads the pickle.

To avoid passing `jobs=` on every call, set the environment variable: `export RTM_JOBS=auto` (or `RTM_JOBS=4`), and every `fast_record_scene` in that shell follows it. An explicit argument wins, including `jobs=1` to force one pass while the variable is set; an unparseable value is ignored rather than failing the render.

A single pass uses one Python core plus the encoder (~3 cores on a 16-core machine), so **the split is the only switch that uses more cores**. Measured on a 1080-frame scene: 14.0 s / 3.4 cores in one pass, 8.9 s / 8.5 cores with `RTM_JOBS=auto`.

**But do not split short clips (measured).** Every worker re-imports and re-builds the scene (~2-4 s), and `jobs="auto"` pays for its probe (one `FrameServer` build plus a few timed frames) even when it then decides *not* to split. A 4 s / 240-frame clip therefore gets slower:

| setting | vector | heavy | static |
| --- | --- | --- | --- |
| `jobs=None` (default) | 13 ms/frame | 18 ms/frame | 9 ms/frame |
| `jobs="auto"` | 14 | 20 | 12 |
| `jobs=4` | 16 | 19 | 15 |

A 20 s clip flips it: heavy 20.9 s in one pass vs 17.2 s with `jobs=4` (1.21x). Rule of thumb: **`jobs=None` below ~8 s; `auto` from 8 s up; a fixed `jobs=4` for long films or repeated renders of the same scene.**

**Encoder settings barely move the clock.** `crf` 18 (default) vs 23 is within noise (4 s clips: text 3.24 vs 3.07 s, heavy 4.25 vs 4.41 s) and `preset` defaults to `fast`. When comparing against ManimCE use `RTM_CRF=23` to match CE's hard-coded 23 -- do not compare RTM at 18 with CE at 23.

**Comparing against ManimCE**: use `scripts/bench/compare.py` (it interleaves RTM -> CE per case and reports the median of 3) rather than two separate batches -- the same laptop drifts +-15 % between batches. CE's `max_inflight_encoders` (`CE_INFLIGHT`) is not a lever here: 1 -> 4 changed nothing (vector 29 -> 30, heavy 105 -> 107, image rows 133 -> 145 ms/frame), because CE is bound by CPU rasterisation, not by the encoder. Measured 1080p60, 4 s clips, RTM `crf=23`: vector 13 vs 29 (2.2x), heavy 18 vs 105 (5.8x), text 13 vs 25 (1.9x), static 9 vs 19 (2.1x), image 10 vs 133 (13x), image+scrim 9 vs 236 (26x).

> A `jobs=N` clip renders **the same frames** as a single pass (`jobs=None`) -- verified frame for frame at 240 and 1080 frames, updater scenes included -- but the two `.mp4` files are not byte-identical: every worker encodes its own segment and the pieces are joined with `-c copy`, so each segment starts on an IDR and x264 reconstructs those frames slightly differently. To judge whether the *renderer* agrees, encode losslessly (`crf=0`, where the reconstruction is the input) and compare frames; `tests/README.md` has the exact commands. Scenes that rely on each animation's `finish()` side effects should still use `jobs=None`.

```python
from real_time_manim import Scene, prepared, shared_prepare

class Film(Scene):
    @classmethod
    def prepare(cls):
        return {"verts": build_terrain()}      # numpy/dicts/lists only

    def construct(self):
        data = prepared()                      # None outside a record
        world = shared_prepare("world-v3", build_world)   # also once
```

`prepared()` returns `None` when the scene is run directly (no recorder), so keep a fallback if the scene must also run standalone. `shared_prepare(key, builder, version=...)` is a small cross-process cache for cases where restructuring into a classmethod is inconvenient; bump `version` when the builder's inputs change.

#### Sample: `scene` (class / instance / no-arg callable)

The same scene recorded three times with three different passing styles: pass the class (RTM builds an instance itself and runs `setup()`+`construct()`), pass an instance, pass a function that takes no arguments.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class SceneFormDemo(Scene):
    TAG = "scene = class"   # passing style: class / instance / no-arg callable

    def construct(self):
        win = MLWindow(960, 540)   # create an RTM window
        win.scene = self   # bind the manim window named "self" to the RTM window named "win"
        label = Text(self.TAG, font_size=40, color=YELLOW).to_edge(UP)   # show the current passing style on screen
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # blue square
        self.add(label)   # put the label into the scene
        win.play(Create(sq), run_time=0.8)   # draw the square
        win.play(sq.animate.scale(1.2), run_time=0.6)   # scale the square up
        win.play(Wait(0.5))   # wait for 0.5s
        win.close()   # close the RTM window


class SceneFormInstance(SceneFormDemo):
    TAG = "scene = instance"   # same scene, changed to the instance form


class SceneFormCallable(SceneFormDemo):
    TAG = "scene = callable"   # same scene, changed to the no-arg callable form


def run_callable():
    SceneFormCallable().construct()   # no-arg callable form: a function that takes no arguments, runs the scene to completion


if __name__ == "__main__" and ("scene_forms" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(SceneFormDemo, out_path="scene_class.mp4", verbose=True)   # class: the most common form
    fast_record_scene(SceneFormInstance(), out_path="scene_instance.mp4", verbose=True)   # instance: build it yourself and pass it
    fast_record_scene(run_callable, out_path="scene_callable.mp4", verbose=True)   # no-arg callable: the whole flow is written by you
```

What this code does: the three subclasses only swap the label to `scene = class` / `scene = instance` / `scene = callable`, and the scene content is exactly the same; then three `fast_record_scene` calls record it in the three forms **class, instance, no-arg callable**, and the three clips produced correspond to the three panels in the video.

When you pass a class RTM builds an instance for you and runs `setup()`+`construct()`; when you pass an instance it runs the one you give; when you pass a function it just calls it, and whatever it runs is entirely up to the function (in the sample it is `SceneFormCallable().construct()`).

<video src="assets/RTM output/05-RTM-Record-and-Window-Options-scene_forms.mp4" controls width="560"></video>

> Note: when you pass a no-arg callable RTM does **not** call `setup()` for you — if your scene depends on `setup()` (for example `MovingCameraScene`'s framing box is built in `setup()`), either pass a class/instance or call it yourself in the function. For everyday use just pass the class.

#### Sample: `out_path` (output path)

`out_path` is simply "where the file lands": give the file path directly, non-existent subdirectories are created automatically, and it does not go through the `media_dir` directory-template set.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class OutPathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # create an RTM window
        win.scene = self   # bind the manim window named "self" to the RTM window named "win"
        label = Text("out_path = clips/demo.mp4", font_size=38,
                     color=YELLOW).to_edge(UP)   # show the output path on screen
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # blue square
        self.add(label)   # put the label into the scene
        win.play(Create(sq), run_time=0.8)   # draw the square
        win.play(sq.animate.scale(1.2), run_time=0.6)   # scale the square up
        win.play(Wait(0.5))   # wait for 0.5s
        win.close()   # close the RTM window


if __name__ == "__main__" and ("out_path" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(OutPathDemo, out_path="clips/demo.mp4", verbose=True)   # out_path gives the file path directly, subdirectories are created automatically
```

What this code does: the scene content is the same as the previous sample, except the call has `out_path="clips/demo.mp4"` — the output lands directly in `demo.mp4` under the `clips/` subdirectory, and `clips/` is created automatically if it does not exist.

The video embedded in the page is this file itself (finally published per the naming convention as `assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4`).

<video src="assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4" controls width="560"></video>

> Note:
>
> - When `out_path` is not passed it writes to `~/Downloads/output.mp4` by default, and it is easy to fill up your desktop downloads directory by accident — it is better to give a path explicitly every time.
> - In a multi-window scene the second window writes `xxx_part2.mp4`; don't let it clash with a file name you gave yourself.

#### Sample: `fps` (configurable)

The same scene requests `fps=30` and `fps=60` and records one clip each. **Both are honoured**: 30 fps is 57 frames, 60 fps is 114 frames, and both last 1.90 s. The frame grid (`ce_frame_count`) follows the rate too, so `scene.time` and the animation pacing follow it -- this is not a 60 fps clip played fast or slow.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class FpsDemo(Scene):
    FPS = 30   # requested frame rate: 30 really renders 30 fps (half the frames of 60)

    def construct(self):
        win = MLWindow(960, 540)   # create an RTM window
        win.scene = self   # bind the manim window named "self" to the RTM window named "win"
        label = Text("fps = %d" % self.FPS, font_size=40, color=YELLOW).to_edge(UP)   # show the requested frame rate on screen
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # blue square
        self.add(label)   # put the label into the scene
        win.play(Create(sq), run_time=0.8)   # draw the square
        win.play(sq.animate.scale(1.2), run_time=0.6)   # scale the square up
        win.play(Wait(0.5))   # wait for 0.5s
        win.close()   # close the RTM window


class FpsDemo60(FpsDemo):
    FPS = 60   # same scene, requests 60 fps


if __name__ == "__main__" and ("fps" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(FpsDemo, out_path="fps_30.mp4", fps=30, verbose=True)   # fps=30: renders at 30 fps (the frame grid follows too)
    fast_record_scene(FpsDemo60, out_path="fps_60.mp4", fps=60, verbose=True)   # fps=60: same scene, 114 frames
```

What this code does: the two calls differ only in `fps=30` / `fps=60` (the scene just puts the number on the label). The difference is entirely on the time axis: the 30 fps clip is 57 frames over 1.90 s, the 60 fps one is 114, and the motion takes the same time on screen.

30 fps (1920×1080, 57 frames):

<video src="assets/RTM output/05-RTM-Record-and-Window-Options-fps-30.mp4" controls width="560"></video>

60 fps (1920×1080, 114 frames):

<video src="assets/RTM output/05-RTM-Record-and-Window-Options-fps-60.mp4" controls width="560"></video>

> Note: an untested integer (75, say) still renders and prints one `[rtm] 75 fps is outside the tested rates ...` line; a non-integer, <1 or >240 raises `OutputFormatError` instead of quietly becoming 60.

#### Sample: `count_only` / `segment` / `overwrite` / `cleanup` / `verbose` (no clip)

These five parameters change "whether to record, where to record, whether to overwrite, whether to keep the temporary directory, whether to talk"; the picture content is exactly the same (it may not even produce a video), so only the code and the measured output are given, no video. The probe below is in the demo script; run `python 05-RTM-Record-and-Window-Options.py probes` to reproduce it:

```python
if __name__ == "__main__" and "probes" in sys.argv[1:]:
    result = fast_record_scene(FpsDemo, out_path="probe_count.mp4", count_only=True, verbose=True)   # count_only: count frames only, no capture and no file
    print("count_only return value: ", result)   # out_path is returned as usual, but the file is not on disk
    fast_record_scene(FpsDemo, out_path="probe_bmp", segment=(0, 30), verbose=True)   # segment: export a BMP directory by frame range, not an MP4
    fast_record_scene(FpsDemo, out_path="probe_clean.mp4", cleanup=False, verbose=True)   # cleanup=False: keep this run's transient output
    try:
        fast_record_scene(FpsDemo, out_path="probe_clean.mp4", overwrite=False, verbose=True)   # overwrite=False: error if the target already exists
    except FileExistsError as exc:
        print("overwrite=False error: ", exc)   # FileExistsError: target already exists
    fast_record_scene(FpsDemo, out_path="probe_quiet.mp4", verbose=False)   # verbose=False: don't print progress lines
```

Measured output (in order):

| Parameter | Measured behaviour |
| --- | --- |
| `count_only=True` | prints `[FastRecord] Count: 114 frames`, writes no files; the return value's `files` is an empty list |
| `segment=(0, 30)` | prints `[FastRecord] BMP mode (0, 30)` and `[FastRecord] BMP: 30 frames in ...`; the directory contains `frame_000000.bmp` ~ `frame_000029.bmp` |
| `cleanup=False` | this run's transient output stays in place (by default only it is removed; shared caches always survive) |
| `overwrite=False` | when the target already exists it raises `FileExistsError: target already exists: ... (pass overwrite=True to replace it)` |
| `verbose=False` | does not print progress lines like `[record] window #1 -> ...` / `[FastRecord] ...` |

> Note:
>
> - `segment` exports a **BMP sequence** (uncompressed, takes a lot of disk space); use it to connect to a frame-by-frame toolchain; if you only want to know "how many frames this animation has", use `count_only=True`, which is the fastest.
> - `overwrite=False`'s protection only looks at whether the file exists, it does not compare content — it is well suited to preventing overwrites in batch scripts.

### `record_scene(...)` (live visible-window recording)

```python
def record_scene(scene, out_path=None, *, fps=60, overwrite=True,
                 cleanup=True, verbose=True, encoder=None, crf=None,
                 preset=None, bitrate=None, threads=None,
                 vaapi_device=None) -> dict:
```

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `scene` | `Scene` class / instance / no-arg callable | —(required) | the scene to run, the three forms are the same as `fast_record_scene` |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | the output `.mp4` file path, same as above |
| `fps` | `int \| None` | `None` → the window's rate (60) | capture frame rate; any integer 1–240, an untested rate warns once |
| `overwrite` | `bool` | `True` | same as `fast_record_scene` |
| `cleanup` | `bool` | `True` | same as `fast_record_scene` |
| `verbose` | `bool` | `True` | same as `fast_record_scene` |

The only difference from `fast_record_scene` is one thing: **the window must be visible**; the animation plays in real time and a background thread grabs the screen while watching (under the hood it is `win.start_record(...)` ... `win.stop_record()`). It suits situations where you render while showing someone; for batch clip production `fast_record_scene` is much faster.

#### Sample: `record_scene`

The same animation goes through live recording: a visible window pops up, it plays to completion by wall clock, and a background thread captures the screen and composites an mp4.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class RecordSceneDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # create an RTM window
        win.scene = self   # bind the manim window named "self" to the RTM window named "win"
        label = Text("record_scene = live window", font_size=38,
                     color=YELLOW).to_edge(UP)   # live recording: the window is visible
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # blue square
        self.add(label)   # put the label into the scene
        win.play(Create(sq), run_time=0.8)   # draw the square
        win.play(sq.animate.scale(1.2), run_time=0.6)   # scale the square up
        win.play(Wait(0.5))   # wait for 0.5s
        win.close()   # close the RTM window


if __name__ == "__main__" and ("record_scene" in sys.argv[1:] or not sys.argv[1:]):
    record_scene(RecordSceneDemo, out_path="record_scene.mp4", fps=60, verbose=True)   # live visible-window recording: pop up a window, run by real time
```

What this code does: the scene content is the same as before (the label is swapped to `record_scene = live window`), but the recording goes through `record_scene` — you will see the window really pop up and play the animation to the end, the console prints `[Record] Recording to ... at 60 fps`, and at the end it reports `Captured N frames in X.Xs (... fps), encoding ...`.

The output video's timing matches real playback.

<video src="assets/RTM output/05-RTM-Record-and-Window-Options-record_scene.mp4" controls width="560"></video>

> Note: live recording's **frame count is not guaranteed to align with offline rendering** — it goes by wall clock (including window startup/finish-up time), and the capture speed is also limited by machine performance (on this machine, measured at about 6.5 frames/second capture; the clip is rearranged to 60fps by actual duration, so the picture is a bit choppy but the rhythm is correct: 130 frames / 2.17s, compared with the offline 114 frames / 1.90s).
>
> For frame-level reproducible output, use `fast_record_scene`.

### Encoder options (`encoder` / `crf` / `preset` / `bitrate` / `threads` / `vaapi_device`)

Both recorders take the same codec knobs. Their defaults are the command every clip and
benchmark in this manual was produced with: **x264 `-crf 18 -preset fast`**. Passing none of
them keeps the ffmpeg argv byte-for-byte identical.

| Parameter | Environment | Default | Description |
| --- | --- | --- | --- |
| `encoder` | `RTM_VIDEO_ENCODER` | `libx264` | any ffmpeg H.264 encoder: `h264_vaapi` (Linux iGPU/dGPU), `h264_nvenc` (NVIDIA), `h264_qsv` (Intel QSV), `h264_videotoolbox` (macOS) |
| `crf` | `RTM_VIDEO_CRF` | `18` | quality 0-51 (lower is better): x264 CRF, NVENC CQ, VAAPI QP, QSV global_quality. On a hardware encoder it replaces the bitrate |
| `preset` | `RTM_VIDEO_PRESET` | `fast` | x264 / NVENC speed preset (`ultrafast` ... `veryslow`); encoders without it ignore the value |
| `bitrate` | `RTM_VIDEO_BITRATE` | `12M` on hardware | rate control instead of a quality number; `-bufsize` is 2x the rate |
| `threads` | -- | encoder default | cap the encoder's thread pool; `jobs=N` computes `(cpu - jobs) / jobs` |
| `vaapi_device` | `RTM_VAAPI_DEVICE` | first `/dev/dri/renderD*` | render node for `*_vaapi`; raises `ValueError` when the machine has none |

```python
fast_record_scene(MyScene, "gpu.mp4", encoder="h264_vaapi", crf=22)   #Linux hardware encode
record_scene(MyScene, "gpu-live.mp4", encoder="h264_nvenc", bitrate="20M")   #NVIDIA live
```

Measured on an Intel Arc iGPU at 1080p60 with every frame changing: `h264_vaapi` encodes a
frame in **5.3 ms** against x264's **14.2 ms** at the same quality, with 6x less CPU (PSNR 47 dB
against the source at `crf=20`). A single RTM scene is usually render-bound, though, so the
hardware path mainly buys CPU headroom (and cores for `jobs=N`); the default stays x264 and the
existing files and benchmark numbers are unchanged.

> VAAPI needs Intel's iHD driver (`intel-media-driver`) installed, otherwise ffmpeg reports
> `Failed to initialise VAAPI connection`. An unavailable encoder surfaces ffmpeg's own error
> (`Unknown encoder ...`) -- it never silently falls back to x264.

### macOS: VideoToolbox (default)

Offline recording on macOS **no longer goes through the ffmpeg pipe by default**: the frame is
handed to VideoToolbox (AVAssetWriter) on the GPU, with no 1080p readback and no pipe; hidden
records also skip the window present (`RTM_NO_PRESENT`, on by default on macOS). Measured on an M4
(1080p60, 240 frames, 5 reps):

| row | CE 0.21 | RTM default (VT) | forced pipe (`RTM_MAC_VT=0`) |
| --- | ---: | ---: | ---: |
| text | 10 ms/f | **10** | 12 |
| static | 8 | **8** | 8 |

- **`RTM_MAC_VT=0`** returns to the x264 pipe; the encoder options above configure the pipe and do
  not apply to VideoToolbox.
- **`RTM_VT_BITRATE`** (default `12000000`) sets the media engine's target bitrate.
- A build without `Vulkan_VTStart` (an old dylib) or a machine without a hardware encoder
  **falls back** to the pipe automatically.
- Regression check: `python scripts/bench/mac_vt_verify.py` (frozen hold 240 frames, present vs
  no-present framemd5, byte-identical pipe).

### Runtime switches (diagnostics / static layer / compile popup)

These are environment variables, not arguments; any non-empty value turns them on.

| Variable | Default | Effect |
| --- | --- | --- |
| `RTM_DIAGNOSTICS` | unset | non-empty: print one summary line per `play` (below) |
| `RTM_NO_STATIC_LAYER` | unset (layer on) | non-empty: disable the static layer, full paint every frame |
| `RTM_NO_PRESENT` | on for hidden records on macOS | `1` / `0` force it on or off (X11 and Windows do not default to it) |
| `RTM_WAIT_POPUP` | `1` | `0` removes the formula-compile wait popup |
| `RTM_WAIT_POPUP_DELAY` | `0.35` | seconds before the popup appears |
| `RTM_WAIT_ICON` | bundled `wait.ico` | custom popup icon |
| `RTM_LANG` | follows the system | popup language: `zh` / `en` / `ja` / `ko` |

#### `RTM_DIAGNOSTICS=1`: one line per `play`

```text
[rtm] play 1: 240f 1.79s | static=on mesh=0v tex_uploads=0 post=off
```

| Field | Meaning |
| --- | --- |
| `240f` / `1.79s` | frames and wall time of this `play` |
| `static=on` / `off` | whether the static layer was active |
| `mesh=0v` | vertex count of the largest 3D mesh batch in this `play` |
| `tex_uploads` | textures uploaded during this `play` |
| `post=off` | whether bloom / tonemap (`set_post`) is on |

It is the quickest way to find the slow `play`: watch `static` when rendering is slow,
`tex_uploads` when textures churn, `mesh` in 3D scenes.

#### Static layer (on by default, `RTM_NO_STATIC_LAYER` opts out)

In an offline hidden record (`fast_record_scene`, `hidden=True` by default), when a `play` can
prove that part of the scene **cannot change** (no updater, no 3D mesh, no custom camera /
camera image), RTM bakes it into one image and each later frame redraws only the moving
mobjects. `static=on` in `RTM_DIAGNOSTICS` means it is working.

**Only the run before the first moving root is baked**: the layer is drawn once as a background,
so a static object that paints *after* a moving one (a plate over an animation) stays out of the
bake and keeps its place in the draw order -- the same rule ManimCE's `static_mobjects` suffix
implements. `static=off` may simply mean there is no such prefix.

On this laptop's `static` bench (1200 squares + 8 labels + one rotating square, 240 frames):
**15 ms/frame**, versus **70 ms/frame** with `RTM_NO_STATIC_LAYER=1`.

> On and off are **not** byte-identical: comparing lossless frames (`encoder="ffv1"`) on that bench,
> about **0.15%** of the pixels differ (by up to ~20 levels), all of them where a moving object's
> anti-aliased edge crosses a static one -- the layer resolves the static content to one image first
> and that order cannot be reproduced. ManimCE's `static_image` composites the same way, so this is
> not an RTM-only difference. The mp4 md5 differs as a whole because the encoder carries those
> residuals; do not use it to measure render differences. To reproduce an existing file exactly,
> re-record with `RTM_NO_STATIC_LAYER=1`.

### `MLWindow(w, h, hidden, device)` (window and frame)

```python
def __init__(self, w=1920, h=1080, hidden=None, device=None):
```

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `w` | `int \| None` | `None` → 1920 | output width in pixels; any even 320–7680 is accepted (odd sides, <320, >7680 and >33.2 Mpx raise `OutputFormatError`) |
| `h` | `int` | `1080` | window/framebuffer height, same as above |
| `hidden` | `bool \| None` | `None` -> follows the class attribute `_hidden_default` | **Accepts** `True` (build as a hidden window) / `False` / `None` (follow the default). Usually not passed directly: `fast_record_scene(hidden=...)` has already set it for you |
| `device` | `int \| str \| None` | `None` -> automatic | which GPU to use; see "GPU selection" below |

#### GPU selection (`device` / `RTM_VULKAN_DEVICE`)

A **discrete GPU is preferred** by default, so a hybrid machine no longer
silently records on the integrated one. The window prints the device it took:

```text
[rtm] Vulkan device 1/2: NVIDIA GeForce RTX 5080 (discrete, 16303 MB) [auto]
```

| Value | Meaning |
| --- | --- |
| unset / `None` / `"auto"` | prefer `discrete`, otherwise the largest device |
| `0`, `1`, ... | index in `vkEnumeratePhysicalDevices` order |
| `"discrete"` / `"integrated"` / `"virtual"` / `"cpu"` | the largest device of that type |
| `"5080"`, `"nvidia"`, `"radeon"` | case-insensitive substring of the device name |

`MLWindow`, `fast_record_scene`, `record_scene` and `FrameServer` all take
`device=`; the same spec can be set with `RTM_VULKAN_DEVICE`. **A spec that
matches nothing lists the devices and fails** instead of silently using
another card:

```python
fast_record_scene(MyScene, "gpu.mp4", device="5080")   # by name
MLWindow(1920, 1080, device=0)                          # by index
record_scene(MyScene, "live.mp4", device="discrete")    # by type
```

**Output spec**: the default is `1920×1080@60` (`SUPPORTED_WIDTH/HEIGHT/FPS` are defaults, not caps). A requested size/rate is honoured; validation lives in `real_time_manim/output_format.py` -- even sides 320–7680 px, area ≤ 33.2 Mpx, integer 1–240 fps. A legal pair outside the tested set prints one warning, an absurd value raises `OutputFormatError` naming the rule. Outside 16:9, `config.frame_width` follows the pixel aspect (`8 * w / h`), so `to_edge`/`to_corner` land where ManimCE puts them.

After the window is created, `win.scene = self` binds the manim scene to it, `win.play(...)` drives playback, and `win.close()` finishes up (when **wrapped by the recording helper** it also ends the encoding along the way: `record._AutoRecord` runs `_finish_fast_record()` / `stop_record()` before the real `MLWindow.close()`, see the `enable_fast_record` section on this page).

#### Sample: `w` / `h` / `hidden` (a group of strongly related parameters)

The two clips request one size each (960×540 / 1080×1080) and the output is exactly those sizes -- the window no longer decides the output size, and visibility only decides whether a window pops up. The 1:1 clip also demonstrates the new aspect rule: `frame_width` becomes 8, and centring / `to_edge(UP)` still land where ManimCE puts them.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class MLWindowDemo(Scene):
    SIZE = "MLWindow(960, 540)"   # the window size IS the output size (even side, 320-7680)
    W, H = 960, 540   # ask for 960x540: really renders 960x540

    def construct(self):
        win = MLWindow(self.W, self.H)   # create an RTM window: "w" / "h" are exactly these two parameters
        win.scene = self   # bind the manim window named "self" to the RTM window named "win"
        label = Text(self.SIZE, font_size=38, color=YELLOW).to_edge(UP)   # show this set of window parameters on screen
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # blue square
        self.add(label)   # put the label into the scene
        win.play(Create(sq), run_time=0.8)   # draw the square
        win.play(sq.animate.scale(1.2), run_time=0.6)   # scale the square up
        win.play(Wait(0.5))   # wait for 0.5s
        win.close()   # close the RTM window


class MLWindowBig(MLWindowDemo):
    SIZE = "MLWindow(1080, 1080)"   # 1:1 instead: the manim frame width follows the pixel aspect (8 * w / h)
    W, H = 1080, 1080   # square output: to_edge(UP) / centring still land where ManimCE puts them


if __name__ == "__main__" and ("mlwindow" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(MLWindowDemo, out_path="mlwin_small.mp4", hidden=True, verbose=True)   # hidden=True: the window never pops up
    fast_record_scene(MLWindowBig, out_path="mlwin_big.mp4", hidden=True, verbose=True)   # 1:1 output: centring is decided by frame_width
```

What this code does: `MLWindowDemo` asks for `MLWindow(960, 540)`, `MLWindowBig` for `MLWindow(1080, 1080)`; both record with `hidden=True` (full speed, no window) and the label shows the requested size.

960×540 (16:9):

<video src="assets/RTM output/05-RTM-Record-and-Window-Options-mlwindow-540.mp4" controls width="560"></video>

1080×1080 (1:1, `frame_width` = 8):

<video src="assets/RTM output/05-RTM-Record-and-Window-Options-mlwindow-1080.mp4" controls width="560"></video>

> Note:
>
> - A visible window (`hidden=False`) is sized by the window manager: a size the screen cannot hold is rewritten, and the recorder scales the real drawable back to the requested output. Use `hidden=True` when you need an exact large size.
> - With `hidden=False` the window steals focus, and it closes automatically after recording.

### `MLWindow.set_post(...)` (bloom / tonemap)

```python
def set_post(self, enabled=True, *, bloom=None, threshold=None, knee=None,
             exposure=None, radius=None, tonemap=None)
```

Turns on the native post pass for this window. Everything is optional; a
parameter you leave out keeps its current value.

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `enabled` | `bool` | `True` | `False` skips the copy and every post pass; the picture is then exactly the no-post path |
| `bloom` | `float` | `0.6` | how much blurred highlight is added (`0` disables the glow) |
| `threshold` | `float` | `0.82` | luma above which a pixel feeds the bright pass |
| `knee` | `float` | `0.12` | soft-knee width around `threshold` |
| `exposure` | `float` | `1.0` | multiplier before the tone curve |
| `radius` | `float` | `1.6` | blur radius in half-resolution texels |
| `tonemap` | `str` | `"none"` | `"none"`, `"aces"` or `"reinhard"` |

```python
class BloomDemo(Scene):
    def construct(self):
        win = MLWindow()
        win.scene = self
        win.set_post(bloom=0.9, threshold=0.65, tonemap="aces")
        self.add(Circle(radius=1.2, color=WHITE, fill_opacity=1, stroke_width=0))
        win.play(Wait(1.0))
        win.close()
```

Notes:

- The pass runs after the scene is resolved and before readback/present, so `win.screenshot(...)`, `fast_record_scene` and `record_scene` all include it.
- `set_post(bloom=0, tonemap="none")` is pixel-identical to leaving post off.
- `tonemap="aces"` is a real grade (white 255 becomes ~204 and midtones lift). Compensate with `exposure` when you use it on an already-bright scene; `"none"` keeps the base image untouched and only adds the glow.
- Cost is one full-resolution copy plus quarter-resolution passes; measured at 1080p it stays inside frame-time noise.
- Without code: `RTM_POST=1` (or `RTM_POST=aces`) enables it for every window; `RTM_POST_BLOOM`, `RTM_POST_THRESHOLD`, `RTM_POST_KNEE`, `RTM_POST_EXPOSURE`, `RTM_POST_RADIUS` and `RTM_POST_TONEMAP` override the values.

### `MLWindow.enable_fast_record(...)` (the low-level recording entry point)

```python
def enable_fast_record(self, path, fps=60, segment=None, hidden=True,
                       count_only=False, encoder=None, crf=None, preset=None,
                       bitrate=None, threads=None, vaapi_device=None):
```

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `path` | `str` | —(required) | the MP4 output path (pipe mode), or the BMP frame directory in `segment` mode |
| `fps` | `int \| None` | `None` → 60 | output rate; any integer 1–240, an untested rate warns once |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` → BMP directory mode |
| `hidden` | `bool` | `True` | hide the window (on win32 `ShowWindow(SW_HIDE)`) |
| `count_only` | `bool` | `False` | count frames only: no capture, no GPU rendering |

Inside `fast_record_scene` this is exactly what is called after creating an `MLWindow`; **the encoding finish-up is done by the `close` wrapped by the `record._AutoRecord` installed by `fast_record_scene` / `record_scene`, which first calls `_finish_fast_record()` (or `stop_record()`), and then executes the real `MLWindow.close()`** (`record.py:181-186`, `window/recording.py:217-221`).

For everyday use `fast_record_scene` is enough; use this layer only when you need to control the window directly. The low-level counterpart of live recording is `win.start_record(path, fps=60)` ... `win.stop_record()` (this pair is what `record_scene` uses).

This section has no clip: each of its parameters shares the name and meaning of `fast_record_scene`, and the on-screen effect is in the corresponding samples above.

> Note: using this layer directly means you are responsible for the finish-up — `MLWindow.close()` itself **does no recording-encoding finish-up**, and **calling `enable_fast_record(...)` + `win.close()` by hand does not finish up**; you must call the internal `win._finish_fast_record()` (internal API, not needed in normal scenes). If you forget it (going through `fast_record_scene`, that means forgetting `win.close()`) the ffmpeg pipe is not closed, and the video is incomplete / does not exist.
>
> Also, the BMP file names written in `segment` mode start from `frame_000000.bmp`; sort them as needed.

**Summary**: three things produce a clip — pass the scene to `fast_record_scene` (or `record_scene` if you want a visible window), give the file to `out_path`, and pick the format with `MLWindow(w, h, fps=...)` or the recorder's `width=`/`height=`/`fps=`; every other `config`/command-line habit must be dropped.

The background colour is the only wired-up config key, see [01-Quality-and-Output](01-Quality-and-Output.md).

Clip status: `scene_forms` 342 frames / 5.70s, `out_path` 114 frames / 1.90s, `fps-30` 57 frames / 1.90s (30 fps), `fps-60` 114 frames / 1.90s, `mlwindow-540` and `mlwindow-1080` 114 frames / 1.90s each; `record_scene` 130 frames / 2.17s. The two fps clips are aligned frame for frame and differ only in frame count -- which is exactly what honouring the rate looks like.

---

See also: [01-Quality-and-Output](01-Quality-and-Output.md) | [03-Paths-and-Windows](03-Paths-and-Windows.md) | [04-ManimCE-CLI-Cheat-Sheet](04-ManimCE-CLI-Cheat-Sheet.md)
