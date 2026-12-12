"""One-call recording helpers for real-time-manim.

Running a Scene that opens an :class:`~real_time_manim.vulkan_bind.MLWindow`
normally requires you to start/stop the recorder yourself.  These helpers wrap
that plumbing so a caller just says::

    from real_time_manim.record import fast_record_scene, record_scene

    fast_record_scene(MyScene, "preview.mp4", fps=60, hidden=True)
    record_scene(MyScene, "final.mp4", fps=60)

Both accept a Scene *subclass*, a Scene *instance*, or any no-arg callable; any
:class:`MLWindow` the scene opens is auto-recorded and its encode is flushed on
close.  The two map onto the engine's two built-in recorders:

* ``fast_record_scene`` — **offline** record via Vulkan framebuffer readback
  streamed straight to ffmpeg (optionally with a hidden window).  This is the
  path used by a batch renderer; fastest, no visible window.
* ``record_scene`` — **real-time** record against a live window
  (``start_record``/``stop_record``): each frame the play loop presents is
  captured on the render thread and piped to ffmpeg, so the file has exactly
  as many frames as the scene draws.  This is the path used by interactive
  playback.

Each function takes rich keyword arguments so the capture/encode step is
customisable (fps, window visibility, count-only probe, BMP segment mode,
overwrite policy, verbosity).  The native backend supports one window per
process; the ``_partN`` suffix helper remains for a future multi-window
backend.  Every helper returns a small dict describing the files it produced
so scripts can act on the result.
"""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable, Dict, List, Optional, Union

from real_time_manim.output_format import resolve_format
from real_time_manim.prepare import scene_prepared


def _default_out_path() -> str:
    """Where output lands when the caller passes no ``out_path``.

    Prefers the user's ``~/Downloads`` folder (created if missing), falling back
    to the current directory if that cannot be determined.
    """
    d = os.path.join(os.path.expanduser("~"), "Downloads")
    try:
        os.makedirs(d, exist_ok=True)
        return os.path.join(d, "output.mp4")
    except OSError:
        return os.path.join(os.getcwd(), "output.mp4")


# --------------------------------------------------------------------------
# scene normalisation
# --------------------------------------------------------------------------

def _requested_format(width, height, fps):
    """The format the *caller* asked for, or ``None`` when the scene decides.

    ``fast_record_scene(S, "out.mp4")`` used to pin 1920x1080@60 on every
    window, so a scene that wrote ``MLWindow(1080, 1920)`` was recorded at
    1080p -- the same "rewrite the request" the validator was added to remove.
    A pin is only correct when the caller (or ``RTM_RESOLUTION``/``RTM_FPS``)
    named the format, because only then was the encoder told it before the
    scene ran.
    """
    from real_time_manim.output_format import _env_fps, _env_size
    explicit = (width is not None or height is not None or fps is not None
                or _env_size() is not None or _env_fps() is not None)
    if not explicit:
        return None
    return resolve_format(width, height, fps)


@contextlib.contextmanager
def _format_scope(fmt):
    """Pin the output format for every window this scene opens.

    The encoder is told ``(width, height, fps)`` before the scene runs, so the
    drawable must resolve to the same trio.  Without this, a scene that writes
    ``MLWindow(1920, 1080)`` would draw 1080p while a ``--size 1280x720``
    request pipes 720p, which shears every row.  ``fmt`` is ``None`` when the
    caller named no format -- then the scene's own ``MLWindow`` is the request
    and nothing is pinned.  Restores the previous pin on exit, so nested
    FrameServer/record calls compose.
    """
    if fmt is None:
        yield
        return
    from real_time_manim.window import MLWindow
    previous = MLWindow._format_override
    MLWindow._format_override = fmt[:3]
    try:
        yield
    finally:
        MLWindow._format_override = previous


@contextlib.contextmanager
def _device_selection(device):
    """Point this run at one GPU (``RTM_VULKAN_DEVICE``).

    The native picker reads the variable when the window is created, so a
    scene that opens its own ``MLWindow`` (the normal case) still honours
    ``fast_record_scene(..., device=...)``.  The previous value is restored
    afterwards, so a library call does not leak a process-wide choice.
    """
    if device is None:
        yield
        return
    previous = os.environ.get("RTM_VULKAN_DEVICE")
    os.environ["RTM_VULKAN_DEVICE"] = str(device)
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("RTM_VULKAN_DEVICE", None)
        else:
            os.environ["RTM_VULKAN_DEVICE"] = previous


def scene_lifecycle(scene) -> None:
    """Run a scene the way Manim does: ``setup()``, ``construct()``, ``tear_down()``.

    Manim's own ``Scene.render()`` calls ``setup()`` before ``construct()`` and
    ``tear_down()`` at the end; RTM used to call ``construct()`` alone, so
    everything a scene prepares in ``setup()`` was missing --
    ``LinearTransformationScene`` (``moving_vectors``), ``ZoomedScene``
    (``zoomed_display``), ``MovingCameraScene`` (``camera.frame``) and any user
    ``setup()`` hook -- and *nothing* ever ran the ``tear_down()`` finish hook
    (wiki 01-场景与相机/场景/01-Scene基础: "全仓库没有任何地方调
    ``tear_down()``").

    ``tear_down()`` now runs exactly once per scene, in a ``finally`` so a
    scene that raises inside ``construct()`` still gets its finish hook (the
    exception keeps propagating -- RTM only guarantees the hook runs).  Only
    the user hook is called: ``Scene.tear_down`` is a no-op in manim 0.21 and
    the file-writer teardown lives elsewhere (``renderer.scene_finished`` /
    ``file_writer``), which RTM deliberately does not drive -- calling it here
    would double-close encode jobs RTM never opened.
    """
    # Phase 6: capture Scene.add_sound so the recorder can mux a real track
    from real_time_manim import audio_track
    audio_track.install_add_sound_hook(scene)
    scene.setup()
    try:
        scene.construct()
    finally:
        # Duck-typed scenes (any object with construct()) may lack the hook.
        tear_down = getattr(scene, "tear_down", None)
        if callable(tear_down):
            tear_down()


