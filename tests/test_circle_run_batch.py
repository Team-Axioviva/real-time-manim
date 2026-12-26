# -*- coding: utf-8 -*-
"""Run-level eligibility for consecutive plain `Circle` leaves.

`_circle_run_from` replaces one memoised `_batch_circle_ok` call per circle
with one tight pass over a consecutive run.  It must enforce the same
conditions: only exact Circle leaves, no camera-image / fixed members, flat
viewport, full progress and visible style.
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from manim import Circle, Square, YELLOW  # noqa: E402
from real_time_manim.window.paint import PaintMixin  # noqa: E402


def _window():
    win = object.__new__(PaintMixin)
    win._batch_flat_2d = True
    return win


def _run(win, roots, skip_ids=None, auto_ids=None, cam_images=None,
         fixed_ids=None):
    last_owner = {id(m): i for i, m in enumerate(roots)}
    return win._circle_run_from(roots, 0, last_owner, skip_ids,
                                auto_ids or set(), cam_images or {},
                                fixed_ids or set())


def _circles(n):
    return [Circle(radius=0.1, color=YELLOW).set_fill(YELLOW, 0.8)
            .move_to([i * 0.3, 0, 0]) for i in range(n)]


def test_plain_circle_run_is_accepted():
    win = _window()
    roots = _circles(5)
    got = _run(win, roots)
    assert got is not None
    run, j = got
    assert run == roots and j == len(roots)


def test_non_flat_viewport_or_hidden_member_rejects_run():
    roots = _circles(5)
    win = _window()
    win._batch_flat_2d = False
    assert _run(win, roots) is None

    win = _window()
    assert _run(win, roots, cam_images={0: "camera"}) is None
    assert _run(win, roots, fixed_ids={id(roots[0])}) is None


def test_run_stops_at_skipped_or_ineligible_member():
    win = _window()
    roots = _circles(7)
    got = _run(win, roots, skip_ids={id(roots[4])})
    assert got is not None
    run, j = got
    assert run == roots[:4] and j == 4

    # A dynamic state flag on a member makes the whole run decline so the
    # generic per-leaf path can classify each circle.
    roots = _circles(5)
    roots[2]._transforming = True
    assert _run(win, roots) is None

    # Too short: the generic direct walk owns runs below four.
    assert _run(win, _circles(3)) is None


def test_run_requires_exact_circle_and_no_children():
    win = _window()
    roots = _circles(5)
    parent = Circle(radius=0.1)
    parent.add(Circle(radius=0.01))       # has submobjects
    roots[1] = parent
    # The run stops at the container and is too short to batch.
    assert _run(win, roots) is None

    assert _run(win, [Square(), *_circles(5)]) is None
