# -*- coding: utf-8 -*-
"""One worker of a *frame-parallel* fast record (spawned by ``record.py``).

Frames of a time-addressable scene are independent, so a range of them can be
rendered by its own process with its own window, and the resulting segments are
concatenated afterwards.  The parent decides the frame count and every worker
derives its own range from ``(n_frames, jobs, index)`` -- the same pure function
on every process.

    python -m real_time_manim._record_worker <kind> <target> <qual> \\
        <index> <jobs> <n_frames> <out.mp4> <fps> [<width> <height> <ratio>]

``kind``/``target``/``qual`` identify the scene class (see ``resolve_scene``);
the parent passes its ``sys.path`` through ``RTM_RECORD_SYSPATH`` (and
``PYTHONPATH``, so ``-m`` resolves at all) so repo-local modules and page
scripts still import.
"""
import contextlib
import json
import os
import shutil
import subprocess
import sys


def frame_block(n_frames, jobs, index, ratio=0.0):
    """Contiguous ``[start, end)`` for worker ``index`` (pure, order-preserving).

    The blocks partition ``range(n_frames)`` exactly, in worker order, so
    concatenating the segments in index order reproduces the whole sequence.

    ``ratio`` is the share of a frame's cost that *every* worker pays for the
    frames before its window (they are evaluated without being drawn, see
    ``Timeline.render_at(draw=False)``).  With ``ratio == 0`` the split is even
    (the first ``n_frames % jobs`` blocks one frame longer).  With a positive
    ratio the early workers get bigger blocks and the later ones smaller ones,
    because a later worker replays more frames before it starts drawing:
    worker ``i`` costs ``ratio * start_i + length_i``, and equalising that gives
    a geometric decay ``l_i = l_0 * (1 - ratio) ** i``.
    """
    n_frames = max(0, int(n_frames))
    jobs = max(1, int(jobs))
    index = min(max(0, int(index)), jobs - 1)
    if ratio <= 1e-9:
        base, extra = divmod(n_frames, jobs)
        start = index * base + min(index, extra)
        return start, start + base + (1 if index < extra else 0)
    decay = 1.0 - min(max(float(ratio), 0.0), 0.9)
    weights = [decay ** i for i in range(jobs)]
    total = sum(weights)
    # Round the cumulative share to whole frames; the last block ends exactly
    # at n_frames so the partition stays exact.
    bounds = [0]
    acc = 0.0
    for w in weights:
        acc += w
        bounds.append(int(round(n_frames * acc / total)))
    bounds[0] = 0
    bounds[-1] = n_frames
    # Geometric decay can round a late block down to zero frames; a worker with
    # no frames writes no segment (harmless) but the split should still use
    # every worker it was given, so guarantee one frame each.
    if n_frames >= jobs:
        for i in range(1, jobs):
            bounds[i] = max(bounds[i], i)
            bounds[i] = min(bounds[i], n_frames - (jobs - i))
        for i in range(1, len(bounds)):
            if bounds[i] < bounds[i - 1]:
                bounds[i] = bounds[i - 1]
    else:
        for i in range(1, len(bounds)):
            if bounds[i] < bounds[i - 1]:
                bounds[i] = bounds[i - 1]
    return bounds[index], bounds[index + 1]


def resolve_scene(kind, target, qual):
    """A scene handle from the parent -> the class.

    ``kind="module"`` imports ``target`` by name; ``kind="file"`` loads a script
    by path, which is how a scene defined in a directly-run
    ``python my_scene.py`` is reached (its ``__module__`` is ``"__main__"`` and
    cannot be imported by name).  ``qual`` is the dotted class name inside it.
    """
    import importlib
    import importlib.util

    if kind == "file":
        spec = importlib.util.spec_from_file_location("_rtm_user_scene", target)
        if spec is None or spec.loader is None:
            raise ImportError("cannot load scene script %r" % target)
        obj = importlib.util.module_from_spec(spec)
        sys.modules["_rtm_user_scene"] = obj
        spec.loader.exec_module(obj)
    else:
        obj = importlib.import_module(target)
    for part in qual.split("."):
        if part:
            obj = getattr(obj, part)
    return obj


def segment_ffmpeg(width, height, fps, pix_fmt, out_path, threads=None):
    """Encode one worker's raw frame pipe with the shared settings."""
    from real_time_manim.window.recording import fast_pipe_ffmpeg_args

    return fast_pipe_ffmpeg_args(width, height, fps, pix_fmt, out_path,
                                 threads=threads)