def _as_runner(scene: Union[type, Any, Callable[[], None]]) -> Callable[[], None]:
    """Turn a Scene subclass / Scene instance / callable into a no-arg runner.

    Scenes in real-time-manim drive themselves via ``construct()`` and close
    their own :class:`MLWindow`, so the runner is just: create (if needed) and
    run the scene's lifecycle.
    """
    if isinstance(scene, type):
        if not hasattr(scene, "construct"):
            raise TypeError(
                "scene looks like a class but has no construct(); pass a Scene "
                "subclass, a Scene instance, or a no-arg callable."
            )
        return lambda: scene_lifecycle(scene())
    if hasattr(scene, "construct"):
        return lambda: scene_lifecycle(scene)
    if callable(scene):
        return scene
    raise TypeError(
        "scene must be a Scene subclass, a Scene instance, or a no-arg callable."
    )


def _window_out(out_path: str, index: int) -> str:
    """Per-window output path; first window uses ``out_path``.

    Later windows get a ``_partN`` suffix.  The current native backend allows
    one window per process (``MLWindow`` rejects a second one), so this is a
    defensive helper for a future multi-window backend, not a working feature.
    """
    if index == 0:
        return out_path
    root, ext = os.path.splitext(out_path)
    return f"{root}_part{index + 1}{ext}"


def _guard_overwrite(out_path: str, overwrite: bool, count_only: bool = False) -> None:
    """Raise if the target exists and overwrite is False (count-only probes
    write no file, so they are exempt)."""
    if not overwrite and not count_only and os.path.exists(out_path):
        raise FileExistsError(
            f"target already exists: {out_path} (pass overwrite=True to replace it)"
        )


def _produced_files(out_path: str) -> List[str]:
    """Existing files matching the out_path / its ``_partN`` siblings."""
    if os.path.exists(out_path):
        return [out_path]
    root, ext = os.path.splitext(out_path)
    hits = sorted(
        p for p in os.listdir(os.path.dirname(out_path) or ".") if p.startswith(os.path.basename(root))
    ) if os.path.isdir(os.path.dirname(out_path) or ".") else []
    return [os.path.join(os.path.dirname(out_path) or ".", p) for p in hits]


def _validate_out_path(out_path: str, *, segment=None,
                       count_only: bool = False) -> None:
    """Refuse destinations that cannot produce a video, before the scene runs.

    A missing extension and a directory both used to reach ffmpeg, which exits
    immediately; because the fast-record pipe captures ffmpeg's stderr, the
    caller only saw ``BrokenPipeError: [Errno 32] Broken pipe`` from the first
    frame write.
    """
    if count_only or segment is not None:
        return                       # count-only writes nothing; BMP mode uses a dir
    from real_time_manim.window.recording import check_pipe_destination
    check_pipe_destination(out_path)


def _require_ffmpeg(what: str) -> None:
    """Fail with an actionable message when ffmpeg is not installed."""
    from real_time_manim._ffmpeg import require
    require("ffmpeg", what)


def _remove_incomplete(path: str) -> None:
    """Delete a header-only file left by a failed record (best effort)."""
    try:
        if os.path.isfile(path) and os.path.getsize(path) < 1024:
            os.remove(path)
    except OSError:
        pass


# --------------------------------------------------------------------------
# frame-parallel fast record
# --------------------------------------------------------------------------

class _NotParallelizable(RuntimeError):
    """The scene cannot be handed to worker processes: record it in one pass."""


def _jobs_from_env(jobs):
    """``RTM_JOBS`` as the default for :func:`fast_record_scene`'s ``jobs``.

    The split is opt-in per call, which means every script has to ask for it.
    ``export RTM_JOBS=auto`` (or a worker count) turns it on for a whole shell
    without touching the scene, the same way ``RTM_VIDEO_ENCODER`` picks the
    codec.  An explicit argument always wins, including ``jobs=1`` to force the
    single pass while the variable is set.
    """
    if jobs is not None:
        return jobs
    raw = os.environ.get("RTM_JOBS", "").strip()
    if not raw:
        return None
    if raw.lower() == "auto":
        return "auto"          # normalised: _parallel_plan compares exactly
    try:
        return max(1, int(raw))
    except ValueError:
        return None


def _planned_jobs(jobs) -> int:
    """How many worker processes to use for a pipe-mode fast record.

    ``"auto"`` picks ``min(4, cpus - 1)``; an int is taken as-is, and 1 (or less)
    means the classic single-pass route.  ``None`` never reaches a worker split
    (see ``_parallel_plan``): it is the default single pass.
    """
    if jobs is None or jobs == "auto":
        return max(1, min(4, (os.cpu_count() or 2) - 1))
    return max(1, int(jobs))


# ``jobs="auto"`` splits only from this many frames on.  Every worker pays its
# own interpreter + Vulkan device + construct() startup (~0.5-1 s each,
# measured) while the frame cost only divides by the worker count, and on one
# GPU the workers also contend for the same readback bandwidth: 4 of them
# measured ~4x slower per frame than a single pass, i.e. the GPU work is shared
# rather than multiplied.  The split therefore only pays when the clip is long
# against that fixed cost.  Measured on a 16-core laptop, best of 3:
#
#   * 4 s clip, 120 squares:  single 3.06 s -> jobs=4 3.88 s   (-27 %)
#   * 4 s clip, 800 circles:  single 4.88 s -> jobs=4 4.39 s   (+11 %)
#   * 18 s clip, 40 shapes:   single 14.3 s -> jobs=4 11.7 s   (+22 %)
#
# A 4 s clip is a coin flip, and its loss is bigger than its win, so the
# threshold sits at 8 s: below it one pass is faster *and* starts sooner, above
# it splitting at least cannot lose.
_AUTO_MIN_FRAMES = 480


def _has_main_guard(path: str) -> bool:
    """True when ``path`` keeps its demo behind ``if __name__ == "__main__"``.

    A by-path import executes the script's module body, so without the guard the
    demo would re-run inside every worker (recursing back into
    ``fast_record_scene``).  Such a scene is recorded in one pass instead.
    """
    import ast
    try:
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=path)
    except Exception:
        return False
    for node in tree.body:
        if not isinstance(node, ast.If):
            continue
        test = node.test
        if (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name)
                and test.left.id == "__name__" and len(test.comparators) == 1):
            value = test.comparators[0]
            if isinstance(value, ast.Constant) and value.value == "__main__":
                return True
    return False


