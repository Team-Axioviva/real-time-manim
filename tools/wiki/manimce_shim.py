# -*- coding: utf-8 -*-
"""manimce_shim -- the CE-side runtime for the wiki's ManimCE twins.

``tools/make_ce_twin.py`` rewrites an RTM page script into a ManimCE one
mechanically (same class bodies, different imports).  The only names it cannot
rewrite are the three below, because ManimCE has no ``MLWindow``:

* :class:`MLWindow` -- stands in for RTM's window.  It swallows the window
  calls and forwards ``play`` to ``Scene.play``, honouring the same play-level
  keywords RTM honours (``run_time`` / ``rate_func`` / the ``path_*`` family:
  they override the value on every animation in that play, which is exactly
  what RTM documents).
* :func:`render` -- renders ``(out_name, class_name, script_path)`` triples
  with ManimCE's own Cairo renderer into
  ``<script dir>/final/<page>/<out_name>.mp4``.
* :func:`concat` -- losslessly joins those fragments into the page twin, the
  way ``fast_record_scene``'s ``PAIRS`` table does on the RTM side.

Output quality is pinned to RTM's fixed output (**1920x1080 @ 60 fps**) so the
twins are frame-aligned with ``assets/RTM output/*.mp4`` and
``tools/wiki_sweep.py`` can diff them.

This module lives next to the generated ``*-manimce.py`` scripts (the generator
puts ``sys.path.insert(0, HERE)`` at the top), so it must stay dependency-free.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys

WIDTH, HEIGHT, FPS = 1920, 1080, 60

#: play-level keywords RTM honours; everything else it warns about and ignores.
PLAY_KWARGS = ("run_time", "rate_func", "path_arc", "path_arc_axis",
               "path_arc_centers", "path_func")


class MLWindow:
    """Minimal stand-in for :class:`real_time_manim.MLWindow`.

    The wiki samples only ever touch ``win.scene``, ``win.play(...)`` and
    ``win.close()`` -- measured across all 116 page scripts -- so that is the
    whole surface this needs.
    """

    def __init__(self, w=WIDTH, h=HEIGHT, hidden=None):
        self.scene = None
        self.width, self.height = w, h
        self.hidden = hidden

    # -- the RTM window surface -------------------------------------------
    def play(self, *animations, **kwargs):
        if self.scene is None:
            raise RuntimeError(
                "manimce_shim.MLWindow.play(): no scene bound "
                "(the sample must do `win.scene = self` first)")
        # RTM applies these to every animation in the play (see its play-level
        # kwarg table); mirror that instead of passing them to Scene.play.
        overrides = {k: kwargs.pop(k) for k in PLAY_KWARGS if k in kwargs}
        if overrides:
            # A `.animate` builder is NOT an Animation yet: manim builds the
            # real `_MethodAnimation` inside `Scene.play` (`prepare_animation`),
            # so setting `run_time` on the builder was silently dropped and
            # every `play(mob.animate..., run_time=...)` ran for the default
            # 1.0 s.  Measured: `move_camera(theta=..., run_time=1.4)` advanced
            # the clock by 1.00 s, so the 3D twins came out 24 frames short and
            # every `.animate` sample was compared against the wrong duration.
            # Build the animations first, then override.
            from manim.animation.animation import prepare_animation
            animations = [prepare_animation(anim) for anim in animations]
            for anim in animations:
                for key, value in overrides.items():
                    setattr(anim, key, value)
        # Call the unbound Scene.play: samples may do `self.play = win.play`
        # (an idiom the manual documents), and going through `self.scene.play`
        # would then recurse for ever.
        from manim import Scene
        return Scene.play(self.scene, *animations, **kwargs)

    def close(self):
        """Nothing to flush: the Cairo renderer writes the file itself."""

    def __repr__(self):
        return f"<manimce_shim.MLWindow {self.width}x{self.height}>"


def _page_name(script_path):
    stem = os.path.splitext(os.path.basename(script_path))[0]
    return stem[:-len("-manimce")] if stem.endswith("-manimce") else stem


def _load(script_path):
    name = "manimce_twin_" + _page_name(script_path).replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, script_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _pin_qhull_hashes():
    """Make ManimCE's ``ConvexHull3D`` face order reproducible for the twins.

    CE hashes each QuickHull point with ``hash(coordinates.tobytes())``, and
    ``hash(bytes)`` is salted per process, so the face order -- and therefore
    the picture, since the faces are translucent and overlap -- changed on
    every run.  RTM's vendored copy hashes the coordinates by value (see
    ``real_time_manim/manim/utils/qhull.py``); apply the same rule here so the
    twin is reproducible AND uses the same face order as RTM, otherwise a hull
    pair can never be compared.
    """
    try:
        import numpy as np
        from manim.utils.qhull import QuickHullPoint
    except Exception:                       # pragma: no cover - optional
        return
    QuickHullPoint.__hash__ = (
        lambda self: hash(tuple(np.asarray(self.coordinates).ravel().tolist()))
    )


def render(names):
    """Render ``(out_name, class_name, script_path)`` triples with ManimCE."""
    if not names:
        return []
    from manim import config          # imported late: the twin's own imports run first

    _pin_qhull_hashes()

    script_path = names[0][2]
    here = os.path.dirname(os.path.abspath(script_path))
    page = _page_name(script_path)
    out_dir = os.path.join(here, "final", page)
    media_dir = os.path.join(here, "final", "_media")
    os.makedirs(out_dir, exist_ok=True)

    config.pixel_width, config.pixel_height = WIDTH, HEIGHT
    config.frame_rate = FPS
    config.media_dir = media_dir
    config.verbosity = "ERROR"
    config.progress_bar = "none"
    config.disable_caching = True
    config.write_to_movie = True
    config.save_last_frame = False
    config.save_pngs = False

    module = _load(script_path)
    written = []
    failed = []
    for out_name, class_name, _ in names:
        # ManimCE leaks the output path into the global config: at the end of a
        # render `SceneFileWriter` does `config["output_file"] = file_path`
        # (scene_file_writer.py:1102), and the next scene then reuses that name
        # (line 267) instead of its own class name -- so every scene after the
        # first overwrites the first one's file.  Clear it per scene.
        config.output_file = None
        try:
            scene = getattr(module, class_name)()
            scene.render()
            produced = _find_mp4(media_dir, class_name)
            if produced is None:
                raise RuntimeError(f"manim produced no file for {class_name}")
            dst = os.path.join(out_dir, out_name + ".mp4")
            shutil.copyfile(produced, dst)
            written.append(dst)
            print(f"[ce] {page}: {out_name}.mp4  <- "
                  f"{os.path.basename(produced)}", flush=True)
        except Exception as exc:
            # ONE sample that ManimCE itself cannot render (a CE bug, or an
            # RTM-only parameter) must not cost the whole page its twins: the
            # wiki's `02b-箭头尖端` has two samples and only one of them trips
            # manim's family-zip check, yet both were lost.  Record it and go on;
            # `concat` skips any group whose fragment is missing.
            failed.append((out_name, f"{type(exc).__name__}: {exc}"))
            print(f"[ce] {page}: {out_name} SKIPPED -- {type(exc).__name__}: "
                  f"{exc}", flush=True)
    shutil.rmtree(media_dir, ignore_errors=True)
    return written, failed


def _find_mp4(media_dir, class_name):
    for root, _dirs, files in os.walk(media_dir):
        for f in files:
            if f == class_name + ".mp4":
                return os.path.join(root, f)
    return None


def concat(parts, dst):
    """Join fragment mp4s (by name) into ``dst`` without re-encoding."""
    here = os.path.dirname(os.path.abspath(dst))
    assets = os.path.dirname(here)
    code_dir = os.path.join(assets, "ManimCE code")
    resolved = []
    for name in parts:
        found = None
        for root, _dirs, files in os.walk(code_dir):
            if name + ".mp4" in files:
                found = os.path.join(root, name + ".mp4")
                break
        if found is None:
            # A fragment is missing because its scene could not be rendered by
            # CE at all (see `render`).  Skip this group instead of aborting the
            # twin: the page's other groups are still valid comparisons.
            print(f"[ce] concat SKIPPED {os.path.basename(dst)} -- no fragment "
                  f"{name}.mp4", flush=True)
            return None
        resolved.append(found)

    os.makedirs(here, exist_ok=True)
    listing = os.path.join(code_dir, "concat.txt")
    with open(listing, "w", encoding="utf-8") as fh:
        for path in resolved:
            fh.write("file '%s'\n" % path.replace("\\", "/"))
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", listing, "-c", "copy", dst],
        check=True)
    os.remove(listing)
    print(f"[ce] concat -> {dst} ({os.path.getsize(dst)} bytes)", flush=True)
    return dst