def _private_media_dir(out_path):
    """Point manim's caches at a folder only this worker uses.

    Manim's ``Text`` / ``Tex`` SVG pipeline is *not* concurrency-safe: the cached
    SVG is parsed through a temporary file written next to it and unlinked right
    after (``SVGMobject.generate_mobject``), so two workers handling the same
    text corrupt each other with a partial parse or a "file is in use" unlink.
    A per-worker media dir removes the sharing entirely.
    """
    import real_time_manim                      # installs the bundled manim
    from manim import config

    path = out_path + ".media"
    os.makedirs(path, exist_ok=True)
    config.media_dir = path
    return path


def _dump_sounds(out_path):
    """Persist ``add_sound`` cues so the parent can mux the joined file."""
    from real_time_manim import audio_track

    if not audio_track.has_sounds():
        return
    data = {
        "sounds": [list(entry) for entry in audio_track._sounds],
        "kwargs": [dict(entry) for entry in audio_track._sound_kwargs],
    }
    with open(out_path + ".sounds.json", "w", encoding="utf-8") as fh:
        json.dump(data, fh)


def _dump_subcaptions(out_path):
    """Persist ``play(subcaption=...)`` cues for the parent's ``.srt``."""
    from real_time_manim.window.play import collect_subcaptions

    entries = collect_subcaptions(None)
    if not entries:
        return
    with open(out_path + ".subcaptions.json", "w", encoding="utf-8") as fh:
        json.dump(entries, fh, ensure_ascii=False)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    kind, target, qual, index, jobs, n_frames, out_path, fps = (
        argv[0], argv[1], argv[2], int(argv[3]), int(argv[4]), int(argv[5]),
        argv[6], int(argv[7]))
    # The parent sends ``fps width height ratio``; the trailing pair is
    # optional so an invocation from before the format plumbing (``fps
    # ratio``) still works.  Without a size the worker falls back to the
    # default and cannot write the format sidecar the parent verifies.
    width = height = 0
    ratio = 0.0
    rest = argv[8:]
    if len(rest) == 1:
        ratio = float(rest[0])
    elif len(rest) >= 2:
        width, height = int(rest[0]), int(rest[1])
        if len(rest) > 2:
            ratio = float(rest[2])
    os.environ["RTM_IN_WORKER"] = "1"              # belt and braces: no re-split
    extra = os.environ.get("RTM_RECORD_SYSPATH")
    if extra:
        for path in json.loads(extra):
            if path and path not in sys.path:
                sys.path.insert(0, path)

    from real_time_manim.record import fast_record_scene

    media_dir = _private_media_dir(out_path)
    try:
        scene_cls = resolve_scene(kind, target, qual)
        count = int(n_frames)
        if count <= 0:
            raise RuntimeError(
                "worker %d was started without a frame count" % index)
        start, end = frame_block(count, jobs, index, ratio)
        if end <= start:                        # more workers than frames
            return 0
        # Render THIS WORKER's frames with the single-pass recorder instead of
        # a cold-seek FrameServer: `fast_record_scene(segment=...,
        # pipe_segment=True)` walks the schedule live and streams only the
        # requested window, so a split record produces the *same pixels* as one
        # process by construction (issue #126: the seek path disagreed on a
        # couple of frames per clip).  Frames outside the window are evaluated
        # without being drawn (see `Timeline.render_at(draw=False)`), so a
        # worker pays for its own slice of GPU work only.
        #
        # The parent already ran this construct on screen: keep the workers
        # quiet so a split record prints the scene as often as a single pass
        # does.
        pipeline = {"fps": fps}
        if width > 0 and height > 0:
            pipeline["width"] = width
            pipeline["height"] = height
        with open(os.devnull, "w") as devnull, \
                contextlib.redirect_stdout(devnull):
            fast_record_scene(
                scene_cls, out_path, segment=(start, end), pipe_segment=True,
                hidden=True, overwrite=True, verbose=False, cleanup=False,
                **pipeline)
            if width > 0 and height > 0:
                # The parent refuses to concatenate segments that disagree on
                # the format; record what this worker was told to produce next
                # to the segment.  The pipe itself already validates the
                # readback size against this trio.
                with open(out_path + ".format.json", "w",
                          encoding="utf-8") as fh:
                    json.dump({"width": int(width), "height": int(height),
                               "fps": int(fps)}, fh)
            if index == 0:
                # The parent muxes the concatenated file once all workers are
                # done; every worker hears the same cues, so one report is
                # enough.
                _dump_sounds(out_path)
                _dump_subcaptions(out_path)
        return 0
    finally:
        shutil.rmtree(media_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