def _scene_token(scene) -> Dict[str, str]:
    """A ``{kind, target, qual}`` handle the workers can re-import.

    ``kind`` is ``"module"`` (``target`` is an importable module name) or
    ``"file"`` (``target`` is a script path -- how a directly-run
    ``python my_scene.py`` is reached).  Anything that cannot be re-imported in
    another process (an instance, a lambda, a class defined inside a function, a
    REPL) raises :class:`_NotParallelizable` so the caller records in one pass.
    """
    if not isinstance(scene, type):
        raise _NotParallelizable("only a Scene class can be split across processes")
    qual = getattr(scene, "__qualname__", "") or ""
    if not qual or "<locals>" in qual:
        raise _NotParallelizable("the Scene class is not importable by name")
    module = getattr(scene, "__module__", "") or ""
    if module == "__main__":
        # A script run directly (`python my_scene.py`) has no importable name:
        # hand the worker the file so it can load it by path.
        path = getattr(sys.modules.get("__main__"), "__file__", None)
        if not path or not os.path.exists(path):
            raise _NotParallelizable("cannot locate the running script for workers")
        path = os.path.abspath(path)
        if not _has_main_guard(path):
            raise _NotParallelizable(
                "the script has no `if __name__ == \"__main__\"` guard, so it "
                "cannot be imported by the workers")
        return {"kind": "file", "target": path, "qual": qual}
    if not module:
        raise _NotParallelizable("the Scene class has no module")
    return {"kind": "module", "target": module, "qual": qual}


#: Above this many workers the measured clips get slower, not faster: the
#: workers contend for one GPU and each still rebuilds the scene.
_MAX_USEFUL_WORKERS = 4

#: Evaluation share above which a split is usually a loss: every worker repeats
#: the evaluation of the frames before its window, and that half does not
#: parallelise.
_EVAL_BOUND_RATIO = 0.6


def _suggest_workers(ratio: float, ceiling: int) -> int:
    """How many workers are worth starting for an evaluation share of ``ratio``.

    Measured on the dense-vector scene (720 frames): jobs=2 15.4 s, jobs=3
    14.0 s, jobs=4 14.1 s, jobs=8 15.8 s.  A frame whose evaluation dominates
    does not gain from more processes, because every worker repeats the
    evaluation of the frames before its window; a drawing/encoding-bound frame
    scales until the GPU saturates (4 here).
    """
    ceiling = max(1, int(ceiling))
    if ratio >= _EVAL_BOUND_RATIO:
        return min(2, ceiling)
    if ratio >= 0.35:
        return min(3, ceiling)
    return ceiling


def _worker_advice(want: int, ratio: float) -> Optional[str]:
    """One line of advice about a ``jobs`` choice, or ``None`` when it is fine."""
    if want > _MAX_USEFUL_WORKERS:
        return ("jobs=%d: more than %d workers measured slower on this class of "
                "scene (they contend for the GPU and each rebuilds it); "
                "jobs=%d is the ceiling worth trying"
                % (want, _MAX_USEFUL_WORKERS, _MAX_USEFUL_WORKERS))
    if ratio >= _EVAL_BOUND_RATIO and want > 2:
        return ("this scene is evaluation-bound (%.0f%% of a frame is "
                "animation/updater work that every worker repeats); jobs=2 is "
                "usually as fast as jobs=%d here" % (ratio * 100.0, want))
    return None


def _parallel_plan(scene, jobs, fps: int, hidden: bool, count_only: bool,
                   segment, verbose: bool,
                   width: int = 1920, height: int = 1080
                   ) -> Optional[Dict[str, Any]]:
    """``{jobs, scene_ref, n_frames}`` when this record should be split, else None.

    Only the explicit forms split: ``jobs=N`` and ``jobs="auto"``.  The default
    ``jobs=None`` returns immediately -- deciding needs a probe pass that brings
    up a window and a Vulkan device just to learn the frame count (~1.4 s
    measured), which is not worth paying on the default path for scenes that
    usually turn out to be short.

    The probe prepares the scene (construct + timeline, no frame drawn) so the
    parent knows the frame count *and* that exactly one window is opened.  Its
    ``construct()`` output is deliberately left on screen: the workers then run
    the same construct with their stdout muted, so the user sees it exactly
    once, as in a single-pass record.
    """
    if jobs is None:                               # default: one pass, no probe
        return None
    if count_only or segment is not None or not hidden:
        return None
    if os.environ.get("RTM_IN_WORKER"):
        return None                                # a worker never re-splits
    want = _planned_jobs(jobs)
    if want < 2:
        return None
    auto = jobs == "auto"
    try:
        token = _scene_token(scene)
    except _NotParallelizable as exc:
        if verbose:
            print("[rtm] %s; recording in one pass" % exc)
        return None
    from real_time_manim.frames import FrameServer, _LAST_WINDOWS
    server = FrameServer(scene, width=width, height=height, fps=fps,
                         hidden=True)
    try:
        # Play-by-play frame count (per-play grids, frozen waits via int()),
        # not round(duration * fps): the two disagree whenever a play's
        # duration is not a frame multiple, which made a split record write a
        # different number of frames than the single-pass one.  The fallback
        # keeps a stand-in server (tests, older wrappers) working.
        frame_times = getattr(server, "frame_times", None)
        if callable(frame_times):
            times = frame_times(fps)
            n_frames = len(times)
        else:
            times = []
            n_frames = max(1, int(round(server.duration * fps)))
        n_windows = len(_LAST_WINDOWS)
        # The swapchain extent is the only size that is guaranteed to match the
        # frames a worker will pipe; use it (a hidden window normally equals the
        # request, but a HiDPI/rounding difference here would shear every row).
        probe = getattr(server, "frame_size", None)
        if probe:
            probe_w, probe_h = int(probe[0]), int(probe[1])
        else:
            probe_w, probe_h = int(width), int(height)
        # Cost split (see `_record_worker.frame_block`): every worker pays for
        # the frames before its window by evaluating them without drawing them.
        # Time a few frames both ways on the probe's own window to learn what
        # share of a frame that is, so a scene with heavy updaters gets its
        # bigger blocks early instead of at the end.
        ratio = 0.0
        # A pure timeline (no mobject updater, no stateful animation) is a
        # function of time: the worker jumps to its window instead of replaying
        # the frames before it (Timeline.can_fast_forward / fast_forward_to),
        # so the replay the ratio models costs nothing and the split should be
        # even.  This is the structural answer, and it is also the more
        # reliable one: the probe times a schedule-mode timeline that carries
        # every play at once, which over-states the evaluation share of a
        # multi-play scene (measured on a 15-play Transform scene: 0.70 on the
        # first four frames, where the live per-play walk is ~0.05).
        pure = bool(getattr(getattr(server, "timeline", None),
                            "can_fast_forward", lambda: False)())
        try:
            sample = times[:4] if times else []
            if len(sample) >= 2 and not pure:
                t0 = time.perf_counter()
                for t in sample:
                    server.timeline.render_at(t, draw=False)
                eval_cost = (time.perf_counter() - t0) / len(sample)
                t0 = time.perf_counter()
                for t in sample:
                    server.timeline.render_at(t)
                draw_cost = (time.perf_counter() - t0) / len(sample) - eval_cost
                if eval_cost > 0.0 and draw_cost > 0.0:
                    ratio = min(0.85, eval_cost / (eval_cost + draw_cost))
        except Exception:
            ratio = 0.0
    finally:
        server.close()
    if n_windows != 1:
        if verbose:
            print("[rtm] scene opens %d windows; recording in one pass" % n_windows)
        return None
    if auto and n_frames < _AUTO_MIN_FRAMES:
        return None                                # not long enough to pay off
    if auto:
        # `auto` may pick the worker count: the probe just measured how much of
        # a frame is evaluation (repeated by every worker) versus drawing
        # (split between them).
        want = min(want, _suggest_workers(ratio, want))
    if verbose:
        advice = _worker_advice(want, ratio)
        if advice:
            print("[rtm] %s" % advice)
    # Never spawn a worker whose block would be empty.
    return {"jobs": min(want, n_frames), "scene_ref": token,
            "n_frames": n_frames, "ratio": ratio,
            "width": probe_w, "height": probe_h, "fps": int(fps)}


