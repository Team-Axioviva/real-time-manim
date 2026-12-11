"""Regression test: a frame-parallel worker may jump to its window.

Issue #133.  ``jobs=N`` draws only its own slice of frames, but every worker
used to *evaluate* the frames before its window (``render_at(draw=False)``) so
a later worker reached the right state.  That replay is what stopped a split
record from scaling: with 4 workers the last one still paid for the whole
timeline.

A timeline with no mobject updater and no stateful animation is a pure function
of ``t`` -- the interpolation is derived from the snapshot ``begin()`` took --
so evaluating once at the window's first frame is identical to stepping through
all of them.  ``Timeline.can_fast_forward`` decides when that holds and
``fast_forward_to`` performs the jump.

Pure Python: stub window, no GPU, no images.
"""
import os
import sys

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from manim import Circle, Rotate, Scene, Square, Transform  # noqa: E402

from real_time_manim.timeline import Timeline  # noqa: E402

FRAMES = 60
DT = 1.0 / 60.0


class _StubWindow:
    """The three calls ``Timeline.render_at`` makes on its window."""

    dll = None

    def sync(self, scene):
        return None

    def tick(self):
        return True

    def request_readback(self):
        return None


def _scene_with(*animations, updater=False):
    """A scene holding the mobjects ``animations`` target, plus their timeline."""
    scene = Scene()
    src = Square(side_length=1.0).move_to([-1.0, 0.0, 0.0])
    dst = Circle(radius=0.6).move_to([1.0, 0.0, 0.0])
    scene.add(src)
    if updater:
        src.add_updater(lambda m, dt: m.rotate(0.01))
    anims = [Transform(src, dst) if a == "transform" else a for a in animations]
    tl = Timeline(_StubWindow(), scene)
    for anim in anims:
        tl.add(anim, 0.0)
    tl.finalize()
    return scene, src, tl


def _walk(tl, src, n=FRAMES):
    """Step every frame, returning the point arrays a worker would see."""
    out = []
    for k in range(n):
        tl.render_at(k * DT)
        out.append(src.points.copy())
    return out


def _jump(tl, src, k):
    """Jump over the first ``k`` frames, then draw frame ``k``."""
    tl.fast_forward_to(k * DT, DT, k)
    tl.render_at(k * DT)
    return src.points.copy()


def test_a_plain_transform_timeline_may_fast_forward():
    _scene, _src, tl = _scene_with("transform")
    assert tl.can_fast_forward() is True


def test_a_mobject_updater_blocks_fast_forward():
    """Every frame then depends on the ones before it: the replay is required."""
    _scene, _src, tl = _scene_with("transform", updater=True)
    assert tl.can_fast_forward() is False


def test_a_stateful_animation_blocks_fast_forward():
    sq = Square(side_length=1.0)
    _scene, _src, tl = _scene_with(Rotate(sq, angle=0.7))
    assert tl.can_fast_forward() is False


def test_fast_forward_matches_the_frame_by_frame_walk():
    """The whole contract: same state, bit for bit, for every jump point."""
    walked, walked_src, walked_tl = _scene_with("transform")
    stepped = _walk(walked_tl, walked_src)
    for k in (1, 17, FRAMES - 1):
        _scene, src, tl = _scene_with("transform")
        assert np.array_equal(_jump(tl, src, k), stepped[k]), (
            "jumping to frame %d produced a different state than walking" % k)


def test_fast_forward_advances_scene_time_by_the_skipped_frames():
    """``Scene.time`` is user-visible, so the skipped frames still count."""
    walked, _src, walked_tl = _scene_with("transform")
    for k in range(FRAMES):
        walked_tl.render_at(k * DT)
    walked_time = walked.time

    _scene, src, tl = _scene_with("transform")
    tl.fast_forward_to((FRAMES - 1) * DT, DT, FRAMES - 1)
    tl.render_at((FRAMES - 1) * DT)
    assert abs(tl.scene.time - walked_time) < 1e-9, (
        "scene.time %r after a jump, %r after the walk"
        % (tl.scene.time, walked_time))


def _waitscene_with_updater():
    """``win.play(Wait(...))`` on a mobject that accumulates every frame."""
    from manim import Wait

    scene = Scene()
    dot = Square(side_length=1.0)
    dot.move_to([0.0, 0.0, 0.0])
    dot.add_updater(lambda m, dt: m.rotate(0.7 * dt))
    scene.add(dot)
    tl = Timeline(_StubWindow(), scene)
    tl.add(Wait(1.5), 0.0)
    tl.finalize()
    return scene, dot, tl


def test_a_draw_false_replay_matches_the_drawn_walk():
    """A segment worker's replay must leave the state a drawn walk leaves.

    This is the exactness argument for ``jobs=N``: the worker evaluates the
    frames before its window with ``render_at(draw=False)``.  Drawing must not
    be part of the state, so switching to drawn frames mid-walk has to be
    invisible -- for an *updater* scene, where the per-frame ``dt`` really does
    accumulate, not just for a pure one.
    """
    _scene, dot, tl = _waitscene_with_updater()
    drawn = []
    for k in range(90):
        tl.render_at(k * DT)
        drawn.append(dot.points.copy())

    _scene, dot, tl = _waitscene_with_updater()
    replayed = []
    for k in range(90):
        if k < 30:
            tl.render_at(k * DT, draw=False)
        else:
            tl.render_at(k * DT)
            replayed.append(dot.points.copy())

    assert replayed, "the test walk produced no frames"
    for i, (a, b) in enumerate(zip(replayed, drawn[30:]), start=30):
        assert np.array_equal(a, b), (
            "frame %d differs after a draw=False replay" % i)