def _check_segment_formats(segments: List[str], width: int, height: int,
                           fps: int) -> None:
    """Refuse to concatenate segments that were not encoded alike.

    ``ffmpeg -f concat -c copy`` trusts every segment to share one codec and
    one frame size; when they do not, the join either fails with a raw ffmpeg
    message or writes a file whose later frames are garbage.  Each worker
    writes ``<segment>.format.json`` next to its mp4, so the parent can name the
    offending worker and both formats instead of leaving the user with a broken
    video.  The expected trio comes from the probe, which every worker is
    started with, so a mismatch means a worker ignored or could not honour it.
    """
    expected = (int(width), int(height), int(fps))
    for index, seg in enumerate(segments):
        side = seg + ".format.json"
        try:
            with open(side, encoding="utf-8") as fh:
                data = json.load(fh)
            got = (int(data["width"]), int(data["height"]), int(data["fps"]))
        except (OSError, KeyError, TypeError, ValueError):
            raise RuntimeError(
                "worker %d wrote no readable output-format record (%r); "
                "refusing to concatenate segments whose size/frame rate cannot "
                "be verified against %dx%d@%d"
                % (index, side, expected[0], expected[1], expected[2]))
        if got != expected:
            raise RuntimeError(
                "worker %d rendered %dx%d@%d fps but the record is %dx%d@%d "
                "fps; refusing to concatenate segments of different formats"
                % (index, got[0], got[1], got[2],
                   expected[0], expected[1], expected[2]))


def _concat_segments(segments: List[str], out_path: str) -> None:
    """Join the workers' segments in order, without re-encoding."""
    # Guard here as well as in the caller: this is the one external process the
    # parallel path runs itself, and a missing ffmpeg must name itself.
    _require_ffmpeg("join the recorded segments into %r" % out_path)
    lst = out_path + ".concat.txt"
    with open(lst, "w", encoding="utf-8") as fh:
        for seg in segments:
            fh.write("file '%s'\n" % seg.replace("\\", "/"))
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
             "-i", lst, "-c", "copy", out_path], check=True)
    finally:
        if os.path.exists(lst):
            os.remove(lst)


def _worker_sounds(segments: List[str]):
    """The first worker's collected ``add_sound`` cues (they are identical)."""
    for seg in segments:
        side = seg + ".sounds.json"
        if not os.path.exists(side):
            continue
        try:
            with open(side, encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            return None
        if data.get("sounds"):
            return ([tuple(s) for s in data["sounds"]],
                    [dict(k) for k in data.get("kwargs", [])])
    return None


def _worker_subcaptions(segments: List[str]):
    """The first worker's collected subcaption cues (they are identical).

    Workers run ``construct`` in schedule mode, so ``play(subcaption=...)``
    lands in the worker's in-memory store; worker 0 persists it next to its
    segment.  Without this the parent's ``audio_track.reset()`` (below) left
    the flat store empty and no ``.srt`` was ever written for a split record.
    """
    for seg in segments:
        side = seg + ".subcaptions.json"
        if not os.path.exists(side):
            continue
        try:
            with open(side, encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            return None
        if data:
            return [dict(entry) for entry in data]
    return None


def _fast_record_parallel(scene, out_path: str, *, fps: int, jobs: int,
                          scene_ref: Dict[str, str], n_frames: int,
                          width: int = 1920, height: int = 1080,
                          ratio: float = 0.0,
                          overwrite: bool, cleanup: bool,
                          verbose: bool,
                          encoder_settings: Optional[Dict[str, Any]] = None,
                          ) -> Dict[str, Any]:
    """Record by splitting the frame range across ``jobs`` processes.

    Frames of a time-addressable scene are independent, so worker *i* renders
    its own contiguous block into its own mp4; the segments are then
    concatenated with ``-c copy``.  Each worker pays its own ``construct()`` and
    window, so this wins when the scene is long compared with that setup cost.
    Expensive pure setup can be shared once via ``Scene.prepare()`` /
    ``shared_prepare`` (see ``real_time_manim/prepare.py``).
    """
    import tempfile

    out_path = os.path.abspath(out_path)
    _validate_out_path(out_path)
    _require_ffmpeg("record %r" % out_path)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    _guard_overwrite(out_path, overwrite)

    from real_time_manim import audio_track
    audio_track.reset()

    tmp_dir = tempfile.mkdtemp(prefix="rtm_frames_")
    try:
        segments = [os.path.join(tmp_dir, "seg_%03d.mp4" % i) for i in range(jobs)]
        env = dict(os.environ)
        # A worker imports the scene by name, so it needs our import path -- both
        # for `-m` to resolve real_time_manim itself (that happens before the
        # module body runs, hence PYTHONPATH) and for the scene's own module
        # (RTM_RECORD_SYSPATH, inserted by the worker before importing).
        import_path = [os.path.abspath(p) for p in sys.path
                       if p and os.path.isdir(p)]
        env["RTM_RECORD_SYSPATH"] = json.dumps(import_path)
        inherited = env.get("PYTHONPATH")
        env["PYTHONPATH"] = os.pathsep.join(
            import_path + ([inherited] if inherited else []))
        env["PYTHONIOENCODING"] = "utf-8"
        # Workers resolve their own ffmpeg command from the environment, so the
        # parent's encoder kwargs have to travel with the process (and must win
        # over whatever the parent shell exported).
        if encoder_settings:
            env["RTM_VIDEO_ENCODER"] = encoder_settings["encoder"]
            if encoder_settings["crf_explicit"]:
                env["RTM_VIDEO_CRF"] = str(encoder_settings["crf"])
            else:
                env.pop("RTM_VIDEO_CRF", None)
            env["RTM_VIDEO_PRESET"] = encoder_settings["preset"]
            if encoder_settings["bitrate"]:
                env["RTM_VIDEO_BITRATE"] = encoder_settings["bitrate"]
            else:
                env.pop("RTM_VIDEO_BITRATE", None)
            if encoder_settings["vaapi_device"]:
                env["RTM_VAAPI_DEVICE"] = encoder_settings["vaapi_device"]
            else:
                env.pop("RTM_VAAPI_DEVICE", None)
        procs = []
        errs = []
        for i, seg in enumerate(segments):
            cmd = [sys.executable, "-m", "real_time_manim._record_worker",
                   scene_ref["kind"], scene_ref["target"], scene_ref["qual"],
                   str(i), str(jobs), str(n_frames), seg, str(fps),
                   str(width), str(height), "%.4f" % float(ratio)]
            err_path = os.path.join(tmp_dir, "err_%03d.log" % i)
            errs.append(err_path)
            procs.append(subprocess.Popen(
                cmd, env=env, cwd=os.getcwd(),
                stdout=subprocess.DEVNULL,      # parent already printed construct
                stderr=open(err_path, "wb")))
        codes = [p.wait() for p in procs]
        if any(codes):
            raise RuntimeError("frame worker(s) failed: exit codes %s\n%s"
                               % (codes, _tail_logs(errs, codes)))

        good = [s for s in segments
                if os.path.exists(s) and os.path.getsize(s) > 0]
        if not good:
            raise RuntimeError("no worker produced a segment")
        _check_segment_formats(good, width, height, fps)
        _concat_segments(good, out_path)

        sounds = _worker_sounds(good)
        if sounds:
            audio_track.reset()
            audio_track._sounds.extend(sounds[0])
            audio_track._sound_kwargs.extend(sounds[1])
        # Restore the cues AFTER the reset(s) above: `reset()` also empties the
        # subcaption store, so merging earlier would throw them away again.
        captions = _worker_subcaptions(good)
        if captions:
            from real_time_manim.window.play import record_subcaption
            for entry in captions:
                try:
                    record_subcaption(None, entry.get("content", ""),
                                      entry.get("start", 0.0),
                                      entry.get("duration", 0.0))
                except Exception:
                    continue
        if verbose:
            total = sum(_frame_count(s) for s in good)
            print("[FastRecord] Parallel: %d workers x %d frames -> %d frames -> %s"
                  % (jobs, n_frames, total, out_path))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    # The workers each used their own `out_path + ".media"` dir and removed it;
    # the parent wrote no media output, so never touch the shared tree here.
    muxed = audio_track.apply_sounds([out_path], verbose=verbose)
    return {
        "out_path": out_path,
        "windows": [out_path],
        "files": [out_path] if os.path.exists(out_path) else [],
        "with_audio": muxed,
    }


def _tail_logs(paths: List[str], codes: List[int], lines: int = 12) -> str:
    """The tail of each failed worker's stderr, for the error message."""
    parts = []
    for path, code in zip(paths, codes):
        if not code or not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read().strip().splitlines()[-lines:]
        except OSError:
            text = ["<unreadable log>"]
        parts.append("--- %s (exit %d) ---\n%s"
                     % (os.path.basename(path), code, "\n".join(text)))
    return "\n".join(parts)


def _frame_count(path: str) -> int:
    """Frame count of an mp4 (ffprobe), 0 when it cannot be read."""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
             "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", path],
            capture_output=True, text=True, encoding="utf-8").stdout.strip()
        return int(out.splitlines()[0])
    except (OSError, ValueError, IndexError):
        return 0                        # no ffprobe / unreadable file: best effort


# --------------------------------------------------------------------------
# shared patcher
# --------------------------------------------------------------------------

class _AutoRecord:
    """Patch MLWindow so every window a scene opens is auto-recorded.

    Wraps ``MLWindow.__init__`` / ``MLWindow.close`` for the duration of a run.
    ``on_init(window, out_path)`` is called right after the real window is built
    (so the recorder can attach before any frame is played); ``on_close(window)``
    is called before the real ``close`` (which shuts Vulkan down), giving the
    recorder a chance to flush/encode.  Used as a context manager so the patch
    is always restored, even if the scene raises.
    """

    def __init__(self, out_path: str,
                 on_init: Callable[[Any, str], None],
                 on_close: Callable[[Any], None],
                 verbose: bool = True):
        import real_time_manim.window as vb
        self._vb = vb
        self._out_path = out_path
        self._on_init = on_init
        self._on_close = on_close
        self.verbose = verbose
        self._orig_init = vb.MLWindow.__init__
        self._orig_close = vb.MLWindow.close
        self._n_windows = 0
        self._n_closed = 0
        self.windows: List[str] = []  # output path assigned to each opened window

    def __enter__(self) -> "_AutoRecord":
        vb = self._vb
        st = self

        def patched_init(self_, *a, **k):
            st._orig_init(self_, *a, **k)
            out = _window_out(st._out_path, st._n_windows)
            st._n_windows += 1
            st.windows.append(out)
            st._on_init(self_, out)
            if st.verbose:
                print(f"[record] window #{st._n_windows} -> {out}")

        def patched_close(self_):
            st._n_closed += 1
            try:
                st._on_close(self_)
            finally:
                # Always shut the window down, even when the encoder raises
                # (the failure is reported by the caller, not masked by a
                # leaked Vulkan device).
                st._orig_close(self_)

        vb.MLWindow.__init__ = patched_init
        vb.MLWindow.close = patched_close
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        self._vb.MLWindow.__init__ = self._orig_init
        self._vb.MLWindow.close = self._orig_close
        return False  # never swallow exceptions


@contextlib.contextmanager
def _private_output_dirs(cleanup: bool):
    """Keep this render's transient output out of the shared media tree.

    ``cleanup=True`` used to ``rmtree(media/)`` after every record.  That also
    deleted files this process never wrote: a concurrent ManimCE render's
    ``media/videos/.../partial_movie_files``, shared ``media/Tex`` /
    ``media/texts`` caches, or another RTM process's output.  Instead, point
    only the *output* directories (videos, images, partial movie files,
    sections, logs) at a per-run temp dir and remove just that.  The cache
    directories stay under the user's ``media_dir``, so ``restore_tex_cache``
    still warms them and other processes keep their files.

    ``cleanup=False`` leaves every config path untouched, exactly as before.
    """
    if not cleanup:
        yield None
        return

    from manim import config

    run_dir = tempfile.mkdtemp(prefix="rtm_record_")
    targets = {
        "video_dir": os.path.join(run_dir, "videos"),
        "images_dir": os.path.join(run_dir, "images"),
        "partial_movie_dir": os.path.join(run_dir, "partial_movie_files",
                                         "{scene_name}"),
        "sections_dir": os.path.join(run_dir, "sections"),
        "log_dir": os.path.join(run_dir, "logs"),
    }
    previous = {}
    for key, value in targets.items():
        try:
            previous[key] = getattr(config, key)
        except Exception:
            previous[key] = None
        try:
            setattr(config, key, value)
        except Exception:
            # An older/lean config may not expose one of these; the render
            # paths that use it then simply keep their existing location.
            pass
    try:
        yield run_dir
    finally:
        for key, value in previous.items():
            if value is not None:
                try:
                    setattr(config, key, value)
                except Exception:
                    pass
        shutil.rmtree(run_dir, ignore_errors=True)


def _run(scene, out_path: str, on_init, on_close,
         verbose: bool, overwrite: bool, count_only: bool,
         cleanup: bool = True, hidden: Optional[bool] = None,
         expect_files: bool = True, segment=None,
         pipe_segment: bool = False) -> Dict[str, Any]:
    runner = _as_runner(scene)
    out_path = os.path.abspath(out_path)
    _validate_out_path(out_path, count_only=count_only,
                       segment=None if pipe_segment else segment)
    if expect_files:
        _require_ffmpeg("record %r" % out_path)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    _guard_overwrite(out_path, overwrite, count_only)
    from real_time_manim import audio_track
    audio_track.reset()
    rec = _AutoRecord(out_path, on_init, on_close, verbose=verbose)
    # ``hidden`` decides whether the scene's windows are *created* hidden (never
    # shown, so nothing pops onto the desktop) -- not merely hidden afterwards.
    from real_time_manim.window import MLWindow
    prev_hidden = MLWindow._hidden_default
    if hidden is not None:
        MLWindow._hidden_default = bool(hidden)
    try:
        with _private_output_dirs(cleanup):
            with rec:
                runner()
    finally:
        MLWindow._hidden_default = prev_hidden
    # A window that was opened but never closed never ran the encoder finish
    # hook (``_finish_fast_record`` / ``stop_record``): the ffmpeg pipe stays
    # open and the file on disk is a 48-byte header.  That used to be reported
    # as success (audit ``forget_close_fast_record``); fail with an actionable
    # message instead of handing back a broken video, and remove the stub so it
    # cannot be mistaken for a real recording later.
    if expect_files and rec._n_windows and rec._n_closed < rec._n_windows:
        for f in rec.windows:
            _remove_incomplete(f)
        raise RuntimeError(
            "recorded %d window(s) but MLWindow.close() was only called %d "
            "time(s): the encoder was never finished, so the output is "
            "incomplete (and the partial file was removed). Call win.close() "
            "at the end of construct()."
            % (rec._n_windows, rec._n_closed)
        )
    # A scene with no MLWindow draws nothing RTM can capture: it ran on
    # ManimCE's Cairo renderer (writing its own output, which
    # `_private_output_dirs` removes) and used to come back as `files: []` --
    # success, with no video and no explanation.  `self.play(...)` is not
    # enough.
    if expect_files and rec._n_windows == 0:
        raise RuntimeError(
            "the scene ran but opened no MLWindow, so nothing was recorded.\n"
            "RTM only captures frames drawn by an MLWindow. Inside "
            "construct():\n"
            "    win = MLWindow(1920, 1080)\n"
            "    win.scene = self\n"
            "    win.play(Create(mobject), run_time=1.0)\n"
            "    win.close()\n"
            "(`self.play(...)` alone runs on ManimCE's Cairo renderer, which "
            "RTM does not record.)"
        )
    # Rendering leaves transient output behind; `_private_output_dirs` already
    # removed this run's copy without touching the shared media tree.  The
    # cache dirs (media/Tex, media/texts) deliberately survive.
    files = [f for f in (rec.windows if rec.windows else _produced_files(out_path))
             if os.path.exists(f)]
    if segment is not None and not pipe_segment:
        # In BMP mode each ``rec.windows`` entry is a directory, so the generic
        # branch above returns the directories themselves -- not the frames
        # that were written.  Callers use ``files`` to know what is on disk.
        bmps = []
        for target in (rec.windows or [out_path]):
            if os.path.isdir(target):
                bmps.extend(sorted(
                    os.path.join(target, name)
                    for name in os.listdir(target) if name.endswith(".bmp")
                ))
        if not bmps:
            raise RuntimeError(
                "BMP segment mode wrote no frames to %r" % out_path
            )
        files = bmps
    # A 262-byte "video" is what an unbound scene leaves behind (no frame was
    # ever drawn) -- see audit ``unbound_window_fast_record``.  Anything below
    # one kilobyte cannot contain a frame.
    if expect_files:
        for f in files:
            try:
                size = os.path.getsize(f)
            except OSError:
                size = 0
            if size < 1024:
                _remove_incomplete(f)
                raise RuntimeError(
                    "recorded file looks empty/incomplete (%d bytes): %s -- "
                    "did the scene forget `win.scene = self`, or forget "
                    "win.close()? (the incomplete file was removed)"
                    % (size, f)
                )
    # Phase 6: attach the sounds the scene registered (copy the video stream).
    muxed = audio_track.apply_sounds(files, verbose=verbose)
    return {
        "out_path": out_path,
        "windows": rec.windows,
        "files": files,
        "with_audio": muxed,
    }


# --------------------------------------------------------------------------
# public API
# --------------------------------------------------------------------------

def record_scene(scene: Union[type, Any, Callable[[], None]],
                 out_path: Optional[str] = None,
                 *,
                 fps: Optional[int] = None,
                 width: Optional[int] = None,
                 height: Optional[int] = None,
                 overwrite: bool = True,
                 cleanup: bool = True,
                 verbose: bool = True,
                 encoder: Optional[str] = None,
                 crf: Optional[int] = None,
                 preset: Optional[str] = None,
                 bitrate: Optional[str] = None,
                 threads: Optional[int] = None,
                 vaapi_device: Optional[str] = None,
                 device: Optional[str] = None) -> Dict[str, Any]:
    """Record a scene to video in **real time** against a visible window.

    This maps onto ``MLWindow.start_record`` / ``stop_record`` (the interactive
    path).  The window is shown, and every frame the play loop presents is
    captured on the render thread and piped straight to ffmpeg -- one captured
    frame per drawn frame, so a 1.0 s ``play`` at 60 fps contributes exactly
    60 frames (no wall-clock sampling and no duplicate padding).  Encoding
    runs alongside the scene and is finished by ``stop_record``.

    Parameters
    ----------
    scene:
        Scene subclass, Scene instance, or no-arg callable to run.
    out_path:
        Destination ``.mp4``.  Defaults to ``~/Downloads/output.mp4`` when
        omitted.  One window per process is supported; ``_partN`` is reserved
        for a future multi-window backend.
    fps:
        Capture frame rate passed to ``start_record``.  ``None`` uses
        ``RTM_FPS``, then 60.
    width / height:
        Output size.  ``None`` uses ``RTM_RESOLUTION``, then 1920x1080.  The
        size is pinned on the scene's window so the drawable and the encoder
        (``-video_size``) agree.
    overwrite:
        When False, refuse to overwrite an existing ``out_path``.
    cleanup:
        Remove this run's transient output dirs (videos, images, partial movie
        files, sections, logs); shared ``media/Tex`` / ``media/texts`` caches
        survive.  Default True; set False to keep this run's transient output.
    verbose:
        Print per-window progress lines.
    encoder:
        ffmpeg video encoder for the live pipe.  Default ``libx264``
        (``-crf 18 -preset fast``); ``h264_vaapi`` / ``h264_nvenc`` /
        ``h264_videotoolbox`` switch to hardware encoding.  The same names can
        be set with ``RTM_VIDEO_ENCODER``.
    crf:
        Quality number (0-51, lower is better) for encoders that have one:
        x264's CRF, NVENC's CQ, VAAPI's QP, QSV's global_quality.  Default 18.
        For a hardware encoder this replaces the default ``bitrate`` pacing.
    preset:
        x264/NVENC speed preset (default ``fast``).  Hardware encoders that
        have no ``-preset`` ignore it.
    bitrate:
        Target bitrate (``12M``) instead of a quality number.  Default is
        x264's CRF; non-x264 encoders keep their ``12M`` default unless
        ``crf`` is passed.
    threads:
        Cap the encoder's thread pool (``None`` lets the encoder choose).
    vaapi_device:
        DRM render node for a ``*_vaapi`` encoder.  Defaults to
        ``RTM_VAAPI_DEVICE``, then the first ``/dev/dri/renderD*``.
    device:
        Vulkan physical device for the window: an index (``0``), a type
        (``"discrete"`` / ``"integrated"``), or part of its name (``"5080"``).
        Same as ``RTM_VULKAN_DEVICE``.  None takes the default choice, which
        already prefers a discrete GPU over an integrated one.

    Returns
    -------
    dict with ``out_path``, ``windows`` (paths handed to each recorder) and
    ``files`` (those actually present on disk after the run).
    """
    from real_time_manim.window.recording import resolve_encoder
    resolve_encoder(encoder, crf, preset, bitrate, vaapi_device)  # fail early
    fmt = _requested_format(width, height, fps)
    width, height, fps = fmt[:3] if fmt else (None, None, None)

    def on_init(win: Any, out: str) -> None:
        win.start_record(out, fps=fps, encoder=encoder, crf=crf, preset=preset,
                         bitrate=bitrate, threads=threads,
                         vaapi_device=vaapi_device)

    def on_close(win: Any) -> None:
        win.stop_record()

    with _format_scope(fmt), _device_selection(device), \
            scene_prepared(scene):
        return _run(scene,
                    out_path if out_path is not None else _default_out_path(),
                    on_init, on_close, verbose, overwrite, count_only=False,
                    cleanup=cleanup)


def fast_record_scene(scene: Union[type, Any, Callable[[], None]],
                      out_path: Optional[str] = None,
                      *,
                      fps: Optional[int] = None,
                      width: Optional[int] = None,
                      height: Optional[int] = None,
                      hidden: bool = True,
                      count_only: bool = False,
                      segment: Optional[tuple] = None,
                      overwrite: bool = True,
                      cleanup: bool = True,
                      verbose: bool = True,
                      jobs: Union[int, str, None] = None,
                      pipe_segment: bool = False,
                      encoder: Optional[str] = None,
                      crf: Optional[int] = None,
                      preset: Optional[str] = None,
                      bitrate: Optional[str] = None,
                      threads: Optional[int] = None,
                      vaapi_device: Optional[str] = None,
                      device: Optional[str] = None) -> Dict[str, Any]:
    """Record a scene **offline** via fast framebuffer readback.

    Maps onto ``MLWindow.enable_fast_record`` / ``_finish_fast_record`` (the
    batch path): each frame is read straight from the Vulkan
    buffer and streamed to ffmpeg, so no visible window is required and capture
    is the engine's fastest route.

    Parameters
    ----------
    scene:
        Scene subclass, Scene instance, or no-arg callable to run.
    out_path:
        Destination ``.mp4`` (pipe mode) or directory (``segment`` BMP mode).
        Defaults to ``~/Downloads/output.mp4`` when omitted (pipe mode).
    fps:
        Output frame rate passed to ``enable_fast_record``.  ``None`` uses
        ``RTM_FPS``, then 60.
    width / height:
        Output size.  ``None`` uses ``RTM_RESOLUTION``, then 1920x1080.  The
        size is pinned on the scene's window and passed to every frame-parallel
        worker, so ``-video_size`` and the drawable cannot disagree.
    hidden:
        Build the window hidden and never show it (default True), so an offline
        capture never pops a window onto the desktop.  Pass False to watch.
    count_only:
        Probe mode — count frames without capturing or GPU-rendering.
    segment:
        ``(start_frame, end_frame)`` to capture a frame *range* into a BMP
        directory instead of one MP4.  When set, ``out_path`` is a directory.
    overwrite:
        When False, refuse to overwrite an existing target (ignored when
        ``count_only`` since that writes nothing).
    cleanup:
        Remove this run's transient output dirs (videos, images, partial movie
        files, sections, logs); shared ``media/Tex`` / ``media/texts`` caches
        survive.  Default True; set False to keep this run's transient output.
    verbose:
        Print per-window progress lines.
    pipe_segment:
        Internal: keep pipe output even when ``segment`` is set, so the
        frame-parallel worker can stream its own window to its own mp4 instead
        of writing a BMP directory.  Not part of the public API.
    jobs:
        Worker processes for the pipe mode.  ``None`` (default) records in one
        pass -- no probe, nothing to pay for short clips.  ``"auto"`` first
        probes the scene (one extra window bring-up) and then splits only if
        that is a win: an importable single-window Scene of at least
        ``_AUTO_MIN_FRAMES`` frames, across ``min(4, cpus - 1)`` processes.  An
        int asks for that many workers, splitting when the scene allows it (the
        frame count and the single-window requirement are checked once, then the
        range is divided and the segments concatenated losslessly).  ``1`` is
        the classic single pass.  ``RTM_JOBS`` (``auto`` or a number) sets the
        default for the whole shell without touching the scene; an explicit
        argument -- including ``jobs=1`` -- always wins.  Splitting needs a
        Scene *class* importable in
        another process, so instances, lambdas and classes defined inside a
        function (or a script with no ``if __name__ == "__main__"`` guard)
        always fall back to one pass.  Workers still reconstruct the scene;
        move expensive pure setup into a ``@classmethod prepare()`` (read with
        ``prepared()``) or ``shared_prepare()`` so it is computed once.
        Ignored for ``count_only``, ``segment`` and ``hidden=False``.
    device:
        Vulkan physical device for the window: an index (``0``), a type
        (``"discrete"`` / ``"integrated"``), or part of its name (``"5080"``).
        Same as ``RTM_VULKAN_DEVICE``; a frame-parallel record passes it to
        every worker.  None takes the default choice (discrete GPU first).
    encoder / crf / preset / bitrate / threads / vaapi_device:
        ffmpeg codec settings; see :func:`record_scene` for the meaning of
        each.  The defaults are byte-for-byte the x264
        ``-crf 18 -preset fast`` command, so an argument-free call records the
        same file as before.  A frame-parallel record hands the same settings
        to every worker.

    Returns
    -------
    dict with ``out_path``, ``windows`` and ``files`` (see :func:`record_scene`).
    """
    from real_time_manim.window.recording import resolve_encoder
    jobs = _jobs_from_env(jobs)
    fmt = _requested_format(width, height, fps)
    # `jobs` still needs a concrete size for the worker argv; without an
    # explicit format the probe below reports the window's real size, but the
    # plan is only exact when the caller named it.
    probe_fmt = fmt or resolve_format(width, height, fps)
    width, height, fps = (fmt[:3] if fmt else (None, None, None))
    settings = None
    if not count_only:
        _t0 = time.perf_counter()

    def _stamp(result: Dict[str, Any]) -> Dict[str, Any]:
        """Add wall time and frame count to a record's result dict.

        Callers used to time the call themselves and re-read the file to know
        how many frames landed; both are free here.
        """
        try:
            files = result.get("files") or []
            frames = 0
            for path in files:
                try:
                    frames += _frame_count(path)
                except Exception:
                    pass
            result["elapsed"] = time.perf_counter() - _t0
            result["frames"] = frames
        except Exception:
            pass
        return result

    settings = resolve_encoder(encoder, crf, preset, bitrate, vaapi_device)

    with _format_scope(fmt), _device_selection(device), \
            scene_prepared(scene):
        plan = _parallel_plan(scene, jobs, fps, hidden, count_only, segment,
                               verbose, width=probe_fmt[0],
                               height=probe_fmt[1])
        if plan is not None:
            return _stamp(_fast_record_parallel(
                scene, out_path if out_path is not None else _default_out_path(),
                overwrite=overwrite, cleanup=cleanup, verbose=verbose,
                encoder_settings=settings, **plan))

        def on_init(win: Any, out: str) -> None:
            win.enable_fast_record(out, fps=fps, hidden=hidden,
                                   segment=segment, count_only=count_only,
                                   pipe_segment=pipe_segment,
                                   encoder=encoder, crf=crf, preset=preset,
                                   bitrate=bitrate, threads=threads,
                                   vaapi_device=vaapi_device)

        def on_close(win: Any) -> None:
            win._finish_fast_record()

        return _stamp(_run(
            scene,
            out_path if out_path is not None else _default_out_path(),
            on_init, on_close, verbose, overwrite,
            count_only=count_only, cleanup=cleanup, hidden=hidden,
            segment=segment, pipe_segment=pipe_segment,
            expect_files=((not count_only)
                          and (segment is None or pipe_segment))))
